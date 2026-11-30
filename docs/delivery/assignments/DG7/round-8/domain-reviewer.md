# DG7 acceptance review: domain-reviewer (round 8, clean re-gate, part 1 of 2)

Task ID: `T-DG7-REV-DOM-RG8`. You are the independent domain-reviewer of the frozen **DG7** candidate (P7 "Independent transfer and release"). This is a **short acceptance round on the SAME candidate**; nothing was re-frozen and no product file changed. It is D-140 option 1, part 1: the protocol (`docs/delivery/agent-protocol.md`, section on findings) lets a Low, non-mandatory finding be accepted as an observation only when a reporting specialist (or another specialist) and the release-auditor both record `ACCEPTED_OBSERVATION` in their own sidecars. The release-auditor is part 2 (round 9).

## Candidate

- **candidate_id:** `sha256:21b505749cd1db683ca4bb93919b63285d2aedb81d47b51fa67d92673b63bdc4`. Verify it with `node tools/gates/candidate.mjs --stage DG7 --diff` (must say `matches: true`) on a complete clone (`git rev-parse --is-shallow-repository` must say false; if not, BLOCKED).
- **manifest:** `docs/delivery/candidates/DG7/21b505749cd1db68.manifest.json`; **source_commit:** `453af0ead2314312445b7ffb570a9256364f1462` (record it in full).
- Round 5 (domain PASS, qa PASS) and round 7 (code-security PASS) are the full reviews of this candidate. Do **not** re-run the full suites; your verdict here concerns only the two findings below. You must still not accept anything you have not read yourself.

## The two open findings (both Low, non-mandatory, `findings.json`)

- **F-DG7-1121** (reported by you): ADR-0066 still records DO-D15's restore rules (symlinked evidence root, non-root pre-check) as not built in A3.3, A3.5 item 2 and residual 11, although DO-D15 is merged and T-E15 passes; a documentation lag in the ADR (the code, tests and guide are correct).
- **F-DG7-1141** (reported by the other specialist): `pnpm deps:verify` (scripts/verify-dependency-pins.mjs) fails against the live registry with a false peer-range failure (typescript 6.0.2 vs `<6.1.0`, major-only comparison) and flags two licences (jszip, nodemailer) that licenses/inventory.csv and D-146/D-197 accept; a developer-tool defect that does not run in the shipped product and was not part of the gate's required checks.

## Your job

For **each** finding decide independently, from the code, the ADR and the evidence (not from the orchestrator's text), whether it is a genuine Low observation that can ship as a documented known limitation, or whether it must be fixed before the gate. Consider: severity honestly judged; no mandatory requirement violated; no product behaviour, security, data-integrity or user-visible effect; the limitation is disclosed in a delivery record the IT team will read (check `docs/handover/known-limitations.md` and the ADR text; say if it is not disclosed and should be).
Write `docs/delivery/reviews/DG7/round-8/domain-reviewer.verifications.json` with one entry per finding `{"finding_id", "result", "status_after", "note", "evidence"}`: `result` PASS and `status_after` `ACCEPTED_OBSERVATION` if you accept it (note = your rationale), or `result` FAIL and `status_after` `OPEN` if it must be fixed. Then write the record `docs/delivery/reviews/DG7/round-8/domain-reviewer.json` (field set of `docs/delivery/reviews/DG7/round-5/domain-reviewer.json`, `round` 8, `assignment` exactly `docs/delivery/assignments/DG7/round-8/domain-reviewer.md`): verdict PASS if you accepted both and found nothing new; FAIL if you reject either or find a new defect (list it as a finding); BLOCKED if you could not check. Evidence under `docs/delivery/test-evidence/DG7/domain/round-8/`.

You grant no business, Finance or IT approval. Product G6 never implies DG7.
