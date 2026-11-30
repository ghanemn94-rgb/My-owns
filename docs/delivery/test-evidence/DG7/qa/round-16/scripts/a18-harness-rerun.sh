#!/usr/bin/env bash
# qa-verifier DG7 round 16: re-run ONLY the A18 harness (tests/qa/integration/a18-transfer-drill.test.ts) on the SAME
# archive that a18-driver.sh built and verified and on which the T-B11 transfer drill PASSED (log
# 77-a18-driver-first-attempt-killed.log). The first harness attempt was killed when the background lane hit its
# 2-hour limit. The archive's sha256 is re-checked against a18/archive.sha256 first. Run under with-pg.sh.
set -u
REPO="$TMPDIR/rv"; B="$TMPDIR/qa-a18"; E=/home/user/My-owns/docs/delivery/test-evidence/DG7/qa/round-16/a18
cd "$REPO" || exit 2
A=$(ls "$B"/arch/*.tar.gz | head -1); S=$(sha256sum "$A" | cut -c1-64)
echo "archive $(basename "$A") sha256 $S; recorded: $(cut -c1-64 "$E/archive.sha256")"
[ "$S" = "$(cut -c1-64 "$E/archive.sha256")" ] || { echo "BLOCKED: archive hash differs"; exit 2; }
mkdir -p "$E/harness"
t0=$(date +%s)
QA_A18_ARCHIVE="$A" QA_A18_ARCHIVE_SHA256="$S" QA_A18_STORE="$TMPDIR/pnpm-store" QA_A18_OUT="$E/harness" \
  npx vitest run --project integration tests/qa/integration/a18-transfer-drill.test.ts
rc=$?
echo "A18 harness exit $rc in $(( $(date +%s) - t0 )) s"
rm -rf "$B"; echo "removed $B"
exit $rc
