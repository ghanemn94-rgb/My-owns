#!/usr/bin/env bash
# qa-verifier DG7 round 15: my independent backup/restore tests in the disposable clone: a temporary copy in
# deploy/scripts/tests/, a disposable PostgreSQL (with-pg.sh) each, then the copy is removed.
#  82: round-3 test (it FAILED on cf1fb7d5 and reproduced F-DG7-1081), unchanged (regression);
#  83: round-4 test (F-DG7-1081 refusals and F-DG7-1082 owner/modes, negative owner cases), unchanged (regression);
#  84: round-5 test (F-DG7-1101 / DO-D15: link chains, relative link, non-empty target via link, dangling chain, the
#      non-root pre-check executed with an id shim).
set -u
. "$(dirname "$0")/env.sh"
for spec in "82-split-phase-config:qa-dg7-rg3-backup-split-phase-config.test.mjs:32555" \
            "83-split-phase-and-owner:qa-dg7-rg4-backup-split-phase-and-owner.test.mjs:32556" \
            "84-restore-symlink-root:qa-dg7-rg5-restore-symlink-root.test.mjs:32557"; do
  IFS=: read -r n t port <<<"$spec"
  cp "/home/user/My-owns/docs/delivery/test-evidence/DG7/qa/tests/$t" "$C/deploy/scripts/tests/$t"
  QA_PG_PORT=$port bash "$S/run.sh" "$n" bash tests/qa/support/with-pg.sh node --test "deploy/scripts/tests/$t"
  rc=$?
  rm -f "$C/deploy/scripts/tests/$t"; echo "copy removed: $([ -e "$C/deploy/scripts/tests/$t" ] && echo NO || echo yes); test exit=$rc" >> "$E/$n.log"
done
