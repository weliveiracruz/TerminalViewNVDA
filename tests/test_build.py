import configparser
import gettext
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build  # noqa: E402
import extract_strings  # noqa: E402
from translations_pt_BR import PLURAL, SINGULAR  # noqa: E402


def test_every_message_has_pt_br_translation():
	singles, plurals = extract_strings.extract()
	assert [s for s in singles if s not in SINGULAR] == []
	assert [p for p in plurals if p not in PLURAL] == []


def test_placeholders_preserved_in_translations():
	import re

	ph = lambda s: sorted(re.findall(r"\{\w+\}", s))  # noqa: E731
	for src, dst in SINGULAR.items():
		assert ph(src) == ph(dst), src
	for (s, p), (ts, tp) in PLURAL.items():
		assert ph(s) == ph(ts) and ph(p) == ph(tp)


def test_package_and_portuguese_session_messages():
	build.build_translations()
	build.build_docs()
	path = build.build_package()
	names = zipfile.ZipFile(path).namelist()
	assert "manifest.ini" in names and "globalPlugins/terminalViewNVDA/__init__.py" in names
	assert not any("__pycache__" in n for n in names)
	man = configparser.ConfigParser()
	man.read_string("[m]\n" + zipfile.ZipFile(path).read("manifest.ini").decode("utf-8").split('description')[0])
	assert man["m"]["name"] == "terminalViewNVDA"
	t = gettext.GNUTranslations(open(os.path.join(ROOT, "addon", "locale", "pt_BR", "LC_MESSAGES", "nvda.mo"), "rb"))
	from engine import i18n
	from engine.text import format_duration, lines_text

	i18n.set_translator(t.gettext, t.ngettext)
	try:
		assert lines_text(1) == "1 linha" and lines_text(3) == "3 linhas"
		assert format_duration(42) == "42 segundos"
	finally:
		i18n.set_translator(lambda s: s, lambda s, p, n: s if n == 1 else p)
