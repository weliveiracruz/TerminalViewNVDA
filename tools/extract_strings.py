"""Extrai as mensagens traduzíveis (_() e ngettext()) do código do addon."""
import ast
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "addon", "globalPlugins")


def extract():
	singles, plurals = [], []
	for base, _dirs, files in os.walk(ROOT):
		for f in sorted(files):
			if not f.endswith(".py"):
				continue
			tree = ast.parse(open(os.path.join(base, f), encoding="utf-8").read())
			for node in ast.walk(tree):
				if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
					continue
				args = node.args
				if node.func.id == "_" and args and isinstance(args[0], ast.Constant) and isinstance(args[0].value, str):
					if args[0].value not in singles:
						singles.append(args[0].value)
				elif node.func.id == "ngettext" and len(args) >= 2 and all(isinstance(a, ast.Constant) for a in args[:2]):
					pair = (args[0].value, args[1].value)
					if pair not in plurals:
						plurals.append(pair)
	return singles, plurals


if __name__ == "__main__":
	s, p = extract()
	for x in s:
		print(repr(x))
	for x in p:
		print("PLURAL", repr(x))
	print(len(s), len(p), file=sys.stderr)
