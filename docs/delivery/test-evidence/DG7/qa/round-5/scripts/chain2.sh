#!/usr/bin/env bash
# qa-verifier DG7 round 5, chain 2: wait until both unit runs of chain 1 have finished (so the Playwright load does not
# skew unit timeouts), then rv2-chain.sh: clone rv2, install, build, root e2e (61), demo e2e (62), offline drill (63),
# keyboard walkthrough (64); then the product journeys and visual specs (60) in rv2.
set -u
. "$(dirname "$0")/env.sh"
until [ -f "$E/21-unit-node24-cutf8.rc" ]; do sleep 30; done
bash $S/rv2-chain.sh
bash $S/w1-e2e-product.sh
echo "chain2 done $(date -u +%FT%TZ)"
