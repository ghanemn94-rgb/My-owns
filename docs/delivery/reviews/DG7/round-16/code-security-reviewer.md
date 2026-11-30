# DG7 round 16: code-security-reviewer narrative

**Verdict: PASS**

| | |
|---|---|
| Candidate | `sha256:eac196a18471e17a75e1e9fcd8c0c39601f46554ba35667dfdcfea1a00ffe28b` (3160 files) |
| Source | `ea6fe389926320adae778cad6fc9afc20144d7b9` |
| Session | `73e8f4cb-6b63-409c-8a14-cc8768213e80` |
| Task | T-DG7-REV-CS-RG16 |

## Outcome

- **New finding.** F-DG7-1271 (Low, not mandatory, not blocking). One D-291 history allow-list entry, S2 `2cff303e…`, is justified as a "masked" quote. Its value is in fact the qa probe's unmasked synthetic positive-control password. History matching is value-wide (`secret-scan.mjs:382`). It is not a credential and the payload is unaffected. I accept it as an observation in my verifications sidecar; it still needs a release-auditor acceptance or a repair.
- **F-DG7-1211: PASS, CLOSED_VERIFIED.**
  - `secret-scan --scope history` passes at the source: 37965 files, exit 0.
  - T-G2 passes.
- **F-DG7-1212: PASS, CLOSED_VERIFIED.** The three remedies are present and tested:
  - the socat preflight;
  - `bash_sandbox_runtime`;
  - the validator's rejection of runs that carry the notice. It now rejects the round-5/7/9 records.

## D-291 validator change, adversarial

I ran 8 probes (log 04b). A re-listing:

- cannot change severity, `mandatory_violation`, title or reporter;
- cannot introduce a new id under a foreign reporter;
- cannot precede the original raising;
- cannot reach `findings.json` or closure with altered mutable fields. The error set is identical to having no re-listing.

A gate-round re-listing that no run wrote is still caught by the run binding. `import-findings.mjs` agrees with the validator.

One non-defect observation: the code also admits a same-round re-listing. That matches D-291's wording but not the new code comment.

## Disclosed deviations and anomalies

- HEAD was the freeze commit `bb4e6c91d`, not the source commit. The candidate id was taken as binding, as in round 14.
- The assignment says `round: 7`; I wrote 16, because the validator requires the directory's round number.
- The DG5 round-7 template does not exist.
- The Node 24.21.0 path does not exist. I used v22.23.5.
- The assignment states both 3158 and 3160 files.
- Free disk at my start was 5.1 GB, not about 25 GB.
- The domain reviewer's round-16 record was committed into the shared tree mid-run. I did not open it.
- I did not see "socat not installed".

## Failures in my logs, all explained

- **Release suite (exit 1):** T-A5 hit EROFS on the read-only pnpm store under HOME. It passed on a re-run with a writable store copy.
- **First T-A11 run (exit 1):** my clone's local-path origin made "user" an R2 owner word. It passed after the origin was set to the repository's URL.
- **First integration run (exit 1 after 916/916 passed):** caused by my own concurrent `assemble-runtime.sh`, which prunes `node_modules` in place, as documented. The re-run exited 0.
- **Skips:**
  - 3 in backup/restore: uid 10001 cannot be mapped in the sandbox, and the runner is root;
  - T-A3: bsdtar is absent;
  - 2 nocodegen fuzz tests: by design.
- **unit-web error-boundary lines:** fixture noise in the header-only tests T12 and T14.
- **`validate --stage DG7` (exit 1):** 44 problems, all classified (old gate record, in-flight round, pending re-audit, pending verifications).

No business, Finance, IT or production approval is claimed. Product G6 does not imply DG7.
