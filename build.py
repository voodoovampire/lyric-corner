"""Joins the modules in src/ into one double-click file, and zips it for a release.

    python build.py      ->  dist/Lyric Corner.pyw  and  dist/lyric-corner-app.zip
"""
import base64, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent
src, dist = ROOT / "src", ROOT / "dist"
names = ["lyric_corner", "skin", "frames", "scenery", "motion", "genre", "timing", "wording", "romanize", "landsat", "places", "picture", "spotify_account"]
assert sorted(names) == sorted(p.stem for p in src.glob("*.py"))
icon = base64.b64encode((src / "icon.ico").read_bytes()).decode()
icon = "\n".join(icon[i:i + 110] for i in range(0, len(icon), 110))
out = '''"""Lyric Corner: lyrics in Landsat letters for the Spotify desktop app, in one file.

Double-click to install or update. It copies itself to the "Lyric Corner" folder in your user folder, downloads the
packages it needs (first time only), puts an icon on the desktop and starts. This file can be deleted afterwards.
The parts of the program are below, each under its own heading."""
import base64, importlib.abc, importlib.util, os, shutil, subprocess, sys, threading, time, traceback
from pathlib import Path

HOME = Path.home() / "Lyric Corner"
APP, VENV, READY, LOG = HOME / "Lyric Corner.pyw", HOME / ".venv", HOME / "ready.txt", HOME / "setup-log.txt"
WINDOWS = sys.platform == "win32"
BIN = VENV / ("Scripts" if WINDOWS else "bin")
PACKAGES = ["pillow>=10", "anyascii", "pykakasi", "pypinyin"] + [p + "; sys_platform == 'win32'" for p in (
    "winrt-runtime<5", "winrt-Windows.Foundation", "winrt-Windows.Foundation.Collections", "winrt-Windows.Media",
    "winrt-Windows.Media.Control", "winrt-Windows.Storage", "winrt-Windows.Storage.Streams")]
PARTS = {}
'''
for n in names:
    text = (src / f"{n}.py").read_text("utf-8")
    assert "\x27\x27\x27" not in text and not text.rstrip().endswith("\\"), n
    title = n.replace("_", " ").upper()
    out += f"\n\n# {'=' * 110}\n# {title}\n# {'=' * 110}\nPARTS[{n!r}] = r\x27\x27\x27{text.strip()}\n\x27\x27\x27\n"
out += f"\nICON = \x27\x27\x27\n{icon}\n\x27\x27\x27\n"
out += r'''

# ==============================================================================================================
# SETUP AND START
# ==============================================================================================================
class Parts(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Lets the parts above import each other as if they were separate files."""

    def find_spec(self, name, path=None, target=None):
        if name in PARTS:
            return importlib.util.spec_from_loader(name, self, origin=str(HOME / f"{name}.py"))

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        module.__file__ = str(HOME / f"{module.__name__}.py")
        exec(compile(PARTS[module.__name__], module.__name__ + ".py", "exec"), module.__dict__)

    def get_source(self, name):  # shows the right lines in error messages
        return PARTS.get(name)


def message(text):
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("Lyric Corner", text)
    root.destroy()


def command(*args):
    """Run something without a black window; its output goes to the log."""
    flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}
    with open(LOG, "ab") as log:
        return subprocess.run([str(a) for a in args], stdin=subprocess.DEVNULL, stdout=log, stderr=log, **flags).returncode


def close_running():
    """Ask an open Lyric Corner to close, so that the new version can take over."""
    if WINDOWS:
        import ctypes
        from ctypes import wintypes as wt
        user = ctypes.WinDLL("user32")
        user.FindWindowW.argtypes, user.FindWindowW.restype = [wt.LPCWSTR, wt.LPCWSTR], wt.HWND
        user.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        window = user.FindWindowW("TkTopLevel", "Lyric Corner")
        if window:
            user.PostMessageW(window, 0x10, 0, 0)  # the same as clicking close
            time.sleep(1.5)


def shortcut():
    if WINDOWS:
        os.environ.update(LC_EXE=str(BIN / "pythonw.exe"), LC_APP=f'"{APP}"', LC_DIR=str(HOME), LC_ICON=str(HOME / "icon.ico"))
        command("powershell", "-NoProfile", "-Command",
                "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([IO.Path]::Combine("
                "[Environment]::GetFolderPath('Desktop'),'Lyric Corner.lnk'));"
                "$s.TargetPath=$env:LC_EXE;$s.Arguments=$env:LC_APP;$s.WorkingDirectory=$env:LC_DIR;"
                "$s.IconLocation=$env:LC_ICON;$s.Save()")


def packages():
    """Make the app's own Python environment. Returns an error text or None."""
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe":
        python = python.with_name("python.exe")
    inside = BIN / ("python.exe" if WINDOWS else "python")
    if command(python, "-m", "venv", "--clear", VENV):
        return "Could not make the app's Python environment."
    if command(inside, "-m", "pip", "install", "--disable-pip-version-check", *PACKAGES):
        return "Could not download the packages. Check the internet connection and open this file again."
    READY.write_text("\n".join(PACKAGES), "utf-8")


def set_up():
    """Show a small window while the packages are downloaded."""
    import tkinter as tk
    from tkinter import ttk
    root, result = tk.Tk(), []
    root.title("Lyric Corner setup")
    root.configure(bg="#161616", padx=28, pady=22)
    tk.Label(root, text="Setting up Lyric Corner", bg="#161616", fg="white", font=("Segoe UI", 14, "bold")).pack(anchor="w")
    tk.Label(root, text="This happens once and can take a few minutes.", bg="#161616", fg="#cccccc", font=("Segoe UI", 10)).pack(anchor="w", pady=(2, 12))
    bar = ttk.Progressbar(root, mode="indeterminate", length=340)
    bar.pack()
    bar.start(12)
    root.protocol("WM_DELETE_WINDOW", lambda: None)

    def work():
        try:
            result.append(packages())
        except Exception as e:
            result.append(f"{type(e).__name__}: {e}")

    def check():
        root.destroy() if result else root.after(200, check)
    threading.Thread(target=work, daemon=True).start()
    check()
    root.mainloop()
    return result[0]


def install():
    if sys.version_info < (3, 10):
        return message("Lyric Corner needs Python 3.10 or newer. Get it from python.org, then open this file again.")
    HOME.mkdir(exist_ok=True)
    me = Path(__file__).resolve()
    close_running()
    if me != APP.resolve():
        shutil.copyfile(me, APP)
    (HOME / "icon.ico").write_bytes(base64.b64decode(ICON))
    done = READY.read_text("utf-8") if READY.exists() else ""
    if done != "\n".join(PACKAGES) or not BIN.exists():
        READY.unlink(missing_ok=True)
        problem = set_up()
        if problem:
            return message(f"{problem}\n\nDetails are in:\n{LOG}")
    shortcut()
    subprocess.Popen([str(BIN / ("pythonw.exe" if WINDOWS else "python")), str(APP)], cwd=HOME)


def start():
    sys.meta_path.insert(0, Parts())
    import lyric_corner
    lyric_corner.main()


if __name__ == "__main__":
    try:
        start() if Path(sys.prefix).resolve() == VENV.resolve() else install()
    except Exception:
        message("Lyric Corner stopped:\n\n" + traceback.format_exc()[-1500:])
'''
compile(out, "Lyric Corner.pyw", "exec")
dist.mkdir(exist_ok=True)
(dist / "Lyric Corner.pyw").write_text(out, "utf-8", newline="\n")
with zipfile.ZipFile(dist / "lyric-corner-app.zip", "w", zipfile.ZIP_DEFLATED) as z:
    starter = (ROOT / "START HERE.bat").read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    z.writestr("START HERE.bat", starter)
    z.write(dist / "Lyric Corner.pyw", "app.pyw")
print("Built", *(p.name for p in sorted(dist.iterdir())))
