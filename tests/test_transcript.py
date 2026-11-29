from engine.transcript import build_transcript
from test_session import Screen, session


def test_transcript_rows_and_text():
	s = session()
	scr = Screen(s)
	scr.run("echo um", ["um"])
	scr.run("cd pasta", [], prompt="C:\\pasta>")
	scr.run("dir", ["", "\x1b[1m a.txt\x1b[0m", " b.txt"], prompt="C:\\pasta>")
	t = build_transcript(s)
	assert t.lines == ["C:\\>echo um", "um", "", "C:\\>cd pasta", "", "C:\\pasta>dir", " a.txt", " b.txt"]
	k1, k2, k3 = [b.id for b in s.history.blocks]
	assert t.row_for(k1, "request") == 0 and t.row_for(k1, "block") == 0
	assert t.row_for(k1, "response") == 1 and t.row_for(k1, "line", 0) == 1
	assert t.row_for(k2, "response") == 3  # sem resposta: fica no pedido
	assert t.row_for(k3, "line", 1) == 7
	assert t.row_for(999, "block") is None


def test_transcript_grows_by_appending():
	s = session()
	scr = Screen(s)
	scr.run("echo um", ["um"])
	before = build_transcript(s).text
	scr.type("ping host")
	scr.enter()
	scr.output("Resposta 1")
	after = build_transcript(s).text
	assert after.startswith(before) and after.endswith("C:\\>ping host\nResposta 1")


def test_block_without_prompt_has_no_request_row():
	s = session()
	s.feed_snapshot("saída antiga sem prompt\nmais uma\n\nC:\\>", 0)
	t = build_transcript(s)
	(key,) = [b.id for b in s.history.blocks]
	assert t.lines[:2] == ["saída antiga sem prompt", "mais uma"]
	assert t.row_for(key, "block") == 0
