"""wx falso, suficiente para o visualizador e o painel: guarda árvore, texto e foco."""
import itertools
import sys
import types

wx = types.ModuleType("wx")
_focus = {"win": None}
_ids = itertools.count(1)

for name, value in dict(
	ID_OK=5100, ID_CLOSE=5101, ID_CANCEL=5102, HORIZONTAL=4, VERTICAL=8, ALL=0xF0, EXPAND=0x2000,
	DEFAULT_DIALOG_STYLE=1, RESIZE_BORDER=2, TR_HAS_BUTTONS=1, TR_HIDE_ROOT=2, TR_LINES_AT_ROOT=4, TR_SINGLE=8,
	TE_MULTILINE=1, TE_READONLY=2, TE_DONTWRAP=4, HSCROLL=8, WXK_F3=342, WXK_RETURN=13, WXK_NUMPAD_ENTER=370,
	EVT_TREE_SEL_CHANGED="sel", EVT_TREE_ITEM_ACTIVATED="act", EVT_BUTTON="button", EVT_CLOSE="close",
	EVT_CHAR_HOOK="char", EVT_LISTBOX="listbox", EVT_CHOICE="choice",
).items():
	setattr(wx, name, value)


class Window:
	def __init__(self, parent=None, *a, **k):
		self.parent = parent
		self.handlers = {}
		self.label = k.get("label", "")

	def Bind(self, evt, handler):
		self.handlers[evt] = handler

	def SetFocus(self):
		_focus["win"] = self

	def fire(self, evt, event=None):
		self.handlers[evt](event or types.SimpleNamespace())


class StaticText(Window):
	pass


class Button(Window):
	def click(self):
		self.fire(wx.EVT_BUTTON)


class TreeItemId:
	def __init__(self, tree, text, parent):
		self.tree, self.text, self.parent = tree, text, parent
		self.children = []
		self.data = None
		self.expanded = False
		self.alive = True

	def IsOk(self):
		return self.alive

	def __bool__(self):
		return self.alive


class TreeCtrl(Window):
	def __init__(self, parent=None, *a, **k):
		super().__init__(parent)
		self.root = None
		self.selection = None

	def AddRoot(self, text):
		self.root = TreeItemId(self, text, None)
		return self.root

	def AppendItem(self, parent, text):
		item = TreeItemId(self, text, parent)
		parent.children.append(item)
		return item

	def SetItemData(self, item, data):
		item.data = data

	def GetItemData(self, item):
		return item.data

	def SetItemText(self, item, text):
		item.text = text

	def GetItemText(self, item):
		return item.text

	def _kill(self, item):
		item.alive = False
		for c in item.children:
			self._kill(c)
		if self.selection is item:
			self.selection = None

	def Delete(self, item):
		item.parent.children.remove(item)
		self._kill(item)

	def DeleteChildren(self, item):
		for c in list(item.children):
			self._kill(c)
		item.children = []

	def Expand(self, item):
		item.expanded = True

	def EnsureVisible(self, item):
		pass

	def SelectItem(self, item):
		self.selection = item
		if wx.EVT_TREE_SEL_CHANGED in self.handlers:
			self.fire(wx.EVT_TREE_SEL_CHANGED)

	def GetSelection(self):
		return self.selection

	# ajudas para os testes
	def top(self):
		return [c for c in self.root.children]


class TextCtrl(Window):
	def __init__(self, parent=None, *a, **k):
		super().__init__(parent)
		self.value = ""
		self.insertion = 0
		self.sel = (0, 0)

	def SetValue(self, v):
		self.value = v
		self.insertion = 0

	def GetValue(self):
		return self.value

	def XYToPosition(self, x, y):
		lines = self.value.split("\n")
		if y >= len(lines):
			return -1
		return sum(len(ln) + 1 for ln in lines[:y]) + x

	def SetInsertionPoint(self, p):
		self.insertion = p

	def GetInsertionPoint(self):
		return self.insertion

	def AppendText(self, t):
		self.value += t
		self.insertion = len(self.value)  # como no wx: o cursor vai para o fim
		self.appended = getattr(self, "appended", 0) + 1

	def PositionToXY(self, pos):
		before = self.value[:pos]
		row = before.count("\n")
		col = len(before) - (before.rfind("\n") + 1)
		return True, col, row

	def row(self):
		return self.PositionToXY(self.insertion)[2]

	def current_line(self):
		return self.value.split("\n")[self.row()]

	def ShowPosition(self, p):
		pass

	def GetSelection(self):
		return self.sel

	def GetStringSelection(self):
		return self.value[self.sel[0]:self.sel[1]]


class Dialog(Window):
	def __init__(self, parent=None, *a, **k):
		super().__init__(parent)
		self.title = k.get("title", "")
		self.shown = False
		self.destroyed = False

	def SetSizerAndFit(self, s):
		pass

	def SetEscapeId(self, i):
		pass

	def CentreOnScreen(self):
		pass

	def FindFocus(self):
		return _focus["win"]

	def Show(self):
		self.shown = True

	def Raise(self):
		pass

	def Close(self):
		self.fire(wx.EVT_CLOSE)

	def Destroy(self):
		self.destroyed = True

	def __bool__(self):
		return not self.destroyed


class BoxSizer:
	def __init__(self, *a):
		pass

	def Add(self, *a, **k):
		pass


class TextEntryDialog(Dialog):
	answer = (5100, "")

	def ShowModal(self):
		return TextEntryDialog.answer[0]

	def GetValue(self):
		return TextEntryDialog.answer[1]


wx.Window, wx.StaticText, wx.Button, wx.TreeCtrl, wx.TreeItemId = Window, StaticText, Button, TreeCtrl, TreeItemId
wx.TextCtrl, wx.Dialog, wx.BoxSizer, wx.TextEntryDialog = TextCtrl, Dialog, BoxSizer, TextEntryDialog
wx.ListBox = wx.Choice = wx.CheckBox = Window
wx.CallLater = lambda ms, f, *a, **k: f(*a)
wx.focus = _focus


class BoxSizerHelper:
	def __init__(self, parent, orientation=None, sizer=None):
		self.parent = parent
		self.sizer = BoxSizer()

	def addItem(self, item, **k):
		return item

	def addLabeledControl(self, label, cls, **k):
		return cls(self.parent, **{x: y for x, y in k.items() if x not in ("choices",)})


class ButtonHelper:
	def __init__(self, orientation):
		pass

	def addButton(self, parent, **k):
		return Button(parent, **k)


guiHelper = types.ModuleType("gui.guiHelper")
guiHelper.BoxSizerHelper = BoxSizerHelper
guiHelper.ButtonHelper = ButtonHelper
guiHelper.BORDER_FOR_DIALOGS = 10

