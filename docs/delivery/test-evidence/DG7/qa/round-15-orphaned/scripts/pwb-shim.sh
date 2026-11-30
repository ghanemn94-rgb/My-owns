#!/usr/bin/env bash
# qa-verifier DG7 round 15: $TMPDIR/pwb = symbolic links that present the INSTALLED chromium-1243 executables under the
# chromium-1194 paths the candidate's @playwright/test 1.56.1 looks for. No browser is downloaded or installed.
set -u
P="$TMPDIR/pwb"; rm -rf "$P"
mkdir -p "$P/chromium_headless_shell-1194/chrome-linux" "$P/chromium-1194/chrome-linux"
ln -s /opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell "$P/chromium_headless_shell-1194/chrome-linux/headless_shell"
ln -s /opt/pw-browsers/chromium-1243/chrome-linux64/chrome "$P/chromium-1194/chrome-linux/chrome"
for d in chromium_headless_shell-1194 chromium-1194; do touch "$P/$d/INSTALLATION_COMPLETE" "$P/$d/DEPENDENCIES_VALIDATED"; done
ln -s /opt/pw-browsers/ffmpeg-1011 "$P/ffmpeg-1011"
find "$P" -maxdepth 3 -printf '%p -> %l\n'
