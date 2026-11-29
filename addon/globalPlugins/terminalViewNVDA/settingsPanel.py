# Terminal View — painel de configurações (NVDA → Preferências → Configurações).
from __future__ import annotations

import addonHandler
import config
import wx
from gui import guiHelper, nvdaControls
from gui.settingsDialogs import SettingsPanel

from .engine.prompts import DEFAULT_PROMPT_PATTERNS

addonHandler.initTranslation()

CONF_SECTION = "terminalViewNVDA"


def conf():
	return config.conf[CONF_SECTION]


class TerminalViewPanel(SettingsPanel):
	# Translators: title of the add-on's settings category.
	title = _("Terminal View")

	def makeSettings(self, settingsSizer):
		c = conf()
		h = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)
		# Translators: checkbox that turns the add-on on or off.
		self.enabled = h.addItem(wx.CheckBox(self, label=_("&Enable Terminal View")))
		self.enabled.SetValue(c["enabled"])
		# Translators: when on, the viewer selects each new request if you were on the latest one.
		self.follow = h.addItem(wx.CheckBox(self, label=_("In the viewer, &follow the newest request")))
		self.follow.SetValue(c["followLatest"])
		# Translators: checkbox to show table rows with the column names in the viewer tree.
		self.tableHeaders = h.addItem(wx.CheckBox(self, label=_("Show table rows with the column &names")))
		self.tableHeaders.SetValue(c["tableHeaders"])
		# Translators: checkbox to play a sound when the terminal finishes responding.
		self.sound = h.addItem(wx.CheckBox(self, label=_("Play a &sound when the terminal finishes responding")))
		self.sound.SetValue(c["completionSound"])
		# Translators: responses faster than this do not play the sound.
		self.minDuration = h.addLabeledControl(
			_("Only for responses longer than (seconds):"), nvdaControls.SelectOnFocusSpinCtrl, min=0, max=3600, initial=c["minDuration"]
		)
		# Translators: for programs without a shell prompt (AI chats), the response is done after this much quiet.
		self.silence = h.addLabeledControl(
			_("Without a prompt (e.g. AI chats), consider it done after this many seconds without changes:"),
			nvdaControls.SelectOnFocusSpinCtrl,
			min=1,
			max=60,
			initial=c["silenceSeconds"],
		)
		self.copyPrompt = h.addItem(wx.CheckBox(self, label=_("When copying, include the prompt and &command")))
		self.copyPrompt.SetValue(c["copyIncludePrompt"])
		self.copyJoin = h.addItem(wx.CheckBox(self, label=_("When copying, &join lines wrapped by the window width")))
		self.copyJoin.SetValue(c["copyJoinWrapped"])
		# Translators: prompt patterns, one regular expression per line; empty uses the defaults.
		self.prompts = h.addLabeledControl(
			_("Prompt patterns (one regular expression per line, empty = default):"), wx.TextCtrl, style=wx.TE_MULTILINE, size=(500, 90)
		)
		self.prompts.SetValue(c["promptPatterns"] or "\n".join(DEFAULT_PROMPT_PATTERNS))
		self.historyBlocks = h.addLabeledControl(
			_("Blocks kept per terminal:"), nvdaControls.SelectOnFocusSpinCtrl, min=10, max=5000, initial=c["historyBlocks"]
		)
		self._debug = [("off", _("Off")), ("events", _("Events only")), ("text", _("Events and text"))]
		# Translators: debug logging level; "Events and text" writes terminal content to the NVDA log.
		self.debug = h.addLabeledControl(_("Debug log:"), wx.Choice, choices=[d[1] for d in self._debug])
		self.debug.SetSelection([d[0] for d in self._debug].index(c["debugLevel"]))

	def onSave(self):
		c = conf()
		c["enabled"] = self.enabled.GetValue()
		c["followLatest"] = self.follow.GetValue()
		c["tableHeaders"] = self.tableHeaders.GetValue()
		c["completionSound"] = self.sound.GetValue()
		c["minDuration"] = self.minDuration.GetValue()
		c["silenceSeconds"] = self.silence.GetValue()
		c["copyIncludePrompt"] = self.copyPrompt.GetValue()
		c["copyJoinWrapped"] = self.copyJoin.GetValue()
		prompts = self.prompts.GetValue().strip()
		c["promptPatterns"] = "" if prompts == "\n".join(DEFAULT_PROMPT_PATTERNS) else prompts
		c["historyBlocks"] = self.historyBlocks.GetValue()
		c["debugLevel"] = self._debug[self.debug.GetSelection()][0]
		from . import onSettingsChanged

		onSettingsChanged()
