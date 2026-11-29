import pytest

from engine.prompts import PromptMatcher, parse_pattern_text

M = PromptMatcher()


@pytest.mark.parametrize(
	"line,cmd",
	[
		("C:\\Users\\ana>dir", "dir"),
		("C:\\>", ""),
		("PS C:\\Users\\ana> git status", "git status"),
		("PS C:\\> ", ""),
		("ana@note:~/proj$ ls -la", "ls -la"),
		("root@srv:/etc# cat hosts", "cat hosts"),
		("[ana@srv tmp]$ make", "make"),
		("$ npm test", "npm test"),
		("❯ cargo build", "cargo build"),
		(">>> print(1)", "print(1)"),
	],
)
def test_prompts_recognized(line, cmd):
	assert M.match(line) == cmd


@pytest.mark.parametrize(
	"line",
	["Volume in drive C has no label.", "total 12", "drwxr-xr-x 2 ana ana 4096 .", "Hello, World!", "  42 passed"],
)
def test_output_not_prompt(line):
	assert M.match(line) is None


def test_custom_patterns_and_invalid_regex_ignored():
	pats = parse_pattern_text("^mysql> ?\n(\n", ["^x"])
	m = PromptMatcher(pats)
	assert m.match("mysql> select 1;") == "select 1;"
	assert parse_pattern_text("", ["^x"]) == ["^x"]
