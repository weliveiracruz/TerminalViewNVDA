"""Simulação mínima das APIs do NVDA usadas pelo addon, para testar a integração sem o NVDA.

Os stubs imitam o comportamento relevante (mapa de gestos com metaclasse, LiveText,
fila de fala, área de transferência), não a implementação real.
"""
import sys
import types


def _mod(name, **attrs):
	m = types.ModuleType(name)
	m.__dict__.update(attrs)
	sys.modules[name] = m
	return m


class Recorder:
	def __init__(self):
		self.reset()

	def reset(self):
		self.spoken = []
		self.messages = []
		self.braille = []
		self.sounds = []
		self.beeps = []
		self.clipboard = None
		self.browseable = []
		self.sent = []
		self.later = []
		self.later_core = []
		self.review = None


rec = Recorder()


# --- scriptHandler / baseObject ---
def script(description="", gesture=None, gestures=None, category=None, **kw):
	def deco(func):
		func.__doc__ = description
		g = list(gestures or [])
		if gesture:
			g.append(gesture)
		func.gestures = g
		return func

	return deco


class ScriptableType(type):
	def __new__(meta, name, bases, dct):
		cls = super().__new__(meta, name, bases, dct)
		key = "_%s__gestures" % name
		gestures = dict(getattr(cls, key, {}) if key in dct else {})
		for attr, val in dct.items():
			if attr.startswith("script_") and hasattr(val, "gestures"):
				for g in val.gestures:
					gestures[g.lower()] = attr[len("script_"):]
		setattr(cls, key, gestures)
		return cls


class ScriptableObject(metaclass=ScriptableType):
	def __init__(self):
		self._gestureMap = {}
		for cls in reversed(type(self).__mro__):
			self.bindGestures(getattr(cls, "_%s__gestures" % cls.__name__, {}))

	def bindGestures(self, gestureMap):
		for g, name in gestureMap.items():
			func = getattr(self, "script_" + name, None)
			if func is not None:
				self._gestureMap[g.lower()] = func

	def clearGestureBindings(self):
		self._gestureMap = {}

	def getScript(self, gesture):
		return self._gestureMap.get(gesture.identifier.lower())


class Gesture:
	def __init__(self, identifier):
		self.identifier = identifier
		self.mainKeyName = identifier.split(":")[-1].split("+")[-1]
		self.isModifier = self.mainKeyName in ("shift", "control", "alt", "nvda")

	def send(self):
		rec.sent.append(self.identifier)


_mod("scriptHandler", script=script)
_mod("baseObject", ScriptableObject=ScriptableObject, ScriptableType=ScriptableType)


# --- textInfos ---
_mod("textInfos", POSITION_ALL="all", POSITION_FIRST="first", UNIT_LINE="line")


class FakeTextInfo:
	def __init__(self, obj, position):
		self.obj = obj
		self.line = 0
		self.position = position

	@property
	def text(self):
		if self.position == "all":
			return "\n".join(self.obj.buffer)
		return self.obj.buffer[self.line] if self.line < len(self.obj.buffer) else ""

	def move(self, unit, count):
		self.line += count
		return count

	def expand(self, unit):
		self.position = "line"

	def copy(self):
		c = FakeTextInfo(self.obj, self.position)
		c.line = self.line
		return c


# --- controlTypes ---
class _Role:
	TERMINAL = "terminal"
	EDITABLETEXT = "editableText"


class _Reason:
	CARET = "caret"


_mod("controlTypes", Role=_Role, OutputReason=_Reason)


# --- NVDAObjects ---
class NVDAObject(ScriptableObject):
	role = None
	name = ""
	windowHandle = 100
	windowClassName = "ConsoleWindowClass"
	processID = 4242

	def __init__(self):
		super().__init__()
		self.buffer = []

		class _App:
			appName = "cmd"

		self.appModule = _App()

	def makeTextInfo(self, position):
		return FakeTextInfo(self, position)

	def event_gainFocus(self):
		pass

	def event_loseFocus(self):
		pass

	def event_typedCharacter(self, ch):
		pass


class LiveText(NVDAObject):
	def _getTextLines(self):
		return list(self.buffer)

	def _reportNewLines(self, lines):
		for line in lines:
			self._reportNewText(line)

	def _reportNewText(self, line):
		rec.spoken.append(("nvda-native", line))


class Terminal(LiveText):
	role = _Role.TERMINAL


nvdaobjects = _mod("NVDAObjects", NVDAObject=NVDAObject)
nvdaobjects.__path__ = []
_mod("NVDAObjects.behaviors", LiveText=LiveText, Terminal=Terminal)


# --- módulos de saída ---
_mod(
	"speech",
	speakText=lambda text, *a, **k: rec.spoken.append(text),
	cancelSpeech=lambda: None,
	speakTextInfo=lambda info, **k: rec.spoken.append(("textInfo", info.text)),
)
_mod("braille", handler=types.SimpleNamespace(message=lambda t: rec.braille.append(t)))
_mod("nvwave", playWaveFile=lambda path, asynchronous=True: rec.sounds.append(path.replace("\\", "/").split("/")[-1]))
_mod("tones", beep=lambda hz, ms, *a, **k: rec.beeps.append(hz))
_mod("ui", message=lambda t, *a, **k: rec.messages.append(t), browseableMessage=lambda t, title="", *a, **k: rec.browseable.append((title, t)))


def _copyToClip(text, notify=False):
	rec.clipboard = text
	return True


_focus = {"obj": None}


def _setReview(info):
	rec.review = info


_mod(
	"api",
	copyToClip=_copyToClip,
	getFocusObject=lambda: _focus["obj"],
	setReviewPosition=_setReview,
	getReviewPosition=lambda: rec.review,
)


class _Later:
	def __init__(self, ms, func, *args, queue=None):
		self.func, self.args = func, args
		(rec.later if queue is None else queue).append(self)

	def Stop(self):
		pass


_mod("core", callLater=lambda ms, func, *args, **kw: _Later(ms, func, *args, queue=rec.later_core))
_mod(
	"winUser",
	GA_ROOT=2,
	getAncestor=lambda hwnd, flag: 1,
	getWindowText=lambda hwnd: _window["title"],
	isWindow=lambda hwnd: _window["alive"],
)
_window = {"title": "Prompt de Comando", "alive": True}


class _Log:
	def __getattr__(self, name):
		return lambda *a, **k: None


_mod("logHandler", log=_Log())


# --- tradução ---
def _initTranslation():
	frame = sys._getframe(1)
	frame.f_globals["_"] = lambda s: s
	frame.f_globals["ngettext"] = lambda s, p, n: s if n == 1 else p


_mod("addonHandler", initTranslation=_initTranslation)


# --- configuração ---
class _Conf(dict):
	def __init__(self):
		super().__init__()
		self.spec = {}

	def __getitem__(self, key):
		if key not in self:
			from terminalViewNVDA.engine.settings import DEFAULTS

			dict.__setitem__(self, key, dict(DEFAULTS))
		return dict.__getitem__(self, key)


config = _mod("config", conf=_Conf())


# --- wx e gui ---
import wx_stub  # noqa: E402

wx = wx_stub.wx
sys.modules["wx"] = wx
_WxBase = wx.Window
_realCallAfter = None
wx.CallAfter = lambda f, *a, **k: _Later(0, f, *a)


class _SettingsPanel(_WxBase):
	pass


class _NVDASettingsDialog:
	categoryClasses = []


settingsDialogs = _mod("gui.settingsDialogs", SettingsPanel=_SettingsPanel, NVDASettingsDialog=_NVDASettingsDialog)
guiHelper = wx_stub.guiHelper
sys.modules["gui.guiHelper"] = guiHelper
nvdaControls = _mod("gui.nvdaControls")
_mainFrame = types.SimpleNamespace(prePopup=lambda: None, postPopup=lambda: None)
gui = _mod("gui", mainFrame=_mainFrame, settingsDialogs=settingsDialogs, guiHelper=guiHelper, nvdaControls=nvdaControls)
gui.__path__ = []


class GlobalPluginBase(ScriptableObject):
	def terminate(self):
		pass

	def chooseNVDAObjectOverlayClasses(self, obj, clsList):
		pass


_mod("globalPluginHandler", GlobalPlugin=GlobalPluginBase)


def set_focus(obj):
	_focus["obj"] = obj


def set_window(title=None, alive=None):
	if title is not None:
		_window["title"] = title
	if alive is not None:
		_window["alive"] = alive
