---
name: capcut-clear
description: Free disk space after a CapCut edit is done by moving the source files that one project used out of ~/Downloads into the Trash. The project itself stays untouched, and files that any other project still uses are kept. Use when the user runs /capcut-clear "<project name>", or says an edit is finished and they want its downloads/footage/raw clips cleaned up, wiped, or deleted to save storage.
---

# capcut-clear

Deletes the ~/Downloads files a finished CapCut project used. Never touches the project folder,
never touches files outside ~/Downloads, and keeps any file another project (including CapCut's
recycle bin) still references, and any file in a client's B-roll library (`capcut-<client>/broll/`).
Files go to the macOS Trash, so "Put Back" still works until the user empties it.

Script: `scripts/clear.py` in this skill (stdlib only, plain `python3`).

## Steps

1. Dry run with the name exactly as the user gave it:
   ```bash
   python3 ~/.claude/skills/capcut-clear/scripts/clear.py "<project name>"
   ```
   If it prints "No project named …", show the user the close matches and ask which one. Project
   names are the folder names in `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/`.

2. Show the user the result: how many files and how much space will go, plus the files kept because
   other projects use them (and which projects). Ask for a clear yes. Do not skip this, even if
   they already said "delete" in the request: they need to see the list first. Files kept because they
   are in a B-roll library are listed with the client.

3. On yes, run the same command with `--trash`. It also removes folders in Downloads that are
   left completely empty afterwards (a folder with anything still inside stays).

4. Check it worked: confirm the listed files no longer exist in ~/Downloads (`ls` a couple of
   them). Tell the user the space only comes back once they empty the Trash.

If CapCut is open with that project, it will show the media as missing. That is expected after
an edit is finished; the project file itself is unchanged.
