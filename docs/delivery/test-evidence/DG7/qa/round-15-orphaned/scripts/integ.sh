#!/usr/bin/env bash
# qa-verifier DG7 round 15: the whole integration project (apps, packages, tests/qa/integration) on a disposable
# PostgreSQL (tests/qa/support/with-pg.sh), locale unset. Ports in this reviewer's range 32500-32599.
set -u
. "$(dirname "$0")/env.sh"
export QA_PG_PORT=32501 MTH_PORT_POOL=32510-32549
env -u LANG -u LC_ALL -u LC_CTYPE bash "$S/run.sh" 40-integration-unset tests/qa/support/with-pg.sh pnpm test:integration
