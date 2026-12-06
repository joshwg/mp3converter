# MP3 Converter

Converts music and video files to MP3, especially **WAV** and **MP4**, and also M4A, MOV, MKV,
WebM, AVI, FLAC, OGG, Opus, AAC, WMA, AIFF, AC3, AMR, 3GP, CAF and MKA.

- You can drag and drop files or folders onto the window, or pass them on the command line.
- When you give it a folder, it converts the files directly in that folder. Sub-folders are not
  searched.
- Each output file keeps its input's name with a `.mp3` ending: `Blue Morning.wav` becomes
  `Blue Morning.mp3`.
- Output goes to the folder you choose, which defaults to **`~/mp3music`**. If that folder doesn't
  exist, you are asked before it is created.
- Video is dropped, and the first audio track is encoded with LAME (192 kbps by default). Title and
  artist tags are carried over.
- Existing MP3s in the output folder are skipped unless you choose to overwrite them.
- If a file is damaged or can't be read, it is reported and the rest carry on. Each MP3 is written
  under a temporary name and renamed when finished, so a failed conversion never leaves a
  half-written MP3.

It is a single Python script (`mp3convert.py`). The window uses Qt (PySide6), and the conversion
is done by ffmpeg.

## Install

There is nothing to compile. The only setup is a Python virtual environment with two packages.

### Requirements

- Python 3.10 or newer (developed on 3.12)
- WSL Ubuntu on Windows 11 (the window shows on the Windows desktop through WSLg), or any Linux
  desktop
- **ffmpeg is not required as a separate install.** The `imageio-ffmpeg` package includes its own
  copy. If an `ffmpeg` is already on your `PATH` (for example from `sudo apt install ffmpeg`), that
  one is used instead.

### Setup

`run.sh` sets everything up automatically the first time it runs: it creates `venv/` and installs
`requirements.txt`. To do it by hand:

```bash
cd ~/projects/mp3converter
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

`requirements.txt` lists:

| Package          | Used for                                  |
|------------------|-------------------------------------------|
| `PySide6`        | The drag-and-drop window (Qt 6)           |
| `imageio-ffmpeg` | A bundled ffmpeg binary for the conversion |

If the window fails to start with a Qt "xcb" plugin error, install the missing system library
with `sudo apt install libxcb-cursor0`. Stock WSLg Ubuntu doesn't need it.

### Project files

| File                      | Purpose                                                        |
|---------------------------|----------------------------------------------------------------|
| `mp3convert.py`           | The program (window and command line)                          |
| `run.sh`                  | Linux/WSL launcher: creates the venv if needed, then runs it    |
| `run.bat`                 | Windows launcher: runs the program inside WSL                   |
| `requirements.txt`        | Python dependencies                                             |
| `docs/make_screenshots.py`| Regenerates the images in `docs/images/`                        |

## Running it

### From Windows: `run.bat`

- **Double-click `run.bat`** to open the converter window.
- **Drop files or folders onto `run.bat`** in Explorer to open the window with them already in
  the list.

`run.bat` is at `\\wsl.localhost\Ubuntu\home\josh\projects\mp3converter\run.bat`. You can copy it,
or put a shortcut to it, anywhere such as the Desktop, because it refers to the project by its full
Linux path. If the project moves, update `APPDIR` at the top of the file. A console window stays
open behind the converter while it runs. If the program exits with an error, the console stays
open so you can read the message.

> **Why drop onto `run.bat` and not onto the window?** The window runs inside WSL, and WSLg doesn't
> pass drag-and-drop from Windows Explorer to Linux apps. Dropping onto `run.bat` gets the paths
> in, and so do the **Add Files…** and **Add Folder…** buttons (Windows drives are under
> `/mnt/c`, `/mnt/d`, …). Dragging from a Linux file manager onto the window works normally.

### From WSL/Linux: `run.sh`

```bash
./run.sh          # open the window
```

### The window

When it opens, the list is empty and accepts dropped files and folders:

![Empty converter window](docs/images/empty.png)

1. **Add input.** Drop files or folders on the list, or use **Add Files…** or **Add Folder…**. A
   folder adds every convertible file directly inside it. Unsupported files (such as `.txt`) and
   sub-folders are left out, and a file that is already in the list isn't added twice. Use
   **Remove Selected** or **Clear** to change the list.

   ![Window with files added](docs/images/files-added.png)

2. **Choose the output folder.** Type a path or use **Browse…**. It starts as `~/mp3music`.
3. **Pick a bitrate** (128k–320k) and tick **Overwrite existing MP3s** if you want to replace MP3s
   that are already in the output folder.
4. Press **Convert**. If the output folder doesn't exist, you are asked whether to create it, and
   answering *No* cancels. The progress bar and log update as each file finishes. **Convert**
   becomes **Stop** while it runs, and **Stop** halts after the file in progress.

   ![Window after converting](docs/images/converted.png)

   Each log line reports *converted*, *skipped* (an MP3 of that name already exists and overwrite
   is off) or *failed* with ffmpeg's error, and a summary line comes last.

### Command line

If you give it any files or folders as arguments, it converts them in the terminal without opening
a window:

```bash
./run.sh song.wav "Concert Clip.mp4"        # convert files into ~/mp3music
./run.sh ~/Music/rips                        # every convertible file in that folder (not sub-folders)
./run.sh ~/Music/rips -o ~/Music/mp3 -b 320k # choose the output folder and bitrate
./run.sh 'D:\Recordings' -o 'D:\MP3'         # Windows paths are converted automatically
./run.sh ~/Music/rips --gui                  # open the window with these already in the list
```

| Option             | Meaning                                                                   |
|--------------------|---------------------------------------------------------------------------|
| `-o`, `--outdir`   | Output folder (default `~/mp3music`)                                       |
| `-b`, `--bitrate`  | MP3 bitrate: `128k`, `192k` (default), `256k`, `320k`, …                   |
| `--overwrite`      | Replace MP3s that already exist in the output folder                       |
| `-y`, `--yes`      | Create the output folder without asking if it doesn't exist                |
| `--gui`            | Open the window with the given inputs already in the list                   |

Sample output:

```
Converting 3 file(s) to /home/josh/mp3music
[1/3] failed    broken.wav  (Error opening input files: Invalid data found when processing input)
[2/3] converted clip.mp4
[3/3] converted tone.wav
```

If the output folder is missing, the command line asks `Create it? [y/N]`. When it isn't run from a
terminal (for example in a script), it exits with an error unless you pass `--yes`. The exit code
is `0` when nothing failed, and `1` if any file failed, nothing was found to convert, or the output
folder wasn't created.

## Regenerating the screenshots

The images above are rendered from the real window using throwaway sample files. Nothing is written
to your real `~/mp3music`. To refresh them after changing the window:

```bash
QT_QPA_PLATFORM=offscreen venv/bin/python docs/make_screenshots.py
```
