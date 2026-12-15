"""The program's log: "app log.txt" next to the program (15 Dec 2026).

What it holds, one line each with the time: the start (program version, Python, game folder, game version), every
mission build (page, map, settings, how long it took), and every error with its traceback - also the ones a page
only shows as "Nothing written: ...". Kept small: past 400 KB the older half is dropped at the next start.
Nothing here may ever stop the program: every function swallows its own errors.

    applog.log("text")          a line
    applog.error("what failed") a line + the traceback of the error being handled
    applog.start(root)          once, when the window exists (ui.Nav does it)
"""
import os, sys, threading, time, traceback

NAME = "app log.txt"
LIMIT = 400 * 1024
_lock = threading.Lock()
_started = False


def _here():
    """The program's folder: map_writer's HERE, else the folder above data\\."""
    for name in ("__main__", "map_writer"):
        here = getattr(sys.modules.get(name), "HERE", None)
        if here:
            return here
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def path():
    return os.path.join(_here(), NAME)


def log(text):
    try:
        with _lock, open(path(), "a", encoding="utf-8") as fh:
            fh.write("%s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
    except Exception:
        pass


def error(what):
    """Call inside an except block: logs what failed and the traceback."""
    log("ERROR  %s\n%s" % (what, traceback.format_exc().rstrip()))


def _trim():
    try:
        p = path()
        if os.path.getsize(p) > LIMIT:
            with open(p, "rb") as fh:
                data = fh.read()[-LIMIT // 2:]
            with open(p, "wb") as fh:
                fh.write(b"(older lines dropped)\n" + data[data.find(b"\n") + 1:])
    except OSError:
        pass


def start(root=None):
    """Trim the log, write the start line, and log errors in button / timer code (Tk prints those to a console the
    EXE doesn't have). Safe to call twice."""
    global _started
    if _started:
        return
    _started = True
    _trim()
    try:
        import update_check
        ver = update_check.VERSION
    except Exception:
        ver = "?"
    log("---- started: version %s, Python %s, %s, folder %s" % (
        ver, sys.version.split()[0], "EXE" if getattr(sys, "frozen", False) else "script", _here()))
    if root is not None:
        old = root.report_callback_exception

        def report(kind, value, tb):
            log("ERROR  in a button or timer\n%s" % "".join(traceback.format_exception(kind, value, tb)).rstrip())
            old(kind, value, tb)
        root.report_callback_exception = report
