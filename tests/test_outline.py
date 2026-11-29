from engine.outline import OutlineSync, build_outline
from test_session import Screen, session


class FakeTree:
	"""Backend que guarda a árvore e registra as operações."""

	def __init__(self):
		self.blocks = {}
		self.order = []
		self.ops = []

	def add_block(self, key, title, request, response):
		self.blocks[key] = {"title": title, "request": request, "response": response, "lines": []}
		self.order.append(key)
		self.ops.append(("add", key))

	def remove_block(self, key):
		del self.blocks[key]
		self.order.remove(key)
		self.ops.append(("remove", key))

	def set_block_title(self, key, title):
		self.blocks[key]["title"] = title
		self.ops.append(("title", key))

	def set_request(self, key, text):
		self.blocks[key]["request"] = text
		self.ops.append(("request", key))

	def set_response(self, key, text):
		self.blocks[key]["response"] = text
		self.ops.append(("response", key))

	def append_lines(self, key, lines):
		self.blocks[key]["lines"].extend(lines)
		self.ops.append(("append", key, len(lines)))

	def reset_lines(self, key, lines):
		self.blocks[key]["lines"] = list(lines)
		self.ops.append(("reset", key))


def live(s):
	tree = FakeTree()
	sync = OutlineSync(tree)
	s.subscribe(lambda sess, kind: sync.sync(build_outline(sess)))
	sync.sync(build_outline(s))
	return tree


def test_request_appears_on_enter_and_response_grows():
	s = session()
	scr = Screen(s)
	tree = live(s)
	scr.type("ping host")
	scr.enter()
	(key,) = tree.order
	node = tree.blocks[key]
	assert node["title"] == "1. ping host — running, 0 lines"
	assert node["request"] == "Request: ping host"
	assert node["response"] == "Response: waiting for output"
	scr.output("Resposta 1")
	scr.output("Resposta 2")
	assert node["lines"] == ["Resposta 1", "Resposta 2"]
	assert ("reset", key) not in tree.ops  # só acréscimos
	assert node["response"] == "Response: 2 lines"
	scr.t += 3
	scr.prompt()
	assert node["title"].startswith("1. ping host — finished in 4 seconds, 2 lines")


def test_new_command_adds_second_block_without_touching_first():
	s = session()
	scr = Screen(s)
	tree = live(s)
	scr.run("dir", ["a.txt"])
	first = tree.order[0]
	tree.ops.clear()
	scr.type("git status")
	scr.enter()
	assert len(tree.order) == 2
	assert all(op[1] != first for op in tree.ops)


def test_progress_rewrite_resets_lines():
	s = session()
	scr = Screen(s, "$ ")
	tree = live(s)
	scr.type("npm i")
	scr.enter()
	scr.output("baixando 10%")
	scr.rewrite_last("baixando 90%")
	key = tree.order[0]
	assert tree.blocks[key]["lines"] == ["baixando 90%"]
	assert ("reset", key) in tree.ops


def test_failed_status_when_exit_code_known():
	from engine.blocks import OutputBlock
	from engine.outline import block_view

	blk = OutputBlock(command="make", start=0, end=5, exit_code=2, lines=["erro"])
	assert block_view(blk, 1, False).title == "1. make — failed with code 2 in 5 seconds, 1 line"


def test_command_without_output_and_history_trim():
	s = session(historyBlocks=10)
	scr = Screen(s)
	tree = live(s)
	scr.run("cd pasta", [])
	assert tree.blocks[tree.order[0]]["response"] == "Response: no output"
	for i in range(12):
		scr.run(f"echo {i}", [str(i)])
	assert len(tree.order) == 10
	assert tree.blocks[tree.order[0]]["title"].startswith("1. echo 2")


def test_long_response_capped_in_tree():
	s = session()
	scr = Screen(s)
	scr.run("type grande", [f"l{i}" for i in range(1500)])
	views = build_outline(s, max_lines=1000)
	assert len(views[0].lines) == 1001
	assert views[0].lines[-1] == "... 500 more lines in the text box below"


def test_table_rows_in_tree_carry_column_names():
	s = session()
	scr = Screen(s, "PS C:\\> ")
	scr.run("Get-Process", ["Name    Id", "----    --", "chrome  1234"], prompt="PS C:\\> ")
	(view,) = build_outline(s)
	assert view.lines == ["Name    Id", "----    --", "Name: chrome, Id: 1234"]
	s.settings["tableHeaders"] = False
	assert build_outline(s)[0].lines[-1] == "chrome  1234"
