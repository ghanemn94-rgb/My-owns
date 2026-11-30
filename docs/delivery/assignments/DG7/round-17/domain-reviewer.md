# DG7 acceptance review: domain-reviewer (round 17, clean re-gate, short acceptance of one Low finding)

Task ID: `T-DG7-REV-DOM-RG17`. You are the independent domain-reviewer of the frozen **DG7** candidate. This is a **short acceptance round on the SAME candidate**; nothing was re-frozen and no candidate file changed. D-140 option 1, part 1, for one finding: a Low, non-mandatory finding can be accepted as an observation only when a specialist and the release-auditor both record `ACCEPTED_OBSERVATION` in their own sidecars. You are the specialist (qa reported it); the release-auditor is part 2 (round 18).

## Candidate

- **candidate_id:** `sha256:eac196a18471e17a75e1e9fcd8c0c39601f46554ba35667dfdcfea1a00ffe28b`. Verify with `node tools/gates/candidate.mjs --stage DG7 --diff` (must say `matches: true`) on a complete clone (`git rev-parse --is-shallow-repository` must say false; else BLOCKED).
- **manifest:** `docs/delivery/candidates/DG7/eac196a18471e17a.manifest.json`; **source_commit:** `ea6fe389926320adae778cad6fc9afc20144d7b9` (record in full).
- Rounds 16 (domain, code-security, qa) are the full reviews of this candidate, all PASS. Do not re-run the suites. This run must exit 0 and run with the Bash sandbox: say whether you saw 'socat not installed'.

## The finding (Low, non-mandatory)

**F-DG7-1281** (qa-verifier, round 16): `docs/delivery/progress.md`'s 'Current checkpoint' had not been updated since 16:44:52Z, so at the round-16 freeze it still named candidate `21b50574` and 'Next action: freeze a NEW candidate (round 14)'. `progress.md` is a delivery record, not a candidate file; the orchestrator has since rewritten the DG7 status line (read it: candidate, which findings are closed, which are accepted, what is open, and that DG7 is NOT approved until the release-auditor records APPROVED). A record-only defect cannot be closed by a fix inside a candidate without another re-freeze, so acceptance is the route. Decide independently, from the file and the history, whether it is a genuine Low record-keeping observation that can be accepted, or something must be fixed first (is the corrected line accurate and not overstated? does it claim any approval that does not exist? is every closed/accepted/open finding it names true in `findings.json`?).

## Your job

Write `docs/delivery/reviews/DG7/round-17/domain-reviewer.verifications.json` with one entry `{"finding_id": "F-DG7-1281", "result", "status_after", "note", "evidence"}`: PASS + `ACCEPTED_OBSERVATION` if you accept it, or FAIL + `OPEN` if it must be fixed. Then the record `docs/delivery/reviews/DG7/round-17/domain-reviewer.json` (field set of `docs/delivery/reviews/DG7/round-16/domain-reviewer.json`, `round` 17, `assignment` exactly `docs/delivery/assignments/DG7/round-17/domain-reviewer.md`): verdict PASS if you accepted it and found nothing new; FAIL if you reject it or find a new defect (list it); BLOCKED if you could not check. **If your record lists a finding in `findings`, write the matching `domain-reviewer.findings.json` sidecar with that finding as a NEW finding of yours (reported_by `domain-reviewer`); do not list an existing finding id in `findings`.** Evidence under `docs/delivery/test-evidence/DG7/domain/round-17/`.

You grant no business, Finance or IT approval. Product G6 never implies DG7.
