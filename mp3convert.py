#!/usr/bin/env python3
"""Convert audio/video files (WAV, MP4, M4A, FLAC, ...) to MP3.

GUI (default when no inputs are given): drag and drop files or folders onto the
window, or use the Add buttons, pick an output folder, press Convert.

CLI: mp3convert.py INPUT [INPUT ...] [-o OUTDIR] [-b BITRATE] [--overwrite] [-y]

Each INPUT is a file or a directory; a directory converts the supported files
directly inside it (sub-directories are not searched). Output files keep the
input's name with a .mp3 extension. The default output folder is ~/mp3music;
if the output folder doesn't exist you are asked before it is created.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTS = {
    ".wav", ".wave", ".mp4", ".m4a", ".m4v", ".mov", ".mkv", ".webm", ".avi",
    ".flac", ".ogg", ".oga", ".opus", ".aac", ".wma", ".aif", ".aiff", ".aifc",
    ".ac3", ".amr", ".3gp", ".caf", ".mka",
}
DEFAULT_OUTDIR = Path.home() / "mp3music"
DEFAULT_BITRATE = "192k"
BITRATES = ["128k", "160k", "192k", "256k", "320k"]


# --------------------------------------------------------------------------- core

def find_ffmpeg() -> str:
    """Return a path to ffmpeg: the system one if on PATH, else the bundled imageio-ffmpeg binary."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            "ffmpeg not found. Install it (sudo apt install ffmpeg) or "
            "pip install imageio-ffmpeg."
        ) from exc


def is_supported(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in SUPPORTED_EXTS


def collect_inputs(paths: list[Path]) -> tuple[list[Path], list[str]]:
    """Expand files/directories (non-recursive) into a de-duplicated list of convertible files.

    Returns (files, warnings).
    """
    files: list[Path] = []
    warnings: list[str] = []
    seen: set[Path] = set()

    def add(p: Path) -> None:
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            files.append(p)

    for p in paths:
        if p.is_dir():
            found = sorted((c for c in p.iterdir() if is_supported(c)), key=lambda c: c.name.lower())
            if not found:
                warnings.append(f"No convertible files in folder: {p}")
            for c in found:
                add(c)
        elif p.is_file():
            if p.suffix.lower() == ".mp3":
                warnings.append(f"Already MP3, skipped: {p}")
            elif is_supported(p):
                add(p)
            else:
                warnings.append(f"Unsupported file type, skipped: {p}")
        else:
            warnings.append(f"Not found: {p}")
    return files, warnings


@dataclass
class Result:
    src: Path
    dst: Path
    status: str  # "converted" | "skipped" | "failed"
    message: str = ""


def output_path(src: Path, outdir: Path) -> Path:
    return outdir / (src.stem + ".mp3")


def convert_file(src: Path, outdir: Path, bitrate: str = DEFAULT_BITRATE,
                 overwrite: bool = False, ffmpeg: str | None = None) -> Result:
    """Convert one file to <outdir>/<stem>.mp3. Writes to a temp name first so a failed
    or interrupted conversion never leaves a truncated .mp3 behind."""
    dst = output_path(src, outdir)
    if dst.exists() and not overwrite:
        return Result(src, dst, "skipped", "output already exists")

    ffmpeg = ffmpeg or find_ffmpeg()
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-i", str(src),
        "-vn",                      # drop video streams (MP4 etc.)
        "-map", "0:a:0",            # first audio stream
        "-map_metadata", "0",       # keep title/artist tags
        "-c:a", "libmp3lame", "-b:a", bitrate,
        "-id3v2_version", "3",
        "-f", "mp3", str(tmp),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              **_no_console_window())
    except OSError as exc:
        return Result(src, dst, "failed", str(exc))
    if proc.returncode != 0:
        tmp.unlink(missing_ok=True)
        err = (proc.stderr or "").strip().splitlines()
        return Result(src, dst, "failed", err[-1] if err else f"ffmpeg exit {proc.returncode}")
    os.replace(tmp, dst)
    return Result(src, dst, "converted")


def _no_console_window() -> dict:
    """On Windows, keep ffmpeg from flashing a console window when run from the GUI."""
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}  # type: ignore[attr-defined]
    return {}


# ---------------------------------------------------------------------------- CLI

def run_cli(args: argparse.Namespace) -> int:
    outdir = Path(args.outdir).expanduser()
    files, warnings = collect_inputs([Path(p).expanduser() for p in args.inputs])
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    if not files:
        print("Nothing to convert.", file=sys.stderr)
        return 1
    if outdir.exists() and not outdir.is_dir():
        print(f"Output path is not a folder: {outdir}", file=sys.stderr)
        return 1
    if not outdir.exists():
        if not args.yes:
            if not sys.stdin.isatty():
                print(f"Output folder {outdir} does not exist; create it or pass --yes.",
                      file=sys.stderr)
                return 1
            reply = input(f"Output folder {outdir} does not exist. Create it? [y/N] ")
            if reply.strip().lower() not in ("y", "yes"):
                print("Cancelled.", file=sys.stderr)
                return 1
        try:
            outdir.mkdir(parents=True)
        except OSError as exc:
            print(f"Cannot create output folder: {exc}", file=sys.stderr)
            return 1
    ffmpeg = find_ffmpeg()
    print(f"Converting {len(files)} file(s) to {outdir}")
    failed = 0
    for i, src in enumerate(files, 1):
        r = convert_file(src, outdir, args.bitrate, args.overwrite, ffmpeg)
        line = f"[{i}/{len(files)}] {r.status:9} {src.name}"
        if r.message:
            line += f"  ({r.message})"
        print(line)
        failed += r.status == "failed"
    return 1 if failed else 0


# ---------------------------------------------------------------------------- GUI

def run_gui(initial: list[str], outdir: str, bitrate: str, overwrite: bool) -> int:
    from PySide6.QtCore import Qt, QThread, Signal
    from PySide6.QtWidgets import (
        QAbstractItemView, QApplication, QCheckBox, QComboBox, QFileDialog, QHBoxLayout,
        QLabel, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit, QProgressBar,
        QPushButton, QVBoxLayout, QWidget,
    )

    class Worker(QThread):
        progress = Signal(int, object)  # index, Result
        finished_all = Signal()

        def __init__(self, files, outdir, bitrate, overwrite):
            super().__init__()
            self.files, self.outdir, self.bitrate, self.overwrite = files, outdir, bitrate, overwrite
            self._stop = False

        def stop(self):
            self._stop = True

        def run(self):
            try:
                ffmpeg = find_ffmpeg()
            except RuntimeError as exc:
                self.progress.emit(0, Result(Path(), Path(), "failed", str(exc)))
                self.finished_all.emit()
                return
            for i, src in enumerate(self.files):
                if self._stop:
                    break
                self.progress.emit(i + 1, convert_file(src, self.outdir, self.bitrate,
                                                       self.overwrite, ffmpeg))
            self.finished_all.emit()

    class DropList(QListWidget):
        """File list that accepts dropped files and folders."""
        dropped = Signal(list)

        def __init__(self):
            super().__init__()
            self.setAcceptDrops(True)
            self.setSelectionMode(QAbstractItemView.ExtendedSelection)

        def dragEnterEvent(self, e):
            e.acceptProposedAction() if e.mimeData().hasUrls() else e.ignore()

        def dragMoveEvent(self, e):
            e.acceptProposedAction() if e.mimeData().hasUrls() else e.ignore()

        def dropEvent(self, e):
            paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
            if paths:
                self.dropped.emit(paths)
                e.acceptProposedAction()

        def paintEvent(self, e):
            super().paintEvent(e)
            if self.count() == 0:
                from PySide6.QtGui import QPainter
                p = QPainter(self.viewport())
                p.setPen(self.palette().placeholderText().color())
                p.drawText(self.viewport().rect(), Qt.AlignCenter,
                           "Drop audio/video files or folders here\n"
                           "(WAV, MP4, M4A, FLAC, OGG, ...)")

    class Window(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("MP3 Converter")
            self.resize(720, 560)
            self.setAcceptDrops(True)
            self.files: list[Path] = []
            self.worker: Worker | None = None

            self.list = DropList()
            self.list.dropped.connect(self.add_paths)

            add_files = QPushButton("Add Files…")
            add_files.clicked.connect(self.pick_files)
            add_dir = QPushButton("Add Folder…")
            add_dir.clicked.connect(self.pick_folder)
            remove = QPushButton("Remove Selected")
            remove.clicked.connect(self.remove_selected)
            clear = QPushButton("Clear")
            clear.clicked.connect(self.clear)
            row1 = QHBoxLayout()
            for b in (add_files, add_dir, remove, clear):
                row1.addWidget(b)
            row1.addStretch()

            self.outdir = QLineEdit(outdir)
            browse = QPushButton("Browse…")
            browse.clicked.connect(self.pick_outdir)
            row2 = QHBoxLayout()
            row2.addWidget(QLabel("Output folder:"))
            row2.addWidget(self.outdir, 1)
            row2.addWidget(browse)

            self.bitrate = QComboBox()
            self.bitrate.addItems(BITRATES)
            self.bitrate.setCurrentText(bitrate if bitrate in BITRATES else DEFAULT_BITRATE)
            self.overwrite = QCheckBox("Overwrite existing MP3s")
            self.overwrite.setChecked(overwrite)
            self.convert_btn = QPushButton("Convert")
            self.convert_btn.setDefault(True)
            self.convert_btn.clicked.connect(self.start_or_stop)
            row3 = QHBoxLayout()
            row3.addWidget(QLabel("Bitrate:"))
            row3.addWidget(self.bitrate)
            row3.addWidget(self.overwrite)
            row3.addStretch()
            row3.addWidget(self.convert_btn)

            self.progress = QProgressBar()
            self.log = QPlainTextEdit()
            self.log.setReadOnly(True)
            self.log.setMaximumBlockCount(5000)
            from PySide6.QtGui import QFontDatabase
            self.log.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))

            lay = QVBoxLayout(self)
            lay.addLayout(row1)
            lay.addWidget(self.list, 3)
            lay.addLayout(row2)
            lay.addLayout(row3)
            lay.addWidget(self.progress)
            lay.addWidget(self.log, 2)

            if initial:
                self.add_paths(initial)

        # Drops anywhere on the window, not just the list.
        def dragEnterEvent(self, e):
            e.acceptProposedAction() if e.mimeData().hasUrls() else e.ignore()

        def dropEvent(self, e):
            self.list.dropEvent(e)

        def add_paths(self, paths):
            new, warnings = collect_inputs([Path(p) for p in paths])
            for w in warnings:
                self.log.appendPlainText(w)
            have = {f.resolve() for f in self.files}
            for f in new:
                if f.resolve() not in have:
                    self.files.append(f)
                    self.list.addItem(str(f))
            self.list.viewport().update()

        def pick_files(self):
            exts = " ".join(f"*{e}" for e in sorted(SUPPORTED_EXTS))
            paths, _ = QFileDialog.getOpenFileNames(
                self, "Choose files", "", f"Audio/Video ({exts});;All files (*)")
            if paths:
                self.add_paths(paths)

        def pick_folder(self):
            d = QFileDialog.getExistingDirectory(self, "Choose a folder to convert")
            if d:
                self.add_paths([d])

        def pick_outdir(self):
            d = QFileDialog.getExistingDirectory(self, "Choose output folder",
                                                 self.outdir.text() or str(DEFAULT_OUTDIR))
            if d:
                self.outdir.setText(d)

        def remove_selected(self):
            for item in self.list.selectedItems():
                row = self.list.row(item)
                self.list.takeItem(row)
                del self.files[row]

        def clear(self):
            self.list.clear()
            self.files.clear()

        def set_busy(self, busy):
            self.convert_btn.setText("Stop" if busy else "Convert")
            for w in (self.list, self.outdir, self.bitrate, self.overwrite):
                w.setEnabled(not busy)

        def start_or_stop(self):
            if self.worker and self.worker.isRunning():
                self.worker.stop()
                self.log.appendPlainText("Stopping after the current file…")
                return
            if not self.files:
                QMessageBox.information(self, "MP3 Converter", "Add some files or a folder first.")
                return
            text = self.outdir.text().strip()
            if not text:
                QMessageBox.warning(self, "MP3 Converter", "Choose an output folder.")
                return
            out = Path(text).expanduser()
            if out.exists() and not out.is_dir():
                QMessageBox.warning(self, "MP3 Converter", f"Output path is not a folder:\n{out}")
                return
            if not out.exists():
                answer = QMessageBox.question(
                    self, "MP3 Converter",
                    f"The output folder does not exist:\n{out}\n\nCreate it?",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
                if answer != QMessageBox.Yes:
                    return
                try:
                    out.mkdir(parents=True)
                except OSError as exc:
                    QMessageBox.critical(self, "MP3 Converter", f"Cannot create output folder:\n{exc}")
                    return
            self.counts = {"converted": 0, "skipped": 0, "failed": 0}
            self.progress.setRange(0, len(self.files))
            self.progress.setValue(0)
            self.log.appendPlainText(f"Converting {len(self.files)} file(s) to {text}")
            self.worker = Worker(list(self.files), out, self.bitrate.currentText(),
                                 self.overwrite.isChecked())
            self.worker.progress.connect(self.on_progress)
            self.worker.finished_all.connect(self.on_done)
            self.set_busy(True)
            self.worker.start()

        def on_progress(self, i, r: Result):
            self.progress.setValue(i)
            self.counts[r.status] += 1
            line = f"{r.status:9} {r.src.name}"
            if r.message:
                line += f"  ({r.message})"
            self.log.appendPlainText(line)

        def on_done(self):
            self.set_busy(False)
            c = self.counts
            self.log.appendPlainText(
                f"Done: {c['converted']} converted, {c['skipped']} skipped, {c['failed']} failed.\n")

        def closeEvent(self, e):
            if self.worker and self.worker.isRunning():
                self.worker.stop()
                self.worker.wait()
            e.accept()

    app = QApplication.instance() or QApplication(sys.argv[:1])
    win = Window()
    win.show()
    return app.exec()


# --------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Convert WAV, MP4 and other audio/video files to MP3. "
                    "With no inputs (or --gui) a drag-and-drop window opens.")
    ap.add_argument("inputs", nargs="*", help="files and/or folders (folders are not searched recursively)")
    ap.add_argument("-o", "--outdir", default=str(DEFAULT_OUTDIR),
                    help=f"output folder (default: {DEFAULT_OUTDIR})")
    ap.add_argument("-b", "--bitrate", default=DEFAULT_BITRATE,
                    help=f"MP3 bitrate, e.g. 128k, 192k, 320k (default: {DEFAULT_BITRATE})")
    ap.add_argument("--overwrite", action="store_true", help="replace existing MP3s in the output folder")
    ap.add_argument("-y", "--yes", action="store_true",
                    help="create the output folder without asking if it doesn't exist")
    ap.add_argument("--gui", action="store_true", help="open the window, pre-loaded with any inputs given")
    args = ap.parse_args(argv)

    if args.gui or not args.inputs:
        return run_gui(args.inputs, args.outdir, args.bitrate, args.overwrite)
    return run_cli(args)


if __name__ == "__main__":
    sys.exit(main())
