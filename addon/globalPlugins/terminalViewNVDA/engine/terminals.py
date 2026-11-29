"""Tabela de terminais suportados e identificação (RF5.1, RF5.2)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class TerminalInfo:
	id: str
	name: str
	adapter: str  # uia | legacy | displayModel | xtermjs | generic | unsupported
	priority: int  # 1, 2, 3; 0 = sem suporte
	app_names: Tuple[str, ...] = ()
	window_classes: Tuple[str, ...] = ()
	uia_classes: Tuple[str, ...] = ()


TERMINALS: Tuple[TerminalInfo, ...] = (
	TerminalInfo(
		"windowsTerminal",
		"Windows Terminal",
		"uia",
		1,
		app_names=("windowsterminal",),
		window_classes=("CASCADIA_HOSTING_WINDOW_CLASS", "Windows.UI.Input.InputSite.WindowClass"),
		uia_classes=("TermControl", "TermControl2"),
	),
	TerminalInfo(
		"conhost",
		"Console do Windows",
		"uia",
		1,
		app_names=("conhost", "openconsole", "cmd", "powershell", "pwsh", "wsl", "bash", "ubuntu"),
		window_classes=("ConsoleWindowClass",),
	),
	TerminalInfo("vscode", "Visual Studio Code", "xtermjs", 2, app_names=("code", "code - insiders", "cursor", "windsurf")),
	TerminalInfo("mintty", "Git Bash (mintty)", "displayModel", 2, app_names=("mintty",), window_classes=("mintty",)),
	TerminalInfo("putty", "PuTTY", "displayModel", 2, app_names=("putty", "kitty"), window_classes=("PuTTY", "KiTTY")),
	TerminalInfo("conemu", "ConEmu", "legacy", 3, app_names=("conemu", "conemu64", "conemuc", "conemuc64"), window_classes=("VirtualConsoleClass",)),
	TerminalInfo("electron", "Terminal Electron (Tabby, Hyper)", "xtermjs", 3, app_names=("tabby", "hyper")),
	TerminalInfo(
		"jetbrains",
		"IDE JetBrains",
		"generic",
		3,
		app_names=("idea64", "pycharm64", "webstorm64", "rider64", "goland64", "clion64", "phpstorm64", "studio64"),
	),
	TerminalInfo("unsupported", "Terminal sem acessibilidade", "unsupported", 0, app_names=("alacritty", "wezterm-gui", "wezterm")),
)

GENERIC = TerminalInfo("generic", "Terminal não reconhecido", "generic", 3)


def identify(
	app_name: Optional[str], window_class: Optional[str] = None, uia_class: Optional[str] = None
) -> Optional[TerminalInfo]:
	"""Identifica pela classe UIA, depois pela classe da janela e por fim pelo processo."""
	app = (app_name or "").lower()
	if app.endswith(".exe"):
		app = app[:-4]
	for t in TERMINALS:
		if uia_class and uia_class in t.uia_classes:
			return t
	for t in TERMINALS:
		if window_class and window_class in t.window_classes:
			# A classe InputSite é genérica de apps WinUI: exige o processo certo
			if window_class.startswith("Windows.UI.") and app not in t.app_names:
				continue
			return t
	for t in TERMINALS:
		if app and app in t.app_names:
			return t
	return None
