"""Rastreador de saída: compara capturas da tela e monta os blocos comando → resposta."""
from __future__ import annotations

import difflib
import time
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from .blocks import HistoryStore, OutputBlock
from .text import strip_ansi
from .prompts import PromptMatcher

# Limite de linhas comparadas por difflib depois do prefixo comum (desempenho, RNF2)
DIFF_WINDOW = 3000


@dataclass
class LineEvent:
	kind: str  # "new" | "changed"
	index: int  # índice na captura nova
	text: str
	old: Optional[str] = None
	role: str = "output"  # output | prompt | input


@dataclass
class Update:
	events: List[LineEvent] = field(default_factory=list)
	started: List[OutputBlock] = field(default_factory=list)
	finished: List[OutputBlock] = field(default_factory=list)
	reset: bool = False
	baseline: bool = False

	@property
	def output_events(self) -> List[LineEvent]:
		return [e for e in self.events if e.role == "output"]

	@property
	def prompt_events(self) -> List[LineEvent]:
		return [e for e in self.events if e.role == "prompt"]

	@property
	def has_output(self) -> bool:
		return any(e.role == "output" for e in self.events)


def normalize_snapshot(text: str) -> List[str]:
	"""Limpa ANSI, tira espaços à direita e as linhas vazias do fim do buffer."""
	lines = [ln.rstrip() for ln in strip_ansi(text or "").split("\n")]
	while lines and not lines[-1]:
		lines.pop()
	return lines


def _common_prefix(a: List[str], b: List[str]) -> int:
	n = min(len(a), len(b))
	i = 0
	while i < n and a[i] == b[i]:
		i += 1
	return i


def diff_snapshots(old: List[str], new: List[str]) -> List[LineEvent]:
	"""Linhas novas ou alteradas de ``new`` em relação a ``old``."""
	p = _common_prefix(old, new)
	if p == len(old):
		return [LineEvent("new", i, new[i]) for i in range(p, len(new))]
	o_start = max(p, len(old) - DIFF_WINDOW)
	n_start = max(p, len(new) - DIFF_WINDOW)
	a, b = old[o_start:], new[n_start:]
	events: List[LineEvent] = []
	sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
	for tag, i1, i2, j1, j2 in sm.get_opcodes():
		if tag == "insert":
			events.extend(LineEvent("new", n_start + j, b[j]) for j in range(j1, j2))
		elif tag == "replace":
			for k in range(j2 - j1):
				j = j1 + k
				if k < i2 - i1:
					if b[j]:
						events.append(LineEvent("changed", n_start + j, b[j], old=a[i1 + k]))
				else:
					events.append(LineEvent("new", n_start + j, b[j]))
	return events


def looks_like_clear(old: List[str], new: List[str], matcher: PromptMatcher) -> bool:
	"""``cls``/``clear``: tela nova curta, sem relação com a anterior, começando num prompt."""
	if len(old) < 3 or len(new) > 3 or not new:
		return False
	if _common_prefix(old, new) > 0:
		return False
	if not any(matcher.is_prompt(ln) for ln in new):
		return False
	return not any(ln in old[-5:] for ln in new if ln and not matcher.is_prompt(ln))


def _trim_trailing_blank(block: OutputBlock) -> None:
	while block.lines and not block.lines[-1].strip():
		block.lines.pop()


class OutputTracker:
	"""Mantém a última captura e o bloco atual, alimentando o histórico."""

	def __init__(
		self,
		matcher: PromptMatcher,
		history: HistoryStore,
		clock: Callable[[], float] = time.monotonic,
	) -> None:
		self.matcher = matcher
		self.history = history
		self.clock = clock
		self.snapshot: List[str] = []
		self.current: Optional[OutputBlock] = None
		self.pending_prompt: Optional[str] = None
		self._has_baseline = False
		self._command_start: Optional[float] = None

	# --- entradas ---
	def feed_snapshot(self, text: str, now: Optional[float] = None) -> Update:
		now = self.clock() if now is None else now
		new = normalize_snapshot(text)
		if not self._has_baseline:
			self._has_baseline = True
			self.snapshot = new
			return self._baseline(new, now)
		if looks_like_clear(self.snapshot, new, self.matcher):
			self.snapshot = new
			upd = Update(reset=True)
			for ln in new:
				cmd = self.matcher.match(ln)
				if cmd is not None:
					self._on_prompt_line(ln, cmd, is_new=True, now=now, upd=upd)
			upd.events.clear()
			return upd
		events = diff_snapshots(self.snapshot, new)
		self.snapshot = new
		return self._process(events, now)

	def feed_lines(self, lines: List[str], now: Optional[float] = None) -> Update:
		"""Para adaptadores que só entregam texto novo (ex.: regiões dinâmicas do xterm.js)."""
		now = self.clock() if now is None else now
		self._has_baseline = True
		events = []
		for raw in lines:
			for ln in strip_ansi(raw).split("\n"):
				ln = ln.rstrip()
				if ln.strip():
					events.append(LineEvent("new", -1, ln))
		return self._process(events, now)

	def finish_current(
		self, now: float, source: str, exit_code: Optional[int] = None
	) -> Optional[OutputBlock]:
		"""Marca o bloco atual (ou o último) como concluído por um sinal externo."""
		blk = self.current or self.history.last()
		if blk is None:
			return None
		if blk.finished and exit_code is not None and blk.exit_code is None:
			blk.exit_code = exit_code
			return blk
		if blk.finished:
			return None
		blk.finish(now, source, exit_code)
		return blk

	def start_command(self, now: float) -> Optional[OutputBlock]:
		"""Enter num prompt com comando: cria o bloco já, antes de qualquer saída."""
		if self.current is not None or not self.pending_prompt:
			return None
		cmd = self.matcher.match(self.pending_prompt) or ""
		if not cmd:
			return None
		blk = OutputBlock(command=cmd, prompt=self.pending_prompt, start=now)
		self.history.add(blk)
		self.current = blk
		self.pending_prompt = None
		self._command_start = None
		return blk

	def mark_command_start(self, now: float) -> None:
		"""Enter pressionado: o próximo bloco começa a contar a partir daqui."""
		self._command_start = now

	def _block_start(self, now: float) -> float:
		start = self._command_start if self._command_start is not None else now
		self._command_start = None
		return start

	def reset(self) -> None:
		self.snapshot = []
		self.current = None
		self.pending_prompt = None
		self._has_baseline = False

	# --- processamento ---
	def _baseline(self, lines: List[str], now: float) -> Update:
		"""Primeira captura: monta o histórico em silêncio com o que já está na tela."""
		upd = Update(baseline=True)
		for i, ln in enumerate(lines):
			cmd = self.matcher.match(ln)
			if cmd is not None:
				self._on_prompt_line(ln, cmd, is_new=True, now=now, upd=upd)
			elif ln.strip():
				self._on_output_line(LineEvent("new", i, ln), now, upd)
		# Nada do que já estava na tela conta como "começou agora"
		for blk in self.history:
			_trim_trailing_blank(blk)
			if not blk.finished and blk is not self.current:
				blk.finish(now, "prompt")
		upd.started.clear()
		upd.finished.clear()
		upd.events.clear()
		return upd

	def _process(self, events: List[LineEvent], now: float) -> Update:
		upd = Update()
		for ev in events:
			cmd = self.matcher.match(ev.text)
			if cmd is not None:
				is_edit = ev.kind == "changed" and ev.old is not None and self.matcher.is_prompt(ev.old)
				ev.role = "input" if is_edit else "prompt"
				self._on_prompt_line(ev.text, cmd, is_new=not is_edit, now=now, upd=upd)
			else:
				ev.role = "output"
				self._on_output_line(ev, now, upd)
			upd.events.append(ev)
		return upd

	def _on_prompt_line(self, line: str, cmd: str, is_new: bool, now: float, upd: Update) -> None:
		if not is_new and self.current is not None and not self.current.lines and cmd:
			# A linha do comando ainda estava sendo atualizada quando o bloco foi criado
			self.current.command = cmd
			self.current.prompt = line
			return
		if is_new:
			# Um prompt novo encerra o bloco aberto...
			if self.current is not None:
				_trim_trailing_blank(self.current)
				if not self.current.finished:
					self.current.finish(now, "prompt")
					upd.finished.append(self.current)
				self.current = None
			# ...ou registra um comando que não produziu saída (ex.: "cd pasta")
			elif self.pending_prompt is not None:
				prev_cmd = self.matcher.match(self.pending_prompt) or ""
				if prev_cmd:
					blk = OutputBlock(command=prev_cmd, prompt=self.pending_prompt, start=self._block_start(now))
					blk.finish(now, "prompt")
					self.history.add(blk)
					upd.started.append(blk)
					upd.finished.append(blk)
		self.pending_prompt = line

	def _on_output_line(self, ev: LineEvent, now: float, upd: Update) -> None:
		if not ev.text.strip() and (self.current is None or not self.current.lines):
			# Linha em branco antes de qualquer saída não abre bloco nem entra nele
			return
		if self.current is None:
			prompt = self.pending_prompt or ""
			cmd = self.matcher.match(prompt) if prompt else ""
			self.current = OutputBlock(command=cmd or "", prompt=prompt, start=self._block_start(now))
			self.history.add(self.current)
			upd.started.append(self.current)
			self.pending_prompt = None
		blk = self.current
		if ev.kind == "changed" and ev.old is not None and blk.lines:
			# Linha reescrita (barra de progresso): substitui em vez de acumular
			for k in range(len(blk.lines) - 1, max(-1, len(blk.lines) - 51), -1):
				if blk.lines[k] == ev.old:
					delta = len(ev.text) - len(blk.lines[k])
					blk.lines[k] = ev.text
					self.history.grew(blk, delta)
					return
		blk.lines.append(ev.text)
		self.history.grew(blk, len(ev.text) + 1)
