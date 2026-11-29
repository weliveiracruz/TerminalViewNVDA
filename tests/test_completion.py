from engine.completion import CompletionWatcher
from test_session import Screen, session


def test_prompt_return_long_and_short():
	w = CompletionWatcher(silence=3, min_duration=3)
	w.command_sent(0)
	assert w.prompt_returned(1) is None and not w.armed  # rápido: sem som
	w.command_sent(10)
	assert w.prompt_returned(20) == 10
	assert w.prompt_returned(21) is None  # só uma vez


def test_silence_needs_change_after_enter():
	w = CompletionWatcher(silence=3, min_duration=3)
	w.command_sent(0)
	assert w.tick(100) is None and w.armed  # nada mudou ainda: continua esperando
	w.screen_changed(1)
	w.screen_changed(8)  # animação "pensando" e resposta chegando
	assert w.tick(10) is None
	assert w.tick(11) == 8  # duração até a última mudança
	assert not w.armed and w.tick(30) is None


def test_session_sound_for_long_shell_command_only():
	s = session()
	scr = Screen(s)
	scr.run("dir", ["a"])
	assert s.pop_completion() is None
	scr.type("npm install")
	scr.enter()
	scr.output("instalando")
	scr.t += 10
	scr.prompt()
	assert round(s.pop_completion()) == 10
	assert s.pop_completion() is None


def test_session_ai_chat_without_prompt_completes_by_silence():
	s = session(silenceSeconds=3, minDuration=3)
	scr = Screen(s, "│ > ")
	scr.type("explique este erro")
	scr.enter()
	assert s.waiting
	for k in range(6):  # "Pensando… (1s)", "(2s)"... e o texto da resposta
		scr.rewrite_last(f"✻ Pensando… ({k}s)", dt=1.0)
	scr.output("A resposta é esta.", "│ > ", dt=1.0)
	s.tick(scr.t + 2)
	assert s.pop_completion() is None and s.waiting
	s.tick(scr.t + 3)
	assert round(s.pop_completion()) == 7
	assert not s.waiting


def test_prompt_like_line_mid_screen_does_not_end_ai_response():
	s = session(minDuration=0)
	scr = Screen(s, "│ > ")
	scr.type("liste")
	scr.enter()
	scr.output("> item citado no meio", "continuando a resposta")
	assert s.pop_completion() is None and s.waiting


def test_sound_setting_off():
	s = session(completionSound=False)
	scr = Screen(s)
	scr.type("sleep 10")
	scr.enter()
	scr.t += 10
	scr.prompt()
	assert s.pop_completion() is None
