"""Detecção de tabelas na saída do terminal e conversão para HTML navegável.

Formatos reconhecidos:
  box        bordas de desenho de caixa (│ ─ ┼)            confiável
  ascii      bordas ASCII (| e +---+) e tabelas Markdown    confiável
  dashes     colunas alinhadas com linha de traços abaixo   confiável
             do cabeçalho (PowerShell Format-Table, tasklist, docker, Get-*)
  spaces     colunas alinhadas só por espaços (df -h, ps)   heurística
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from .i18n import _, ngettext
from .text import strip_ansi

_BOX_V = "│┃║"
_BOX_BORDER_RE = re.compile(r"^\s*[┌┏╔├┣╠└┗╚╭╰─━═┬┳╦┼╋╬┴┻╩┐┓╗┤┫╣┘┛╝╮╯\s]+$")
_BOX_HEAD_SEP_RE = re.compile(r"^\s*[├┣╠╞╟].*[┤┫╣╡╢]\s*$")
_ASCII_BORDER_RE = re.compile(r"^\s*\+[-=+:]+\+\s*$")
_MD_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")
_DASH_RULE_RE = re.compile(r"^\s*[-=]{2,}(?:\s+[-=]{2,})+\s*$")

CONFIDENT = ("box", "ascii", "dashes")


@dataclass
class Table:
	kind: str
	start: int  # índice da primeira linha (inclusive) no texto original
	end: int  # índice final (exclusivo)
	header: Optional[List[str]]
	rows: List[List[str]] = field(default_factory=list)
	# linha original -> índice da linha de dados (para a leitura ao vivo)
	row_lines: List[int] = field(default_factory=list)

	@property
	def columns(self) -> int:
		widths = [len(r) for r in self.rows] + ([len(self.header)] if self.header else [])
		return max(widths) if widths else 0

	@property
	def confident(self) -> bool:
		return self.kind in CONFIDENT

	def headers(self) -> List[str]:
		n = self.columns
		head = list(self.header or [])
		# Translators: generated column name when a table has no header, e.g. "Column 3".
		return [h if h else _("Column {n}").format(n=i + 1) for i, h in enumerate(head + [""] * (n - len(head)))]

	def describe_row(self, index: int) -> str:
		"""Linha de dados lida com o nome das colunas: "Nome: CPU, Valor: 12%"."""
		row = self.rows[index]
		heads = self.headers()
		parts = []
		for i, value in enumerate(row):
			if value:
				parts.append(f"{heads[i]}: {value}" if self.header else value)
		return ", ".join(parts)


def _split_sep(line: str, seps: str) -> List[str]:
	cells = re.split("[" + re.escape(seps) + "]", line)
	if cells and not cells[0].strip():
		cells = cells[1:]
	if cells and not cells[-1].strip():
		cells = cells[:-1]
	return [c.strip() for c in cells]


def _pipe_table(lines: List[str], i: int, seps: str, border_re, kind: str) -> Optional[Table]:
	"""Tabela com separadores verticais a partir da linha i.

	O cabeçalho é a primeira linha de dados quando ela vem seguida de uma linha
	separadora (├──┼──┤, +----+, |---|---|) e há mais dados depois.
	"""
	start = i
	items: List[Tuple[str, int, List[str]]] = []  # ("sep"|"row", linha, células)
	while i < len(lines):
		line = lines[i]
		if border_re.match(line) or (kind == "ascii" and _MD_SEP_RE.match(line)) or (
			kind == "box" and _BOX_HEAD_SEP_RE.match(line) and not any(c in line for c in seps)
		):
			items.append(("sep", i, []))
		elif sum(line.count(c) for c in seps) >= 2:
			items.append(("row", i, _split_sep(line, seps)))
		else:
			break
		i += 1
	rows = [(idx, cells) for k, idx, cells in items if k == "row"]
	if len(rows) < 2:
		return None
	header: Optional[List[str]] = None
	first_pos = next(n for n, it in enumerate(items) if it[0] == "row")
	if first_pos + 1 < len(items) and items[first_pos + 1][0] == "sep" and any(
		it[0] == "row" for it in items[first_pos + 2:]
	):
		header = rows[0][1]
		rows = rows[1:]
	return Table(kind, start, i, header, [c for _i, c in rows], [idx for idx, _c in rows])


def _runs_from_rule(rule: str) -> List[Tuple[int, int]]:
	return [(m.start(), m.end()) for m in re.finditer(r"[-=]+", rule)]


def _cut(line: str, starts: List[int]) -> List[str]:
	"""Corta nas posições de início de cada coluna (colunas separadas por espaços)."""
	cells = []
	for k, s in enumerate(starts):
		e = starts[k + 1] if k + 1 < len(starts) else len(line)
		cells.append(line[s:e].strip() if s < len(line) else "")
	return cells


def _cut_by_runs(line: str, runs: List[Tuple[int, int]]) -> List[str]:
	"""Corta pela régua de traços, aceitando valores alinhados à direita ou mais largos.

	Entre duas colunas, o corte é o último espaço da linha no intervalo entre o fim
	dos traços de uma e o início dos traços da seguinte.
	"""
	cuts = [0]
	for k in range(len(runs) - 1):
		lo, hi = runs[k][1], runs[k + 1][0]
		cut = hi
		for p in range(min(hi, len(line) - 1), lo - 1, -1):
			if p < len(line) and line[p] == " ":
				cut = p
				break
		cuts.append(max(cut, cuts[-1]))
	cuts.append(max(len(line), cuts[-1]))
	return [line[cuts[k]:cuts[k + 1]].strip() for k in range(len(runs))]


def _dash_table(lines: List[str], i: int) -> Optional[Table]:
	"""Cabeçalho na linha i, régua de traços em i+1, dados até a linha em branco."""
	if i + 1 >= len(lines) or not lines[i].strip() or not _DASH_RULE_RE.match(lines[i + 1]):
		return None
	runs = _runs_from_rule(lines[i + 1])
	header = _cut_by_runs(lines[i], runs)
	rows, row_lines = [], []
	j = i + 2
	while j < len(lines) and lines[j].strip():
		rows.append(_cut_by_runs(lines[j], runs))
		row_lines.append(j)
		j += 1
	if not rows:
		return None
	return Table("dashes", i, j, header, rows, row_lines)


def _space_table(lines: List[str], i: int) -> Optional[Table]:
	"""Bloco de 3+ linhas cujas colunas se alinham por espaços na mesma posição."""
	j = i
	while j < len(lines) and lines[j].strip():
		j += 1
	block = lines[i:j]
	if len(block) < 3:
		return None
	width = max(len(ln) for ln in block)
	gap = [all(p >= len(ln) or ln[p] == " " for ln in block) for p in range(width)]
	starts = [0] if not gap[0] else []
	run = widest = 0
	for p in range(1, width):
		run = run + 1 if gap[p - 1] else 0
		if not gap[p] and gap[p - 1]:
			starts.append(p)
			widest = max(widest, run)
	# Tabela de verdade tem 3+ colunas e algum espaçamento largo (texto corrido não tem)
	if len(starts) < 3 or widest < 2:
		return None
	cells = [_cut(ln, starts) for ln in block]
	filled = sum(1 for row in cells for c in row if c) / float(len(cells) * len(starts))
	if filled < 0.7:
		return None
	first = cells[0]
	numeric = lambda c: bool(re.fullmatch(r"[-+]?[\d.,]+[%KMGTB]*", c))  # noqa: E731
	header = first if not any(numeric(c) for c in first) else None
	rows = cells[1:] if header else cells
	row_lines = list(range(i + 1, j)) if header else list(range(i, j))
	return Table("spaces", i, j, header, rows, row_lines)


def find_tables(raw_lines: List[str], include_heuristic: bool = True) -> List[Table]:
	lines = [strip_ansi(ln).rstrip() for ln in raw_lines]
	tables: List[Table] = []
	i = 0
	while i < len(lines):
		line = lines[i]
		t: Optional[Table] = None
		if any(c in line for c in _BOX_V) or (_BOX_BORDER_RE.match(line) and re.search("[─━═]", line)):
			t = _pipe_table(lines, i, _BOX_V, _BOX_BORDER_RE, "box")
		elif line.count("|") >= 2 or _ASCII_BORDER_RE.match(line):
			t = _pipe_table(lines, i, "|", _ASCII_BORDER_RE, "ascii")
		if t is None:
			t = _dash_table(lines, i)
		if t is None and include_heuristic and line.strip() and (i == 0 or not lines[i - 1].strip()):
			t = _space_table(lines, i)
		if t is not None:
			tables.append(t)
			i = max(t.end, i + 1)
		else:
			i += 1
	return tables


# --- HTML ---
def to_html(raw_lines: List[str], title: str, lang: str = "pt-BR") -> str:
	"""Página com o texto e as tabelas da resposta; tabelas com <th scope="col">."""
	lines = [strip_ansi(ln).rstrip() for ln in raw_lines]
	tables = find_tables(lines)
	parts: List[str] = [f"<h1>{html.escape(title)}</h1>"]
	pos = 0
	text: List[str] = []

	def flush_text():
		chunk = "\n".join(text).strip("\n")
		if chunk.strip():
			parts.append("<pre>" + html.escape(chunk) + "</pre>")
		text.clear()

	for n, t in enumerate(tables, 1):
		text.extend(lines[pos:t.start])
		flush_text()
		heads = t.headers()
		# Translators: caption of a table in the HTML view, e.g. "Table 1: 12 rows, 4 columns".
		caption = _("Table {n}: {rows}, {cols}").format(
			n=n,
			rows=ngettext("{n} row", "{n} rows", len(t.rows)).format(n=len(t.rows)),
			cols=ngettext("{n} column", "{n} columns", t.columns).format(n=t.columns),
		)
		out = [f"<table><caption>{html.escape(caption)}</caption>", "<thead><tr>"]
		out += [f'<th scope="col">{html.escape(h)}</th>' for h in heads]
		out.append("</tr></thead><tbody>")
		for row in t.rows:
			cells = list(row) + [""] * (len(heads) - len(row))
			out.append("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in cells[: len(heads)]) + "</tr>")
		out.append("</tbody></table>")
		parts.append("\n".join(out))
		pos = t.end
	text.extend(lines[pos:])
	flush_text()
	if not tables:
		# Translators: shown in the HTML view when no table was found in the output.
		parts.insert(1, "<p>" + html.escape(_("No table found in this output.")) + "</p>")
	style = (
		"body{font-family:Segoe UI,sans-serif;margin:1em}table{border-collapse:collapse;margin:1em 0}"
		"th,td{border:1px solid #888;padding:.2em .5em;text-align:left}caption{font-weight:bold;text-align:left}"
		"pre{white-space:pre-wrap}"
	)
	return (
		f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
		f"<style>{style}</style></head><body>\n" + "\n".join(parts) + "\n</body></html>"
	)


def table_summary(tables: List[Table]) -> Optional[str]:
	"""Frase curta para anunciar ao fim do comando, só para tabelas confiáveis."""
	good = [t for t in tables if t.confident]
	if not good:
		return None
	t = max(good, key=lambda x: len(x.rows))
	rows = ngettext("{n} row", "{n} rows", len(t.rows)).format(n=len(t.rows))
	cols = ngettext("{n} column", "{n} columns", t.columns).format(n=t.columns)
	# Translators: spoken when a command's output contains a table.
	return _("Table with {rows} and {cols}. Press NVDA+Alt+T then T to browse it.").format(rows=rows, cols=cols)
