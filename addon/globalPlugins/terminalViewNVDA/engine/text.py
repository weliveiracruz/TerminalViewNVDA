"""Limpeza de texto do terminal e formatação de durações."""
from __future__ import annotations

import re

from .i18n import _, ngettext

# CSI (ESC [ ... letra), OSC (ESC ] ... BEL ou ESC \), outras sequências ESC de 2 bytes
_ANSI_RE = re.compile(
	r"""
	\x1b\[[0-?]*[ -/]*[@-~]          # CSI
	| \x1b\][^\x07\x1b]*(?:\x07|\x1b\\)  # OSC
	| \x1b[PX^_][^\x1b]*\x1b\\       # DCS, SOS, PM, APC
	| \x1b[@-Z\\-_]                  # ESC de 2 bytes
	| \x9b[0-?]*[ -/]*[@-~]          # CSI de 8 bits
	""",
	re.VERBOSE,
)
# Caracteres de controle exceto tabulação e quebra de linha
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def strip_ansi(text: str) -> str:
	"""Remove sequências de escape ANSI e caracteres de controle."""
	if not text:
		return ""
	text = _ANSI_RE.sub("", text)
	text = text.replace("\r\n", "\n").replace("\r", "\n")
	return _CTRL_RE.sub("", text)


def format_duration(seconds: float) -> str:
	seconds = int(round(seconds))
	if seconds < 60:
		# Translators: a duration in seconds.
		return ngettext("{n} second", "{n} seconds", seconds).format(n=seconds)
	minutes, secs = divmod(seconds, 60)
	if minutes < 60:
		# Translators: a duration in minutes and seconds, e.g. "2 min 5 s".
		return _("{m} min {s} s").format(m=minutes, s=secs)
	hours, minutes = divmod(minutes, 60)
	# Translators: a duration in hours and minutes, e.g. "1 h 20 min".
	return _("{h} h {m} min").format(h=hours, m=minutes)


def lines_text(n: int) -> str:
	# Translators: number of lines of terminal output.
	return ngettext("{n} line", "{n} lines", n).format(n=n)
