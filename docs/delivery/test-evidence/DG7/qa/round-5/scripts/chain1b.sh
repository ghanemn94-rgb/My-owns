#!/usr/bin/env bash
# qa-verifier DG7 round 5, chain 1b (rv): what chain1.sh did not reach before its background task's 2 h limit:
# the release-tool and licence tests file by file (72, one log, each file's exit), then seqF (58b A26 regression, A18).
set -u
. "$(dirname "$0")/env.sh"
cd "$C" || exit 2
L="$E/72-release-tool-tests-per-file.log"; : > "$L"; fails=0
for f in tools/release/tests/*.test.mjs licenses/tests/*.test.mjs; do
  s=$(date +%s); echo "### $f start $(date -u +%FT%TZ) load=$(cut -d' ' -f1-3 /proc/loadavg)" >> "$L"
  MTH_PNPM_STORE="$TMPDIR/store" node --test "$f" >> "$L" 2>&1; rc=$?
  echo "### $f exit=$rc seconds=$(( $(date +%s) - s ))" >> "$L"; [ "$rc" = 0 ] || fails=$((fails + 1))
done
echo "### files failed: $fails" >> "$L"; echo "$fails" > "$E/72-release-tool-tests-per-file.rc"
bash $S/seqF.sh
echo "chain1b done $(date -u +%FT%TZ)"
