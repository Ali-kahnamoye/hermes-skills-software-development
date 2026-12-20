#!/usr/bin/env bash
# Install the GitHub CLI on Windows WITHOUT winget.
# winget's MSI path dies with exit 1622 (installer log failure) on this box; the release zip always works.
# Usage: bash gh-install-windows.sh [version]        default: 2.106.1
set -euo pipefail

VER="${1:-2.106.1}"
DEST="${LOCALAPPDATA:-$HOME/AppData/Local}/Programs/gh"
ZIP="gh_${VER}_windows_amd64.zip"
URL="https://github.com/cli/cli/releases/download/v${VER}/${ZIP}"

if command -v gh >/dev/null 2>&1; then
  echo "gh already on PATH: $(gh --version | head -1)"
  exit 0
fi

mkdir -p "$DEST"
cd "$DEST"

# Release assets crawl at ~35 KB/s from Iran and time out; the mirror is ~20x faster.
if curl -fsSL -m 180 -o "$ZIP" "https://gh-proxy.com/$URL"; then
  echo "downloaded via gh-proxy.com"
else
  echo "mirror failed; downloading from github.com directly (slow)"
  curl -fsSL -m 900 -o "$ZIP" "$URL"
fi

unzip -oq "$ZIP"        # MSYS tar cannot read .zip archives
export PATH="$PATH:$DEST/bin"
rm -f "$ZIP"
gh --version

# Persist on the USER PATH. Never use setx (truncates at 1024 chars).
# Single-quoted so the backtick-bearing %USERPROFILE% is not expanded by bash or PowerShell.
powershell.exe -NoProfile -Command '$p=[Environment]::GetEnvironmentVariable("Path","User"); if($p -notlike "*Programs\gh\bin*"){[Environment]::SetEnvironmentVariable("Path",$p+";"+$env:LOCALAPPDATA+"\Programs\gh\bin","User"); "PATH updated (new shells only)"} else {"PATH already had gh"}'
