# DG7 round 11: code-security source review notes (T-DG7-REV-CS-RG11)

Reviewer: code-security-reviewer, session 945fb384-8faf-447b-9398-045620a01606. Candidate `sha256:21b505749cd1db683ca4bb93919b63285d2aedb81d47b51fa67d92673b63bdc4`, source `453af0ead2314312445b7ffb570a9256364f1462`. P7 diff base: the approved DG6 source `d8868b2a5c074b13c04693a88644c25ef2792583` (`git diff d8868b2a5..453af0ead`: 6401 files; 330 outside `docs/`). The line numbers below are those of the candidate at `453af0ead`. I read the code in a disposable clone, which I have since deleted. All data is SYNTHETIC. Nothing here is a business, Finance or IT approval, and nothing here decides DG7.

## 1. restore.sh (F-DG7-1101 re-verification; ADR-0066 A3.2/A3.3)

- `deploy/scripts/restore.sh:146-152`: a symbolic-link `--target-evidence-path` is resolved once with `readlink -e`. A dangling link, or a link to a non-directory, is refused with exit 2 before step 4.
- `:153-159`: an existing root must be empty. It is re-resolved, and the default owner comes from `stat -L` of the resolved directory.
- `:164-169`: for a non-root runner, another owner, or an existing root the runner cannot write, is refused with exit 2 before step 4.
- `:191-212` (copy-in, chown, chmod) and `:265-267` (the R7 counts and the owner) all use the resolved path.
- The behaviour was re-run: suite 23 pass, 0 fail, 3 stated skips (02 log). My probes, 8 of 8 (03 log): P1 a relative chain of two links, with a trailing slash, a name with spaces and a 0755 target (the round-4 failure case), passes R7 with `groupOrOtherBits` 0. P2 a missing root below a symlinked parent passes. P3 a link to a non-empty directory gives exit 2 and 0 tables. P4 a dangling link gives exit 2 and nothing is created. P5 to P7 run as non-root uid 1000 in a user namespace: a symlinked root restores with R7 PASS and owner 1000:1000; another owner gives exit 2 and 0 tables; a 0500 root behind a link gives exit 2 and 0 tables. A sibling of the target is untouched (P1).
- **Observation (not a finding), P8.** I copied the set and planted an **unlisted symbolic link** `evidence/retention/planted-link -> /etc/hostname`, then restored with the original `--manifest-sha256`.
  - Step 1's "no unlisted file" scan (`:116-118`, `find . -type f`) does not see a symbolic link, so the package checks pass.
  - `cp -R` (`:197-200`) copies the link as a link. Nothing is written outside the store; `chown -R` and `find -type f -exec chmod` never follow it.
  - R7 then fails: `groupOrOtherBits` is 1, because the link's mode is 0777. The restore exits 1 after step 4 has committed the database (351 tables).
  - So a tampered set fails closed, but late: exit 1 rather than exit 2, on a target that must be rebuilt.
  - Why this is not a finding: planting the link needs write access to the owner-only (0700) backup root. `backup.sh` never writes a link into a set. No data is lost, nothing outside the store is touched, and the restore never reports success. This is hardening that would let step 1 refuse such a set (for example `find . ! -type f ! -type d`). It is recorded for the owner, not raised.

## 2. Migration export, import and attachments (REQ-S19-014, REQ-S19-016)

- **Path confinement.**
  - `packages/db/src/transfer/export.ts:426-433` `confinedPath` refuses absolute paths, `..` segments and escapes.
  - `packages/db/src/transfer/manifest.ts:227` checks a table file against `^tables\/[a-z][a-z0-9_]{0,62}\.ndjson$`, and `:300-301` an attachment file against `^attachments\/[0-9a-f]{64}$`, which must equal its SHA-256.
  - Evidence object names go through `apps/api/src/modules/evidence/stores/filesystem.ts:24` (KEY regex) and `:32-36` (no `..`, and a resolved-path prefix check).
  - Copy-in checks every package file against its entry before any write. It refuses a target object that holds other bytes, and it reads every object back afterwards (`apps/api/src/modules/transfer/attachments.ts:205-239`).
- **The audit trail on import.**
  - `packages/db/src/transfer/import.ts:676` takes `LOCK TABLE audit_event IN EXCLUSIVE MODE`.
  - `:251-262` E4 requires both `audit_event_immutable` triggers to be enabled ('O').
  - `:706` disables USER triggers only on the other exported tables, inside the load transaction, and `:777` re-enables them.
  - `audit_event` is never a DELETE target (`:705`, `:712-715`), and a deferred `audit_event` column is refused (`:692-695`).
  - Table identifiers are quoted with `quoteIdent`. The plan comes from the target's catalogue, and the package must match it exactly (`:683-690`).
- **Credentials.**
  - `0133_p7_transfer_migration_manifest.sql:35-60`: sessions, OIDC login state and the like are `exclude_credential`, and SecretRef columns are unbound.
  - `transfer-drill.test.mjs` (07b log) passes, including the round-trip of ids, links, audit and checksums.
- **Authorization.**
  - `apps/api/src/modules/transfer/export/service.ts:142-147` grants access only where `migration.export` is held at **organization** scope (export-scope.test.ts: narrower scopes get 403 and write nothing).
  - The package never leaves through the API; only the two manifests do, with no row data (ADR-0064 §1, §7).
  - Import reads use `migration_import.read` (`import/service.ts:157-162`).

## 3. Configuration bundle import (REQ-S19-008)

- **Validate and commit** (`apps/api/src/modules/transfer/config-bundle/service.ts:690-830`):
  - `freshRightAt`, the right re-checked on grants reloaded inside the transaction;
  - the per-organization advisory lock and If-Match (`lockedImport`, `:682-687`);
  - `.where("version", "=", current.version)` on the update;
  - one audit event per step;
  - the commit re-plans and refuses a changed plan (`samePlan`), and adapters write drafts only, never a publish (`registry.ts` header).
- **Routes** (`config-bundle/routes.ts:262-283`): the right is checked at the import's own organization before If-Match.
- **Version checks.** An unknown or absent `bundleSchemaVersion` is refused (422) before the envelope is parsed (`service.ts:566-578`).
- **Disclosed scope.** `automation_rule` records are not carried (422 `config_bundle.unportable_reference`; ADR-0065 A1, known-limitations). That refusal fails closed.

## 4. Retention (REQ-S16-024)

- `0144_p7_retention_runs.sql:260-319`: `retention_purge_record` is SECURITY DEFINER with `search_path` pinned.
  - It refuses a non-running run, a non-purge-eligible or non-operational class, an append-only table, a record never archived, and a record not past retention.
  - The DELETE uses `%I` identifiers and a parameterized key, and it must hit exactly one row.
  - EXECUTE is revoked from PUBLIC. `mth_app` has no write grant on `retention_table_class`. `audit_event` and the snapshot classes are `purge_eligible = false`.
- Run creation (`retention/runs/routes.ts:115-145`, `service.ts` header) uses commit-time re-authorization, the advisory lock, the `retention_run_one_active` unique index, an Idempotency-Key, and an audit event plus outbox event.

## 5. The OIDC loopback exception (D-258 item 2)

- `packages/config/src/load.ts:398-423`: in production a plain-http issuer is accepted only for the exact hosts `localhost`, `127.0.0.1` and `[::1]`. The API's `allowHttp` uses the same predicate (`apps/api/src/modules/identity/oidc.ts:72-75`).
- Tests refuse `http://localhost.evil.example`, `http://hub.localhost.example.com`, `http://10.0.0.5…` and `http://idp.example.test` (`load.test.ts:171-246`). They pass in unit-node (04 log).
- A carried user whose identity is unbound cannot sign in by OIDC, by e-mail binding or by dev login (`oidc.ts:323-324`, `:361-363`; `routes.ts:274-283`). The integration test `unbound-signin.test.ts` passes (06 log).

## 6. Scanners and allow-lists (DO-J2, DO-E6)

- **secret-scan.**
  - Allow-list entries are rule plus value SHA-256 plus path. `globCoversProtected` refuses an entry that could cover `.env.example`, `deploy/compose|docker|keycloak/**`, `docs/handover/**` or non-test `apps|packages/*/src/**` (`tools/release/secret-scan.mjs:184-209`), and stale entries fail.
  - **Observation:** a file over 20 MiB is reported as `skipped-size` but does not fail the scan (`:394-397`, `:439`). No file was skipped in the payload (3160 files) or history (37099 blobs) scans (05 log: 0 `skipped-size` lines).
- **scan-assets.**
  - PASS on the real built SPA, the assembled runtime tree and the configuration: 15737 files, exit 0 (07j log).
  - **Observation:** its R2 owner and slug rule comes from `git remote get-url origin` (`tools/release/scan-assets.mjs:174-184`). In my first run, the clone's origin was the local path `/home/user/My-owns`, so "user" was taken as the owner and the scan failed closed on 3962 hits (07i log). With the repository's real origin it passes. Without any origin, the owner rule is not applied (by design, "if any"); the host, path and key rules still apply.

## 7. Image and Dockerfile (DO-E3, DO-E4)

- `deploy/docker/Dockerfile`: the reporting manifest was added, and the pnpm home was created before `corepack enable`. `.dockerignore` re-includes only tracked `*secret*.ts(x)` sources under `apps|packages/*/src` (code, not values), plus `docs/delivery/requirements.csv`.
- `deploy/scripts/image-bundle.sh`: `load` checks the tar's size and SHA-256 before any docker call, and `save` refuses to move an existing tag. Tests pass (07 log).
- No Docker daemon is available here. I judged the orchestrator's host run (D-267, `host-run-3c.log`) and the Compose drill logs:
  - Since the host-run commit `e44dcd90`, only the `backup` profile service of `deploy/compose/compose.yaml` and `transfer-attachments` changed.
  - Both are exercised by `compose-backup-rg5` at `16d961d03`, whose `restore.sh`, `backup.sh`, drill script, Compose files and `transfer-attachments.ts` are byte-identical to the candidate's. R1-R8 PASS, C0-C11 PASS, and its log has 0 error, fail or warn lines.

## 8. Seal and verify (REQ-DLV-041, REQ-S20-028)

- `tools/release/seal.mjs:76-83` writes output only outside the repository, or into a meta-excluded or ignored path, so sealing never changes the payload. `verify-seal.mjs` reads the envelope in memory (no extraction).
- `build-from-archive.sh:82-98` checks the archive's SHA-256 before `tar -x`, and `build-archive.mjs` refuses symbolic links and submodules.
- Tests: the release suite gives 448 pass, 1 environmental fail and 2 skips (07c log; explained in the record). T-A5 passes with a writable pnpm store (07g log).

## 9. Web

- New P7 screens: no `dangerouslySetInnerHTML`, `innerHTML`, `eval` or `new Function` was added. `href`s are API paths built from record ids (`apps/web/src/api/p7.ts`). The EN and AR component tests pass in unit-web, 2199/2199 (04 log).

## 10. CI

- `.github/workflows/ci.yml`: actions are pinned by commit SHA, there is a top-level `permissions:` block, there is no `pull_request_target`, and the new jobs run the scans and tool tests.
