"""Recupera, do buffer completo do terminal, linhas que rolaram para fora da área visível."""
from __future__ import annotations

from typing import List, Optional, Tuple

from .blocks import OutputBlock
from .prompts import PromptMatcher
from .tracker import normalize_snapshot


def find_block_span(
	lines: List[str], block: OutputBlock, matcher: PromptMatcher
) -> Optional[Tuple[int, int]]:
	"""(início, fim exclusivo) das linhas de saída do bloco no buffer, procurando do fim."""
	prompt = (block.prompt or "").rstrip()
	for i in range(len(lines) - 1, -1, -1):
		line = lines[i].rstrip()
		cmd = matcher.match(line)
		if cmd is None:
			continue
		if (prompt and line == prompt) or (block.command and cmd == block.command):
			start = i + 1
			end = start
			while end < len(lines) and matcher.match(lines[end]) is None:
				end += 1
			# pula linhas em branco nas bordas
			while start < end and not lines[start].strip():
				start += 1
			while end > start and not lines[end - 1].strip():
				end -= 1
			if start >= end and block.lines:
				continue
			return start, end
	return None


def reconcile_block(buffer_text: str, block: OutputBlock, matcher: PromptMatcher) -> bool:
	"""Substitui as linhas do bloco pelas do buffer completo, se este tiver mais. Devolve se mudou."""
	lines = normalize_snapshot(buffer_text)
	span = find_block_span(lines, block, matcher)
	if not span:
		return False
	full = lines[span[0]:span[1]]
	if len(full) <= len(block.lines):
		return False
	# Só aceita se o fim conferir com o que já temos (é o mesmo bloco)
	tail = [ln for ln in block.lines if ln.strip()][-3:]
	if tail and [ln for ln in full if ln.strip()][-len(tail):] != tail:
		return False
	block.lines = full
	return True
