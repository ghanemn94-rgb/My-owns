#!/usr/bin/env bash
# qa-verifier DG7 round 5, chain 1 in $TMPDIR/rv: seqA (build+static), then unit twice (locale unset, C.UTF-8),
# then seqB (integration), then seqE (tool tests, A19, dictionary, handover), then seqF (A26 regression, A18).
set -u
S=/home/user/My-owns/docs/delivery/test-evidence/DG7/qa/round-5/scripts
R="bash $S/run.sh"
bash $S/seqA.sh
$R 20-unit-node24-unset env -u LANG -u LC_ALL -u LC_CTYPE pnpm test
$R 21-unit-node24-cutf8 env LANG=C.UTF-8 LC_ALL=C.UTF-8 pnpm test
bash $S/seqB.sh
bash $S/seqE.sh
bash $S/seqF.sh
echo "chain1 done $(date -u +%FT%TZ)"
