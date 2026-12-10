"""Verify that every advertised input format in samples/ converts cleanly to MP3."""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import mp3convert  # noqa: E402

SAMPLES_DIR = ROOT / "samples"

EXPECTED_FORMATS = {
    ".wav",
    ".mp4",
    ".m4a",
    ".mov",
    ".mkv",
    ".webm",
    ".avi",
    ".flac",
    ".ogg",
    ".opus",
    ".aac",
    ".wma",
    ".aiff",
    ".ac3",
    ".amr",
    ".3gp",
    ".caf",
    ".mka",
}

DURATION_RE = re.compile(r"Duration:\s+(\d+):(\d+):(\d+(?:\.\d+)?)")


def verify_mp3(mp3_path: Path, ffmpeg: str) -> None:
    """Assert that mp3_path is a valid, audio-only, non-zero-duration MP3 file."""
    if not mp3_path.is_file():
        raise AssertionError(f"Output MP3 missing: {mp3_path}")
    if mp3_path.stat().st_size == 0:
        raise AssertionError(f"Output MP3 is empty: {mp3_path}")

    # Probe container/stream metadata via ffmpeg (always available even without ffprobe).
    probe = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(mp3_path)],
        capture_output=True,
        text=True,
    )
    info = probe.stderr or ""
    if "Audio: mp3" not in info:
        raise AssertionError(f"Output is not an MP3 audio stream ({mp3_path.name}):\n{info}")
    if re.search(r"Stream #\d+:\d+.*Video:", info):
        raise AssertionError(f"Output unexpectedly contains a video stream ({mp3_path.name}):\n{info}")

    m = DURATION_RE.search(info)
    if not m:
        raise AssertionError(f"Could not read duration for {mp3_path.name}:\n{info}")
    seconds = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    if seconds < 1.0:
        raise AssertionError(f"Output MP3 duration too short ({mp3_path.name}): {seconds:.2f}s")

    # Decode the full MP3 stream to verify there are no corrupted frames.
    decode = subprocess.run(
        [ffmpeg, "-hide_banner", "-v", "error", "-i", str(mp3_path), "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    if decode.returncode != 0 or (decode.stderr or "").strip():
        raise AssertionError(
            f"ffmpeg failed decoding {mp3_path.name} (exit {decode.returncode}): {decode.stderr}"
        )


class TestSampleConversions(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ffmpeg = mp3convert.find_ffmpeg()
        cls.sample_files = sorted(
            (p for p in SAMPLES_DIR.iterdir() if mp3convert.is_supported(p)),
            key=lambda p: p.name.lower(),
        )

    def test_all_expected_formats_present(self) -> None:
        present = {p.suffix.lower() for p in self.sample_files}
        missing = EXPECTED_FORMATS - present
        self.assertEqual(missing, set(), f"Missing sample files for formats: {sorted(missing)}")

    def test_convert_each_sample_format(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mp3conv_test_") as tmp:
            outdir = Path(tmp)
            for src in self.sample_files:
                with self.subTest(format=src.suffix.lower(), file=src.name):
                    res = mp3convert.convert_file(src, outdir, ffmpeg=self.ffmpeg)
                    self.assertEqual(
                        res.status,
                        "converted",
                        f"Failed to convert {src.name}: {res.message}",
                    )
                    self.assertEqual(res.dst, outdir / f"{src.stem}.mp3")
                    self.assertFalse(
                        res.dst.with_name(res.dst.name + ".part").exists(),
                        f"Temp .part file left behind for {src.name}",
                    )
                    verify_mp3(res.dst, self.ffmpeg)

    def test_cli_converts_samples_directory(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mp3conv_cli_") as tmp:
            outdir = Path(tmp) / "out"
            rc = mp3convert.main([str(SAMPLES_DIR), "-o", str(outdir), "-y"])
            self.assertEqual(rc, 0, "CLI returned non-zero exit code for samples/")
            expected_mp3s = {f"{p.stem}.mp3" for p in self.sample_files}
            actual_mp3s = {p.name for p in outdir.glob("*.mp3")}
            self.assertEqual(actual_mp3s, expected_mp3s)


if __name__ == "__main__":
    unittest.main(verbosity=2)
