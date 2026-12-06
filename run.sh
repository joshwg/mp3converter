#!/usr/bin/env bash
# Launch MP3 Converter. No args = drag-and-drop window; otherwise CLI (see --help).
# Windows paths (C:\..., \\server\...) - e.g. files dropped onto run.bat - are
# converted to WSL paths first.
set -e
cd "$(dirname "$0")"
if [ ! -x venv/bin/python ]; then
  python3 -m venv venv
  venv/bin/pip install -q -r requirements.txt
fi
args=()
for a in "$@"; do
  if command -v wslpath >/dev/null && [[ $a =~ ^[A-Za-z]:[\\/] || $a == '\\'* ]]; then
    a=$(wslpath -u "$a")
  fi
  args+=("$a")
done
exec venv/bin/python mp3convert.py "${args[@]}"
