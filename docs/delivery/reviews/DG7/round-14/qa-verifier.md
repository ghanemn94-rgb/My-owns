# DG7 round 14: qa-verifier narrative (T-DG7-REV-QA-RG14)

**Run:** `DG7-T-DG7-REV-QA-RG14-qa-verifier-20261130T164558Z-b203d2cd`, with the Claude Code Bash sandbox active. The text "socat not installed" did not appear.

**Verdict: FAIL.**

## Candidate

- Candidate `sha256:663e50842a0abac742c9bd02d65b5ed8b074bfcb8673a8a2d2ddc0f9114e378f`, 3160 files.
- Source `c2c2b35bdcf767db1384df88804b543356cc0ab4`; HEAD at the start was the freeze commit `4b01473b2`.
- It differs from `21b50574` only in `decisions.md` (D-287 to D-289) and `environment.md` (the container-rebuild row). The product tree is byte-identical to `453af0ead`.

## The product passes everything again

| Area | Result |
|---|---|
| Build and static checks | All exit 0 |
| Unit tests | 3056 + 2199 + 259 passed (2 skips by design) |
| Integration (locale unset) | 4696 passed, 8 explained skips, 1 todo |
| Integration (`tests/qa`, C.UTF-8) | 489 passed |
| Product e2e, en + ar | 572 passed; the 2 skips ran on the demo stack |
| Root acceptance specs | 288 passed, 18 by-design axe skips; loopback-only connections |
| Demo A02 | 12/12 |
| A18 | Archive carries `663e5084`; transfer drill D0–D11 PASS; harness 10/10 |
| Offline drill | 10/10 |
| A19 restore drill | R1–R9 PASS |
| Backup/restore tests | 23 passed, 3 explained skips; my regression tests 2/2, 6/6, 8/8 |
| A26 regression test | 7/7 |
| A27 re-drill | Met |
| Dictionary and production init | PASS |
| Handover tools | PASS; OpenAPI coverage 965 operations |
| Validator tests | 60/60 |

The container half (host run, Compose drills rg3b, rg4c and rg5) was judged from the orchestrator's logs, not re-run.

## Verification of F-DG7-1191

F-DG7-1191 is **CLOSED_VERIFIED**:

- the progress.md checkpoint now states the real DG7 state and next action;
- D-288's "round 11" line is marked superseded;
- F-DG7-1151 to 1155 are imported into findings.json and listed as open.

## New findings (all about the delivery records around the candidate)

**F-DG7-1221 (Medium, mandatory, blocking).** The history secret scan fails on this candidate's own source.

- `secret-scan.mjs --scope history` at `c2c2b35bd` reports 30 S2 hits, and the candidate's test T-G2 fails (31/32).
- All hits are in `test-evidence/DG7/code-security/round-11/07i-scan-assets-direct.log`, committed in `ed2d51cf3` after `453af0ead`. That log quotes example `user:password@` URLs from third-party package docs (fast-uri, nodemailer, pg-boss).
- No real secret is exposed. But REQ-S16-031's A18 scan does not pass as executed, and CI's history step would fail.
- The likely repair is allow-list entries in `tools/release/secret-allowlist.json`. That is a candidate file, so it needs a new freeze. The freeze checks should also scan reviewer evidence before it is committed.

**F-DG7-1222 (Medium, blocking).** The write-once round-13 domain record cannot pass validation.

- It lists F-DG7-1191 in `findings[]` and has no `.findings.json` sidecar.
- `validate --stage DG7` reports this error and will keep reporting it at every gate attempt; no record discloses it.
- The orchestrator must decide on a remedy, as it did for the DG1 precedent (D-056).

**F-DG7-1223 (Low, not blocking).** The DG7 stage history in stages.json is out of order.

- At the freeze, stages.json gives DG7 a FIXING entry stamped 16:50:00Z. The commit that wrote it is from 16:45:54Z, and the entry comes before a REVIEWING entry stamped 16:45:18Z.
- As a result the protocol audit now reports a DG7 C9 "history-out-of-order" hit.

## Disclosures

**Assignment inconsistencies:**
- Node 24 at `/opt/nvm` does not exist; I used Node 22.23.5.
- It gives both 3158 and 3160 files; 3160 is correct.
- It says `round: 7`; the validator requires 14.
- The DG5 round-7 template does not exist.
- "git diff --stat lists only those two files" is literally false: it lists 724 files. Only two of them are candidate files.

**Independence:**
- The first, killed attempt of my A27 re-drill printed the subjects of the orchestrator's round-14 commits for the other reviewers.
- My findings were already formed by then. I withheld the subjects in the kept log and opened none of those records.

**Observation, not raised:** the D-288 disk-cleanup figures differ between progress.md (8 GB, `/tmp`) and decisions.md (30 GB, `/var/tmp`).

No business, Finance or IT approval is granted or implied. Product G6 never implies DG7.
