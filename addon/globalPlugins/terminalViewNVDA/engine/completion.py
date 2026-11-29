"""Quando o terminal terminou de responder? (som de conclusão)

Depois do Enter, a resposta é considerada pronta quando:
  prompt  — o shell voltou ao prompt (comandos comuns); ou
  silence — a tela parou de mudar por ``silence`` segundos. É o caso das
            conversas com IA no terminal (Claude Code, Copilot CLI), que não
            voltam ao prompt do shell; a animação de "pensando" conta como
            mudança, então o silêncio só chega quando a resposta acaba.

O som só toca se a resposta levou pelo menos ``min_duration`` segundos, para não
apitar a cada comando rápido.
"""
from __future__ import annotations

from typing import Optional


class CompletionWatcher:
	def __init__(self, silence: float = 3.0, min_duration: float = 3.0) -> None:
		self.silence = float(silence)
		self.min_duration = float(min_duration)
		self.armed = False
		self.started = 0.0
		self.last_change = 0.0
		self.changed = False

	def command_sent(self, now: float) -> None:
		self.armed = True
		self.started = now
		self.last_change = now
		self.changed = False

	def screen_changed(self, now: float) -> None:
		if self.armed:
			self.last_change = now
			self.changed = True

	def prompt_returned(self, now: float) -> Optional[float]:
		"""Prompt de volta: devolve a duração se merece som, senão None."""
		if not self.armed:
			return None
		self.armed = False
		return self._worth(now - self.started)

	def tick(self, now: float) -> Optional[float]:
		"""Verificação periódica do silêncio; devolve a duração se merece som."""
		if not (self.armed and self.changed):
			return None
		if now - self.last_change < self.silence - 1e-6:
			return None
		self.armed = False
		return self._worth(self.last_change - self.started)

	def _worth(self, duration: float) -> Optional[float]:
		return duration if duration >= self.min_duration else None
