"""Sessão: observa a tela e monta o histórico de pedidos e respostas."""
from engine.session import TerminalSession
from engine.terminals import identify

WT = identify("WindowsTerminal", uia_class="TermControl2")


class Screen:
	"""Simula o buffer de um terminal que vai recebendo texto."""

	def __init__(self, session, first="C:\\>"):
		self.s = session
		self.lines = [first]
		self.t = 0.0
		self.s.feed_snapshot(self.text, self.t)

	@property
	def text(self):
		return "\n".join(self.lines)

	def type(self, cmd):
		self.t += 0.1
		self.lines[-1] += cmd
		return self.s.feed_snapshot(self.text, self.t)

	def enter(self):
		self.t += 0.1
		self.s.on_enter(self.t)

	def output(self, *lines, dt=0.2):
		self.t += dt
		self.lines.extend(lines)
		return self.s.feed_snapshot(self.text, self.t)

	def rewrite_last(self, line, dt=0.2):
		self.t += dt
		self.lines[-1] = line
		return self.s.feed_snapshot(self.text, self.t)

	def prompt(self, p="C:\\>", dt=0.2):
		return self.output("", p, dt=dt)

	def run(self, cmd, out, dt=0.2, prompt="C:\\>"):
		self.type(cmd)
		self.enter()
		if out:
			self.output(*out, dt=dt)
		return self.prompt(prompt, dt=dt)


def session(**settings):
	return TerminalSession("hwnd", WT, settings, app_name="windowsterminal")


def test_baseline_builds_history_from_screen():
	s = session()
	s.feed_snapshot("C:\\>dir\n a\n b\n\nC:\\>", 0)
	assert s.last_block().command == "dir"
	assert s.last_block().lines == [" a", " b"]


def test_enter_creates_request_immediately_and_notifies():
	s = session()
	events = []
	s.subscribe(lambda sess, kind: events.append((kind, [b.command for b in sess.history])))
	scr = Screen(s)
	scr.type("ping host")
	scr.enter()
	assert events[-1] == ("command", ["ping host"])
	blk = s.history.last()
	assert blk.command == "ping host" and not blk.finished and blk.lines == []
	scr.output("", "Resposta 1")
	assert events[-1][0] == "output"
	assert blk.lines == ["Resposta 1"]  # linha em branco inicial não entra
	finished = scr.prompt()
	assert finished == [blk] and blk.finished
	assert len(s.history) == 1


def test_enter_on_empty_prompt_creates_no_block():
	s = session()
	scr = Screen(s)
	scr.enter()
	scr.prompt()
	assert len(s.history) == 0


def test_command_without_output_and_duration():
	s = session()
	scr = Screen(s)
	scr.type("cd pasta")
	scr.enter()
	scr.t += 5
	scr.prompt("C:\\pasta>")
	blk = s.history.last()
	assert blk.command == "cd pasta" and blk.lines == [] and round(blk.duration()) == 5


def test_typing_after_enter_updates_command_text():
	s = session()
	scr = Screen(s)
	scr.type("git sta")
	scr.enter()
	# o terminal terminou de desenhar a linha só depois do Enter
	scr.lines[-1] = "C:\\>git status"
	s.feed_snapshot(scr.text, scr.t + 0.05)
	assert s.history.last().command == "git status"


def test_copy_text_options():
	s = session()
	scr = Screen(s)
	scr.run("ipconfig", ["", "\x1b[1mIPv4: 10.0.0.2\x1b[0m", "Mask: 255.0.0.0"])
	assert s.copy_text() == "IPv4: 10.0.0.2\nMask: 255.0.0.0"
	s.settings["copyIncludePrompt"] = True
	assert s.copy_text().startswith("C:\\>ipconfig\n")


def test_table_html_and_detection():
	s = session()
	scr = Screen(s, "PS C:\\> ")
	scr.run("Get-Process", ["", "Name    Id", "----    --", "chrome  1234"], prompt="PS C:\\> ")
	assert s.has_table()
	assert '<th scope="col">Name</th>' in s.table_html()


def test_unsubscribe_and_listener_errors_ignored():
	s = session()
	calls = []

	def bad(sess, kind):
		raise RuntimeError("x")

	ok = lambda sess, kind: calls.append(kind)  # noqa: E731
	s.subscribe(bad)
	s.subscribe(ok)
	assert s.watched
	scr = Screen(s)
	scr.type("dir")
	scr.enter()
	s.unsubscribe(ok)
	s.unsubscribe(bad)
	scr.output("a")
	assert calls == ["output", "command"]
	assert not s.watched


def test_settings_reapplied_keep_history():
	s = session()
	scr = Screen(s)
	scr.run("dir", ["a"])
	s.apply_settings({"historyBlocks": 50, "promptPatterns": "^mysql> ?"})
	assert len(s.history) == 1 and s.history.max_blocks == 50
	assert s.matcher.match("mysql> select 1") == "select 1"
