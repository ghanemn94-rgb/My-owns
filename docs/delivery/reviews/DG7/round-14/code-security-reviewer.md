# DG7 round 14: code-security-reviewer narrative (T-DG7-REV-CS-RG14)

**Verdict: FAIL.** Two new Medium findings; F-DG7-1154 verified PASS.

Candidate `sha256:663e50842a0abac742c9bd02d65b5ed8b074bfcb8673a8a2d2ddc0f9114e378f` (source `c2c2b35bdcf767db1384df88804b543356cc0ab4`, 3160 files). Session `47a04d8d-099c-4dee-94b2-d278b46ce76e`.

This review grants no business, Finance, IT or production approval, and it does not decide DG7. Product gates G1–G6 and engineering gate DG7 do not imply each other.

## Identity

- The candidate id was recomputed in the repository (3160 files) and in a full clone at `c2c2b35`; `--diff` matches true.
- HEAD is `4b01473b2`, the freeze commit. It differs from the source only in the manifest, the assignments and `stages.json`.
- The product tree is byte-identical to `453af0ead`. The manifests differ only in `decisions.md` and `environment.md`.
- I took the candidate id as the binding identity and disclose the HEAD ≠ source deviation.
- This run had the Bash sandbox. I did **not** see "socat not installed".

## Findings

### F-DG7-1211 (Medium, mandatory, REQ-S16-031)

`secret-scan.mjs --scope history` exits 1 at the frozen source: 30 S2 hits.

- Cause: the shared mask format `[<RULE>:…]` contains a colon. When scan-assets masks the user part of a URL, S2 reads the masked text as `user:password`. The A1.2 own-mask exclusion only exempts a password that starts with `[S<digit>:`.
- The hits sit in my own role's round-11 evidence log, committed in `ed2d51cf3` (bisect: the parent passes, that commit fails).
- T-G2 fails, and so would the CI `secret-scan` job.
- No real secret is involved.
- The repair (the scanner or the allow-list) needs a new freeze.

### F-DG7-1212 (Medium, not mandatory, REQ-DLV-023)

The validator's "Bash-sandboxed run" binding (`rules.mjs:330-343`) and `meta.bash_sandbox` check only the settings, and the runner never preflights `socat`.

- So the F-DG7-1154 class of failure (Bash sandbox silently off) still passes the gate tooling.
- This is the residual of F-DG7-1154 that its stated remedy did not cover.

## Verified

**F-DG7-1154: PASS → CLOSED_VERIFIED.**

- `socat` is installed.
- My shell's egress is refused by the sandbox proxy, and `/tmp` is read-only.
- Runs RG10–RG14 carry no "Sandbox disabled" line.
- `environment.md` and D-288/D-289 record the incident.
- The rg10 probe proves only an agent refusal; the direct runtime evidence carries this point instead.

## Everything else re-run on the clone

| Check | Result |
|---|---|
| Build | exit 0 |
| unit-node | 3056/3056 |
| unit-formula-nocodegen | 259 pass, 2 skips by design |
| unit-web | 2199/2199 |
| P7 integration | 916/916 |
| backup-restore | 23 pass, 0 fail, 3 skips (environmental) |
| transfer drill and dictionary | 83/83 |
| gate tooling | 66/66 |
| licences | 16/16 |
| payload secret scan, claims scan, no-CDN scan | PASS |
| DG1–DG6 historical | PASS |
| register | PASS; 54 ids match |

The fresh pass over the raw-SQL sinks found no injection. The Compose and host evidence was judged on unchanged code (`16d961d03` → `c2c2b35`: no diff in `deploy/`).

The release-tool suite and the protocol audit are in the record.
