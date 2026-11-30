#!/usr/bin/env bash
# qa-verifier DG7 round 15, sequence C (in $TMPDIR/rv, built; after sequence B): browser suites on the real stack, both
# Playwright projects (chromium-en LTR, chromium-ar RTL), one worker, Chromium 1243 from /opt/pw-browsers via the shim
# (never downloaded); then the offline drill (bwrap --unshare-net works in this container). The A17 webhook signing secret
# is a random SYNTHETIC value per run. Ports 32570-32599.
set -u
. "$(dirname "$0")/env.sh"
R="bash $S/run.sh"
MTH_SECRET_QA_A17_WEBHOOK_SIGNING_SECRET="qa-synthetic-$(head -c 12 /dev/urandom | od -An -tx1 | tr -d ' \n')"
export MTH_SECRET_QA_A17_WEBHOOK_SIGNING_SECRET
E2E_PG_PORT=32570 E2E_API_PORT=32571 $R 60-e2e-product apps/web/e2e/support/with-stack.sh npx playwright test --workers=1 --trace=off --reporter=list apps/web/e2e
mapfile -t ROOTSPECS < <(cd "$C" && find e2e -maxdepth 1 -name '*.spec.ts' ! -name 'a02-*' | LC_ALL=C sort)
rm -rf "$TMPDIR/qa-conn"; mkdir -p "$TMPDIR/qa-conn"
MTH_PORT_POOL=32580-32599 E2E_PG_PORT=32572 E2E_API_PORT=32573 QA_CONNECTION_LOG="$TMPDIR/qa-conn/connection-log.jsonl" \
  $R 61-e2e-root e2e/support/a21-connection-log-run.sh npx playwright test --workers=1 --trace=off --reporter=list "${ROOTSPECS[@]}"
[ -f "$TMPDIR/qa-conn/connection-log.jsonl" ] && gzip -c "$TMPDIR/qa-conn/connection-log.jsonl" > "$E/61-e2e-root.connection-log.jsonl.gz"
rm -rf "$TMPDIR/qa-conn"
E2E_PG_PORT=32574 E2E_API_PORT=32575 $R 62-e2e-demo e2e/support/with-demo-stack.sh npx playwright test --workers=1 --trace=off --reporter=list e2e/a02-demo-labels.spec.ts e2e/a02-demo-users-walkthrough.spec.ts e2e/a02-guided-walkthrough.spec.ts apps/web/e2e/p6-walkthrough-keyboard.spec.ts
mkdir -p "$E/offline"
$R 63-offline-drill deploy/scripts/offline-drill.sh --out "$E/offline"
echo "seqC done $(date -u +%FT%TZ)"
