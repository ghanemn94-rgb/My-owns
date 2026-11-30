# DG7 round 12: qa-verifier narrative (T-DG7-REV-QA-RG12)

**Verdict: PASS** on candidate `sha256:21b505749cd1db683ca4bb93919b63285d2aedb81d47b51fa67d92673b63bdc4` (source `453af0ead`, 3160 files). The record is in `qa-verifier.json` and the evidence in `docs/delivery/test-evidence/DG7/qa/round-12/`.

## Sandbox (D-025, F-DG7-1154)

This run had the Claude Code Bash sandbox. `/tmp` and the delivery records were read-only to my shell, and my run's `stderr.log` contains no 'socat not installed' line, so I did not see that warning. `bwrap --unshare-net` works in this container. The offline drill and the T-B11 transfer drill therefore ran exactly as shipped, without the `unshare -rn` workaround of round 5.

## What I ran (all re-executed in this round, nothing copied)

| Area | Result |
| --- | --- |
| Build, typecheck, lint, OpenAPI lint, no-CDN, format | all exit 0 |
| Unit (`pnpm test`) | 5513 of 5514 pass + 2 skipped by design. The one failure is the qa harness test `a13-child-ready-race`: it timed out at 5036 ms under load ~7 and passes alone 3 of 3 times |
| Integration (whole project) | 475/475 files, 4696 tests, exit 0. The qa acceptance suites again under C.UTF-8: 49/49 |
| e2e, both locales | product 572 pass (287 en / 287 ar); root acceptance 288 pass (18 axe routes NOT SCANNED by design), connection log on loopback only; demo A02 12 pass |
| A18 | one archive (`48d0c60d…`): verify 7/7, T-B11 D0–D11 PASS, harness 10/10 |
| Offline drill | egress probe isolated, 10/10 spec runs, 277 loopback connections, none outside |
| A19 | restore drill R1–R9 PASS (backup 4.8 s, restore 8.6 s); T-E1..T-E15 23 pass + 3 skipped with reason; harness 13/13 |
| A06, A26, A27 | A06 replay 28 + 27; A26 regression 7/7 on the candidate; my A27 re-drill at two checkpoints |
| Tools | validator 60/60, sandbox 6/6, every release-tool and licence file (T-A5 needs the writable store; T-A11 run on an assembled runtime tree, 9/9) |
| Secrets, handover | payload and history scans PASS; handover strict PASS with the rg3 report it is generated from; OpenAPI coverage 965 operations, contract tests 231/231 |
| Container half | judged from the orchestrator's logs (host run 3/3b/3c, Compose rg5 C0–C11 PASS); not re-run (no Docker daemon) |

## Findings

- **F-DG7-1111** (mine, Low): re-verified, **CLOSED_VERIFIED** (`qa-verifier.verifications.json`).
- **F-DG7-1191** (new, Low, not mandatory, not blocking): `progress.md`'s 'Current checkpoint' still states the 2026-11-16 next action. Its D-288 plan names a re-audit as round 11, while `stages.json` records the round-11 code-security and round-12 qa re-runs. Owner: delivery-orchestrator. It is the only maintainer of `progress.md`, and no implementer role in the assignment's list owns it; the findings schema accepts this owner.

## Disclosures

- The assignment says both Node 24 at `/opt/nvm`, which is absent, and "Node 22.23.5 only"; I used 22.23.5. It asks for `round: 7`, but the validator requires the directory's round, so the record says 12. The DG5 round-7 template it names does not exist.
- Playwright ran Chrome 158 (chromium-1243) through a path shim. Nothing was downloaded.
- `pnpm deps:verify` timed out without network. This is the live-registry residual, D-057.
- The protocol audit's three new DG7 C2 hits are heuristic misses on post-freeze review assignments.
- After my verdict was formed, my end-check log printed the subject of the round-11 orchestrator commit ('code-security PASS'). I read nothing else of other reviewers' round-10, 11 or 12 records.

No business, Finance, IT or production approval is granted or implied. Product G6 does not imply DG7.
