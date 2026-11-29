"""Sessão de um terminal: observa a tela e mantém o histórico de pedidos e respostas.

A sessão não fala nada: a leitura do terminal continua sendo a do NVDA. Ela só
alimenta o visualizador, avisando os interessados (``subscribe``) a cada mudança.
"""
from __future__ import annotations

from typing import Any, List, Mapping, Optional

from . import clipformat
from .blocks import HistoryStore, OutputBlock
from .completion import CompletionWatcher
from .i18n import _
from .prompts import DEFAULT_PROMPT_PATTERNS, PromptMatcher, parse_pattern_text
from .settings import effective_settings
from .tables import find_tables, to_html
from .terminals import GENERIC, TerminalInfo
from .tracker import OutputTracker, Update


class TerminalSession:
	def __init__(
		self,
		key: Any,
		info: Optional[TerminalInfo] = None,
		settings: Optional[Mapping[str, Any]] = None,
		app_name: str = "",
	) -> None:
		self.key = key
		self.info = info or GENERIC
		self.app_name = app_name
		self.revision = 0
		self.focused = True
		self._listeners: list = []
		self._completed: Optional[float] = None
		self.settings: dict = {}
		self.apply_settings(settings or {})

	def apply_settings(self, base: Mapping[str, Any]) -> None:
		first = not hasattr(self, "history")
		self.settings = effective_settings(base)
		s = self.settings
		self.matcher = PromptMatcher(parse_pattern_text(s["promptPatterns"], DEFAULT_PROMPT_PATTERNS))
		if first:
			self.history = HistoryStore(s["historyBlocks"], s["historyMB"] * 1024 * 1024)
			self.tracker = OutputTracker(self.matcher, self.history)
			self.watcher = CompletionWatcher(s["silenceSeconds"], s["minDuration"])
		else:
			self.watcher.silence = float(s["silenceSeconds"])
			self.watcher.min_duration = float(s["minDuration"])
			self.history.max_blocks = s["historyBlocks"]
			self.history.max_bytes = s["historyMB"] * 1024 * 1024
			self.tracker.matcher = self.matcher

	# --- entradas ---
	def feed_snapshot(self, text: str, now: float) -> List[OutputBlock]:
		"""Processa uma captura da tela; devolve os blocos que terminaram nela."""
		upd = self.tracker.feed_snapshot(text, now)
		self._watch(upd, now)
		self._notify_update(upd)
		return list(upd.finished)

	def feed_lines(self, lines: List[str], now: float) -> List[OutputBlock]:
		upd = self.tracker.feed_lines(lines, now)
		self._watch(upd, now)
		self._notify_update(upd)
		return list(upd.finished)

	def on_enter(self, now: float) -> None:
		"""Enter num prompt: o pedido entra no histórico na hora, antes da resposta."""
		blk = self.tracker.start_command(now)
		if blk is None:
			self.tracker.mark_command_start(now)
		self.watcher.command_sent(now)
		self.history.reset_cursor()
		self._notify("command")

	# --- fim da resposta (som) ---
	@property
	def waiting(self) -> bool:
		"""Há um Enter aguardando resposta (a verificação periódica deve continuar)."""
		return self.watcher.armed

	def _watch(self, upd: Update, now: float) -> None:
		if upd.baseline or upd.reset:
			return
		if upd.events:
			self.watcher.screen_changed(now)
		snap = self.tracker.snapshot
		prompt_last = bool(snap) and self.matcher.is_prompt(snap[-1])
		# Só conta como "voltou ao prompt" se o prompt é a última linha da tela (onde está o
		# cursor). Uma linha parecida com prompt no meio de uma resposta de IA não encerra nada.
		if prompt_last and (upd.finished or upd.prompt_events):
			self._complete(self.watcher.prompt_returned(now))

	def tick(self, now: float) -> None:
		"""Chamado periodicamente: detecta o fim por silêncio."""
		was_armed = self.watcher.armed
		duration = self.watcher.tick(now)
		if was_armed and not self.watcher.armed:
			# Programas sem prompt (IA no terminal): a resposta acabou por silêncio
			blk = self.tracker.current
			if blk is not None and not blk.finished:
				blk.finish(self.watcher.last_change, "silence")
				self._notify("status")
		self._complete(duration)

	def _complete(self, duration: Optional[float]) -> None:
		if duration is not None and self.settings["completionSound"]:
			self._completed = duration

	def pop_completion(self) -> Optional[float]:
		"""Duração da resposta que acabou de terminar e merece som (uma vez só)."""
		value, self._completed = self._completed, None
		return value

	def reconcile(self, block: OutputBlock, buffer_text: str) -> bool:
		"""Completa um bloco com as linhas que rolaram para fora da área visível."""
		from .locate import reconcile_block

		changed = reconcile_block(buffer_text, block, self.matcher)
		if changed:
			self._notify("output")
		return changed

	# --- avisos de mudança ---
	def subscribe(self, listener) -> None:
		if listener not in self._listeners:
			self._listeners.append(listener)

	def unsubscribe(self, listener) -> None:
		if listener in self._listeners:
			self._listeners.remove(listener)

	@property
	def watched(self) -> bool:
		return bool(self._listeners)

	def _notify_update(self, upd: Update) -> None:
		if upd.started or upd.finished or upd.has_output or upd.baseline or upd.reset:
			self._notify("output")

	def _notify(self, kind: str) -> None:
		self.revision += 1
		for listener in list(self._listeners):
			try:
				listener(self, kind)
			except Exception:
				pass

	# --- consultas do visualizador ---
	def last_block(self) -> Optional[OutputBlock]:
		return self.history.last_with_output()

	def copy_text(self, blk: Optional[OutputBlock] = None) -> str:
		blk = blk or self.last_block()
		if blk is None:
			return ""
		return clipformat.format_block(
			blk,
			include_prompt=self.settings["copyIncludePrompt"],
			join_wrapped_lines=self.settings["copyJoinWrapped"],
		)

	def table_html(self, blk: Optional[OutputBlock] = None) -> Optional[str]:
		"""Página HTML da resposta, com as tabelas navegáveis; None se não houver bloco."""
		blk = blk or self.last_block()
		if blk is None:
			return None
		return to_html(blk.lines, blk.command or _("no command"))

	def has_table(self, blk: Optional[OutputBlock] = None) -> bool:
		blk = blk or self.last_block()
		return bool(blk and find_tables(blk.lines))
