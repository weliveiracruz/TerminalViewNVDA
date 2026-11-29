"""Padrões de prompt: separam um comando (pedido) da resposta seguinte."""
from __future__ import annotations

import re
from typing import Iterable, List, Optional, Pattern, Tuple

# Cada padrão deve casar com o INÍCIO da linha e terminar exatamente onde o
# comando digitado começa. O texto após o match é tratado como o comando.
DEFAULT_PROMPT_PATTERNS: Tuple[str, ...] = (
	# PowerShell: "PS C:\Users\ana>"
	r"^PS [^>\r\n]*>\s?",
	# cmd: "C:\Users\ana>"
	r"^[A-Za-z]:\\[^<>|?*\r\n]*>\s?",
	# bash/zsh no formato usuario@host:caminho$
	r"^[\w.\-]+@[\w.\-]+(?::[^\r\n$#]*)?\s?[$#%]\s?",
	# [usuario@host pasta]$
	r"^\[[^\]\r\n]+\][$#]\s?",
	# "$ ", "# " e "% " sozinhos no início (Git Bash, sh, zsh mínimo)
	r"^[$#%]\s",
	r"^[$#%]$",
	# Prompts com símbolos de temas populares (starship, oh-my-zsh)
	r"^[❯➜λ]\s?",
	# REPL do Python e do Node
	r"^>>>\s?",
	r"^>\s",
	r"^>$",
)

def compile_patterns(patterns: Iterable[str], flags: int = 0) -> List[Pattern[str]]:
	"""Compila os padrões, ignorando linhas vazias, comentários e regex inválidas."""
	compiled: List[Pattern[str]] = []
	for p in patterns:
		p = p.strip("\r\n")
		if not p.strip() or p.lstrip().startswith("#!"):
			continue
		try:
			compiled.append(re.compile(p, flags))
		except re.error:
			continue
	return compiled


def parse_pattern_text(text: str, defaults: Iterable[str]) -> List[str]:
	"""Converte o texto do painel (um padrão por linha) em lista; vazio = padrões padrão."""
	lines = [ln for ln in (text or "").splitlines() if ln.strip()]
	return lines if lines else list(defaults)


class PromptMatcher:
	"""Reconhece linhas de prompt e extrai o comando digitado depois dele."""

	def __init__(self, patterns: Optional[Iterable[str]] = None) -> None:
		self.patterns = compile_patterns(patterns if patterns is not None else DEFAULT_PROMPT_PATTERNS)

	def match(self, line: str) -> Optional[str]:
		"""Devolve o comando (talvez vazio) se a linha for um prompt, senão None."""
		for pat in self.patterns:
			m = pat.match(line)
			if m:
				return line[m.end():].strip()
		return None

	def is_prompt(self, line: str) -> bool:
		return self.match(line) is not None
