"""Tradução para o núcleo.

O núcleo não importa o NVDA. A camada de integração chama ``set_translator``
com as funções do gettext do addon; nos testes ficam as funções identidade.
"""
from __future__ import annotations

from typing import Callable

_gettext: Callable[[str], str] = lambda s: s
_ngettext: Callable[[str, str, int], str] = lambda s, p, n: s if n == 1 else p


def set_translator(gettext_func: Callable[[str], str], ngettext_func=None) -> None:
	global _gettext, _ngettext
	_gettext = gettext_func
	if ngettext_func is not None:
		_ngettext = ngettext_func


def _(text: str) -> str:
	return _gettext(text)


def ngettext(singular: str, plural: str, n: int) -> str:
	return _ngettext(singular, plural, n)
