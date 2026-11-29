# Terminal View — leitura do texto dos terminais, conforme a tecnologia de cada um.
from __future__ import annotations

from typing import Optional

import textInfos
import winUser
from logHandler import log

from .engine.terminals import GENERIC, TerminalInfo, identify

# Adaptadores capazes de ler o buffer inteiro (inclusive o que rolou para cima)
FULL_BUFFER_ADAPTERS = frozenset({"uia", "legacy"})


def uia_class(obj) -> Optional[str]:
	element = getattr(obj, "UIAElement", None)
	if element is None:
		return None
	try:
		return element.cachedClassName
	except Exception:
		return None


def app_name(obj) -> str:
	try:
		return (obj.appModule.appName or "").lower()
	except Exception:
		return ""


def identify_obj(obj) -> Optional[TerminalInfo]:
	try:
		window_class = obj.windowClassName
	except Exception:
		window_class = None
	return identify(app_name(obj), window_class, uia_class(obj))


def info_for(obj) -> TerminalInfo:
	return identify_obj(obj) or GENERIC


def root_window(obj) -> int:
	try:
		return winUser.getAncestor(obj.windowHandle, winUser.GA_ROOT) or obj.windowHandle
	except Exception:
		return 0


def session_key(obj):
	return (root_window(obj), getattr(obj, "windowHandle", 0))


def window_title(hwnd: int) -> str:
	try:
		return winUser.getWindowText(hwnd) or ""
	except Exception:
		return ""


def read_visible(obj) -> Optional[str]:
	"""Texto que o NVDA usa para comparar (normalmente a área visível)."""
	getter = getattr(obj, "_getTextLines", None)
	if getter is not None:
		try:
			return "\n".join(getter())
		except Exception:
			log.debugWarning("terminalViewNVDA: _getTextLines falhou", exc_info=True)
	return read_all(obj)


def read_all(obj) -> Optional[str]:
	"""Buffer completo do terminal, quando disponível."""
	try:
		return obj.makeTextInfo(textInfos.POSITION_ALL).text
	except Exception:
		log.debugWarning("terminalViewNVDA: leitura do buffer falhou", exc_info=True)
		return None
