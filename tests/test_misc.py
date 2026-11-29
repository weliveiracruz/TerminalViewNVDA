from engine.blocks import HistoryStore, OutputBlock
from engine.clipformat import estimate_width, format_block, join_wrapped
from engine.settings import DEFAULTS, effective_settings
from engine.terminals import identify
from engine.text import format_duration, strip_ansi


def test_history_limits_blocks_and_navigation():
	h = HistoryStore(max_blocks=3)
	for i in range(5):
		h.add(OutputBlock(command=f"c{i}", lines=[str(i)]))
	assert [b.command for b in h] == ["c2", "c3", "c4"]
	assert h.move(-1).command == "c3"
	h.add(OutputBlock(command="c5"))
	assert h.cursor is None and h.current().command == "c5"


def test_history_byte_limit_truncates_giant_block():
	h = HistoryStore(max_blocks=10, max_bytes=2048)
	blk = h.add(OutputBlock(command="cat"))
	for i in range(1000):
		blk.lines.append("x" * 20)
		h.grew(blk, 21)
	assert blk.truncated
	assert sum(len(x) + 1 for x in blk.lines) <= 2048


def test_join_wrapped_and_width():
	lines = ["a" * 80, "b" * 80, "fim", "c" * 80, "d"]
	assert estimate_width(lines) == 80
	assert join_wrapped(lines, 80) == ["a" * 80 + "b" * 80 + "fim", "c" * 80 + "d"]


def test_format_block_options():
	blk = OutputBlock(command="ipconfig", prompt="C:\\>ipconfig", lines=["", "\x1b[32mIPv4: 10.0.0.2\x1b[0m   ", ""])
	assert format_block(blk) == "IPv4: 10.0.0.2"
	assert format_block(blk, include_prompt=True) == "C:\\>ipconfig\nIPv4: 10.0.0.2"


def test_strip_ansi_and_durations():
	assert strip_ansi("\x1b[1;32mOK\x1b[0m \x1b]0;titulo\x07fim\x08\r\n") == "OK fim\n"
	assert format_duration(1) == "1 second"
	assert format_duration(125) == "2 min 5 s"
	assert format_duration(3700) == "1 h 1 min"


def test_settings_defaults():
	assert effective_settings({}) == DEFAULTS
	assert effective_settings({"followLatest": False, "lixo": 1})["followLatest"] is False


def test_identify_terminals():
	assert identify("WindowsTerminal", "Windows.UI.Input.InputSite.WindowClass", "TermControl2").id == "windowsTerminal"
	assert identify("cmd", "ConsoleWindowClass").id == "conhost"
	assert identify("putty.exe", "PuTTY").id == "putty"
	assert identify("Code").id == "vscode"
	assert identify("alacritty").adapter == "unsupported"
	assert identify("explorer", "Windows.UI.Input.InputSite.WindowClass") is None
	assert identify("notepad") is None
