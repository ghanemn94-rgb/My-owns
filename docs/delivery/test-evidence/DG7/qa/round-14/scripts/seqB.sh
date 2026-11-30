#!/usr/bin/env bash
# qa-verifier DG7 round 14, sequence B (in $TMPDIR/rv, after the integration suite): deploy/backup tool tests, the
# (sandbox, Compose layout and deploy tool tests ran earlier, logs 71, 73c, 73) backup-restore tests T-E1..T-E15 on a disposable PostgreSQL, the Compose layout tests, the transfer-drill tests, the
# A19 restore drill (container-free half), production-init/dictionary (REQ-S19-005), my backup/restore regression tests
# (82-84), the sandbox tests. Ports 32540-32559.
set -u
. "$(dirname "$0")/env.sh"
R="bash $S/run.sh"
QA_PG_PORT=32544 $R 73b-backup-restore-tests bash tests/qa/support/with-pg.sh node --test deploy/scripts/tests/backup-restore.test.mjs
mkdir -p "$E/a19"
QA_PG_PORT=32542 $R 76-a19-restore-drill bash tests/qa/support/with-pg.sh bash -c 'deploy/scripts/restore-drill.sh --admin-url "$TEST_DATABASE_ADMIN_URL" --work "$TMPDIR/qa-a19-drill" --out '"$E/a19"'; rc=$?; rm -rf "$TMPDIR/qa-a19-drill"; exit $rc'
QA_PG_PORT=32546 $R 57-dictionary-and-init bash tests/qa/support/with-pg.sh bash $S/dictionary.sh
QA_PG_PORT=32540 $R 74-transfer-drill-tests bash tests/qa/support/with-pg.sh node --test deploy/scripts/tests/transfer-drill.test.mjs
bash $S/split-phase.sh
echo "seqB done $(date -u +%FT%TZ)"
