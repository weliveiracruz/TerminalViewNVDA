from engine.blocks import OutputBlock
from engine.locate import reconcile_block
from engine.prompts import PromptMatcher

M = PromptMatcher()
BUFFER = "\n".join(
	["C:\\>echo a", "a", "", "C:\\>dir"] + [f" f{i}" for i in range(100)] + ["", "C:\\>"]
)


def test_reconcile_recovers_scrolled_lines():
	blk = OutputBlock(command="dir", prompt="C:\\>dir", lines=[f" f{i}" for i in range(70, 100)])
	assert reconcile_block(BUFFER, blk, M)
	assert len(blk.lines) == 100 and blk.lines[0] == " f0"


def test_reconcile_rejects_different_block():
	blk = OutputBlock(command="dir", prompt="C:\\>dir", lines=["outra coisa"])
	assert not reconcile_block(BUFFER, blk, M)
	assert blk.lines == ["outra coisa"]
