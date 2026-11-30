#!/usr/bin/env bash
# qa-verifier DG7 round 5: the offline drill (REQ-S19-001/002, REQ-S01-006, A21) when bwrap cannot create namespaces
# ("bwrap: Creating new namespace failed: Operation not permitted" after the container rebuild, D-287) but
# `unshare -rn` can. The drill's own INNER mode (MTH_OD_INNER=1, exactly what its outer mode runs inside
# `bwrap --dev-bind / / --unshare-net`) is run inside `unshare -rn` after lo-up.py brings the loopback up (the reason
# the script avoids plain unshare: its loopback is down). The inner mode's own probe (1.1.1.1:443 and a DNS lookup must
# both fail) and its connection check decide isolation; the output is tee'd to <out>/offline-drill.log as the outer
# mode does.
set -u
. "$(dirname "$0")/env.sh"
O="$E/offline"; mkdir -p "$O"
cd "$TMPDIR/rv2" || exit 2
unshare -rn bash -c 'python3 -I "$0/lo-up.py" && MTH_OD_INNER=1 PGBIN=/usr/lib/postgresql/16/bin bash deploy/scripts/offline-drill.sh --out "$1"' "$S" "$O" 2>&1 | tee "$O/offline-drill.log"
exit "${PIPESTATUS[0]}"
