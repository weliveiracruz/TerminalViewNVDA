# Terminal View — visualizador em árvore de pedidos e respostas do terminal, para o NVDA.
# O complemento não muda a leitura do terminal: o NVDA continua falando tudo do jeito nativo
# (inclusive o autocompletar). O addon só observa a tela para montar o visualizador,
# aberto com NVDA+Alt+T, e toca um som quando o terminal termina de responder.
# Copyright (C) 2026 Wellington Cruz
# Licença: GNU General Public License, versão 2.
from __future__ import annotations

import time
from typing import Dict, Optional

import os

import addonHandler
import api
import config
import controlTypes
import core
import globalPluginHandler
import nvwave
import ui
import winUser
import wx
from gui import settingsDialogs
from logHandler import log
from NVDAObjects import NVDAObject
from NVDAObjects.behaviors import LiveText, Terminal
from scriptHandler import script

from . import adapters, viewer
from .engine import i18n as engineI18n
from .engine.session import TerminalSession
from .engine.settings import CONFSPEC, DEFAULTS
from .settingsPanel import CONF_SECTION, TerminalViewPanel

addonHandler.initTranslation()
engineI18n.set_translator(_, globals().get("ngettext"))

# Translators: category of the add-on's commands in the Input Gestures dialog.
CATEGORY = _("Terminal View")
config.conf.spec[CONF_SECTION] = CONFSPEC

# Enquanto o visualizador está aberto ou um Enter aguarda resposta, a tela do terminal é
# relida neste intervalo: a árvore se atualiza e o som de fim toca mesmo com o foco em outro lugar.
WATCH_MS = 500
COMPLETE_SOUND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds", "complete.wav")
VSCODE_APPS = ("code", "code - insiders", "cursor", "windsurf")

_plugin: Optional["GlobalPlugin"] = None


def _now() -> float:
	return time.monotonic()


def onSettingsChanged() -> None:
	if _plugin is not None:
		_plugin.reloadSettings()


# ---------------------------------------------------------------------------
# Classes sobrepostas: o NVDA faz tudo do jeito dele; o addon só observa depois.
# ---------------------------------------------------------------------------
class _TerminalHooks:
	def _ta_session(self) -> Optional[TerminalSession]:
		if _plugin is None or not _plugin.active:
			return None
		return _plugin.sessionFor(self)

	def _ta_observe(self) -> None:
		"""Lê a tela e atualiza o histórico. Nunca fala nem impede a fala do NVDA."""
		try:
			sess = self._ta_session()
			if sess is None:
				return
			text = adapters.read_visible(self)
			if text is not None:
				finished = sess.feed_snapshot(text, _now())
				_plugin.afterFeed(sess, finished, self)
		except Exception:
			log.debugWarning("terminalViewNVDA: erro ao observar o terminal", exc_info=True)

	def event_gainFocus(self):
		super().event_gainFocus()
		if _plugin is not None:
			_plugin.onTerminalFocus(self)

	def event_loseFocus(self):
		try:
			if _plugin is not None and _plugin.active:
				_plugin.sessionFor(self).focused = False
		except Exception:
			pass
		super().event_loseFocus()

	def script_ta_enter(self, gesture):
		try:
			sess = self._ta_session()
			if sess is not None:
				# Lê a linha do prompt antes do Enter, para registrar o comando completo
				self._ta_observe()
				sess.on_enter(_now())
				_plugin.startWatch()
		except Exception:
			log.debugWarning("terminalViewNVDA: erro ao registrar o comando", exc_info=True)
		finally:
			# O Enter segue exatamente como o NVDA o trataria
			flush = getattr(self, "script_flush_queuedChars", None)
			if flush is not None:
				flush(gesture)
			else:
				gesture.send()


class AccessibleLiveText(_TerminalHooks, LiveText):
	"""Terminais em que o NVDA compara o texto (conhost, Windows Terminal, PuTTY, mintty...)."""

	def _reportNewLines(self, lines):
		super()._reportNewLines(lines)
		self._ta_observe()

	__gestures = {"kb:enter": "ta_enter", "kb:numpadEnter": "ta_enter"}


if not hasattr(LiveText, "_reportNewLines"):
	# Versões do NVDA que só têm o anúncio linha a linha
	def _legacyReportNewText(self, line):
		super(AccessibleLiveText, self)._reportNewText(line)
		self._ta_observe()

	AccessibleLiveText._reportNewText = _legacyReportNewText


class AccessibleNotificationTerminal(_TerminalHooks, NVDAObject):
	"""Windows Terminal quando o NVDA usa notificações UIA em vez da comparação de texto."""

	_ta_pending = None

	def event_UIA_notification(self, **kwargs):
		super().event_UIA_notification(**kwargs)
		if self._ta_pending is None and self._ta_session() is not None:
			self._ta_pending = core.callLater(100, self._ta_flush)

	def _ta_flush(self):
		self._ta_pending = None
		self._ta_observe()

	__gestures = {"kb:enter": "ta_enter", "kb:numpadEnter": "ta_enter"}


def _isTerminalClassList(obj, clsList) -> bool:
	if any(isinstance(c, type) and issubclass(c, Terminal) for c in clsList):
		return True
	try:
		if obj.role == controlTypes.Role.TERMINAL:
			return True
	except Exception:
		pass
	info = adapters.identify_obj(obj)
	return info is not None and info.adapter != "unsupported"


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	scriptCategory = CATEGORY

	def __init__(self):
		super().__init__()
		global _plugin
		_plugin = self
		self.sessions: Dict[tuple, TerminalSession] = {}
		self.objects: Dict[tuple, object] = {}
		self.lastKey: Optional[tuple] = None
		self._watchTimer = None
		self.settings = dict(DEFAULTS)
		self.reloadSettings()
		settingsDialogs.NVDASettingsDialog.categoryClasses.append(TerminalViewPanel)

	def terminate(self):
		global _plugin
		try:
			settingsDialogs.NVDASettingsDialog.categoryClasses.remove(TerminalViewPanel)
		except ValueError:
			pass
		self._stopWatch()
		self.sessions.clear()
		self.objects.clear()
		_plugin = None
		super().terminate()

	# --- configurações ---
	@property
	def active(self) -> bool:
		return bool(self.settings.get("enabled", True))

	def reloadSettings(self) -> None:
		section = config.conf[CONF_SECTION]
		self.settings = {k: section[k] for k in DEFAULTS}
		for sess in self.sessions.values():
			sess.apply_settings(self.settings)

	def _debug(self, msg, *args, text: bool = False) -> None:
		level = self.settings.get("debugLevel", "off")
		if level == "off" or (text and level != "text"):
			return
		log.info("terminalViewNVDA: " + msg, *args)

	# --- sessões ---
	def chooseNVDAObjectOverlayClasses(self, obj, clsList):
		hasLiveText = any(isinstance(c, type) and issubclass(c, LiveText) for c in clsList)
		hasNotifications = any("NotificationsBased" in getattr(c, "__name__", "") for c in clsList)
		if not (hasLiveText or hasNotifications):
			return
		if not _isTerminalClassList(obj, clsList):
			return
		clsList.insert(0, AccessibleLiveText if hasLiveText else AccessibleNotificationTerminal)

	def sessionFor(self, obj) -> TerminalSession:
		key = adapters.session_key(obj)
		sess = self.sessions.get(key)
		if sess is None:
			self._dropClosed()
			info = adapters.info_for(obj)
			sess = TerminalSession(key, info, self.settings, app_name=adapters.app_name(obj))
			self.sessions[key] = sess
			self._debug("nova sessão %s (%s, adaptador %s)", key, info.id, info.adapter)
		self.objects[key] = obj
		self.lastKey = key
		return sess

	def _dropClosed(self) -> None:
		for key in [k for k in self.sessions if not winUser.isWindow(k[0])]:
			self.sessions.pop(key, None)
			self.objects.pop(key, None)
			if self.lastKey == key:
				self.lastKey = None

	def onTerminalFocus(self, obj) -> None:
		if self.active:
			self.sessionFor(obj).focused = True
			obj._ta_observe()

	def playCompletion(self, sess: TerminalSession) -> None:
		duration = sess.pop_completion()
		if duration is None:
			return
		self._debug("resposta concluída em %.1f s", duration)
		try:
			nvwave.playWaveFile(COMPLETE_SOUND, asynchronous=True)
		except Exception:
			log.debugWarning("terminalViewNVDA: não foi possível tocar o som", exc_info=True)

	def afterFeed(self, sess: TerminalSession, finished, obj) -> None:
		self.playCompletion(sess)
		if finished:
			self._debug("%d bloco(s) concluído(s)", len(finished))
		if sess.info.adapter in adapters.FULL_BUFFER_ADAPTERS:
			for blk in finished:
				if blk.line_count >= 20:
					full = adapters.read_all(obj)
					if full and sess.reconcile(blk, full):
						self._debug("bloco %d completado a partir do buffer", blk.id)

	def event_liveRegionChange(self, obj, nextHandler):
		nextHandler()
		if not self.active or adapters.app_name(obj) not in VSCODE_APPS:
			return
		try:
			focus = api.getFocusObject()
			if not self._isVSCodeTerminal(focus):
				return
			text = getattr(obj, "name", None) or adapters.read_all(obj) or ""
			if text.strip():
				self.sessionFor(focus).feed_lines([text], _now())
		except Exception:
			log.debugWarning("terminalViewNVDA: erro ao observar o VS Code", exc_info=True)

	@staticmethod
	def _isVSCodeTerminal(obj) -> bool:
		if obj is None or adapters.app_name(obj) not in VSCODE_APPS:
			return False
		return "terminal" in (getattr(obj, "name", None) or "").lower()

	def _targetSession(self):
		"""O terminal em foco; se o foco estiver em outro lugar, o último terminal usado."""
		focus = api.getFocusObject()
		if isinstance(focus, _TerminalHooks) or self._isVSCodeTerminal(focus):
			sess = self.sessionFor(focus)
			if isinstance(focus, _TerminalHooks):
				focus._ta_observe()
			return sess
		if self.lastKey in self.sessions and winUser.isWindow(self.lastKey[0]):
			return self.sessions[self.lastKey]
		return None

	# --- atualização em segundo plano enquanto o visualizador está aberto ---
	def startWatch(self) -> None:
		if self._watchTimer is None:
			self._watchTimer = core.callLater(WATCH_MS, self._onWatch)

	def _stopWatch(self) -> None:
		if self._watchTimer is not None:
			try:
				self._watchTimer.Stop()
			except Exception:
				pass
			self._watchTimer = None

	def _onWatch(self):
		self._watchTimer = None
		if not self.active:
			return
		active = [(k, s) for k, s in self.sessions.items() if s.watched or s.waiting]
		if not active:
			return
		now = _now()
		for key, sess in active:
			obj = self.objects.get(key)
			try:
				# Com o terminal em foco, o próprio NVDA avisa as mudanças; fora dele, relemos a tela
				if obj is not None and isinstance(obj, _TerminalHooks) and (sess.watched or not sess.focused):
					obj._ta_observe()
				sess.tick(now)
				self.playCompletion(sess)
			except Exception:
				log.debugWarning("terminalViewNVDA: erro na verificação periódica", exc_info=True)
		self._watchTimer = core.callLater(WATCH_MS, self._onWatch)

	# --- comando ---
	# Translators: description of the command that opens the output viewer.
	@script(description=_("Opens the viewer with the requests and responses of the terminal"), gesture="kb:NVDA+alt+t")
	def script_openViewer(self, gesture):
		if not self.active:
			# Translators: reported when the add-on is turned off in its settings.
			ui.message(_("Terminal View is off"))
			return
		focus = api.getFocusObject()
		info = adapters.identify_obj(focus) if focus is not None else None
		if info is not None and info.adapter == "unsupported":
			# Translators: reported for terminals that do not expose their text to screen readers.
			ui.message(_("This terminal does not expose its text to screen readers. Terminal View cannot read it."))
			return
		sess = self._targetSession()
		if sess is None:
			# Translators: reported when no terminal has been used yet.
			ui.message(_("No terminal found. Focus a terminal and try again."))
			return
		wx.CallAfter(viewer.show, sess)
		self.startWatch()


def showTableHtml(sess, blk) -> None:
	"""Abre a resposta como página HTML: T vai para a tabela, Ctrl+Alt+setas navegam nas células."""
	page = sess.table_html(blk)
	# Translators: title of the window that shows an output with navigable tables.
	title = _("Output of {command}").format(command=blk.command or _("no command"))
	try:
		ui.browseableMessage(page, title, isHtml=True)
	except Exception:
		log.debugWarning("terminalViewNVDA: browseableMessage falhou; abrindo no navegador", exc_info=True)
		import os
		import tempfile

		path = os.path.join(tempfile.gettempdir(), "terminalViewNVDA-tabela.html")
		with open(path, "w", encoding="utf-8") as f:
			f.write(page)
		os.startfile(path)
