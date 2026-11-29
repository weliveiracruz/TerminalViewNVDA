# Terminal View — visualizador de saída em árvore de pedidos e respostas (RF2.5, RF3.5).
# Enquanto aberto, a árvore acompanha o terminal: um item novo a cada comando enviado e
# as linhas da resposta acrescentadas conforme chegam.
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import addonHandler
import api
import gui
import ui
import wx
from gui import guiHelper

from .engine import clipformat
from .engine.outline import OutlineSync, build_outline
from .engine.transcript import Transcript, build_transcript
from .engine.session import TerminalSession
from .engine.text import lines_text

addonHandler.initTranslation()

REFRESH_MS = 150
_instance: Optional["OutputViewer"] = None


class TreeBackend:
	"""Aplica no wx.TreeCtrl as mudanças calculadas por OutlineSync."""

	def __init__(self, tree):
		self.tree = tree
		self.root = tree.AddRoot("")
		# chave do bloco -> (item do bloco, item do pedido, item da resposta)
		self.items: Dict[int, Tuple[object, object, object]] = {}
		self.lines: Dict[int, List[object]] = {}

	def add_block(self, key, title, request, response):
		blk = self.tree.AppendItem(self.root, title)
		self.tree.SetItemData(blk, ("block", key, -1))
		req = self.tree.AppendItem(blk, request)
		self.tree.SetItemData(req, ("request", key, -1))
		resp = self.tree.AppendItem(blk, response)
		self.tree.SetItemData(resp, ("response", key, -1))
		self.items[key] = (blk, req, resp)
		self.lines[key] = []

	def remove_block(self, key):
		blk = self.items.pop(key)[0]
		self.lines.pop(key, None)
		self.tree.Delete(blk)

	def set_block_title(self, key, title):
		self.tree.SetItemText(self.items[key][0], title)

	def set_request(self, key, text):
		self.tree.SetItemText(self.items[key][1], text)

	def set_response(self, key, text):
		self.tree.SetItemText(self.items[key][2], text)

	def append_lines(self, key, lines):
		resp = self.items[key][2]
		items = self.lines[key]
		for line in lines:
			item = self.tree.AppendItem(resp, line)
			self.tree.SetItemData(item, ("line", key, len(items)))
			items.append(item)

	def reset_lines(self, key, lines):
		resp = self.items[key][2]
		self.tree.DeleteChildren(resp)
		self.lines[key] = []
		self.append_lines(key, lines)


class OutputViewer(wx.Dialog):
	def __init__(self, parent, session: TerminalSession, block_index: Optional[int] = None, line: int = 0):
		# Translators: title of the output viewer window.
		super().__init__(parent, title=_("Terminal output viewer"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.session = session
		self._search = ""
		self._pending = None
		main = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Rótulo criado logo antes da árvore: o Windows o usa como nome acessível dela
		# Translators: label of the tree with each command (request) and its response.
		helper.addItem(wx.StaticText(self, label=_("&Requests and responses")))
		self.tree = wx.TreeCtrl(
			self, style=wx.TR_HAS_BUTTONS | wx.TR_HIDE_ROOT | wx.TR_LINES_AT_ROOT | wx.TR_SINGLE, size=(700, 320)
		)
		helper.addItem(self.tree, flag=wx.EXPAND, proportion=1)
		# Translators: label of the read-only field with the whole terminal text (every command and response).
		self.text = helper.addLabeledControl(
			_("Full terminal &text"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP | wx.HSCROLL, size=(700, 220)
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: button that copies the selected tree item.
		copy = buttons.addButton(self, label=_("&Copy item (Ctrl+C)"))
		# Translators: button that opens the search box (Ctrl+F).
		find = buttons.addButton(self, label=_("&Find... (Ctrl+F)"))
		# Translators: button that shows the selected response as a navigable table.
		table = buttons.addButton(self, label=_("Ta&ble view (Ctrl+T)"))
		# Translators: button that selects the most recent request.
		latest = buttons.addButton(self, label=_("&Latest"))
		close = buttons.addButton(self, id=wx.ID_CLOSE, label=_("Clo&se"))
		helper.addItem(buttons)
		main.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND, proportion=1)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CLOSE)

		self.backend = TreeBackend(self.tree)
		self.sync = OutlineSync(self.backend)
		self.sync.sync(build_outline(session))
		self._transcript = Transcript()
		self._updateTranscript()

		self.tree.Bind(wx.EVT_TREE_SEL_CHANGED, self._onSelChanged)
		self.tree.Bind(wx.EVT_TREE_ITEM_ACTIVATED, self._onActivate)
		copy.Bind(wx.EVT_BUTTON, lambda evt: self._copyItem())
		find.Bind(wx.EVT_BUTTON, lambda evt: self._askFind())
		table.Bind(wx.EVT_BUTTON, lambda evt: self._showTable())
		latest.Bind(wx.EVT_BUTTON, lambda evt: self._selectLatest(focus=True))
		close.Bind(wx.EVT_BUTTON, lambda evt: self.Close())
		self.Bind(wx.EVT_CLOSE, self._onClose)
		self.Bind(wx.EVT_CHAR_HOOK, self._onCharHook)
		session.subscribe(self._onSessionChange)

		self._selectInitial(block_index, line)
		self.CentreOnScreen()

	# --- seleção ---
	def _data(self, item=None):
		item = item if item is not None else self.tree.GetSelection()
		if not item or not item.IsOk():
			return None
		return self.tree.GetItemData(item)

	def _block(self, key):
		for blk in self.session.history.blocks:
			if blk.id == key:
				return blk
		return None

	def _selectInitial(self, block_index, line):
		keys = self.sync.keys
		if not keys:
			self.tree.SetFocus()
			return
		idx = len(keys) - 1 if block_index is None else max(0, min(block_index, len(keys) - 1))
		key = keys[idx]
		blkItem, _req, resp = self.backend.items[key]
		self.tree.Expand(blkItem)
		target = blkItem
		lines = self.backend.lines.get(key, [])
		if line and lines:
			self.tree.Expand(resp)
			target = lines[min(line, len(lines) - 1)]
		self.tree.SelectItem(target)
		self.tree.EnsureVisible(target)
		self.tree.SetFocus()

	def _selectLatest(self, focus=False):
		keys = self.sync.keys
		if not keys:
			return
		item = self.backend.items[keys[-1]][0]
		self.tree.SelectItem(item)
		self.tree.EnsureVisible(item)
		if focus:
			self.tree.SetFocus()

	def _onSelChanged(self, evt):
		# O cursor do campo de texto acompanha a seleção da árvore (sem tirar o foco dela)
		self._caretToSelection()

	def _caretToSelection(self) -> bool:
		data = self._data()
		if data is None:
			return False
		kind, key, idx = data
		row = self._transcript.row_for(key, kind, idx)
		if row is None:
			return False
		pos = self.text.XYToPosition(0, row)
		pos = pos if pos >= 0 else 0
		self.text.SetInsertionPoint(pos)
		self.text.ShowPosition(pos)
		return True

	def _activate(self):
		"""Enter na árvore: vai para o campo de texto completo, na linha do item."""
		self._updateTranscript()
		if self._caretToSelection():
			self.text.SetFocus()

	def _onActivate(self, evt):
		self._activate()

	def _caretRow(self) -> int:
		res = self.text.PositionToXY(self.text.GetInsertionPoint())
		# wxPython 4 devolve (ok, coluna, linha)
		return res[-1] if res and (len(res) < 3 or res[0]) else 0

	def _updateTranscript(self) -> None:
		"""Atualiza o texto completo sem tirar o cursor do lugar onde o usuário está lendo."""
		new = build_transcript(self.session)
		old_text, new_text = self._transcript.text, new.text
		self._transcript = new
		if new_text == old_text:
			return
		if old_text and new_text.startswith(old_text):
			pos = self.text.GetInsertionPoint()
			self.text.AppendText(new_text[len(old_text):])
			self.text.SetInsertionPoint(pos)
		else:
			row = self._caretRow() if old_text else 0
			self.text.SetValue(new_text)
			pos = self.text.XYToPosition(0, min(row, max(0, len(new.lines) - 1)))
			self.text.SetInsertionPoint(pos if pos >= 0 else 0)

	# --- atualização ao vivo ---
	def _onSessionChange(self, session, kind):
		if self._pending is None:
			self._pending = wx.CallLater(REFRESH_MS, self._refresh)

	def _refresh(self):
		self._pending = None
		if not self:
			return
		keysBefore = self.sync.keys
		sel = self._data()
		wasOnLatest = sel is None or bool(keysBefore and sel[1] == keysBefore[-1])
		self.sync.sync(build_outline(self.session))
		keys = self.sync.keys
		newBlock = bool(keys) and (not keysBefore or keys[-1] != keysBefore[-1])
		follow = self.session.settings.get("followLatest", True)
		self._updateTranscript()
		if newBlock and wasOnLatest and follow and self.FindFocus() is not self.text:
			# Quem está no pedido mais recente acompanha o próximo; o NVDA anuncia o item novo
			self._selectLatest()

	# --- cópia ---
	def _itemText(self) -> str:
		data = self._data()
		if data is None:
			return ""
		kind, key, idx = data
		blk = self._block(key)
		if blk is None:
			return ""
		if kind == "request":
			return blk.command
		if kind == "line":
			lines = clipformat.clean_lines(blk.lines)
			return lines[idx] if 0 <= idx < len(lines) else ""
		return self.session.copy_text(blk)

	def _copyItem(self):
		if self.FindFocus() is self.text:
			start, end = self.text.GetSelection()
			text = self.text.GetStringSelection() if end > start else self.text.GetValue()
		else:
			text = self._itemText()
		if not text:
			# Translators: reported when there is nothing to copy.
			ui.message(_("Nothing to copy"))
			return
		if api.copyToClip(text, notify=False):
			# Translators: confirmation after copying, e.g. "Copied: 42 lines".
			ui.message(_("Copied: {lines}").format(lines=lines_text(len(text.splitlines()))))

	def _showTable(self):
		data = self._data()
		blk = self._block(data[1]) if data else None
		if blk is None:
			return
		from . import showTableHtml

		showTableHtml(self.session, blk)

	# --- pesquisa ---
	def _askFind(self):
		# Translators: title and prompt of the find box in the viewer.
		dlg = wx.TextEntryDialog(self, _("Text to find:"), _("Find"), self._search)
		if dlg.ShowModal() == wx.ID_OK:
			self._search = dlg.GetValue()
			self._find(forward=True)
		dlg.Destroy()

	def _find(self, forward=True):
		if not self._search:
			return self._askFind()
		needle = self._search.lower()
		flat = []  # (chave, índice da linha, texto); -1 = o pedido
		for key in self.sync.keys:
			blk = self._block(key)
			if blk is None:
				continue
			flat.append((key, -1, blk.command))
			shown = len(self.backend.lines.get(key, []))
			flat.extend((key, i, ln) for i, ln in enumerate(clipformat.clean_lines(blk.lines)[:shown]))
		if not flat:
			return
		data = self._data()
		pos = -1
		if data is not None:
			kind, key, idx = data
			for k, (fk, fi, _t) in enumerate(flat):
				if fk == key and fi == (idx if kind == "line" else -1):
					pos = k
					break
		step = 1 if forward else -1
		if pos < 0 and not forward:
			pos = len(flat)
		for n in range(1, len(flat) + 1):
			k = (pos + step * n) % len(flat)
			key, idx, text = flat[k]
			if needle in text.lower():
				blkItem, req, resp = self.backend.items[key]
				self.tree.Expand(blkItem)
				if idx < 0:
					target = req
				else:
					self.tree.Expand(resp)
					target = self.backend.lines[key][idx]
				self.tree.SetFocus()
				self.tree.SelectItem(target)
				self.tree.EnsureVisible(target)
				return
		# Translators: reported when the search finds nothing.
		ui.message(_("Not found"))

	def _onCharHook(self, evt):
		key = evt.GetKeyCode()
		if evt.ControlDown() and key == ord("F"):
			self._askFind()
		elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and self.FindFocus() is self.tree:
			# Numa caixa de diálogo o Enter não chega à árvore: tratamos aqui
			self._activate()
		elif evt.ControlDown() and key == ord("T"):
			self._showTable()
		elif key == wx.WXK_F3:
			self._find(forward=not evt.ShiftDown())
		elif evt.ControlDown() and key == ord("C") and self.FindFocus() is self.tree:
			self._copyItem()
		else:
			evt.Skip()

	def _onClose(self, evt):
		global _instance
		self.session.unsubscribe(self._onSessionChange)
		if self._pending is not None:
			self._pending.Stop()
			self._pending = None
		_instance = None
		self.Destroy()


def show(session: TerminalSession, block_index: Optional[int] = None, line: int = 0) -> None:
	global _instance
	if _instance is not None:
		try:
			if _instance.session is session:
				_instance._selectInitial(block_index, line)
				_instance.Raise()
				_instance.tree.SetFocus()
				return
			_instance.Close()
		except Exception:
			_instance = None
	gui.mainFrame.prePopup()
	_instance = OutputViewer(gui.mainFrame, session, block_index, line)
	_instance.Show()
	gui.mainFrame.postPopup()
