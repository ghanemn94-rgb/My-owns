# DG7 round 14: code-security source review notes (T-DG7-REV-CS-RG14)

Reviewer: code-security-reviewer, session 47a04d8d-099c-4dee-94b2-d278b46ce76e. Candidate `sha256:663e50842a0abac742c9bd02d65b5ed8b074bfcb8673a8a2d2ddc0f9114e378f`, source `c2c2b35bdcf767db1384df88804b543356cc0ab4`. All data is SYNTHETIC. Nothing here is a business, Finance or IT approval, and nothing here decides DG7.

## 0. Scope of the source review this round

- The product tree is byte-identical to the previously reviewed candidate `21b50574` (source `453af0ead`): `git diff 453af0ead c2c2b35 -- . ':!docs/delivery'` is 0 bytes, and the manifests differ only in `docs/delivery/decisions.md` and `docs/delivery/environment.md` (00 log).
- So the line-level source review of my role's round 11 (`docs/delivery/test-evidence/DG7/code-security/round-11/12-code-review-notes.md`) applies unchanged to this code. I re-ran the behaviour (suites, logs 02-13) rather than trusting it. This round I also did a fresh pass over the injection sinks of the P7 diff (`git diff d8868b2a5..c2c2b35`, 189 non-test source files; 15 log).

## 1. Raw SQL in the P7 diff (fresh pass)

- `packages/db/src/transfer/import.ts:577,584`: the sequence name comes from `pg_get_serial_sequence(quote_ident(...))`, which returns a quoted, qualified name. The column and table names go through `quoteIdent`. Both come from the target's catalogue, not the package.
- `import.ts:336-338`: the raw `WHERE id = ANY('{...}'::uuid[])` is built from ids the database returned (`SELECT id::text FROM audit_event WHERE id = ANY($1::uuid[])`, `:324-326`), not from package text.
- `packages/db/src/transfer/reconcile.ts:100-111`: `seq <= M` uses a BigInt, and the `present` ids are checked against a strict UUID regex (`:82`, `:103`) before they go into the raw clause.
- `apps/worker/src/handlers/retention/archive.ts:89,198-217`: the identifiers are double-quote escaped (`ident`), the column kinds come from `pg_attribute`, and the table, key and age columns come from `retention_table_class`, which `mth_app` cannot write (round 11 §4). The period and run id are bound parameters.
- `apps/api/src/modules/transfer/attachments.ts:277-280` and `packages/db/src/transfer/export.ts:200-203`, `table-digest.ts:45-48`: identifiers are quoted. The table and column names come from the catalogue plan.
- No `eval`, `new Function`, `shell: true`, `dangerouslySetInnerHTML` or `innerHTML` was added in non-test P7 source. The one `new Function` match is a comment in `architecture.testkit.ts:98`.

## 2. F-DG7-1211 (new): the history secret scan fails at the candidate

See the finding sidecar. In short:
- `tools/release/secret-scan.mjs:39` S2 matches `<scheme>://<user>:<password>@`.
- The shared `mask()` (`tools/release/lib/patterns.mjs`) prints `[<RULE>:<prefix>…]`, which contains a colon.
- `scan-assets.mjs` masks the owner word in a URL's user-only userinfo, giving `[R2` + `:` + `user…]` before the `@`. S2 then reads `[R2` as the user and `user…]` as the password.
- `OWN_MASK` (`:53`, A1.2) only exempts a password that *starts* with `[S<digit>:`. So it misses this shape, and the same shape with an `[S2` prefix too (05d/05f logs).
- My own round-11 evidence log `07i-scan-assets-direct.log`, committed in `ed2d51cf3`, quotes 30 such lines. Since then `--scope history` exits 1 at every descendant, including the frozen source `c2c2b35` (05b/05c logs: `453af0ead` PASS, `0689705f0` (parent) PASS, `ed2d51cf3` FAIL, `c2c2b35` FAIL). T-G2 fails (11 log), and so would the CI `secret-scan` job that every product job `needs`.
- I disclose that the offending blob is evidence written by my own role in round 11.

## 3. F-DG7-1212 (new): the validator's "Bash-sandboxed run" binding checks settings, not the runtime

- `tools/gates/lib/rules.mjs:330-343` says that gate records "must come from runs whose Bash was OS-sandboxed". It checks only `settings.json` (`enabled`, `failIfUnavailable`, `allowUnsandboxedCommands: false`).
- `tools/agents/run_meta.py:142-143` derives `meta.bash_sandbox` from the same settings.
- `run-agent.sh:49-50` preflights `bwrap` and `setpriv`, but not `socat`.
- Nothing reads the runtime's "Sandbox disabled: ... socat not installed" line (`grep -i 'disabled|socat'` over `tools/agents` and `tools/gates/lib` finds nothing).
- The stage validator run of this round (14b log) rejects the round-5/7 records only because they predate the freeze and because of the exit code. It raises no sandbox complaint for runs whose stderr says the Bash sandbox was disabled (00 log lists 8 such runs).
- The F-DG7-1154 incident (five review rounds unsandboxed) was caught only by an auditor's manual grep. If `socat` (or another sandbox dependency) goes missing again, the gate tooling would again accept records from unsandboxed runs.

## 4. F-DG7-1191 (judged fresh, not mine to verify)

`progress.md` l.7 ("Current checkpoint") now states the actual DG7 state: candidate 21b50574 with rounds 10-12 PASS, the round-9 BLOCK, F-DG7-1151 to 1155 and 1191 open, the round-13 FAIL and D-289. It also gives the actual next action: freeze round 14, three full reviews, verify 1151-1154 and 1191, accept 1155, re-audit, then A28 only if APPROVED. The D-288 note (l.178) now says "superseded by D-289". In my judgment the defect as reported is repaired at HEAD. The verification belongs to its reporter or another specialist.

## 5. Observations carried, not findings

- The restore step-1 symlink hardening (round 11 P8) is still an observation. It fails closed at R7.
- The `secret-scan` `skipped-size` rule: 0 skipped in this round's scans.
