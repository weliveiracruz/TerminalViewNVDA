"""Integração com o NVDA (stubs): o addon só observa; a fala continua 100% nativa."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "addon", "globalPlugins"))

import nvda_stubs as S  # noqa: E402  (precisa vir antes do plugin)
from nvda_stubs import Gesture, rec  # noqa: E402

import terminalViewNVDA as TA  # noqa: E402
from terminalViewNVDA import viewer  # noqa: E402


class FakeClock:
	t = 1000.0


@pytest.fixture(autouse=True)
def clock(monkeypatch):
	FakeClock.t = 1000.0
	monkeypatch.setattr(TA, "_now", lambda: FakeClock.t)
	return FakeClock


@pytest.fixture
def plugin():
	rec.reset()
	S.config.conf.clear()
	S.set_window(title="Prompt de Comando", alive=True)
	viewer._instance = None
	p = TA.GlobalPlugin()
	yield p
	if viewer._instance is not None:
		viewer._instance.Close()
	p.terminate()


def make_terminal(plugin, base=S.Terminal, buffer=("C:\\>",)):
	cls_list = [base]
	plugin.chooseNVDAObjectOverlayClasses(None, cls_list)
	cls = type("DynamicTerminal", tuple(cls_list), {})
	obj = cls()
	obj.buffer = list(buffer)
	S.set_focus(obj)
	obj.event_gainFocus()
	return obj, cls_list


def run_script(plugin, identifier):
	func = plugin.getScript(Gesture(identifier))
	assert func is not None, identifier
	func(Gesture(identifier))


def run_later():
	"""Executa o que o plugin agendou com wx.CallAfter (ex.: abrir o visualizador)."""
	while rec.later:
		job = rec.later.pop(0)
		job.func(*job.args)


def type_and_run(obj, cmd, output, advance=0.5):
	obj.buffer[-1] += cmd
	obj._reportNewLines([cmd])
	obj.script_ta_enter(Gesture("kb:enter"))
	FakeClock.t += advance
	obj.buffer.extend(output)
	obj._reportNewLines(output)


def finish(obj, prompt="C:\\>", advance=0.2):
	FakeClock.t += advance
	obj.buffer.extend(["", prompt])
	obj._reportNewLines([prompt])


def native(lines):
	return [("nvda-native", ln) for ln in lines]


def test_plugin_registers_settings_panel(plugin):
	assert TA.TerminalViewPanel in S.settingsDialogs.NVDASettingsDialog.categoryClasses
	assert S.config.conf.spec["terminalViewNVDA"] is TA.CONFSPEC


def test_overlay_only_for_terminals(plugin):
	cls_list = [S.Terminal]
	plugin.chooseNVDAObjectOverlayClasses(None, cls_list)
	assert cls_list[0] is TA.AccessibleLiveText

	class Edit(S.NVDAObject):
		pass

	other = [Edit]
	plugin.chooseNVDAObjectOverlayClasses(None, other)
	assert other == [Edit]


def test_native_speech_untouched_including_autocomplete(plugin):
	obj, _ = make_terminal(plugin)
	rec.reset()
	# digitação e autocompletar (Tab, sugestão do PowerShell): o NVDA decide o que falar
	obj.buffer[-1] = "C:\\>git st"
	obj._reportNewLines(["git st"])
	obj.buffer[-1] = "C:\\>git status"
	obj._reportNewLines(["atus"])
	obj.script_ta_enter(Gesture("kb:enter"))
	obj.buffer += ["On branch main", "nothing to commit"]
	obj._reportNewLines(["On branch main", "nothing to commit"])
	assert rec.spoken == native(["git st", "atus", "On branch main", "nothing to commit"])
	assert rec.sent == ["kb:enter"]
	assert rec.messages == [] and rec.sounds == [] and rec.beeps == []


def test_enter_is_sent_even_if_observation_fails(plugin, monkeypatch):
	obj, _ = make_terminal(plugin)

	def boom(*a, **k):
		raise RuntimeError("falha")

	monkeypatch.setattr(TA.adapters, "read_visible", boom)
	rec.sent.clear()
	obj.script_ta_enter(Gesture("kb:enter"))
	assert rec.sent == ["kb:enter"]
	rec.spoken.clear()
	obj._reportNewLines(["texto"])
	assert rec.spoken == native(["texto"])


def test_enter_uses_nvda_flush_when_available(plugin):
	flushed = []

	class TypedCharTerminal(S.Terminal):
		def script_flush_queuedChars(self, gesture):
			flushed.append(gesture.identifier)
			gesture.send()

	obj, _ = make_terminal(plugin, base=TypedCharTerminal)
	obj.script_ta_enter(Gesture("kb:enter"))
	assert flushed == ["kb:enter"] and rec.sent == ["kb:enter"]


def test_history_is_built_silently(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "dir", [" a.txt", " b.txt"])
	finish(obj)
	sess = plugin.sessions[next(iter(plugin.sessions))]
	blk = sess.last_block()
	assert (blk.command, blk.lines, blk.finished) == ("dir", [" a.txt", " b.txt"], True)


def test_nvda_alt_t_opens_viewer_on_latest(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "echo um", ["um"])
	finish(obj)
	type_and_run(obj, "echo dois", ["dois"])
	finish(obj)
	run_script(plugin, "kb:NVDA+alt+t")
	run_later()
	v = viewer._instance
	assert v is not None and v.shown
	top = v.tree.top()
	assert [t.text.split(" — ")[0] for t in top] == ["1. echo um", "2. echo dois"]
	assert v.tree.GetSelection() is top[1] and top[1].expanded
	# de novo com o visualizador aberto: só traz o foco de volta, sem abrir outro
	run_script(plugin, "kb:NVDA+alt+t")
	run_later()
	assert viewer._instance is v


def test_viewer_opens_for_last_terminal_when_focus_elsewhere(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "dir", ["a"])
	finish(obj)
	S.set_focus(S.NVDAObject())
	run_script(plugin, "kb:NVDA+alt+t")
	run_later()
	assert viewer._instance is not None


def test_no_terminal_and_unsupported_and_disabled(plugin):
	S.set_focus(S.NVDAObject())
	run_script(plugin, "kb:NVDA+alt+t")
	assert rec.messages[-1] == "No terminal found. Focus a terminal and try again."
	ala = S.NVDAObject()
	ala.appModule.appName = "alacritty"
	ala.windowClassName = "Window Class"
	S.set_focus(ala)
	run_script(plugin, "kb:NVDA+alt+t")
	assert "does not expose its text" in rec.messages[-1]
	S.config.conf["terminalViewNVDA"]["enabled"] = False
	plugin.reloadSettings()
	run_script(plugin, "kb:NVDA+alt+t")
	assert rec.messages[-1] == "Terminal View is off"


def test_disabled_addon_does_not_track(plugin):
	S.config.conf["terminalViewNVDA"]["enabled"] = False
	plugin.reloadSettings()
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "dir", ["a"])
	assert plugin.sessions == {}
	assert rec.sent == ["kb:enter"]


def test_background_watch_updates_open_viewer(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "ping host", ["Resposta 1"])
	run_script(plugin, "kb:NVDA+alt+t")
	run_later()
	v = viewer._instance
	S.set_focus(v.tree)  # foco no visualizador: o NVDA não avisa mudanças do terminal
	obj.buffer += ["Resposta 2", "", "C:\\>"]
	timer = rec.later_core[-1]
	timer.func(*timer.args)
	blk = v.tree.top()[0]
	assert [c.text for c in blk.children[1].children] == ["Resposta 1", "Resposta 2"]
	assert "finished in" in blk.text
	# fechando o visualizador, a vigilância para
	v.Close()
	before = len(rec.later_core)
	timer = rec.later_core[-1]
	timer.func(*timer.args)
	assert len(rec.later_core) == before


def test_closed_window_session_dropped(plugin):
	make_terminal(plugin)
	S.set_window(alive=False)
	other = S.NVDAObject()
	other.windowHandle = 999
	S.set_window(alive=False)
	plugin._dropClosed()
	assert plugin.sessions == {}


def test_vscode_live_region_tracked_without_blocking_nvda(plugin):
	focus = S.NVDAObject()
	focus.appModule.appName = "code"
	focus.name = "Terminal 1, bash"
	S.set_focus(focus)
	region = S.NVDAObject()
	region.appModule.appName = "code"
	called = []
	for text in ("$ ls", "arquivo1", "$ "):
		region.name = text
		plugin.event_liveRegionChange(region, lambda: called.append(1))
	assert called == [1, 1, 1]  # o NVDA sempre fala a região dinâmica
	sess = plugin.sessions[next(iter(plugin.sessions))]
	assert sess.last_block().command == "ls" and sess.last_block().lines == ["arquivo1"]


def test_reconcile_long_block_from_full_buffer(plugin):
	obj, _ = make_terminal(plugin)
	obj._getTextLines = lambda: obj.buffer[-10:]  # o NVDA só vê as últimas 10 linhas
	obj.buffer[-1] += "dir"
	obj._reportNewLines(["dir"])
	obj.script_ta_enter(Gesture("kb:enter"))
	for i in range(40):
		obj.buffer.append(f"f{i}")
		obj._reportNewLines([f"f{i}"])
	finish(obj)
	blk = plugin.sessions[next(iter(plugin.sessions))].last_block()
	assert blk.line_count == 40 and blk.lines[0] == "f0"


def test_completion_sound_for_long_command(plugin):
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "npm install", ["instalando"])
	rec.sounds.clear()
	finish(obj, advance=10)
	assert rec.sounds == ["complete.wav"]
	assert [s for s in rec.spoken if not isinstance(s, tuple)] == []  # só som, nenhuma fala extra


def test_completion_sound_in_background_for_ai_chat(plugin):
	obj, _ = make_terminal(plugin, buffer=["│ > "])
	obj.buffer[-1] += "explique"
	obj._reportNewLines(["explique"])
	obj.script_ta_enter(Gesture("kb:enter"))
	obj.event_loseFocus()
	S.set_focus(S.NVDAObject())  # usuário foi para o navegador
	rec.sounds.clear()
	assert rec.later_core, "a verificação periódica deve começar no Enter"
	for k in range(4):
		FakeClock.t += 1
		obj.buffer[-1:] = [f"✻ Pensando… ({k}s)"]
		job = rec.later_core.pop(0)
		job.func(*job.args)
	obj.buffer += ["Aqui está a explicação.", "│ > "]
	for _ in range(8):
		FakeClock.t += 0.5
		job = rec.later_core.pop(0)
		job.func(*job.args)
		if rec.sounds:
			break
	assert rec.sounds == ["complete.wav"]
	# sem nada esperando e sem visualizador aberto, a verificação para
	before = len(rec.later_core)
	if rec.later_core:
		job = rec.later_core.pop(0)
		job.func(*job.args)
	assert len(rec.later_core) <= before


def test_completion_sound_disabled(plugin):
	S.config.conf["terminalViewNVDA"]["completionSound"] = False
	plugin.reloadSettings()
	obj, _ = make_terminal(plugin)
	type_and_run(obj, "sleep 10", [])
	finish(obj, advance=10)
	assert rec.sounds == []
