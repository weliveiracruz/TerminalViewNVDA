import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN_DIR = os.path.join(ROOT, "addon", "globalPlugins")
# O núcleo é importado como pacote "engine" (sem passar pelo __init__ do plugin,
# que depende do NVDA); o plugin completo é testado com stubs em test_plugin.py.
sys.path.insert(0, os.path.join(PLUGIN_DIR, "terminalViewNVDA"))
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def fixture_text(name: str) -> str:
	with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
		return f.read()
