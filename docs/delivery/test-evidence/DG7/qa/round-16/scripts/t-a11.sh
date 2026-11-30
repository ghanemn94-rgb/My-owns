#!/usr/bin/env bash
# qa-verifier DG7 round 16: T-A11 (REQ-S19-019: the real built SPA, runtime tree and configuration scan) needs an
# assembled runtime tree. assemble-runtime.sh prunes its workspace in place, so it runs LAST, on the disposable clone
# $TMPDIR/rv after every e2e suite and drill finished. Round 5 found that scan-assets derives the repository owner from
# `git remote get-url origin`, and a local-path origin (/home/user/My-owns, owner "user") makes the comment word "user"
# a hit; so the clone's origin is set to the main repository's own origin URL first (read locally; no network use).
set -u
. "$(dirname "$0")/env.sh"
git -C "$C" remote set-url origin "$(git -C /home/user/My-owns remote get-url origin)"
echo "clone origin equals the main repository's origin: $([ "$(git -C "$C" remote get-url origin)" = "$(git -C /home/user/My-owns remote get-url origin)" ] && echo yes || echo NO)"
R="$TMPDIR/qa-runtime"; rm -rf "$R"
echo "## assemble-runtime.sh ($C -> $R)"
bash "$C/deploy/scripts/assemble-runtime.sh" --store-dir "$TMPDIR/pnpm-store/v10" "$C" "$R" 2>&1 | tail -8
a=${PIPESTATUS[0]}; echo "assemble exit=$a; tree $(du -sh "$R" 2>/dev/null | cut -f1)"
[ "$a" = 0 ] || exit 1
echo "## scan-assets.mjs and scan-assets.test.mjs with MTH_RELEASE_RUNTIME_DIR"
cd "$C" && MTH_RELEASE_RUNTIME_DIR="$R" node --test tools/release/tests/scan-assets.test.mjs 2>&1 | grep -E "^ok|^not ok|# (tests|pass|fail|skipped)|BLOCKED|hit"
b=${PIPESTATUS[0]}; echo "scan-assets test exit=$b"
rm -rf "$R"; echo "runtime tree removed"
git -C "$C" remote set-url origin /home/user/My-owns
exit $b
