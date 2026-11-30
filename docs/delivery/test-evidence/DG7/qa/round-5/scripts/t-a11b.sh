#!/usr/bin/env bash
# qa-verifier DG7 round 5: T-A11 again. The first run (72c-...-local-origin) failed with one R2 hit "user" in a comment
# of deploy/scripts/drill/journey.mjs, because scan-assets.mjs derives the repository owner from
# `git remote get-url origin`, and my disposable clone's origin is the local path /home/user/My-owns (owner "user").
# Here the clone's origin is set to the main repository's own origin URL (read from it; not printed; no network use),
# rv2 is re-installed (assemble-runtime.sh pruned it in place) and the runtime tree assembled again.
set -u
. "$(dirname "$0")/env.sh"
git -C "$C" remote set-url origin "$(git -C /home/user/My-owns remote get-url origin)"
echo "clone origin now equals the main repository's origin: $([ "$(git -C "$C" remote get-url origin)" = "$(git -C /home/user/My-owns remote get-url origin)" ] && echo yes || echo NO); local path: $(git -C "$C" remote get-url origin | grep -q '^/' && echo yes || echo no)"
(cd "$TMPDIR/rv2" && pnpm install --offline --frozen-lockfile --store-dir "$TMPDIR/store/v10" 2>&1 | tail -2)
bash "$S/t-a11.sh"; rc=$?
git -C "$C" remote set-url origin /home/user/My-owns; echo "clone origin restored to the local path"
exit $rc
