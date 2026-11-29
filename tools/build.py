"""Gera som, traduções (.po/.mo), documentação HTML e o pacote .nvda-addon.

Uso: python tools/build.py
Saída: terminalViewNVDA-<versão>.nvda-addon na raiz do projeto.
"""
import html
import os
import re
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ADDON = os.path.join(ROOT, "addon")
sys.path.insert(0, HERE)

import extract_strings  # noqa: E402
import make_sounds  # noqa: E402
from translations_pt_BR import PLURAL, SINGULAR  # noqa: E402

PLURAL_FORMS = "nplurals=2; plural=(n > 1);"


# --- traduções ---
def po_escape(s):
	return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def build_translations():
	singles, plurals = extract_strings.extract()
	missing = [s for s in singles if s not in SINGULAR] + [p for p in plurals if p not in PLURAL]
	if missing:
		raise SystemExit("Faltam traduções pt_BR:\n" + "\n".join(map(repr, missing)))
	out_dir = os.path.join(ADDON, "locale", "pt_BR", "LC_MESSAGES")
	os.makedirs(out_dir, exist_ok=True)
	header = (
		"Project-Id-Version: terminalViewNVDA\n"
		"Language: pt_BR\n"
		"MIME-Version: 1.0\n"
		"Content-Type: text/plain; charset=UTF-8\n"
		"Content-Transfer-Encoding: 8bit\n"
		f"Plural-Forms: {PLURAL_FORMS}\n"
	)
	lines = ['msgid ""', f'msgstr "{po_escape(header)}"', ""]
	for s in singles:
		lines += [f'msgid "{po_escape(s)}"', f'msgstr "{po_escape(SINGULAR[s])}"', ""]
	for p in plurals:
		t = PLURAL[p]
		lines += [
			f'msgid "{po_escape(p[0])}"',
			f'msgid_plural "{po_escape(p[1])}"',
			f'msgstr[0] "{po_escape(t[0])}"',
			f'msgstr[1] "{po_escape(t[1])}"',
			"",
		]
	with open(os.path.join(out_dir, "nvda.po"), "w", encoding="utf-8") as f:
		f.write("\n".join(lines))
	# Catálogo .mo (formato GNU, little-endian)
	entries = {"": header}
	entries.update({s: SINGULAR[s] for s in singles})
	entries.update({p[0] + "\0" + p[1]: PLURAL[p][0] + "\0" + PLURAL[p][1] for p in plurals})
	keys = sorted(entries)
	ids = b"".join(k.encode("utf-8") + b"\0" for k in keys)
	strs = b"".join(entries[k].encode("utf-8") + b"\0" for k in keys)
	n = len(keys)
	key_start = 7 * 4 + 16 * n
	value_start = key_start + len(ids)
	koffsets, voffsets, ko, vo = [], [], 0, 0
	for k in keys:
		kb, vb = k.encode("utf-8"), entries[k].encode("utf-8")
		koffsets += [len(kb), key_start + ko]
		voffsets += [len(vb), value_start + vo]
		ko += len(kb) + 1
		vo += len(vb) + 1
	data = struct.pack("Iiiiiii", 0x950412DE, 0, n, 7 * 4, 7 * 4 + 8 * n, 0, 0)
	data += struct.pack(f"{2 * n}i", *koffsets) + struct.pack(f"{2 * n}i", *voffsets) + ids + strs
	with open(os.path.join(out_dir, "nvda.mo"), "wb") as f:
		f.write(data)
	return len(singles), len(plurals)


# --- documentação: Markdown simples → HTML ---
def inline(text):
	text = html.escape(text, quote=False)
	text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
	text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
	return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)


def md_to_html(md, title, lang):
	out, para, i = [], [], 0
	lines = md.splitlines()

	def flush():
		if para:
			out.append("<p>" + inline(" ".join(para)) + "</p>")
			para.clear()

	while i < len(lines):
		line = lines[i]
		if line.startswith("```"):
			flush()
			code = []
			i += 1
			while i < len(lines) and not lines[i].startswith("```"):
				code.append(html.escape(lines[i]))
				i += 1
			out.append("<pre><code>" + "\n".join(code) + "</code></pre>")
		elif re.match(r"^#{1,6} ", line):
			flush()
			level = len(line) - len(line.lstrip("#"))
			out.append(f"<h{level}>{inline(line[level + 1:])}</h{level}>")
		elif line.startswith("| "):
			flush()
			rows = []
			while i < len(lines) and lines[i].startswith("|"):
				cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
				if not all(re.fullmatch(r"-+", c) for c in cells):
					rows.append(cells)
				i += 1
			i -= 1
			table = ["<table>", "<tr>" + "".join(f'<th scope="col">{inline(c)}</th>' for c in rows[0]) + "</tr>"]
			table += ["<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:]]
			out.append("\n".join(table + ["</table>"]))
		elif re.match(r"^(- |\d+\. )", line):
			flush()
			tag = "ul" if line.startswith("- ") else "ol"
			items = []
			while i < len(lines) and re.match(r"^(- |\d+\. )", lines[i]):
				items.append("<li>" + inline(re.sub(r"^(- |\d+\. )", "", lines[i])) + "</li>")
				i += 1
			i -= 1
			out.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
		elif not line.strip():
			flush()
		else:
			para.append(line.strip())
		i += 1
	flush()
	return (
		f'<!DOCTYPE html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n<title>{html.escape(title)}</title>\n'
		"<style>body{font-family:Segoe UI,sans-serif;max-width:52em;margin:2em auto;line-height:1.5}"
		"table{border-collapse:collapse}td,th{border:1px solid #888;padding:.3em .6em;text-align:left}</style>\n"
		"</head>\n<body>\n" + "\n".join(out) + "\n</body>\n</html>\n"
	)


def build_docs():
	built = []
	for lang in os.listdir(os.path.join(ADDON, "doc")):
		src = os.path.join(ADDON, "doc", lang, "readme.md")
		if os.path.isfile(src):
			md = open(src, encoding="utf-8").read()
			title = md.splitlines()[0].lstrip("# ").strip()
			with open(os.path.join(ADDON, "doc", lang, "readme.html"), "w", encoding="utf-8") as f:
				f.write(md_to_html(md, title, lang.replace("_", "-")))
			built.append(lang)
	return built


def version():
	for line in open(os.path.join(ADDON, "manifest.ini"), encoding="utf-8"):
		if line.startswith("version"):
			return line.split("=", 1)[1].strip()
	return "0.0.0"


def build_package():
	path = os.path.join(ROOT, f"terminalViewNVDA-{version()}.nvda-addon")
	with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
		for base, dirs, files in os.walk(ADDON):
			dirs[:] = [d for d in dirs if d != "__pycache__"]
			for f in files:
				if f.endswith((".pyc", ".pyo")) or (f == "readme.md"):
					continue
				full = os.path.join(base, f)
				z.write(full, os.path.relpath(full, ADDON).replace(os.sep, "/"))
	return path


if __name__ == "__main__":
	for name, parts in make_sounds.SOUNDS.items():
		make_sounds.write(name, parts)
	s, p = build_translations()
	print(f"Traduções pt_BR: {s} mensagens, {p} plurais")
	print("Documentação:", ", ".join(build_docs()))
	print("Pacote:", build_package())
