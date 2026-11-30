#!/usr/bin/env bash
# qa-verifier DG7 round 5: packages/db/test/integration/p7-transfer-guards.test.ts alone, 5 times, each on its own
# disposable PostgreSQL (with-pg.sh), after its teardown failure in 40-integration-unset (22/22 tests passed; 1 idle
# owner connection still open after 10 s, so the scratch database was not dropped).
set -u
. "$(dirname "$0")/env.sh"
cd "$C" || exit 2
fails=0
for i in 1 2 3 4 5; do
  echo "## run $i $(date -u +%FT%TZ) load=$(cut -d' ' -f1-3 /proc/loadavg)"
  QA_PG_PORT=$((32563 + i)) tests/qa/support/with-pg.sh npx vitest run --project integration packages/db/test/integration/p7-transfer-guards.test.ts 2>&1 | grep -E "Test Files|Tests |FAIL|still open|Error"
  rc=${PIPESTATUS[0]}; echo "run $i exit=$rc"; [ "$rc" = 0 ] || fails=$((fails + 1))
done
echo "failures: $fails of 5"
[ "$fails" = 0 ]
