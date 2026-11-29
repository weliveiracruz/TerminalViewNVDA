"""Texto completo do terminal para o campo de texto do visualizador.

Cada bloco vira a linha do pedido (o prompt com o comando, como aparece no
terminal) seguida das linhas da resposta e de uma linha em branco. ``rows``
diz em que linha do texto começa cada bloco, para o Enter na árvore levar o
cursor direto à linha certa.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from . import clipformat


@dataclass
class BlockRows:
	request: Optional[int]  # linha do pedido (None quando o bloco não tem pedido)
	first: int  # primeira linha da resposta
	count: int  # quantas linhas de resposta


@dataclass
class Transcript:
	lines: List[str] = field(default_factory=list)
	rows: Dict[int, BlockRows] = field(default_factory=dict)

	@property
	def text(self) -> str:
		return "\n".join(self.lines)

	def row_for(self, key: int, kind: str, index: int = -1) -> Optional[int]:
		"""Linha do texto para um item da árvore: bloco, pedido, resposta ou linha da resposta."""
		r = self.rows.get(key)
		if r is None:
			return None
		if kind == "line" and 0 <= index < r.count:
			return r.first + index
		if kind in ("response", "line") or r.request is None:
			return r.first if r.count else (r.request if r.request is not None else r.first)
		return r.request


def build_transcript(session) -> Transcript:
	t = Transcript()
	for blk in session.history.blocks:
		request_row: Optional[int] = None
		head = (blk.prompt or "").rstrip() or blk.command
		if head:
			request_row = len(t.lines)
			t.lines.append(head)
		resp = clipformat.clean_lines(blk.lines)
		t.rows[blk.id] = BlockRows(request_row, len(t.lines), len(resp))
		t.lines.extend(resp)
		t.lines.append("")
	while t.lines and not t.lines[-1]:
		t.lines.pop()
	return t
