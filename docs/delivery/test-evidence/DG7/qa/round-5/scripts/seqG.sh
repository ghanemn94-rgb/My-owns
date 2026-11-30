#!/usr/bin/env bash
# qa-verifier DG7 round 5, sequence G (rv, after chain 1): my backup/restore tests (82-84), secret scans (30),
# backup-root probe (86), A27 re-drill (52) and stale-review drill (53) in their own disposable clones.
set -u
. "$(dirname "$0")/env.sh"
bash $S/split-phase.sh
bash $S/run.sh 30-secret-scan bash $S/secret-scan.sh
bash $S/run.sh 86-backup-root-probe bash $S/backup-root-probe.sh
bash $S/a27-k11.sh > "$E/52-a27-k11-redrill.log" 2>&1; echo "a27-k11 exit=$?" >> "$E/52-a27-k11-redrill.log"
bash $S/a27-k10b.sh > "$E/53-a27-k10b-stale-review.log" 2>&1; echo "a27-k10b exit=$?" >> "$E/53-a27-k10b-stale-review.log"
echo "seqG done $(date -u +%FT%TZ)"
