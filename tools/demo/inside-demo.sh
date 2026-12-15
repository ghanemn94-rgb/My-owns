#!/usr/bin/env bash
# Demo-only: run INSIDE the demo stack, e.g.  e2e/support/with-demo-stack.sh bash tools/demo/inside-demo.sh
# Starts the worker (KPI calculations, notifications), adds synthetic Oct/Nov 2026 KPI readings, then keeps running.
set -u
node apps/worker/dist/main.js >>"${TMPDIR:-/tmp}/mth-demo-worker.log" 2>&1 </dev/null &
WORKER=$!
trap 'kill $WORKER 2>/dev/null' EXIT
sleep 3
node tools/demo/enrich-demo.mjs || echo "enrich: skipped (see above)"
echo "Demo ready: ${APP_BASE_URL:-http://localhost:${PORT:-3000}}/home  (Ctrl+C to stop)"
wait $WORKER
