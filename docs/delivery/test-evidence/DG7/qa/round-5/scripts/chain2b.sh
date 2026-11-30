#!/usr/bin/env bash
# qa-verifier DG7 round 5, chain 2b (rv2, already installed and built by rv2-chain.sh: 59a/59b exit 0): the e2e groups
# again with PLAYWRIGHT_BROWSERS_PATH=$TMPDIR/pwb (env.sh; the pinned chromium-1194 is absent after the rebuild):
# root acceptance (61), demo (62), offline drill (63), keyboard walkthrough (64), product journeys and visuals (60).
set -u
. "$(dirname "$0")/env.sh"
[ -x "$PLAYWRIGHT_BROWSERS_PATH/chromium_headless_shell-1194/chrome-linux/headless_shell" ] || bash $S/pwb-shim.sh
bash $S/w1-e2e-root.sh
bash $S/w2-rv2.sh
bash $S/w1-e2e-product.sh
echo "chain2b done $(date -u +%FT%TZ)"
