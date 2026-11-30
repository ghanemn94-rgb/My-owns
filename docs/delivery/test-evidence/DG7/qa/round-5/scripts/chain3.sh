#!/usr/bin/env bash
# qa-verifier DG7 round 5, chain 3: after chain 1 has finished, sequence G.
set -u
. "$(dirname "$0")/env.sh"
until grep -q 'chain1 done' "$E/chain1.out" 2>/dev/null; do sleep 30; done
bash $S/seqG.sh
echo "chain3 done $(date -u +%FT%TZ)"
