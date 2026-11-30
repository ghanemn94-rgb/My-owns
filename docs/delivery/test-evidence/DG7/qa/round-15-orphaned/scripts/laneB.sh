#!/usr/bin/env bash
# qa-verifier DG7 round 15, lane B (in $TMPDIR/rv, built): browser shim, sequence C (product e2e en+ar, root acceptance
# specs with the connection log, demo A02 specs, offline drill), then the A18 archive/transfer drill + harness. Ports 32560-32599.
set -u
. "$(dirname "$0")/env.sh"
bash $S/pwb-shim.sh > $E/e2e-browser-shim.log 2>&1
bash $S/seqC.sh
QA_PG_PORT=32548 bash $S/run.sh 77-a18-driver bash tests/qa/support/with-pg.sh bash $S/a18-driver.sh
echo "laneB done $(date -u +%FT%TZ)"
