"""
MyMP3 - desktop app: paste a YouTube URL, click Convert, get an MP3.

Default save folder: "urmusic" on your Desktop (created automatically).
You can pick any other folder with the Browse button.

Run:
    python mymp3.py
"""
import ctypes
import os
import queue
import shutil
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from yt_dlp import YoutubeDL

APP_NAME = "MyMP3"
FOLDER_NAME = "urmusic"


def desktop_dir() -> Path:
    """Real Desktop path (works even when the Desktop is inside OneDrive)."""
    try:
        buf = ctypes.create_unicode_buffer(260)
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf)  # CSIDL_DESKTOPDIRECTORY
        if buf.value:
            return Path(buf.value)
    except Exception:
        pass
    return Path.home() / "Desktop"


def find_ffmpeg_dir():
    """Return a folder containing ffmpeg.exe if it is not on this process's PATH.

    A program started before ffmpeg was installed has an old PATH, so we also
    look at the current PATH stored in the Windows registry.
    """
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return None  # already findable
    try:
        import winreg

        sources = [
            (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
            (winreg.HKEY_CURRENT_USER, "Environment"),
        ]
        for hive, sub in sources:
            with winreg.OpenKey(hive, sub) as key:
                value, _ = winreg.QueryValueEx(key, "Path")
            for folder in os.path.expandvars(value).split(os.pathsep):
                if folder and (Path(folder) / "ffmpeg.exe").exists():
                    return folder
    except Exception:
        pass
    return None


class QuietLogger:
    """yt-dlp must not print: a windowed app has no console."""

    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.events: "queue.Queue[tuple]" = queue.Queue()
        self.busy = False

        root.title(APP_NAME)
        root.geometry("560x290")
        root.minsize(480, 270)

        frm = ttk.Frame(root, padding=16)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(1, weight=1)

        ttk.Label(frm, text="YouTube URL").grid(row=0, column=0, sticky="w", pady=4)
        self.url = tk.StringVar()
        url_entry = ttk.Entry(frm, textvariable=self.url)
        url_entry.grid(row=0, column=1, columnspan=2, sticky="ew", pady=4)
        url_entry.focus()
        url_entry.bind("<Return>", lambda e: self.start())

        ttk.Label(frm, text="Save to").grid(row=1, column=0, sticky="w", pady=4)
        self.folder = tk.StringVar(value=str(desktop_dir() / FOLDER_NAME))
        ttk.Entry(frm, textvariable=self.folder).grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Button(frm, text="Browse...", command=self.browse).grid(row=1, column=2, padx=(6, 0))

        ttk.Label(frm, text="Quality").grid(row=2, column=0, sticky="w", pady=4)
        self.quality = tk.StringVar(value="192")
        ttk.Combobox(
            frm, textvariable=self.quality, values=("128", "192", "256", "320"),
            width=6, state="readonly",
        ).grid(row=2, column=1, sticky="w", pady=4)
        ttk.Label(frm, text="kbps").grid(row=2, column=1, sticky="w", padx=(60, 0))

        self.go = ttk.Button(frm, text="Convert to MP3", command=self.start)
        self.go.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(12, 6), ipady=4)

        self.bar = ttk.Progressbar(frm, maximum=100)
        self.bar.grid(row=4, column=0, columnspan=3, sticky="ew", pady=6)

        self.status = tk.StringVar(value="Paste a link and press Convert.")
        ttk.Label(frm, textvariable=self.status, wraplength=520).grid(
            row=5, column=0, columnspan=3, sticky="w"
        )

        self.open_btn = ttk.Button(frm, text="Open folder", command=self.open_folder)
        self.open_btn.grid(row=6, column=0, columnspan=3, sticky="e", pady=(8, 0))

        self.root.after(100, self.poll)

    # ---- UI actions -------------------------------------------------------
    def browse(self):
        chosen = filedialog.askdirectory(initialdir=self.folder.get() or str(desktop_dir()))
        if chosen:
            self.folder.set(str(Path(chosen)))

    def open_folder(self):
        path = Path(self.folder.get())
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)

    def start(self):
        if self.busy:
            return
        url = self.url.get().strip()
        if not url:
            self.status.set("Please paste a YouTube URL first.")
            return
        out = Path(self.folder.get().strip() or desktop_dir() / FOLDER_NAME)
        try:
            out.mkdir(parents=True, exist_ok=True)
        except OSError as err:
            self.status.set(f"Cannot use that folder: {err}")
            return

        self.busy = True
        self.go.state(["disabled"])
        self.bar["value"] = 0
        self.status.set("Starting...")
        threading.Thread(
            target=self.worker, args=(url, out, self.quality.get()), daemon=True
        ).start()

    # ---- background download ---------------------------------------------
    def worker(self, url: str, out: Path, quality: str):
        def hook(d):
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                if total:
                    self.events.put(("progress", d["downloaded_bytes"] * 100 / total))
            elif d["status"] == "finished":
                self.events.put(("status", "Converting to MP3..."))

        options = {
            "format": "bestaudio/best",
            "outtmpl": str(out / "%(title)s.%(ext)s"),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "logger": QuietLogger(),
            "progress_hooks": [hook],
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": quality,
                }
            ],
        }
        ffmpeg_dir = find_ffmpeg_dir()
        if ffmpeg_dir:
            options["ffmpeg_location"] = ffmpeg_dir

        try:
            self.events.put(("status", "Downloading..."))
            with YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=True)
            title = info.get("title", "audio") if info else "audio"
            self.events.put(("done", f"Done: {title}.mp3\nSaved in {out}"))
        except Exception as err:  # show a short, readable message
            text = str(err).replace("ERROR: ", "").strip().splitlines()[-1]
            self.events.put(("error", text))

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "progress":
                    self.bar["value"] = value
                    self.status.set(f"Downloading... {value:.0f}%")
                elif kind == "status":
                    self.status.set(value)
                elif kind in ("done", "error"):
                    self.status.set(value if kind == "done" else f"Failed: {value}")
                    self.bar["value"] = 100 if kind == "done" else 0
                    self.busy = False
                    self.go.state(["!disabled"])
                    if kind == "done":
                        self.url.set("")
        except queue.Empty:
            pass
        self.root.after(100, self.poll)


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
