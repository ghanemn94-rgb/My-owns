# DG7 gate review: code-security-reviewer (round 16)

Task ID: `T-DG7-REV-CS-RG16`. Stage `DG7` (P7 "Independent transfer and release"). You are the independent code-security-reviewer of the frozen **DG7** candidate. You implemented no DG7 requirement and are read-only to implementation. Requirement ids: the 54 DG7-final rows listed below. Base revision: `ea6fe389926320adae778cad6fc9afc20144d7b9`.

## Candidate

- **candidate_id:** `sha256:eac196a18471e17a75e1e9fcd8c0c39601f46554ba35667dfdcfea1a00ffe28b`. Verify it with `node tools/gates/candidate.mjs --stage DG7` (3158 files) on a complete clone, and with `--diff` against the manifest.
- **manifest:** `docs/delivery/candidates/DG7/eac196a18471e17a.manifest.json`.
- **source_commit:** `ea6fe389926320adae778cad6fc9afc20144d7b9` (record this full id in your record's `source_commit`).
- **Node:** 24.21.0 at `/opt/nvm/versions/node/v24.21.0/bin` (the default PATH resolves 22.22.x; put 24 first).
- **Browser:** pre-installed Chromium (`PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers`). Never run `playwright install`.
- **Ports:** use ports below 32768. **Your range is 32400–32499.** The other two reviewers run at the same time.
- **Previous gates:** DG0–DG6 are APPROVED. `node tools/gates/validate.mjs --historical --stage DG6` must pass (and DG5…DG1).
- **Design and delivery context:** `docs/architecture/p7-plan.md`, `docs/architecture/p7-work-split.md`, ADR-0062 … ADR-0073 with their dated amendments (which win), `docs/delivery/decisions.md` D-242 to D-291, the DG7 handbacks in `docs/delivery/handbacks/DG7/`, QA evidence in `docs/delivery/test-evidence/DG7/qa/`, and the orchestrator evidence in `docs/delivery/test-evidence/DG7/orchestrator/` (host run, prefreeze checks, protocol audit, A26 and A27 drill reports, release notes).
- **The binding acceptance texts** are in `docs/delivery/requirements.csv` (`acceptance`, rows with `final_gate` = DG7). All 412 rows are IMPLEMENTED; 18 DG7 rows rely on the Q19 extension (D-274). Judge each literally; do not treat a disclosed gap as met.
- **Product gates G1–G6 are business approvals inside the product.** They never imply DG0–DG7. Product G6 never implies DG7. No record may claim a business, Finance, IT or production approval.
- **Sandbox limits:** read-only `node_modules` (Vitest needs `--configLoader runner`), no Docker daemon in agent sandboxes (the container half was run by the orchestrator, D-267; judge that evidence, do not mark it PASS yourself unless you re-run it), a disposable PostgreSQL via `tests/qa/support/with-pg.sh`.

## What this round is


Round 16 of the clean DG7 re-gate (D-281, D-291): a **full review of a NEW frozen candidate** (`sha256:eac196a18471e17a75e1e9fcd8c0c39601f46554ba35667dfdcfea1a00ffe28b`, source `ea6fe389926320adae778cad6fc9afc20144d7b9`, 3160 files). Compared with the round-15 candidate `7af76dacdd73394d` (source `e50825082`) it changes: `tools/gates/lib/rules.mjs` and `tools/gates/tests/validator.test.mjs` (a narrow validator change the user approved: a later findings sidecar may re-list a finding an earlier sidecar already raised when `reported_by` is the original reporter's; new findings with a foreign reporter and re-listings with another reporter are still rejected), `tools/release/secret-allowlist.json` (three history-scope entries for the orphaned round-15 qa transcript) and `docs/delivery/decisions.md` (D-291). Confirm with `git diff --stat e50825082 ea6fe389926320adae778cad6fc9afc20144d7b9`. Compared with the round-5 candidate `21b505749cd1db68` the product tree outside `tools/` and `docs/delivery` is byte-identical (`git diff 453af0ead ea6fe389926320adae778cad6fc9afc20144d7b9 -- . ':!docs/delivery' ':!tools'` is empty; confirm). Round 15: domain FAIL (F-DG7-1231: my orchestrator-authored round-13 sidecar can never satisfy the validator; F-DG7-1232: a findings mirror), code-security and qa killed by a container restart before any record (kept as `-orphaned` run directories). Read D-282 to D-291 in `decisions.md` and the D-288 to D-289 notes in `docs/delivery/progress.md`. **Be adversarial about the validator change:** try to use it to launder a changed or invented finding.

**This run must exit 0 and must run with the Claude Code Bash sandbox (D-025).** Check your own output for 'socat not installed' and say in your record whether you saw it. About 25 GB of disk is free; delete your own scratch clones as you go. Full clone (`git rev-parse --is-shallow-repository` false). Node 22.23.5 only. The Compose drill logs (rg3b, rg4c, rg5) are in `docs/delivery/test-evidence/DG7/orchestrator/`; no Docker daemon here, judge the logs. `node tools/gates/validate.mjs --stage DG7` is expected to report problems that belong to the gate record and the audit still to be redone (the gate record on disk is the old BLOCKED one) and to findings still awaiting verification; list every error and say which are not explained by that.

**Verify, as the independent specialist, F-DG7-1211 and F-DG7-1212 (and judge, line by line, the orchestrator edits to `tools/release/secret-allowlist.json`, `tools/agents/run-agent.sh`, `tools/agents/run_meta.py` and `tools/gates/lib/rules.mjs`, D-290 and D-291) on THIS candidate** (write a `code-security-reviewer.verifications.json` sidecar: finding_id, result PASS|FAIL, status_after CLOSED_VERIFIED when PASS or OPEN when FAIL; the note must say what you read or ran). The repairs and their fix commits are in `findings.json` (`fix_revision`). Then judge the whole DG7 candidate in full, as in earlier rounds.

## Your focus

correctness, architecture, authorization, data integrity, concurrency, injection and security of every P7 change: migration manifest/import/export tools and their audit append-only handling, configuration bundle import, the OIDC loopback exception (D-258), secret and asset scanners and their allow-lists (DO-J2, DO-E6), the image bundle and Dockerfile changes (DO-E3/E4), the seal and verify tools. Every mutation needs server-side authorization, validation, optimistic concurrency and an audit event, each covered by tests. Decimal money; Unknown/Stale never zero or green; Arabic RTL and English LTR. Never report a check as passed that did not run.

## Requirements to check (record EXACTLY these, 54)

- `REQ-DLV-005`
- `REQ-DLV-008`
- `REQ-DLV-009`
- `REQ-DLV-010`
- `REQ-DLV-011`
- `REQ-DLV-012`
- `REQ-DLV-014`
- `REQ-DLV-018`
- `REQ-DLV-021`
- `REQ-DLV-024`
- `REQ-DLV-027`
- `REQ-DLV-028`
- `REQ-DLV-030`
- `REQ-DLV-031`
- `REQ-DLV-039`
- `REQ-DLV-040`
- `REQ-DLV-041`
- `REQ-S01-001`
- `REQ-S01-006`
- `REQ-S02-003`
- `REQ-S02-005`
- `REQ-S16-008`
- `REQ-S16-009`
- `REQ-S16-024`
- `REQ-S16-031`
- `REQ-S16-033`
- `REQ-S17-004`
- `REQ-S19-001`
- `REQ-S19-002`
- `REQ-S19-003`
- `REQ-S19-005`
- `REQ-S19-007`
- `REQ-S19-008`
- `REQ-S19-009`
- `REQ-S19-010`
- `REQ-S19-011`
- `REQ-S19-012`
- `REQ-S19-013`
- `REQ-S19-014`
- `REQ-S19-015`
- `REQ-S19-016`
- `REQ-S19-017`
- `REQ-S19-018`
- `REQ-S19-019`
- `REQ-S20-018`
- `REQ-S20-019`
- `REQ-S20-023`
- `REQ-S20-026`
- `REQ-S20-027`
- `REQ-S20-028`
- `REQ-S20-031`
- `REQ-S21-002`
- `REQ-S21-003`
- `REQ-S21-004`

## Evidence honesty (DG2 round-21 audit condition 1, binding)

- In your record, report every non-zero exit, failed suite, hook timeout, skipped or flaky test, or error line that appears in any log you cite. Explain each one, whatever its cause, in the check's `actual`.
- A check whose evidence holds an unexplained failure cannot be PASS.
- A probe that exits non-zero "by design" must say exactly which assertions failed and why.

## Environmental residuals: NOT BLOCKED gate checks

Record each of these as PASS on the offline/config surface, and note the residual. A BLOCKED check fails the gate round.
- Live registry: REQ-DLV-042 AC-1, D-057.
- Live CI: REQ-DLV-025 A24, D-058.
- Keycloak and a real enterprise IdP: D-049. The OIDC clauses are tested against the bundled test issuer (REQ-S16-007); the SAML broker is documented, not run.
- External systems: no real Mobily system, mail server, messaging service or AI provider is reachable. Connectors, outbound writes, notification channels and the assistant are exercised through their test adapters and the shipped "disabled" configuration (ADR-0055, ADR-0054, ADR-0059).
- Production capacity: the REQ-S20-029 and REQ-S20-030 targets are provisional engineering targets measured on one sandbox host, not verified Mobily capacity (the register notes).

## Record format (MANDATORY)

Write `docs/delivery/reviews/DG7/round-16/code-security-reviewer.json` with these fields:

- `assignment` = exactly `docs/delivery/assignments/DG7/round-16/code-security-reviewer.md` (bare path);
- `candidate_id` as above; `source_commit` as above;
- `reviewer_role: code-security-reviewer`, `round: 7`, `stage_id: DG7`;
- `checks_run[]`, each `{id, environment, procedure, expected, actual, exit_status (int), result (PASS|FAIL|BLOCKED), evidence[]}`;
- `requirements_checked[]`: exactly the ids listed above;
- `findings[]`: only the ids of NEW findings (strings);
- `verdict`: PASS only if all four hold:
  - every requirement you check is verifiable with evidence;
  - every failure in the logs you cite is disclosed and explained;
  - nothing Critical, High or mandatory is unresolved;
  - you raised no finding you consider blocking.

Mirror the field set of `docs/delivery/reviews/DG5/round-7/code-security-reviewer.json`. Put your evidence under `docs/delivery/test-evidence/DG7/code-security/round-16/`.

## Finding record format: STRICT (use YOUR id range only)

- **Your id range for any NEW finding:** **F-DG7-1271 to F-DG7-1279**, used in order. Never use another id. The other reviewers have their own ranges.
- **The sidecar.** If you raise findings, write `docs/delivery/reviews/DG7/round-16/code-security-reviewer.findings.json` = `{ "schema_version": 1, "findings": [ ... ] }`. If you raise none, set `findings: []` and write no sidecar.
- **Each finding object has EXACTLY these keys, and no others.** `locations` is NOT allowed:
  - `id`;
  - `stage_id` ("DG7");
  - `requirement`;
  - `severity` (Critical|High|Medium|Low);
  - `mandatory_violation` (bool);
  - `title`, `reproduction`, `expected`, `actual`;
  - `evidence` (array of repository paths);
  - `reported_by` ("code-security-reviewer");
  - `reported_in` ("docs/delivery/reviews/DG7/round-16/code-security-reviewer.json");
  - `owner` (an implementer role: backend-workflow-engineer | kpi-benefits-engineer | frontend-ux-engineer | solution-architect | transformation-analyst | devops-engineer);
  - `status` ("OPEN");
  - `history` (`[{at, status:"OPEN", note}]`).

**Severity guidance.**
- **High or mandatory** is a broken acceptance criterion, a security or authorization hole, a wrong financial result, or a business approval that can be fabricated or bypassed.
- **Medium** must be repaired before the gate (D-192): it cannot be accepted as an observation. Use it for a real defect with a bounded effect.
- **Low** is cosmetic, or a documentation drift with no behavioural effect.
- Be precise. An observation you do not consider a defect belongs in a check's `actual`, not in a finding.
