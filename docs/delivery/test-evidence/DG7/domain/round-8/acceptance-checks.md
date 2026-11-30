# DG7 round 8 — domain-reviewer acceptance checks (T-DG7-REV-DOM-RG8)

Run: DG7-T-DG7-REV-DOM-RG8-domain-reviewer-20261130T120922Z-c5c146f1. Environment: /home/user/My-owns (frozen tree, read-only), Node v22.23.5, Linux sandbox without network. Scratch: $TMPDIR/s (removed after use).

## C0 Candidate

```
$ sha256sum docs/delivery/assignments/DG7/round-8/domain-reviewer.md
7ec26bd18a2f7b59676b8d86688f1109e5fbea98ddba248730d034edfb056f9c   (matches the invocation)
$ git rev-parse HEAD                      -> 5d0792da4d03a706f64dd93f1ee0d5ab863bd55d
$ git rev-parse --is-shallow-repository   -> false
$ node tools/gates/candidate.mjs --stage DG7 --diff
  frozen = working_tree = sha256:21b505749cd1db683ca4bb93919b63285d2aedb81d47b51fa67d92673b63bdc4, matches: true, added/removed/changed: []   EXIT=0
$ git log --oneline 453af0ea..HEAD | wc -l            -> 12
$ git diff --stat 453af0ea HEAD -- . ':!docs/delivery' -> (empty: no product file changed since source_commit)
```

## C1 F-DG7-1121 (ADR-0066 lag behind DO-D15)

- `grep -n Amendment ADR-0066…` lists only Amendments 1–3. Amendment 4 does not exist.
- ADR l.483 (A3.3 Verification status): "None of this is built or tested at this amendment's base … recorded as built by the next amendment". This is still present.
- ADR l.520 (A3.5 item 2): "a symbolic-link target root, is F-DG7-1101, open until DO-D15 is merged". This is still present.
- ADR l.526-530 (A3.6 residual 11): the non-root check is "**not built** at this amendment's base … If it is merged and its tests pass … the next amendment records the messages as built". This is still present.
- deploy/scripts/restore.sh l.141-169 (candidate): the symlinked root is resolved once with `readlink -e` before step 4. A dangling link is refused ("…symbolic link whose target does not exist…"), and so is a link to a non-directory ("…which is not a directory"). Without root, an evidence owner other than the runner is refused ("…is not the account running restore.sh…; run the restore as that account or as root"), and so is an unwritable root ("…is not writable by the account running restore.sh…"). Each refusal comes before `# 4. The database, in one transaction`.
- docs/handover/backup-restore.md l.254 documents T-E15a/T-E15c (refusal before the database is touched), the T-E15b skip and the T-E15d skip under root.
- Judgement: every stale sentence in the ADR is scoped to "this amendment's base" or is conditional on the merge. The drift *understates* the protection (it says the two cases fail after step 4), and the hand-over guide that the operator follows is correct. No behaviour, security or data-integrity effect.
- REQ-S19-012 acceptance (A19) concerns the drill recovering every scope with checks and timings. It does not depend on the ADR's wording of residual 11.

## C2 F-DG7-1141 (deps:verify false failures)

Offline reproduction from the candidate's own source (`git show 453af0ea:scripts/verify-dependency-pins.mjs`, extracted `semverSatisfies`):

```
6.0.2 ">=4.8.4 <6.1.0" -> false   (wrong: 6.0.2 is inside the range)
5.9.0 ">=4.8.4 <6.1.0" -> true
6.1.0 ">=4.8.4 <6.1.0" -> false
ALLOWED:  "MIT", "ISC", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "0BSD", "BlueOak-1.0.0", "MPL-2.0", "OFL-1.1", "Python-2.0", "CC0-1.0",
EXIT=0
```

- Root cause confirmed at l.53-55: `maj >= Number(m[1]) && (!lt || maj < Number(lt[1]))` compares majors only. MIT-0 is missing from ALLOWED_LICENCES, and SPDX `OR` expressions are not evaluated.
- licenses/inventory.csv: `jszip,3.10.2,(MIT OR GPL-3.0-or-later),…,not_required` and `nodemailer,10.2.1,MIT-0,…,not_required`.
- decisions.md D-146: "jszip's MIT OR GPL-3.0-or-later (used under MIT)". D-197 item 2: "`nodemailer@10.2.1` (MIT-0, 0 dependencies…)". Both licences were reviewed by a human.
- Usage: `grep -rn "deps:verify|verify-dependency-pins"` finds only package.json l.24, DG1 handbacks and candidate manifests. There are no references from tools/gates, .github or docs/handover (upgrades.md does not mention it). It is not a required check of the gate, and it is not shipped or run by the product.
- REQ-S16-009 acceptance (A18): "every direct dependency is pinned in a lockfile and listed in the licence inventory with its licence; any licence requiring procurement is flagged". This is met by the lockfile and inventory, and the helper's false FAIL does not change it.
- I did not re-run `pnpm deps:verify` against the live registry: this sandbox has no network. The registry-side rows come from qa round-5 log 15c. My own reproduction covers the code defect, which is deterministic.

## C3 Disclosure

- `grep -n -i "1121|1141|deps:verify|verify-dependency" docs/handover/known-limitations.md` finds no hits. Neither finding is in known-limitations.md. The ADR-0066 row (l.166) lists other limits only.
- Both findings are disclosed in docs/delivery/findings.json, which is part of the delivery package. Recommendation, not a condition: add one line each to known-limitations.md (or an ADR-0066 Amendment 4, plus a fix of semverSatisfies/licence rule) in the first maintenance change.
