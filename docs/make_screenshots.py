#!/usr/bin/env python3
"""Regenerate the README screenshots in docs/images/.

Renders the real converter window offscreen against throwaway sample files
(nothing is written to your real ~/mp3music). Run from the project root:

    QT_QPA_PLATFORM=offscreen venv/bin/python docs/make_screenshots.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "docs" / "images"

# Fake home so "~/mp3music" in the window points at a temp folder.
home = Path(tempfile.mkdtemp(prefix="mp3shots-"))
os.environ["HOME"] = str(home)
sys.path.insert(0, str(ROOT))
import mp3convert as m  # noqa: E402  (after HOME is set: DEFAULT_OUTDIR reads it)

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


def make_samples() -> None:
    ff = m.find_ffmpeg()
    music = home / "Music"
    (music / "Old Albums").mkdir(parents=True)  # sub-folder: ignored by design

    def gen(name, *args):
        subprocess.run([ff, "-loglevel", "error", "-y", *args, str(music / name)], check=True)

    gen("Blue Morning.wav", "-f", "lavfi", "-i", "sine=f=440:d=3")
    gen("Evening Walk.wav", "-f", "lavfi", "-i", "sine=f=330:d=3")
    gen("Concert Clip.mp4", "-f", "lavfi", "-i", "testsrc=d=3:s=320x240",
        "-f", "lavfi", "-i", "sine=f=550:d=3", "-shortest", "-c:v", "libx264", "-c:a", "aac")
    gen("Field Recording.flac", "-f", "lavfi", "-i", "anoisesrc=d=3:a=0.1")
    gen("Interview.m4a", "-f", "lavfi", "-i", "sine=f=220:d=3", "-c:a", "aac")
    (music / "liner notes.txt").write_text("not audio\n")
    # One file already converted, to show the "skipped" case in the log.
    out = home / "mp3music"
    out.mkdir()
    (out / "Interview.mp3").write_bytes(b"")


def main() -> int:
    make_samples()
    os.chdir(home)  # relative paths -> short, readable entries in the file list
    IMAGES.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")

    def shot(win, name):
        win.grab().save(str(IMAGES / name))
        print("wrote", IMAGES / name)

    def drive():
        win = next(w for w in app.topLevelWidgets() if w.windowTitle() == "MP3 Converter")
        win.resize(760, 560)
        shot(win, "empty.png")
        win.add_paths(["Music"])
        shot(win, "files-added.png")
        win.start_or_stop()

        def wait():
            if win.worker.isRunning():
                QTimer.singleShot(100, wait)
                return
            shot(win, "converted.png")
            app.quit()
        QTimer.singleShot(100, wait)

    QTimer.singleShot(200, drive)
    try:
        m.run_gui([], "~/mp3music", m.DEFAULT_BITRATE, False)
    finally:
        shutil.rmtree(home, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
