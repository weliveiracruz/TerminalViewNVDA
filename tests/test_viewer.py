"""Visualizador em árvore, com wx falso: atualização ao vivo, cópia, pesquisa e tabela."""
from test_plugin import FakeClock, Gesture, S, finish, make_terminal, plugin, rec, run_later, run_script, type_and_run  # noqa: F401

import wx_stub
from terminalViewNVDA import viewer


def open_viewer(plugin_):
	run_script(plugin_, "kb:NVDA+alt+t")
	run_later()
	return viewer._instance


def labels(item):
	return [c.text for c in item.children]


def test_tree_has_request_and_response_per_command(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "dir", [" a.txt", " b.txt"])
	finish(obj)
	v = open_viewer(plugin)
	(blk,) = v.tree.top()
	assert blk.text.startswith("1. dir — finished in") and blk.text.endswith(", 2 lines")
	assert labels(blk) == ["Request: dir", "Response: 2 lines"]
	assert labels(blk.children[1]) == [" a.txt", " b.txt"]
	assert wx_stub.wx.focus["win"] is v.tree


def test_viewer_updates_on_new_request_and_response(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "echo um", ["um"])
	finish(obj)
	v = open_viewer(plugin)
	obj.buffer[-1] += "ping host"
	obj._reportNewLines(["ping host"])
	obj.script_ta_enter(Gesture("kb:enter"))
	top = v.tree.top()
	assert len(top) == 2
	assert top[1].text == "2. ping host — running, 0 lines"
	assert labels(top[1]) == ["Request: ping host", "Response: waiting for output"]
	assert v.tree.GetSelection() is top[1]  # estava no mais recente: acompanha
	for i in range(3):
		FakeClock.t += 1
		obj.buffer.append(f"Resposta {i}")
		obj._reportNewLines([f"Resposta {i}"])
	assert labels(top[1].children[1]) == ["Resposta 0", "Resposta 1", "Resposta 2"]
	finish(obj)
	assert "finished in" in top[1].text


def test_follow_latest_setting_off(plugin):
	S.config.conf["terminalViewNVDA"]["followLatest"] = False
	plugin.reloadSettings()
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "echo um", ["um"])
	finish(obj)
	v = open_viewer(plugin)
	first = v.tree.GetSelection()
	type_and_run(obj, "echo dois", ["dois"])
	assert len(v.tree.top()) == 2 and v.tree.GetSelection() is first


def test_does_not_steal_selection_when_reading_older_block(plugin):
	obj, _ = make_terminal(plugin)
	for cmd in ("echo um", "echo dois"):
		type_and_run(obj, cmd, [cmd.split()[1]])
		finish(obj)
	v = open_viewer(plugin)
	first = v.tree.top()[0]
	v.tree.SelectItem(first)
	type_and_run(obj, "echo tres", ["tres"])
	finish(obj)
	assert len(v.tree.top()) == 3 and v.tree.GetSelection() is first


def test_copy_items(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "ipconfig", ["IPv4: 10.0.0.2", "Mask: 255.0.0.0"])
	finish(obj)
	v = open_viewer(plugin)
	req, resp = v.tree.top()[0].children
	v.tree.SelectItem(req)
	v._copyItem()
	assert rec.clipboard == "ipconfig"
	v.tree.SelectItem(resp.children[1])
	v._copyItem()
	assert rec.clipboard == "Mask: 255.0.0.0"
	v.tree.SelectItem(resp)
	v._copyItem()
	assert rec.clipboard == "IPv4: 10.0.0.2\nMask: 255.0.0.0"
	assert rec.messages[-1] == "Copied: 2 lines"


class Key:
	def __init__(self, code, ctrl=False, shift=False):
		self.code, self.ctrl, self.shift, self.skipped = code, ctrl, shift, False

	def GetKeyCode(self):
		return self.code

	def ControlDown(self):
		return self.ctrl

	def ShiftDown(self):
		return self.shift

	def Skip(self):
		self.skipped = True


def three_commands(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "echo um", ["um"])
	finish(obj)
	type_and_run(obj, "dir", [" a.txt", " b.txt", " c.txt"])
	finish(obj)
	type_and_run(obj, "echo tres", ["tres"])
	finish(obj)
	return obj, open_viewer(plugin)


def test_text_field_has_whole_terminal(plugin):
	obj, v = three_commands(plugin)
	assert v.text.GetValue() == "C:\\>echo um\num\n\nC:\\>dir\n a.txt\n b.txt\n c.txt\n\nC:\\>echo tres\ntres"


def test_enter_on_tree_line_goes_to_that_line_in_full_text(plugin):
	obj, v = three_commands(plugin)
	dir_block = v.tree.top()[1]
	line_b = dir_block.children[1].children[1]
	v.tree.SetFocus()
	v.tree.SelectItem(line_b)
	key = Key(wx_stub.wx.WXK_RETURN)
	v._onCharHook(key)
	assert not key.skipped
	assert wx_stub.wx.focus["win"] is v.text
	assert v.text.current_line() == " b.txt"
	# pedido e bloco vão para a linha do comando; a resposta, para a primeira linha dela
	for item, expected in ((dir_block.children[0], "C:\\>dir"), (dir_block, "C:\\>dir"), (dir_block.children[1], " a.txt")):
		v.tree.SetFocus()
		v.tree.SelectItem(item)
		v._onCharHook(Key(wx_stub.wx.WXK_NUMPAD_ENTER))
		assert v.text.current_line() == expected
	# a ativação pelo próprio controle (duplo clique) faz o mesmo
	v.tree.SelectItem(v.tree.top()[2].children[1].children[0])
	v.tree.fire(wx_stub.wx.EVT_TREE_ITEM_ACTIVATED)
	assert v.text.current_line() == "tres"


def test_reading_position_kept_while_new_output_arrives(plugin):
	obj, v = three_commands(plugin)
	v.tree.SetFocus()
	v.tree.SelectItem(v.tree.top()[0].children[1].children[0])
	v._onCharHook(Key(wx_stub.wx.WXK_RETURN))
	assert v.text.current_line() == "um"
	type_and_run(obj, "ping host", ["Resposta 1", "Resposta 2"])
	assert v.text.GetValue().endswith("C:\\>ping host\nResposta 1\nResposta 2")
	assert v.text.appended >= 1  # acrescentado, não recriado
	assert v.text.current_line() == "um"  # o cursor ficou onde o usuário estava lendo


def test_selection_moves_caret_without_leaving_tree(plugin):
	obj, v = three_commands(plugin)
	v.tree.SetFocus()
	v.tree.SelectItem(v.tree.top()[2])
	assert wx_stub.wx.focus["win"] is v.tree
	assert v.text.current_line() == "C:\\>echo tres"


def test_find_in_tree(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "build", ["compilando", "error: falhou"])
	finish(obj)
	type_and_run(obj, "git log", ["commit abc"])
	finish(obj)
	v = open_viewer(plugin)
	wx_stub.TextEntryDialog.answer = (wx_stub.wx.ID_OK, "error")
	v._askFind()
	sel = v.tree.GetSelection()
	assert sel.text == "error: falhou" and sel.parent.expanded
	wx_stub.TextEntryDialog.answer = (wx_stub.wx.ID_OK, "git")
	v._askFind()
	assert v.tree.GetSelection().text == "Request: git log"
	v._search = "nada disso"
	v._find()
	assert rec.messages[-1] == "Not found"


def test_table_view_and_rows_with_headers(plugin):
	obj, _ = make_terminal(plugin, buffer=["PS C:\\> "])
	type_and_run(obj, "Get-Process", ["", "Name    Id", "----    --", "chrome  1234"])
	finish(obj, prompt="PS C:\\> ")
	v = open_viewer(plugin)
	resp = v.tree.top()[0].children[1]
	assert labels(resp)[-1] == "Name: chrome, Id: 1234"
	v._showTable()
	title, page = rec.browseable[-1]
	assert title == "Output of Get-Process"
	assert '<th scope="col">Name</th>' in page and "<td>chrome</td><td>1234</td>" in page


def test_close_unsubscribes(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "dir", ["a"])
	finish(obj)
	v = open_viewer(plugin)
	sess = v.session
	v.Close()
	assert viewer._instance is None and v.destroyed and not sess.watched
	type_and_run(obj, "dir", ["b"])
