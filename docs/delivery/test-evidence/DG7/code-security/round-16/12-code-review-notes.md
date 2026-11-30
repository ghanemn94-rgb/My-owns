# DG7 round 16: code-security source and diff review notes

Reviewer: code-security-reviewer. Task: T-DG7-REV-CS-RG16. Session: 73e8f4cb-6b63-409c-8a14-cc8768213e80.
Candidate: sha256:eac196a18471e17a75e1e9fcd8c0c39601f46554ba35667dfdcfea1a00ffe28b. Source: ea6fe389926320adae778cad6fc9afc20144d7b9.

## 1. Scope of the change

- The round-15 manifest (7af76dac) and this manifest (eac196a1) both have 3160 entries. Nothing was added or removed.
- Exactly four entries changed (log 00):
  - `docs/delivery/decisions.md`
  - `tools/gates/lib/rules.mjs`
  - `tools/gates/tests/validator.test.mjs`
  - `tools/release/secret-allowlist.json`
- Product tree: `git diff 453af0ead ea6fe389 -- . ':!docs/delivery' ':!tools'` is 0 bytes.
- The fix commits ff233fdf0 (D-290) and b1a03524f / ea6fe3899 (D-291) are ancestors of the source.

## 2. tools/gates/lib/rules.mjs (D-291, user-approved), line by line

Lines 498-503 of `collectRaisedFindings`: the reporter check `f.reported_by !== sidecar[1]` is relaxed when
`raised.get(f.id)` already exists and its `finding.reported_by === f.reported_by`.

- `raised` is filled only on the FIRST sight of an id: rounds in ascending numeric order, files sorted within a round.
- A first sight still requires `reported_by === sidecar role`, so the earliest version always comes from a matching
  slot.
- The immutable-field check (`stage_id`, `requirement`, `severity`, `mandatory_violation`, `title`, `reported_by`)
  still runs against the earliest version.
- `findings.json` is compared to the earliest version only.

Adversarial probes (04a/04b, 8/8 as expected):

| Case | Probe | Result |
|---|---|---|
| B | Foreign re-listing that downgrades severity, mandatory_violation or title | Rejected (3 errors) |
| C | Foreign re-listing with changed mutable fields (reproduction, expected, actual, evidence, owner, status CLOSED_VERIFIED, reported_in, a "laundered" history) | Zero effect: the error set is identical to no re-listing. The earliest version wins; nothing reaches findings.json or closure. |
| D | Re-listing placed in an earlier round than the original raising | Rejected |
| E | Invented id in a foreign slot | Rejected. Under the slot's own role it is only an extra unresolved finding ("missing from findings.json"), which is pre-existing behaviour, and it can only add obligations. |
| F | Gate-round re-listing that no run wrote | Rejected by the run binding (lines 461-467) |
| G | Re-listing whose reporter is changed to the slot's role | Rejected (immutable reported_by) |

Observation A (not a defect): the code accepts a re-listing in the SAME round, in a sidecar processed after the
original in file order. The new comment says "an earlier round's sidecar", but D-291 says "an earlier sidecar". The
effect is the same as a later-round re-listing (case C): nothing changes.

`import-findings.mjs` skips already-imported ids before its reporter check (line 42-45), so the import tool and the
validator agree. This does not repeat the F-DG7-1232 class of defect.

Conclusion: the change cannot launder a changed or invented finding. Historical DG0-DG6 still PASS (log 01).

## 3. tools/release/secret-allowlist.json

- D-290 (F-DG7-1211): four history-scope entries for the round-11 07i log. Their values are masked scan-assets quotes.
- D-291: three history-scope entries for the orphaned round-15 qa transcript. Hits, classified without printing the
  values (log 05c):
  - S2 cdbd014c and S3 c8acf362: masked (ellipsis and mask bracket).
  - S2 2cff303e: **unmasked**, 13 characters, shape aaaaaa9aaaaaa. It is the qa probe's synthetic positive-control
    password, written into a scratch file named `d-real-password.txt` by the qa script, which itself redacts it with
    sed. It is not a real credential. It occurs nowhere else in the tree outside `docs/delivery/runs` (git grep -F).
- The shared `reason` text says the transcript "quotes, in masked form, the scan probes". That is false for 2cff303e.
- `secret-scan.mjs:382` ignores `path` in history scope, so each entry allows its value anywhere in history (the A1.3
  breadth). The 2cff303e entry therefore allow-lists that literal value-wide in history. The payload scope is
  unaffected.
- This is raised as F-DG7-1271 (Low, not mandatory): an inaccurate justification on a security control's allow-list,
  with no behavioural effect on any shipped artefact.

## 4. tools/agents/run-agent.sh, run_meta.py, tools/gates/lib/rules.mjs (D-290, F-DG7-1212)

- `run-agent.sh:50`: socat preflight, exit 65. It sits next to the existing bwrap and setpriv preflights.
- `run_meta.py:145-152`: `bash_sandbox_runtime` is `disabled` when stderr.log contains "Sandbox disabled" or "WITHOUT
  sandboxing", `active` otherwise, and `unknown` when stderr.log is missing.
- `rules.mjs:342-347`: rejects `meta.bash_sandbox_runtime === "disabled"` and, independently, any stderr.log of the run
  that contains the notice. The regex matches the real CLI notice in the round-7 stderr.log.
- The current DG7 validation rejects the round-5/7/9 records for exactly this reason (log 02).
- Residuals (not defects):
  - Detection depends on the CLI's notice wording.
  - A missing stderr.log gives `unknown`, which is accepted. run-agent.sh always creates the file (`2>` redirect), and
    `docs/delivery/runs/DG7` is write-once once committed (`checkWriteOnce`).
- This run's own stderr.log has no notice. socat and bwrap are present, /tmp is read-only and egress is refused.

## 5. Product spot checks (tree byte-identical to the round-5/7/11/14 reviews)

- OIDC loopback exception (D-258): `secureIssuerAllowed` allows a plain-http issuer in production only for localhost,
  127.0.0.1 or [::1]. The `LOOPBACK_HOSTS` set is exact-match, so `localhost.` and other names fail closed.
  `enableNonRepudiationChecks` is on.
- Config bundle routes: `config_bundle.export` and `config_bundle.import` permissions, If-Match on validate and commit,
  a body limit, and a transactional commit with the stored object read and hashed before the transaction.
- Migration import (`tools/migration/import.mjs`): a verify report is required when attachments exist. A report from
  another package, or with a wrong count, is refused (`attachment-report.ts`). Mismatches are passed to mth-db (exit 4).
  The tool never writes delivery records.
- `assemble-runtime.sh` prunes `<workspace>/node_modules` in place. This is documented (header line 11: "use a
  disposable copy"). My own concurrent run on the test clone caused the exit 1 at the end of my first integration run
  (log 10), not a product defect.
