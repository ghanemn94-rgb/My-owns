#!/usr/bin/env bash
# qa-verifier DG7 round 5: T-A11 (the real built SPA, runtime tree and configuration scan) needs an assembled runtime
# tree. rv2 (built, e2e finished) is the DISPOSABLE workspace that assemble-runtime.sh prunes in place; the tree goes
# to $TMPDIR/qa-runtime; then scan-assets.test.mjs runs in rv with MTH_RELEASE_RUNTIME_DIR set. Both removed afterwards.
set -u
. "$(dirname "$0")/env.sh"
R="$TMPDIR/qa-runtime"; rm -rf "$R"
echo "## assemble-runtime.sh (rv2 -> $R)"
bash "$TMPDIR/rv2/deploy/scripts/assemble-runtime.sh" --store-dir "$TMPDIR/store/v10" "$TMPDIR/rv2" "$R" 2>&1 | tail -8
a=${PIPESTATUS[0]}; echo "assemble exit=$a; tree $(du -sh "$R" 2>/dev/null | cut -f1)"
[ "$a" = 0 ] || exit 1
echo "## scan-assets.test.mjs with MTH_RELEASE_RUNTIME_DIR"
cd "$C" && MTH_RELEASE_RUNTIME_DIR="$R" node --test tools/release/tests/scan-assets.test.mjs 2>&1 | grep -E "^✔|^✖|^﹣|^ℹ (tests|pass|fail|skipped)|BLOCKED"
b=${PIPESTATUS[0]}; echo "scan-assets exit=$b"
rm -rf "$R"; echo "runtime tree removed"
exit $b
