#!/usr/bin/env bash
# qa-verifier DG7 round 16, lane A (in $TMPDIR/rv, built): unit (locale unset), the A13 race test alone x3,
# the whole integration project (locale unset), tests/qa/integration under C.UTF-8, sequence B (backup/restore,
# A19 drill, dictionary/init, transfer-drill tests, my backup regression tests 82-84). Ports 32501-32559.
set -u
. "$(dirname "$0")/env.sh"
R="bash $S/run.sh"
$R 10-static bash -c 'for c in typecheck lint openapi:lint check:no-cdn format:check; do s=$(date +%s); pnpm $c > "$TMPDIR/st.out" 2>&1; rc=$?; echo "## pnpm $c exit=$rc $(( $(date +%s)-s ))s"; tail -4 "$TMPDIR/st.out"; done; rm -f "$TMPDIR/st.out"'
env -u LANG -u LC_ALL -u LC_CTYPE $R 20-unit pnpm test
for i in 1 2 3; do $R 20b-unit-a13-ready-race-isolated-$i npx vitest run --configLoader runner --project unit-node tests/qa/unit/a13-child-ready-race.test.ts; done
bash $S/integ.sh
QA_PG_PORT=32502 MTH_PORT_POOL=32550-32559 LANG=C.UTF-8 LC_ALL=C.UTF-8 $R 41-integration-tests-qa-cutf8 tests/qa/support/with-pg.sh npx vitest run --project integration tests/qa/integration
bash $S/seqB.sh
echo "laneA done $(date -u +%FT%TZ)"
