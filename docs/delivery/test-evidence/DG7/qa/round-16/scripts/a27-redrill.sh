#!/usr/bin/env bash
# qa-verifier DG7 round 16: independent A27 resumption re-drill (REQ-S20-027, REQ-DLV-030, REQ-DLV-027) at two recent
# checkpoints: b1a03524f (round-15 repairs, D-291) and ea6fe3899 (round-16 source: D-291 addendum, new freeze next).
# For each: K9 candidate at the checkpoint (--ref); K10 validate --reconcile in a shared sparse clone; K11 the next action
# that progress.md states at the checkpoint vs. the commits that followed; K12 --pipeline (no DG7 approval).
# K10b: at the round-16 freeze commit bb4e6c91d a SYNTHETIC record on eac196a1 is "(current)" and becomes STALE after
# one candidate byte changes. K13: no session id is reused by any run. Clones are deleted afterwards.
set -u
M=/home/user/My-owns
END=bb4e6c91d0e4086e1ece590c6288c0ea9e4b643b  # pinned to the round-16 freeze commit (independence: commits after it are other reviewers' round-16 records)
for CP in b1a03524f ea6fe3899; do
  C="$TMPDIR/k-$CP"; rm -rf "$C"
  git clone -q --shared --no-checkout "$M" "$C" && git -C "$C" sparse-checkout set --no-cone "/*" "!/docs/delivery/test-evidence/" "!/docs/delivery/handbacks/" "!/docs/delivery/runs/" "!/trading_agent/" && git -C "$C" checkout -q $CP || exit 2
  echo "################ checkpoint $(git -C "$C" rev-parse HEAD)"
  echo "## K9 candidate at checkpoint"; (cd "$M" && node tools/gates/candidate.mjs --stage DG7 --ref $CP); echo "exit=$?"
  echo "## K10 reconcile"; (cd "$C" && node tools/gates/validate.mjs --reconcile 2>&1 | tail -30); echo "exit=${PIPESTATUS[0]}"
  echo "## K11 progress.md at checkpoint: 'Current checkpoint' next action"; git -C "$M" show $CP:docs/delivery/progress.md | grep -o '\*\*Next action:\*\*[^.]*\.[^.]*\.' | head -1
  echo "## K11 progress.md at checkpoint: last dated section (tail)"; git -C "$M" show $CP:docs/delivery/progress.md | awk '/^## D-2(8[789]|9[01])/{p=1} p' | cut -c1-700 | tail -12
  echo "## K11 commits after checkpoint"; git -C "$M" log --reverse --format='%h %s' $CP..$END | cut -c1-160
  echo "## K12 pipeline at checkpoint"; (cd "$C" && node tools/gates/validate.mjs --pipeline 2>&1 | tail -4); echo "exit=${PIPESTATUS[0]}"
  echo "gates/DG7.json at checkpoint: $(git -C "$M" cat-file -e $CP:docs/delivery/gates/DG7.json 2>/dev/null && echo PRESENT || echo absent)"
  rm -rf "$C"; echo "clone removed"
done
echo "gates/DG7.json now: $([ -e "$M/docs/delivery/gates/DG7.json" ] && echo PRESENT || echo absent)"
H=bb4e6c91d0e4086e1ece590c6288c0ea9e4b643b; C="$TMPDIR/k10b"; rm -rf "$C"
git clone -q --shared --no-checkout "$M" "$C" && cd "$C" && git sparse-checkout set --no-cone '/*' '!/docs/delivery/test-evidence/' '!/docs/delivery/handbacks/' '!/docs/delivery/runs/' '!/trading_agent/' && git checkout -q "$H" || exit 2
echo "################ K10b at the round-16 freeze commit $(git rev-parse HEAD)"
echo "## (a) reconcile as frozen"; node tools/gates/validate.mjs --reconcile | tail -8; echo "exit=${PIPESTATUS[0]}"
R=docs/delivery/reviews/DG7/round-16/qa-verifier.json; mkdir -p "$(dirname "$R")"
printf '{"candidate_id":"sha256:eac196a18471e17a75e1e9fcd8c0c39601f46554ba35667dfdcfea1a00ffe28b","verdict":"PASS","note":"SYNTHETIC drill fixture in a disposable clone, not a review"}\n' > "$R"
echo "## (b) synthetic record on the frozen candidate"; node tools/gates/validate.mjs --reconcile | tail -8; echo "exit=${PIPESTATUS[0]}"
printf '\n// qa A27 drill byte\n' >> apps/api/src/server.ts
echo "## (c) one candidate source byte changed"; node tools/gates/validate.mjs --reconcile | tail -8; echo "exit=${PIPESTATUS[0]}"
echo "## (d) --stage DG7 must FAIL (no approval without records and a gate record)"; node tools/gates/validate.mjs --stage DG7 2>&1 | tail -4; echo "exit=${PIPESTATUS[0]}"
cd /; rm -rf "$C"; echo "clone removed"
echo "## K13 session ids"; python3 - "$M" <<'PY'
import json,glob,sys,collections
m=sys.argv[1]; ids=collections.Counter(); n=0
for p in glob.glob(m+'/docs/delivery/runs/*/*/meta.json'):
    j=json.load(open(p)); s=j.get('result_session_id') or (j.get('invocation_reference') or {}).get('session_id')
    if s: ids[s]+=1; n+=1
print('runs with a session id:',n,'distinct:',len(ids),'reused:',[s for s,c in ids.items() if c>1])
PY
