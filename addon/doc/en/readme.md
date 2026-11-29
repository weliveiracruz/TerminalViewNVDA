# Terminal View

Terminal View organizes what happens in a terminal into a tree of **requests and responses** that you can browse, search and copy. Terminal reading does not change: NVDA keeps speaking everything natively, including autocomplete and PowerShell suggestions. The add-on only watches the screen.

## Usage

With a terminal focused, press **NVDA+Alt+T** to open the viewer. If focus is elsewhere, it opens the last terminal you used.

Each command is an item with two children: **Request** (the command you sent) and **Response** (the output, one line per item). Use the arrows to move, Right Arrow to expand and Left Arrow to collapse.

| Key in the viewer | Action |
| --- | --- |
| Ctrl+C | Copy the item: the command, the line or the whole response |
| Ctrl+F | Find in requests and responses |
| F3 / Shift+F3 | Next / previous match |
| Ctrl+T | Show the response as a navigable table |
| Enter in the tree | Move to the full terminal text, at that item's line |
| Alt+L | Go to the latest request |
| Escape | Close and return to the terminal |

While the viewer is open, the tree follows the terminal: a new item appears as soon as you send a command and response lines are added as they arrive, even with focus in the viewer. If you are on the latest request, the selection moves to the new one. Below the tree, the **Full terminal text** field holds every command and response, like the terminal itself; Enter on any tree item moves there at that item's line, and new output is appended without moving your reading position.

## Completion sound

When a response takes more than 3 seconds, a short sound tells you it finished, even if you are in another program. Only a sound is played, nothing is spoken. The end is detected when the shell prompt returns or, for programs without a prompt such as AI chats in the terminal, when the screen stops changing for 3 seconds after your Enter. Both values can be changed in the settings.

## Tables

Tables in the output are recognized (box drawing, ASCII and Markdown, columns with a dash rule under the header, and heuristically space-aligned columns). In the tree, data rows show the column names, such as "Name: chrome, Id: 1234". Ctrl+T opens the response as a real HTML table: T jumps to the table and Ctrl+Alt+arrows move between cells with column headers announced.

## Privacy

Terminal text stays in memory only and is discarded when the window closes. Nothing is sent over the network.

## Project

Source code, releases and issue reports: [github.com/weliveiracruz/TerminalViewNVDA](https://github.com/weliveiracruz/TerminalViewNVDA).
