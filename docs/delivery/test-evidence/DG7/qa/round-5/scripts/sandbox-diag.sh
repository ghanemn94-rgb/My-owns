#!/usr/bin/env bash
# qa-verifier DG7 round 5: diagnostic for 71-sandbox-tests (5/6 failed with "bwrap: Creating new namespace failed:
# Operation not permitted"). tools/gates/sandbox-run.sh resets PATH, so the bwrap wrapper is not used. In the
# DISPOSABLE clone only, its bwrap line gets "--unshare-user --uid 0 --gid 0"; the suite is re-run; the file is then
# restored with git checkout and the restore is verified. Nothing in the main repository changes.
set -u
. "$(dirname "$0")/env.sh"
cd "$C" || exit 2
git diff --quiet -- tools/gates/sandbox-run.sh || { echo "clone copy already modified"; exit 2; }
sed -i 's|^  bwrap --ro-bind / / |  /usr/bin/bwrap --unshare-user --uid 0 --gid 0 --ro-bind / / |' tools/gates/sandbox-run.sh
echo "## diagnostic change in the clone:"; git diff -- tools/gates/sandbox-run.sh | grep '^[-+] '
node --test tools/gates/tests/sandbox.test.mjs 2>&1 | grep -E "^✔|^✖|^ℹ (tests|pass|fail)"
rc=${PIPESTATUS[0]}
git checkout -q -- tools/gates/sandbox-run.sh
echo "## restored: $(git diff --quiet -- tools/gates/sandbox-run.sh && echo yes || echo NO); suite exit=$rc"
exit $rc
