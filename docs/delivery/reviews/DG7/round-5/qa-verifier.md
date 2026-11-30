# DG7 round 5: qa-verifier narrative (T-DG7-REV-QA-RG5)

Candidate `sha256:21b505749cd1db683ca4bb93919b63285d2aedb81d47b51fa67d92673b63bdc4` (3160 files), source commit `453af0ead2314312445b7ffb570a9256364f1462`. The JSON record `qa-verifier.json` is authoritative. This file summarises it.

**Verdict: PASS.**

- F-DG7-1111, which I reported in round 4, is repaired on this candidate. I verified it and closed it.
- I raise one new Low finding, F-DG7-1141. It does not block the gate.
- Nothing is Critical, High or mandatory.
- The `round` field is 5, not the 7 the assignment's format section names: the validator requires it to match the `round-5` directory.

## Verification (as the reporter)

| Finding | Result | Why |
| --- | --- | --- |
| F-DG7-1111 | PASS, CLOSED_VERIFIED | ADR-0066 Amendment 3 (SA-ADR74) records DO-D14 as built. It covers `--evidence-owner`, the default owner, step 5's `chown` and `0700`/`0600`, the R7 owner fields, the `.backup-state` listing with its refusals, and A2.6/residual 9 restated from rg4/rg4b/rg4c. Guide §8 records rg4c. Every claim matches the code and my runs. |

**The ADR still lags DO-D15.** Amendment 3 predates DO-D15, so A3.3 and residual 11 still call the symlink rule and the non-root pre-check "not built". That is the domain reviewer's F-DG7-1121. I saw it by accident at the start of my run (see the independence declaration). I concur it is Low and raise no duplicate.

## New finding

**F-DG7-1141 (Low, solution-architect, REQ-S16-009).** The npm registry is now reachable through the sandbox proxy, so `pnpm deps:verify` really ran against it. It exits 1 on three rows:

- **A false peer failure.** typescript 6.0.2 "does not satisfy" typescript-eslint's `>=4.8.4 <6.1.0`. The script compares major versions only.
- **Two licence rows.** MIT-0 and `MIT OR GPL-3.0-or-later` are flagged, although the licence inventory and D-146/D-197 accept both.

The REQ-S16-009 acceptance itself is met: the lockfile pins and the inventory carry licences and procurement flags.

## The DO-D15 repair (F-DG7-1101, code-security's finding)

My independent test `qa-dg7-rg5-restore-symlink-root.test.mjs` passes 8/8:

- a chain of two links;
- a relative link to a `0755` directory, which is normalised;
- a trailing slash;
- a link to a non-empty directory: refused with exit 2 before the database is touched;
- a dangling chain: refused with exit 2;
- the non-root pre-check, executed through an `id` shim in three cases, each exit 2 with nothing written. T-E15d itself never runs as root.

My round-3 and round-4 tests still pass (2/2 and 6/6).

## Everything else on this candidate

**Gate checks**

- Validators: DG6…DG0 historical, the pipeline and reconcile pass.
- `--stage DG7` fails only because the gate record does not exist yet.

**Build and tests**

- Build and static checks pass.
- Unit tests, in both locales: 3050, 2199 and 259 tests pass. One file lacked its input in my sparse clone; it passes alone 6/6.
- Integration: 4696 passed, 8 skipped, 1 todo, the same counts as round 4.
  - One file's teardown timed out at host load 12–14. All its tests passed, and it passes alone 5/5.
  - The `tests/qa` integration files pass again with C.UTF-8 (489).
- e2e, in English (LTR) and Arabic (RTL):
  - Product: 572 passed.
  - Root acceptance: 288 passed. The 18 axe skips are by design. The connection log shows only loopback destinations.
  - Demo: 10 passed. Keyboard walkthrough: 2 passed.
  - Offline drill: 10 of 10 spec runs passed, isolation effective, connection log loopback only.

**Drills**

- A18, on one archive (`9c7d12a6…`): verify PASS, D0–D11 PASS, harness 10/10.
- A19, container-free: R1–R9 PASS.
- A06 28/28 and 27/27; A26 7/7; the A27 re-drill (K9–K13) and the stale-review drill pass; dictionary/init pass.

**Tool tests and release checks**

- Secret scans pass. The handover checks pass against the rg3 report that `known-limitations.md` is generated from.
- My protocol audit has 279 hits, all disclosed, the same as the orchestrator's rg4 report.
- Tool suites: validator 60, deploy 125 and transfer-drill 70 pass. Release and licence tests: 477 of 479 pass (2 skipped), and T-A11 passes on my assembled runtime tree.
- The sandbox suite failed 5 of 6 tests because of the container's bwrap restriction. In the clone, with a user namespace, it passes 6/6.

## Environment changes after the container rebuild (D-287), all disclosed

- **Node.** v24.21.0 is gone. I used `/opt/node24` (v24.22.3).
- **Chromium.** `/opt/pw-browsers` holds chromium-1243 (Chrome 158), not the pinned 1194.
  - All e2e ran on Chrome 158, through symbolic links in `$TMPDIR/pwb`. Nothing was downloaded.
  - The failed first attempts are kept.
- **bwrap.** It refuses `--unshare-net` without a user namespace.
  - A18 and the tool tests ran with a wrapper that adds `--unshare-user`.
  - The offline drill ran its own inner mode under `unshare -rn`.

## Not re-run by me

- **Compose rg5 C0–C11 and the D-267 host run.** I judged them from the orchestrator's logs, because there is no Docker daemon here. rg5 ran on `16d961d03`, which differs from the candidate only in `decisions.md`.
- **Live CI.** Not run (D-058).

## Approvals

No business, Finance or IT approval is claimed. Product G6 never implies DG7.
