"""Tells you once when a newer release is on the project's GitHub page (15 Dec 2026).

At start, in the background: asks GitHub for the latest release of REPO and compares its tag (v1.2.3, anything
after the numbers ignored) with VERSION. Newer -> one question: open the download page? "No" is remembered for
that version (settings "update_skipped"). No release, no internet, a private repo: nothing happens.
Nothing is downloaded or installed here.

VERSION is the program's version: raise it with every release (and the release's tag with it).
"""
import json, re, sys, threading

VERSION = "0.2.5"
REPO = "daniel8hun/Project-Thunderhead"
API = "https://api.github.com/repos/%s/releases/latest" % REPO
PAGE = "https://github.com/%s/releases/latest" % REPO


def numbers(tag):
    """'v0.2.1-alpha' -> (0, 2, 1); () if it has no version in it."""
    m = re.search(r"\d+(?:\.\d+)*", tag or "")
    return tuple(int(n) for n in m.group(0).split(".")) if m else ()


def newer(tag, mine=VERSION):
    a, b = numbers(tag), numbers(mine)
    n = max(len(a), len(b))
    return bool(a) and a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


ASK3LAD_TESTED = "3.0.0-alpha.26"  # the newest version of Ask3lad's app this release was checked against


def ask3lad_version():
    """The version of Ask3lad's app that last installed its missions (from its own settings file), or ""."""
    try:
        import os
        with open(os.path.join(os.environ.get("APPDATA", ""), "ask3lad.testdrive3", "settings.json"),
                  encoding="utf-8") as f:
            return str(json.load(f).get("missionsFor") or "")
    except Exception:
        return ""


def ask3lad_newer(his, tested=ASK3LAD_TESTED):
    """3.0.0-alpha.26.1 and 3.0.0 are newer than 3.0.0-alpha.26; 3.0.0-alpha.25 and "" are not."""
    def key(s):
        n = [int(x) for x in re.findall(r"\d+", s)]
        return n[:3], "-" not in s, n[3:]
    return bool(his) and key(his) > key(tested)


def latest(timeout=6):
    """(tag, page) of the latest release, or None."""
    try:  # (the import too: an EXE built before this file existed may not carry urllib)
        import urllib.request
        req = urllib.request.Request(API, headers={"User-Agent": "NDX-Map-Writer", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
        return (d["tag_name"], d.get("html_url") or PAGE) if d.get("tag_name") else None
    except Exception:
        return None


def start(root):
    """Check in the background; ask on the window's own thread (Tk isn't safe from other threads)."""
    found = []
    threading.Thread(target=lambda: found.append(latest()), daemon=True).start()

    def look(tries=10):
        if not found:
            if tries:
                root.after(1500, look, tries - 1)
            return
        try:
            import applog
            got = found[0]
            applog.log("update check: %s" % (got[0] if got else "no release found"))
            mw = sys.modules.get("__main__")
            if not got or not newer(got[0]) or not hasattr(mw, "load_app_settings") or \
                    mw.load_app_settings().get("update_skipped") == got[0]:
                return
            from tkinter import messagebox
            if messagebox.askyesno("NDX Map Writer", "A newer version is available: %s (you have %s).\n\n"
                                   "Open the download page?" % (got[0], VERSION)):
                import webbrowser
                webbrowser.open(got[1])
            else:
                mw.save_app_settings(update_skipped=got[0])
        except Exception:
            pass
    root.after(3000, look)
