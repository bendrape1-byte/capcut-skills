"""Export a project with CapCut's own Export, by script: no computer use, nobody at the Mac.

    python3 export_app.py "Project name" [--quit]

Opens the project from CapCut's home page, File > Export, clicks Export with the dialog's settings as they were
last left, waits for the file, checks its length against the project, closes the panel and the project.
Prints the exported file's path. --quit also quits CapCut, so scripts can write projects again.

It uses the real mouse and brings CapCut to the front, so it is for when the user is away. The Mac has to be
awake and unlocked. The only buttons it clicks: the project's card, Export, Close, the window's close button.
How it was found and what CapCut does on export: ../reference/export.md
"""
import argparse, glob, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")
OUT = os.path.expanduser("~/Movies/CapCut")
HOME, EDITOR, EXPORT, DONE = "HomePageStartProjectDesp", "MainWindowTitleBarExportBtn", "ExportOkBtn", "automationcloseBtn"


def ui():
    """{name: (centre x, centre y)} of CapCut's elements now; {} while it has no window."""
    r = subprocess.run(["swift", f"{HERE}/ui.swift"], capture_output=True, text=True)
    assert r.returncode != 2, "no Accessibility permission for the app running this script"
    els = {}
    for line in r.stdout.splitlines():
        name, x, y, w, h = line.rsplit("\t", 4)
        els.setdefault(name, (int(x) + int(w) / 2, int(y) + int(h) / 2))
    return els


def wait(*names, timeout=60):
    """Poll until one of the names is on screen; return (name, all elements)."""
    end = time.time() + timeout
    while time.time() < end:
        els = ui()
        for n in names:
            if n in els:
                return n, els
        time.sleep(1)
    sys.exit(f"gave up after {timeout} s waiting for {' / '.join(names)} (Mac locked, or a dialog in the way?)")


def click(x, y):
    subprocess.run(["osascript", "-e", 'tell application "CapCut" to activate'], check=True)
    time.sleep(0.6)
    subprocess.run(["swift", f"{HERE}/ui.swift", "click", str(x), str(y)], check=True)


def seconds(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def main(name, quit=False):
    want = json.load(open(f"{ROOT}/{name}/draft_info.json", encoding="utf-8"))["duration"] / 1e6
    start = time.time()
    subprocess.run(["open", "-a", "CapCut"], check=True)
    state, els = wait(HOME, EDITOR, timeout=90)
    assert EXPORT not in els and DONE not in els, "CapCut has an export dialog open - close it first"
    if state == EDITOR:                         # some project is open and its name is not on screen: go home first
        click(*els["AXCloseButton"])
        _, els = wait(HOME)
    # ponytail: no scrolling. Only the first row of the home page is looked at; a project a script just saved
    # is first (capcut.touch). Scroll the page here if older projects ever need exporting.
    title = f"HomePageDraftTitle:{name}"
    assert title in els, f"'{name}' is not in the first row of CapCut's home page"
    x, y = els[title]
    click(x, y - 80)                            # the thumbnail above the title
    wait(EDITOR, timeout=180)
    time.sleep(3)                               # the timeline is still loading when the window appears
    if "Link media" in ui():                    # a file of the media bin is gone: the dialog blocks File > Export
        subprocess.run(["osascript", "-e", 'tell application "CapCut" to activate'], check=True)
        time.sleep(0.6)
        subprocess.run(["osascript", "-e", 'tell application "System Events" to key code 53'], check=True)   # Escape
        time.sleep(1)
        print("closed CapCut's Link media dialog: check the export for missing pictures or sound", file=sys.stderr)
    subprocess.run(["osascript", "-e", 'tell application "System Events" to tell process "CapCut" to click '
                    'menu item "Export" of menu "File" of menu bar 1'], check=True, capture_output=True)
    _, els = wait(EXPORT, timeout=60)
    click(*els[EXPORT])
    _, els = wait(DONE, timeout=600 + 20 * want)
    new = [f for f in glob.glob(f"{OUT}/*/*.mp4") if os.path.getmtime(f) > start]
    assert new, "CapCut says it exported, but no new mp4 is in ~/Movies/CapCut"
    out = max(new, key=os.path.getmtime)
    got = seconds(out)
    assert abs(got - want) < 0.1, f"{out} is {got:.2f} s, the project is {want:.2f} s"
    click(*els[DONE])                           # Close, never Share (publish_pc_btn)
    _, els = wait(EDITOR)
    click(*els["AXCloseButton"])
    wait(HOME)
    if quit:
        quit_capcut()
    print(out)


def quit_capcut():
    """Quit CapCut from its home page (with a project open it may ask first) and wait until it is gone."""
    subprocess.run(["osascript", "-e", 'tell application "CapCut" to quit'], capture_output=True)
    end = time.time() + 30
    while subprocess.run(["pgrep", "-f", "CapCut.app/Contents/MacOS"], capture_output=True).returncode == 0:
        assert time.time() < end, "CapCut did not quit"
        time.sleep(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("name")
    ap.add_argument("--quit", action="store_true")
    a = ap.parse_args()
    main(a.name, a.quit)
