"""Bloco de saída (comando + resposta) e o histórico de blocos (RF2, RNF3)."""
from __future__ import annotations

import itertools
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, List, Optional

_ids = itertools.count(1)


@dataclass
class OutputBlock:
	command: str = ""
	prompt: str = ""
	lines: List[str] = field(default_factory=list)
	start: float = 0.0
	end: Optional[float] = None
	exit_code: Optional[int] = None
	completion_source: Optional[str] = None  # marker | prompt | process | silence
	truncated: bool = False
	id: int = field(default_factory=lambda: next(_ids))

	@property
	def finished(self) -> bool:
		return self.end is not None

	@property
	def line_count(self) -> int:
		return len(self.lines)

	@property
	def text(self) -> str:
		return "\n".join(self.lines)

	def duration(self, now: Optional[float] = None) -> float:
		stop = self.end if self.end is not None else now
		if stop is None:
			return 0.0
		return max(0.0, stop - self.start)

	def size(self) -> int:
		return sum(len(line) + 1 for line in self.lines) + len(self.command)

	def finish(self, now: float, source: str, exit_code: Optional[int] = None) -> None:
		if self.end is None:
			self.end = now
			self.completion_source = source
		if exit_code is not None:
			self.exit_code = exit_code


class HistoryStore:
	"""Fila circular de blocos de um terminal, limitada em quantidade e bytes."""

	def __init__(self, max_blocks: int = 200, max_bytes: int = 10 * 1024 * 1024) -> None:
		self.max_blocks = max(1, int(max_blocks))
		self.max_bytes = max(1024, int(max_bytes))
		self._blocks: Deque[OutputBlock] = deque()
		self._bytes = 0
		# Índice do bloco "selecionado" pela navegação P/N; None = o mais recente
		self._cursor: Optional[int] = None

	def __len__(self) -> int:
		return len(self._blocks)

	def __iter__(self):
		return iter(self._blocks)

	@property
	def blocks(self) -> List[OutputBlock]:
		return list(self._blocks)

	def add(self, block: OutputBlock) -> OutputBlock:
		self._blocks.append(block)
		self._bytes += block.size()
		self._cursor = None
		self._trim()
		return block

	def grew(self, block: OutputBlock, added_bytes: int) -> None:
		"""Avisa que um bloco do histórico recebeu mais linhas."""
		self._bytes += added_bytes
		self._trim(keep=block)

	def _trim(self, keep: Optional[OutputBlock] = None) -> None:
		while len(self._blocks) > self.max_blocks or (
			self._bytes > self.max_bytes and len(self._blocks) > 1
		):
			if self._blocks[0] is keep:
				break
			old = self._blocks.popleft()
			self._bytes -= old.size()
			if self._cursor is not None:
				self._cursor = max(0, self._cursor - 1)
		# Um bloco gigante sozinho: corta as linhas mais antigas
		if self._bytes > self.max_bytes and self._blocks:
			blk = self._blocks[-1] if keep is None else keep
			while blk.lines and self._bytes > self.max_bytes:
				removed = blk.lines.pop(0)
				self._bytes -= len(removed) + 1
				blk.truncated = True

	def last(self) -> Optional[OutputBlock]:
		return self._blocks[-1] if self._blocks else None

	def last_with_output(self) -> Optional[OutputBlock]:
		"""Último bloco com saída ou comando (ignora prompts vazios)."""
		for blk in reversed(self._blocks):
			if blk.lines or blk.command:
				return blk
		return None

	def last_finished(self) -> Optional[OutputBlock]:
		for blk in reversed(self._blocks):
			if blk.finished:
				return blk
		return None

	def index_of(self, block: OutputBlock) -> int:
		for i, b in enumerate(self._blocks):
			if b is block:
				return i
		return -1

	# --- navegação (RF2.3) ---
	@property
	def cursor(self) -> Optional[int]:
		return self._cursor

	def current(self) -> Optional[OutputBlock]:
		if not self._blocks:
			return None
		if self._cursor is None:
			return self._blocks[-1]
		return self._blocks[self._cursor]

	def move(self, delta: int) -> Optional[OutputBlock]:
		"""Move a seleção; devolve o novo bloco ou None se já estava na borda."""
		if not self._blocks:
			return None
		pos = len(self._blocks) - 1 if self._cursor is None else self._cursor
		new = pos + delta
		if new < 0 or new >= len(self._blocks):
			return None
		self._cursor = new
		return self._blocks[new]

	def reset_cursor(self) -> None:
		self._cursor = None

	def clear(self) -> None:
		self._blocks.clear()
		self._bytes = 0
		self._cursor = None
