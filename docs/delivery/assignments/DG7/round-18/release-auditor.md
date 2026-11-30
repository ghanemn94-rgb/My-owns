# DG7 release audit: single audit and decision run (release-auditor, round 18 of the clean re-gate, part 2 of 2)

Task ID: `T-DG7-AUDIT-RG-R18`. You are the independent release auditor of the frozen **DG7** candidate (P7 "Independent transfer and release"), re-gated on a clean branch (D-281). Read D-242 to D-291 in `decisions.md` and the D-287 to D-289 notes at the end of `progress.md`. You cannot replace a missing specialist review or waive an unmet mandatory requirement. You grant no business, Finance or IT approval; product G6 never implies DG7.

**Part 2 of 2 (D-140 option 1).** Part 1: specialists accepted the Low, non-mandatory findings **F-DG7-1121, F-DG7-1141** (round 8: domain and qa), **F-DG7-1155** (round 14: domain), **F-DG7-1271** (round 16: code-security) and **F-DG7-1281** (round 17: domain) as `ACCEPTED_OBSERVATION`; the orchestrator imported that into `findings.json`. This run audits the gate in full, accepts or rejects those five in your own `release-auditor.verifications.json`, and writes the gate record.

## History you must judge (not trust)

Your round-9 audit (`docs/delivery/reviews/DG7/round-9/`, BLOCKED, write-once) found record and environment defects. Since then (D-288 to D-291, read each from history and logs): the Bash sandbox was restored and every review since round 10 ran under it (check each run's `stderr.log` and `meta.json` `bash_sandbox_runtime`); full reviews on the next candidates; a new candidate was frozen twice so that record fixes lie inside it (the closure rule needs the fix commit to be an ancestor of the verifying round's frozen source commit); a validator change the user approved (D-291) lets a later sidecar re-list an earlier finding with its original reporter; the orchestrator made edits to `tools/gates/lib/rules.mjs`, `tools/agents/run-agent.sh`, `tools/agents/run_meta.py` and `tools/release/secret-allowlist.json` (D-290, D-291; judge them and the allow-list entries, including that one entry's justification was inaccurate, F-DG7-1271); an orchestrator-authored sidecar `docs/delivery/reviews/DG7/round-13/domain-reviewer.findings.json` exists (disclosed in D-290, a verbatim copy of an existing finding); killed runs of rounds 5 and 15 are kept as `-orphaned` where committed and some untracked partial directories of round 5 were deleted before commit (F-DG7-1155, accepted); the mistyped first batch of `fix_revision` ids (disclosed in D-288, see `history[].note` of seven findings). Decide whether the gate may pass, and say it plainly. If you cannot waive something, the gate is BLOCKED with the exact condition.

## Candidate

- **candidate_id:** `sha256:eac196a18471e17a75e1e9fcd8c0c39601f46554ba35667dfdcfea1a00ffe28b` (3160 files). Verify with `node tools/gates/candidate.mjs --stage DG7 --diff` (must say `matches: true`) on a complete clone (`git rev-parse --is-shallow-repository` must say false). After the freeze only meta-excluded records may have changed (assignments, reviews, runs, test evidence, `findings.json`, `stages.json`, `progress.md`); `decisions.md`, `environment.md` and `tools/**` equal their content at the freeze. Product tree outside `tools/` and `docs/delivery` is byte-identical to round 5's (`git diff 453af0ead ea6fe389926320adae778cad6fc9afc20144d7b9 -- . ':!docs/delivery' ':!tools'` is empty).
- **manifest:** `docs/delivery/candidates/DG7/eac196a18471e17a.manifest.json`; **source_commit:** `ea6fe389926320adae778cad6fc9afc20144d7b9` (record the full id).
- **Clones, not worktrees.** Work in a `git clone --no-local` under your private `$TMPDIR`. Never run `git worktree add` (D-082).
- **Node:** 22.23.5 at `/opt/node22/bin` (Node 24 absent; say so). Delete your own scratch clones as you go; disk has been a problem.

## The gate's specialist reviews (all on this candidate, round 16)

- domain-reviewer: `docs/delivery/reviews/DG7/round-16/domain-reviewer.json` (PASS).
- code-security-reviewer: `docs/delivery/reviews/DG7/round-16/code-security-reviewer.json` (PASS).
- qa-verifier: `docs/delivery/reviews/DG7/round-16/qa-verifier.json` (PASS).
Acceptance records: round 8 (domain, qa), round 14 (domain), round 17 (domain). Earlier rounds 1 to 15 are in `stages.json` `review_rounds`.

## Audit (all of it, independently)

1. **Clone and identity.** As above. `node tools/gates/validate.mjs --historical --stage DG6` passes, and DG5 to DG0.
2. **Independence and provenance.** Each gate record's `invocation_reference` resolves to a real, distinct, successful (exit 0), sandboxed run started after the candidate froze; each run's `sandbox.json` matches `meta.process_sandbox_sha256`; its `stderr.log` has no 'Sandbox disabled ... WITHOUT sandboxing'; no reviewer implemented any DG7 requirement; no run reports a non-empty `external_config_changed`.
3. **Verdicts.** The three records are PASS on this candidate, each `source_commit` is the full 40-hex id, each a full review.
4. **Findings.** Every DG7 finding in `findings.json` is CLOSED_VERIFIED by a non-owner with a full 40-hex `fix_revision` that is a commit object and an ancestor of the verifying round's `source_commit`, of the verifying run's start and of this candidate; except the five Low accepted observations, which you accept or reject (rejecting makes the gate BLOCKED). `findings.json` `acceptance` blocks (rationale, owner, `accepted_by`) are mirrored by the orchestrator AFTER your sidecar; say in your record which roles' sidecars accept each finding so that the mirror is exact.
5. **Write-once.** Nothing under `docs/delivery/reviews/DG7`, `runs/DG7`, `candidates/DG7` or `assignments/DG7/round-*` was ever deleted or rewritten in this branch's history; the validator's write-once check reports nothing.
6. **Incidents and orchestrator decisions.** Judge each (see History above).
7. **Requirements.** Each of the 54 `final_gate=DG7` requirements below is in qa's or domain's `requirements_checked`, and `node tools/gates/validate.mjs --register DG7` passes.
8. **Decisions.** D-242 to D-291 (and the progress.md notes) are recorded with rationale. Quote, do not paraphrase.
9. **Evidence honesty.** Every specialist record discloses and explains each non-zero exit, failed test or timeout in the logs it cites. Grep the cited logs yourself.
10. **Product vs engineering gates.** G1 to G6 are business approvals: nothing grants a real business, Finance or IT approval, and nothing ties G1 to G6 to DG0 to DG7. Demo data is synthetic and labelled. Brand tokens are provisional; nothing claims official PMI status or certification.

**The 54 DG7-final requirements:** `REQ-DLV-005`, `REQ-DLV-008`, `REQ-DLV-009`, `REQ-DLV-010`, `REQ-DLV-011`, `REQ-DLV-012`, `REQ-DLV-014`, `REQ-DLV-018`, `REQ-DLV-021`, `REQ-DLV-024`, `REQ-DLV-027`, `REQ-DLV-028`, `REQ-DLV-030`, `REQ-DLV-031`, `REQ-DLV-039`, `REQ-DLV-040`, `REQ-DLV-041`, `REQ-S01-001`, `REQ-S01-006`, `REQ-S02-003`, `REQ-S02-005`, `REQ-S16-008`, `REQ-S16-009`, `REQ-S16-024`, `REQ-S16-031`, `REQ-S16-033`, `REQ-S17-004`, `REQ-S19-001`, `REQ-S19-002`, `REQ-S19-003`, `REQ-S19-005`, `REQ-S19-007`, `REQ-S19-008`, `REQ-S19-009`, `REQ-S19-010`, `REQ-S19-011`, `REQ-S19-012`, `REQ-S19-013`, `REQ-S19-014`, `REQ-S19-015`, `REQ-S19-016`, `REQ-S19-017`, `REQ-S19-018`, `REQ-S19-019`, `REQ-S20-018`, `REQ-S20-019`, `REQ-S20-023`, `REQ-S20-026`, `REQ-S20-027`, `REQ-S20-028`, `REQ-S20-031`, `REQ-S21-002`, `REQ-S21-003`, `REQ-S21-004`.

## Records

Write these with Write/Edit only:

- **Your audit record:** `docs/delivery/reviews/DG7/round-18/release-auditor.json`. Mirror `docs/delivery/reviews/DG7/round-9/release-auditor.json`. `assignment` = exactly `docs/delivery/assignments/DG7/round-18/release-auditor.md`; `reviewer_role: release-auditor`, `round: 18`, `stage_id: DG7`; `source_commit` = the full id above.
- **Your sidecar:** `docs/delivery/reviews/DG7/round-18/release-auditor.verifications.json`: one entry for each of the five accepted findings (`result` PASS + `status_after` ACCEPTED_OBSERVATION, or FAIL + OPEN), with your rationale. **If your record lists a finding in `findings`, write the matching `release-auditor.findings.json` sidecar with it as a NEW finding of yours (reported_by `release-auditor`); do not list an existing finding id in `findings`.**
- **The gate record:** `docs/delivery/gates/DG7.json` (it currently holds the round-9 BLOCKED record; replace it). Mirror `docs/delivery/gates/DG6.json` key for key. `reviews` = the three round-16 records; `release_audit` = your round-18 record; `accepted_observations` = the five findings if you accept them; `manifest_path` as above; `previous_gate: DG6`; `requirements.final_gate_ids` = the 54 above; `decision` = APPROVED only if every item holds, otherwise BLOCKED with `blocking_conditions`.
- **Evidence:** under `docs/delivery/test-evidence/DG7/audit/round-18/`.
- **New findings:** ids F-DG7-1291 to F-DG7-1299.
- **Ports:** below 32768. Your range is 32600-32699.

## Your own evidence cannot exist yet

At the end, run `node tools/gates/validate.mjs --stage DG7`. Report its output and exit code. Record PASS only if every reported error concerns your own in-flight run_id and the acceptance mirror that the orchestrator adds afterwards (list them). Any other error means BLOCKED.
