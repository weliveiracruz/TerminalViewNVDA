"""Árvore de pedidos e respostas do visualizador, com atualização incremental.

Cada bloco do histórico vira um item expansível:

    3. git status — concluído em 2 segundos, 8 linhas
        Pedido: git status
        Resposta: 8 linhas
            On branch main
            ...

``OutlineSync`` compara o histórico atual com o que já está na árvore e manda
ao "backend" (o wx.TreeCtrl no NVDA, um falso nos testes) só as mudanças, para
não mexer no item em que o usuário está.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Protocol

from . import clipformat
from .blocks import OutputBlock
from .i18n import _
from .text import format_duration, lines_text
from .tables import find_tables

# Linhas por resposta na árvore; o resto fica no painel de texto
MAX_TREE_LINES = 1000


def _duration(seconds: float) -> str:
	return format_duration(seconds)


@dataclass
class BlockView:
	key: int
	title: str
	request: str
	response: str
	lines: List[str] = field(default_factory=list)


def block_status(blk: OutputBlock, running: bool) -> str:
	if running:
		# Translators: status of a command that is still running, in the viewer tree.
		return _("running")
	if blk.exit_code not in (None, 0):
		# Translators: status of a failed command in the viewer tree.
		return _("failed with code {code} in {duration}").format(code=blk.exit_code, duration=_duration(blk.duration()))
	# Translators: status of a finished command in the viewer tree.
	return _("finished in {duration}").format(duration=_duration(blk.duration()))


def block_view(
	blk: OutputBlock, position: int, running: bool, max_lines: int = MAX_TREE_LINES, table_headers: bool = True
) -> BlockView:
	cmd = blk.command or _("no command")
	lines = clipformat.clean_lines(blk.lines)
	count = len(lines)
	# Translators: tree item of an output block, e.g. "3. git status — finished in 2 seconds, 8 lines".
	title = _("{pos}. {command} — {status}, {lines}").format(
		pos=position, command=cmd, status=block_status(blk, running), lines=lines_text(count)
	)
	# Translators: tree item with the command that was sent.
	request = _("Request: {command}").format(command=cmd)
	if count:
		# Translators: tree item that groups the lines of the response.
		response = _("Response: {lines}").format(lines=lines_text(count))
	elif running:
		response = _("Response: waiting for output")
	else:
		response = _("Response: no output")
	shown = lines[:max_lines]
	if table_headers and count <= 5000:
		# Linhas de dados de tabela aparecem com o nome das colunas ("Nome: CPU, Valor: 12%")
		for t in find_tables(shown, include_heuristic=False):
			if t.header:
				for r, li in enumerate(t.row_lines):
					shown[li] = t.describe_row(r) or shown[li]
	if count > max_lines:
		# Translators: last tree item when a response has more lines than the tree shows.
		shown.append(_("... {n} more lines in the text box below").format(n=count - max_lines))
	return BlockView(blk.id, title, request, response, [ln if ln.strip() else " " for ln in shown])


def build_outline(session, max_lines: int = MAX_TREE_LINES) -> List[BlockView]:
	current = session.tracker.current
	views = []
	for i, blk in enumerate(session.history.blocks):
		running = blk is current and not blk.finished
		views.append(block_view(blk, i + 1, running, max_lines, session.settings.get("tableHeaders", True)))
	return views


class OutlineBackend(Protocol):
	def add_block(self, key: int, title: str, request: str, response: str) -> None: ...
	def remove_block(self, key: int) -> None: ...
	def set_block_title(self, key: int, title: str) -> None: ...
	def set_request(self, key: int, text: str) -> None: ...
	def set_response(self, key: int, text: str) -> None: ...
	def append_lines(self, key: int, lines: List[str]) -> None: ...
	def reset_lines(self, key: int, lines: List[str]) -> None: ...


class OutlineSync:
	def __init__(self, backend: OutlineBackend) -> None:
		self.backend = backend
		self._mirror: Dict[int, BlockView] = {}
		self._order: List[int] = []

	@property
	def keys(self) -> List[int]:
		return list(self._order)

	def sync(self, views: List[BlockView]) -> None:
		wanted = [v.key for v in views]
		wanted_set = set(wanted)
		for key in [k for k in self._order if k not in wanted_set]:
			self.backend.remove_block(key)
			del self._mirror[key]
		self._order = [k for k in self._order if k in wanted_set]
		for view in views:
			old: Optional[BlockView] = self._mirror.get(view.key)
			if old is None:
				self.backend.add_block(view.key, view.title, view.request, view.response)
				if view.lines:
					self.backend.append_lines(view.key, list(view.lines))
				self._order.append(view.key)
			else:
				if old.title != view.title:
					self.backend.set_block_title(view.key, view.title)
				if old.request != view.request:
					self.backend.set_request(view.key, view.request)
				if old.response != view.response:
					self.backend.set_response(view.key, view.response)
				n = len(old.lines)
				if view.lines[:n] == old.lines:
					if len(view.lines) > n:
						self.backend.append_lines(view.key, view.lines[n:])
				else:
					# Linha reescrita (progresso) ou aviso de truncamento: refaz as linhas
					self.backend.reset_lines(view.key, list(view.lines))
			self._mirror[view.key] = BlockView(view.key, view.title, view.request, view.response, list(view.lines))
