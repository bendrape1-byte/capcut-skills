# Export through CapCut itself, by script

CapCut's own Export for a named project, started from a script: `scripts/export_app.py "Project" [--quit]`.
For when nobody is at the Mac. Verified by running, 2026-11-10, CapCut 9.4.0, macOS 27: a 29 s project from
CapCut's home page to the finished file in 47 s; from a closed CapCut to the file and CapCut closed again in 53 s.

## Why a script and not computer use
- CapCut has no command-line export. Its `capcut://` links only open features (`…/uganchor/anchor_point/…`); none
  opens a project. No document types, no AppleScript dictionary.
- Computer use works but needs approvals that can only be clicked at the Mac: the app grant, and full-screen
  control for the click on Export. They last for one session and do not reach a phone over Remote Control (tested
  2026-11-10; the request comes back `user_denied` after about 5 minutes). So it fails exactly when it is needed.
- macOS UI scripting needs Accessibility for the app that runs the script (and Automation of System Events for the
  menu). That is granted once and stays.

## What CapCut exposes
- Its controls carry names in accessibility (title or description), flat under the window:
  home page `HomePageStartProjectDesp`, `HomePageDraftTitle:<project name>` (one per project in view);
  editor `MainWindowTitleBarExportBtn`; Export dialog `ExportOkBtn`, `automationcancel`;
  finished panel `automationcloseBtn` (Close), `publish_pc_btn` (Share: never click),
  `automationopenFolderBtn`. The window's close button has subrole `AXCloseButton`.
  `scripts/ui.swift` lists them with positions.
- The open project's name is not on screen anywhere in accessibility. To know what is open, open it yourself.
- CapCut ignores accessibility presses on all of these, and ignores clicks while it is in the background. A real
  mouse click with CapCut in front works. Menu bar items do work through accessibility: File > Export.
- The home page lists only the projects in view: 8 in the first row at a 1440-wide window. `export_app.py` does not
  scroll; a project a script just saved is first (`capcut.touch`).

## What Export does
- Opening the Export dialog already renders the video, into `~/Movies/CapCut/.__capcut_export_temp_folder_<n>__/`
  (a 58 s 4K clip: 29 s). Clicking Export moves that file to `~/Movies/CapCut/<name>/<name>.mp4` (3 s when the
  render is done); Cancel deletes it. If the name is taken CapCut adds `(1)`, `(2)`.
- The dialog keeps its settings from the last export: resolution, frame rate, codec, and the Audio tick, which adds
  an `.MP3` next to the video. The script does not change them.
- After the export a panel offers sharing; a second, TikTok-shaped render starts in it. Close ends both.
- Opening and closing a project makes CapCut save it again (`draft_info.json` rewritten) and puts it first on the
  home page.
- From the home page CapCut quits without asking.

## Limits
- The Mac has to be awake and unlocked. The script moves the real mouse and brings CapCut to the front.
- It refuses to start when an export dialog or finished panel is already open.
- It checks the result: the new file's length must match the project's `duration` within 0.1 s.
