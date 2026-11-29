from engine.blocks import HistoryStore
from engine.prompts import PromptMatcher
from engine.tracker import OutputTracker, diff_snapshots, normalize_snapshot


def make():
	h = HistoryStore()
	return OutputTracker(PromptMatcher(), h, clock=lambda: 0.0), h


def test_normalize_removes_trailing_blank_and_ansi():
	assert normalize_snapshot("a  \n\x1b[31mb\x1b[0m\n\n\n") == ["a", "b"]


def test_diff_append_only():
	ev = diff_snapshots(["a", "b"], ["a", "b", "c", "d"])
	assert [(e.kind, e.text) for e in ev] == [("new", "c"), ("new", "d")]


def test_diff_changed_last_line():
	ev = diff_snapshots(["a", "50%"], ["a", "60%"])
	assert [(e.kind, e.text, e.old) for e in ev] == [("changed", "60%", "50%")]


def test_diff_scrolled_buffer():
	old = [f"l{i}" for i in range(100)]
	new = old[10:] + ["n1", "n2"]
	ev = diff_snapshots(old, new)
	assert [e.text for e in ev] == ["n1", "n2"]


def test_baseline_is_silent_and_builds_history():
	t, h = make()
	screen = "C:\\>echo oi\noi\n\nC:\\>dir\n arquivo.txt\n\nC:\\>"
	upd = t.feed_snapshot(screen, 0)
	assert upd.baseline and not upd.events and not upd.started
	assert [b.command for b in h] == ["echo oi", "dir"]
	assert h.last().lines == [" arquivo.txt"]
	assert t.pending_prompt == "C:\\>"


def test_command_output_and_prompt_make_block():
	t, h = make()
	t.feed_snapshot("C:\\>", 0)
	# usuário digita (edição da linha de prompt)
	upd = t.feed_snapshot("C:\\>dir", 1)
	assert [e.role for e in upd.events] == ["input"]
	t.mark_command_start(1.5)
	upd = t.feed_snapshot("C:\\>dir\n a.txt\n b.txt", 2)
	assert [e.text for e in upd.output_events] == [" a.txt", " b.txt"]
	assert len(upd.started) == 1 and upd.started[0].command == "dir"
	assert upd.started[0].start == 1.5
	upd = t.feed_snapshot("C:\\>dir\n a.txt\n b.txt\n\nC:\\>", 5)
	assert len(upd.finished) == 1
	blk = upd.finished[0]
	assert blk.lines == [" a.txt", " b.txt"]
	assert blk.completion_source == "prompt"
	assert blk.duration() == 3.5


def test_command_without_output_creates_empty_block():
	t, h = make()
	t.feed_snapshot("C:\\>", 0)
	t.feed_snapshot("C:\\>cd pasta", 1)
	upd = t.feed_snapshot("C:\\>cd pasta\n\nC:\\pasta>", 2)
	assert len(upd.finished) == 1
	assert upd.finished[0].command == "cd pasta"
	assert upd.finished[0].lines == []


def test_progress_line_replaced_not_accumulated():
	t, h = make()
	t.feed_snapshot("$ ", 0)
	t.feed_snapshot("$ npm i", 1)
	t.feed_snapshot("$ npm i\nbaixando 10%", 2)
	t.feed_snapshot("$ npm i\nbaixando 50%", 3)
	t.feed_snapshot("$ npm i\nbaixando 100%", 4)
	assert h.last().lines == ["baixando 100%"]


def test_clear_screen_resets_without_events():
	t, h = make()
	t.feed_snapshot("C:\\>dir\n a\n b\n c\n\nC:\\>cls", 0)
	upd = t.feed_snapshot("C:\\>", 1)
	assert upd.reset and not upd.events


def test_feed_lines_for_live_region_adapters():
	t, h = make()
	t.feed_lines(["PS C:\\> ls"], 0)
	upd = t.feed_lines(["arquivo1\narquivo2"], 1)
	assert [e.text for e in upd.output_events] == ["arquivo1", "arquivo2"]
	upd = t.feed_lines(["PS C:\\> "], 2)
	assert upd.finished and upd.finished[0].command == "ls"


def test_finish_current_by_marker_sets_exit_code():
	t, h = make()
	t.feed_snapshot("$ ", 0)
	t.feed_snapshot("$ false\nerro", 1)
	blk = t.finish_current(2, "marker", 1)
	assert blk.exit_code == 1 and blk.completion_source == "marker"
	# o prompt que vem depois não gera segundo "finished"
	upd = t.feed_snapshot("$ false\nerro\n$ ", 3)
	assert upd.finished == []
