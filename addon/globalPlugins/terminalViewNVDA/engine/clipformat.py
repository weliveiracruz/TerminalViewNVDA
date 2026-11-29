"""Formatação do texto copiado (RF3.6)."""
from __future__ import annotations

from collections import Counter
from typing import Iterable, List, Optional

from .blocks import OutputBlock
from .text import strip_ansi


def estimate_width(lines: Iterable[str]) -> Optional[int]:
	"""Largura da janela: o maior comprimento que se repete em várias linhas longas."""
	lengths = [len(ln) for ln in lines if len(ln) >= 40]
	if len(lengths) < 2:
		return None
	longest = max(lengths)
	count = Counter(lengths)[longest]
	return longest if count >= 2 else None


def join_wrapped(lines: List[str], width: Optional[int]) -> List[str]:
	"""Une linhas que o terminal quebrou por atingir exatamente a largura."""
	if not width:
		return list(lines)
	out: List[str] = []
	buf = ""
	for ln in lines:
		buf += ln
		if len(ln) == width:
			continue
		out.append(buf)
		buf = ""
	if buf:
		out.append(buf)
	return out


def clean_lines(lines: Iterable[str]) -> List[str]:
	result: List[str] = []
	for ln in lines:
		result.extend(part.rstrip() for part in strip_ansi(ln).split("\n"))
	while result and not result[-1]:
		result.pop()
	while result and not result[0]:
		result.pop(0)
	return result


def format_block(
	block: OutputBlock,
	include_prompt: bool = False,
	join_wrapped_lines: bool = True,
	width: Optional[int] = None,
) -> str:
	lines = clean_lines(block.lines)
	if join_wrapped_lines:
		lines = join_wrapped(lines, width or estimate_width(lines))
	if include_prompt and (block.prompt or block.command):
		head = block.prompt.rstrip() if block.prompt else block.command
		lines = [head] + lines
	return "\n".join(lines)


def format_lines(lines: Iterable[str], join_wrapped_lines: bool = False) -> str:
	cleaned = clean_lines(lines)
	if join_wrapped_lines:
		cleaned = join_wrapped(cleaned, estimate_width(cleaned))
	return "\n".join(cleaned)
