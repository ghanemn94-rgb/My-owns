# DG7 release audit: single audit and decision run (release-auditor, round 9 of the clean re-gate, part 2 of 2)

Task ID: `T-DG7-AUDIT-RG-R9`. You are the independent release auditor of the frozen **DG7** candidate (P7 "Independent transfer and release"), re-gated on a clean branch (D-281). Read D-242 to D-286 in `decisions.md` first, then the D-287 section at the end of `progress.md` (it is there, not in `decisions.md`, because `decisions.md` is a candidate file and the freeze had already happened). You cannot replace a missing specialist review or waive an unmet mandatory requirement. You grant no business, Finance or IT approval; product G6 never implies DG7.

**Part 2 of 2 (D-140 option 1).** Part 1 (round 8, `docs/delivery/reviews/DG7/round-8/`): domain-reviewer and qa-verifier each accepted the two open Low, non-mandatory findings **F-DG7-1121** and **F-DG7-1141** as `ACCEPTED_OBSERVATION`; the orchestrator imported that (`findings.json` status ACCEPTED_OBSERVATION; the `acceptance` block is added after your sidecar). This run audits the gate in full, accepts or rejects those two in your own `release-auditor.verifications.json`, and writes the gate record.

## Candidate

- **candidate_id:** `sha256:21b505749cd1db683ca4bb93919b63285d2aedb81d47b51fa67d92673b63bdc4` (3160 files). Verify with `node tools/gates/candidate.mjs --stage DG7 --diff` (must say `matches: true`) on a complete clone (`git rev-parse --is-shallow-repository` must say false). After the freeze only meta-excluded records may have changed (assignments, reviews, runs, test evidence, `findings.json`, `stages.json`, `progress.md`). Confirm that, and that `decisions.md` equals its content at the freeze. **Know this:** the orchestrator once committed a D-287 row into `decisions.md` after the freeze, which made the round-6 code-security run BLOCKED before it reviewed anything; the file was restored and the note moved to `progress.md` (commit history shows it). Judge that.
- **manifest:** `docs/delivery/candidates/DG7/21b505749cd1db68.manifest.json`; **source_commit:** `453af0ead2314312445b7ffb570a9256364f1462` (record the full id).
- **Clones, not worktrees.** Work in a `git clone --no-local` under your private `$TMPDIR`. Never run `git worktree add` (D-082).
- **Node:** 22.23.5 at `/opt/node22/bin` is what this host has (Node 24 is absent; say so, do not claim a Node 24 run).

## The gate's specialist reviews (all on this candidate)

- domain-reviewer: `docs/delivery/reviews/DG7/round-5/domain-reviewer.json` (PASS); acceptance `round-8/domain-reviewer.json` (PASS).
- code-security-reviewer: `docs/delivery/reviews/DG7/round-7/code-security-reviewer.json` (PASS). Its round-5 record is BLOCKED (shallow clone) and its round-6 record BLOCKED (candidate-identity precondition); both are write-once and stay.
- qa-verifier: `docs/delivery/reviews/DG7/round-5/qa-verifier.json` (PASS); acceptance `round-8/qa-verifier.json` (PASS).
- Rounds 1 to 4 (candidates `9822d8fe`, `33266ccd`, `cf1fb7d5`, `9d3d5f62`) are in `stages.json` `review_rounds`; judge that every finding of them is CLOSED_VERIFIED.

## Audit (all of it, independently)

1. **Clone and identity.** As above. `node tools/gates/validate.mjs --historical --stage DG6` passes, and so do DG5 to DG0.
2. **Independence and provenance.** Each specialist record's `invocation_reference` resolves to a real, distinct, successful, sandboxed run; each run's `sandbox.json` matches `meta.process_sandbox_sha256`; no reviewer implemented any DG7 requirement; no DG7 review run reports a non-empty `external_config_changed`.
3. **Verdicts.** The three gate records are PASS on this candidate, each `source_commit` is the full 40-hex id, and each was a full review of the candidate. Check each record's checks and evidence; the code-security review of round 7 builds on its round-4 full review plus the DO-D14/DO-D15 delta (judge that this is a full review of this candidate).
4. **Findings.** Every DG7 finding in `findings.json` is CLOSED_VERIFIED by a non-owner with a full 40-hex `fix_revision` that is a commit object and an ancestor of the verifying round's `source_commit` and of this candidate; except **F-DG7-1121** and **F-DG7-1141** (Low, not mandatory), which are ACCEPTED_OBSERVATION by the two specialists of round 8 and must be accepted by you too, or rejected (then the gate is BLOCKED and say what must be fixed). Judge them yourself: neither is listed in `docs/handover/known-limitations.md`; both round-8 specialists called that a non-gate disclosure gap. Decide whether the gate may still pass, and say it plainly.
5. **Write-once.** Nothing under `docs/delivery/reviews/DG7`, `runs/DG7`, `candidates/DG7` or `assignments/DG7/round-*` was ever deleted or rewritten in this branch's history; the validator's write-once check reports nothing. Note: the orchestrator deleted **untracked, never committed** partial run and evidence directories of reviewer runs that a container restart had killed before any record existed (the first round-5 launch and a qa re-run); judge whether that is acceptable.
6. **Incidents and orchestrator decisions.** Judge each, from history, not from this text: the container restarts and relaunches; the round 5, 6, 7 and 8 structure (BLOCKED records kept, later rounds on the same candidate); the orchestrator edits to `tools/gates/schemas/findings.schema.json` and `tools/gates/import-findings.mjs` (D-282, D-283); the orchestrator edits to `deploy/scripts/drill/compose-backup-drill.sh` (D-285); the two history allow-list changes; the limited pre-freeze evidence of rounds 4 and 5 (D-285, D-286: four checks and the Compose drill, not the full 19); the Compose drill runs rg3, rg3b, rg4, rg4b, rg4c, rg5 (judge the logs; you have no Docker daemon); the user's choices recorded in `progress.md` (acceptance of F-DG7-973 as an observation on the old branch; the clean re-gate).
7. **Requirements.** Each of the 54 `final_gate=DG7` requirements below is in qa's or domain's `requirements_checked` of the gate records, and `node tools/gates/validate.mjs --register DG7` passes.
8. **Decisions.** D-242 to D-286 and the progress.md entries are recorded with rationale. Quote, do not paraphrase.
9. **Evidence honesty.** Every specialist record discloses and explains each non-zero exit, failed test or timeout in the logs it cites. Grep the cited logs yourself.
10. **Product vs engineering gates.** G1 to G6 are business approvals: nothing grants a real business, Finance or IT approval, and nothing ties G1 to G6 to DG0 to DG7. Demo data is synthetic and labelled. Brand tokens are provisional; nothing claims official PMI status or certification.

**The 54 DG7-final requirements:** `REQ-DLV-005`, `REQ-DLV-008`, `REQ-DLV-009`, `REQ-DLV-010`, `REQ-DLV-011`, `REQ-DLV-012`, `REQ-DLV-014`, `REQ-DLV-018`, `REQ-DLV-021`, `REQ-DLV-024`, `REQ-DLV-027`, `REQ-DLV-028`, `REQ-DLV-030`, `REQ-DLV-031`, `REQ-DLV-039`, `REQ-DLV-040`, `REQ-DLV-041`, `REQ-S01-001`, `REQ-S01-006`, `REQ-S02-003`, `REQ-S02-005`, `REQ-S16-008`, `REQ-S16-009`, `REQ-S16-024`, `REQ-S16-031`, `REQ-S16-033`, `REQ-S17-004`, `REQ-S19-001`, `REQ-S19-002`, `REQ-S19-003`, `REQ-S19-005`, `REQ-S19-007`, `REQ-S19-008`, `REQ-S19-009`, `REQ-S19-010`, `REQ-S19-011`, `REQ-S19-012`, `REQ-S19-013`, `REQ-S19-014`, `REQ-S19-015`, `REQ-S19-016`, `REQ-S19-017`, `REQ-S19-018`, `REQ-S19-019`, `REQ-S20-018`, `REQ-S20-019`, `REQ-S20-023`, `REQ-S20-026`, `REQ-S20-027`, `REQ-S20-028`, `REQ-S20-031`, `REQ-S21-002`, `REQ-S21-003`, `REQ-S21-004`.

## Records

Write these with Write/Edit only:

- **Your audit record:** `docs/delivery/reviews/DG7/round-9/release-auditor.json`. Mirror `docs/delivery/reviews/DG6/round-9/release-auditor.json`. `assignment` = exactly `docs/delivery/assignments/DG7/round-9/release-auditor.md`; `reviewer_role: release-auditor`, `round: 9`, `stage_id: DG7`; `source_commit` = the full id above.
- **Your sidecar:** `docs/delivery/reviews/DG7/round-9/release-auditor.verifications.json`: one entry for each of F-DG7-1121 and F-DG7-1141 (`result` PASS + `status_after` ACCEPTED_OBSERVATION, or FAIL + OPEN), with your rationale.
- **The gate record:** `docs/delivery/gates/DG7.json` (it does not exist on this branch yet). Mirror `docs/delivery/gates/DG6.json` key for key. `reviews` = the three gate records above (domain round 5, code-security round 7, qa round 5); `release_audit` = your round-9 record; `accepted_observations` = `["F-DG7-1121", "F-DG7-1141"]` if you accept them; `manifest_path` as above; `previous_gate: DG6`; `requirements.final_gate_ids` = the 54 above; `decision` = APPROVED only if every item holds, otherwise BLOCKED with `blocking_conditions`.
- **Evidence:** under `docs/delivery/test-evidence/DG7/audit/round-9/`.
- **New findings:** ids F-DG7-1151 to F-DG7-1159, in a sidecar `docs/delivery/reviews/DG7/round-9/release-auditor.findings.json` in the format of the round-5 reviewers.
- **Ports:** below 32768. Your range is 32600-32699.

## Your own evidence cannot exist yet

At the end, run `node tools/gates/validate.mjs --stage DG7`. Report its output and exit code. Record PASS only if every reported error concerns your own in-flight run_id, and list those errors. Any other error means BLOCKED.
