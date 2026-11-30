// qa-verifier DG7 round 5 (T-DG7-REV-QA-RG5): independent regression tests for the DO-D15 repair of F-DG7-1101
// (a target evidence root given as a symbolic link is judged by its target) and for the non-root pre-check DO-D15 added
// (DO-D14 Q3), written from ADR-0066 A3.3 / residual 11 and docs/handover/backup-restore.md §5, not from T-E15.
// Cases the repair's own tests do not cover: a CHAIN of links, a RELATIVE link, a link to a NON-EMPTY directory, a
// 0755 link target (modes normalised on the target, link untouched), a dangling chain, and the non-root pre-check
// executed with an `id` shim (the sandbox runner is uid 0 in a namespace that maps only uid 0, so T-E15d skips).
//
// Written during the review of a frozen candidate, so it lives under docs/delivery/test-evidence/DG7/qa/tests/ and does
// not alter the candidate (agent-protocol.md). To run it, copy it into deploy/scripts/tests/ of a DISPOSABLE clone:
//   tests/qa/support/with-pg.sh node --test deploy/scripts/tests/qa-dg7-rg5-restore-symlink-root.test.mjs
// Without TEST_DATABASE_ADMIN_URL every test FAILS with "BLOCKED: …". SYNTHETIC demo data only; nothing here approves
// anything (no G1-G6, Finance or IT approval; no DG gate).
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import {
  chmodSync,
  existsSync,
  lstatSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  readlinkSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

const REPO = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
const BACKUP = join(REPO, "deploy/scripts/backup.sh");
const RESTORE = join(REPO, "deploy/scripts/restore.sh");
const ADMIN = process.env.TEST_DATABASE_ADMIN_URL ?? "";
const work = mkdtempSync(join(process.env.TMPDIR ?? tmpdir(), "qa-rg5-link-"));
const dbs = [];
let src;
let evidence;
let set;

function blocked() {
  if (!ADMIN) throw new Error("BLOCKED: TEST_DATABASE_ADMIN_URL is not set (run under tests/qa/support/with-pg.sh)");
}
function dbUrl(name, role = "mth_owner") {
  const u = new URL(ADMIN);
  u.pathname = `/${name}`;
  if (role) u.searchParams.set("options", `-c role=${role}`);
  return u.toString().replace(/\+/g, "%20");
}
function psql(url, sql) {
  const r = spawnSync("psql", ["-X", "-q", "-A", "-t", "-v", "ON_ERROR_STOP=1", url], { input: sql, encoding: "utf8" });
  if (r.status !== 0) throw new Error(`psql: ${r.stderr}`);
  return r.stdout.trim();
}
function createDb(prefix) {
  const name = `${prefix}_${process.pid}_${dbs.length}`;
  psql(ADMIN, `CREATE DATABASE ${name} OWNER mth_owner ENCODING 'UTF8' LC_COLLATE 'C' LC_CTYPE 'C' TEMPLATE template0`);
  dbs.push(name);
  return name;
}
const tableCount = (db) => Number(psql(dbUrl(db, null), "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'"));
function cli(args, env) {
  const r = spawnSync("node", ["--conditions=@mth/source", "src/cli.ts", ...args], {
    cwd: join(REPO, "packages/db"),
    env: { ...process.env, NODE_ENV: "development", ...env },
    encoding: "utf8",
  });
  assert.equal(r.status, 0, `mth-db ${args.join(" ")}: ${r.stdout}${r.stderr}`);
}
function sh(file, args, env = {}, pathPrefix = "") {
  const tmp = mkdtempSync(join(work, "proc-"));
  const r = spawnSync("bash", ["-c", 'umask 022; exec bash "$0" "$@"', file, ...args], {
    cwd: REPO,
    env: {
      PATH: pathPrefix ? `${pathPrefix}:${process.env.PATH}` : process.env.PATH,
      HOME: process.env.HOME ?? tmpdir(),
      TMPDIR: tmp,
      LANG: "C.UTF-8",
      ...env,
    },
    encoding: "utf8",
    timeout: 600_000,
  });
  rmSync(tmp, { recursive: true, force: true });
  return { status: r.status, stdout: r.stdout, stderr: r.stderr, out: `${r.stdout}${r.stderr}` };
}
const BENV = () => ({
  DATABASE_URL: dbUrl(src),
  EVIDENCE_STORAGE_DRIVER: "filesystem",
  EVIDENCE_STORAGE_PATH: evidence,
  MTH_TRANSFER_ATTACHMENTS: "none",
});
function copyOut(dir) {
  const id = readFileSync(join(dir, ".backup-state/id"), "utf8").trim();
  const urlFile = join(work, "database_url.secret");
  writeFileSync(urlFile, `${dbUrl(src)}\n`, { mode: 0o600 });
  const r = spawnSync(
    "node",
    [
      "--conditions=@mth/source",
      "apps/api/src/cli/transfer-attachments.ts",
      "copy-out",
      "--to",
      join(dir, "evidence"),
      "--out",
      join(dir, "evidence/attachments.json"),
      "--export-id",
      id,
    ],
    {
      cwd: REPO,
      env: {
        ...process.env,
        NODE_ENV: "development",
        DATABASE_URL: "",
        DATABASE_URL_FILE: urlFile,
        EVIDENCE_STORAGE_DRIVER: "filesystem",
        EVIDENCE_STORAGE_PATH: evidence,
      },
      encoding: "utf8",
    },
  );
  assert.equal(r.status, 0, `${r.stdout}${r.stderr}`);
}
function tree(dir) {
  return [dir, ...readdirSync(dir, { recursive: true }).map((p) => join(dir, p))].map((p) => {
    const st = lstatSync(p);
    return { path: p, owner: `${st.uid}:${st.gid}`, mode: st.mode & 0o777, dir: st.isDirectory() };
  });
}
const restore = (target, ev, out, extra = [], pathPrefix = "") =>
  sh(RESTORE, ["--from", set, "--target-database-url", dbUrl(target), "--target-evidence-path", ev, "--out", out, ...extra], {}, pathPrefix);
const r7of = (out) => JSON.parse(readFileSync(join(out, "restore-report.json"), "utf8")).checks.find((c) => c.id === "R7");
function assertRestoredInto(real, out, where) {
  const me = `${process.getuid()}:${process.getgid()}`;
  for (const p of tree(real)) {
    assert.equal(p.owner, me, `${where}: ${p.path}`);
    assert.equal(p.mode, p.dir ? 0o700 : 0o600, `${where}: ${p.path} mode ${p.mode.toString(8)}`);
  }
  const r7 = r7of(out);
  console.log(`${where}: R7 ${JSON.stringify(r7.actual)} ${r7.result}`);
  assert.equal(r7.result, "PASS", where);
  assert.deepEqual(r7.actual, r7.expected, where);
  assert.equal(r7.actual.owner, me, where);
  assert.equal(r7.actual.otherOwner, 0, where);
  assert.equal(r7.actual.groupOrOtherBits, 0, where);
}
// An `id` that reports a non-root account (1000:1000, groups 1000) to restore.sh; any other use is the real id.
function idShim() {
  const d = join(work, "id-shim");
  mkdirSync(d, { recursive: true });
  writeFileSync(
    join(d, "id"),
    '#!/bin/sh\ncase "$1" in -u) echo 1000;; -g) echo 1000;; -G) echo 1000;; *) exec /usr/bin/id "$@";; esac\n',
    { mode: 0o755 },
  );
  return d;
}

before(() => {
  if (!ADMIN) return;
  for (const r of ["mth_owner", "mth_app"])
    if (psql(ADMIN, `SELECT count(*) FROM pg_roles WHERE rolname = '${r}'`) === "0") psql(ADMIN, `CREATE ROLE ${r} NOLOGIN`);
  src = createDb("qa_rg5_src");
  cli(["migrate"], { DATABASE_OWNER_URL: dbUrl(src) });
  cli(["seed-demo"], { DATABASE_OWNER_URL: dbUrl(src), AUTH_MODE: "dev", MTH_ENV: "demo" });
  evidence = join(work, "evidence");
  mkdirSync(evidence, { mode: 0o700 });
  mkdirSync(join(work, "backups"), { mode: 0o700 });
  const label = "qa-rg5-link";
  const base = ["--out", join(work, "backups"), "--label", label, "--operator", "qa rg5 synthetic"];
  const d = sh(BACKUP, [...base, "--phase", "database"], BENV());
  assert.equal(d.status, 0, d.out);
  set = join(work, "backups", label);
  copyOut(set);
  const f = sh(BACKUP, [...base, "--phase", "finish"], BENV());
  assert.equal(f.status, 0, f.out);
});
after(() => {
  if (ADMIN) for (const d of dbs) psql(ADMIN, `DROP DATABASE IF EXISTS ${d} WITH (FORCE)`);
  rmSync(work, { recursive: true, force: true });
});

test("QA-RG5-a (F-DG7-1101): a CHAIN of two links to an empty 0700 directory restores into the directory; R7 PASS; links untouched", () => {
  blocked();
  const real = join(work, "a-real");
  mkdirSync(real, { mode: 0o700 });
  const l1 = join(work, "a-link1");
  const l2 = join(work, "a-link2");
  symlinkSync(real, l1);
  symlinkSync(l1, l2);
  const target = createDb("qa_rg5_a");
  const out = join(work, "rep-a");
  const r = restore(target, l2, out);
  console.log(`chain: exit ${r.status}: ${r.out.trim().split("\n").slice(-1)[0]}`);
  assert.equal(r.status, 0, r.out);
  assert.ok(lstatSync(l1).isSymbolicLink() && lstatSync(l2).isSymbolicLink(), "both links stay links");
  assert.equal(readlinkSync(l2), l1);
  assertRestoredInto(real, out, "chain");
  assert.ok(tableCount(target) > 0, "the database was restored");
});

test("QA-RG5-b (F-DG7-1101): a RELATIVE link to a 0755 directory: the target is normalised to 0700, R7 PASS", () => {
  blocked();
  const dir = join(work, "b");
  mkdirSync(dir);
  const real = join(dir, "real");
  mkdirSync(real);
  chmodSync(real, 0o755);
  const link = join(dir, "rel-link");
  symlinkSync("real", link);
  const target = createDb("qa_rg5_b");
  const out = join(work, "rep-b");
  const r = restore(target, link, out);
  assert.equal(r.status, 0, r.out);
  assert.equal(readlinkSync(link), "real", "the link is left as it was");
  assertRestoredInto(real, out, "relative 0755");
});

test("QA-RG5-b2 (F-DG7-1101): the link given WITH a trailing slash (link/) is restored into its target; R7 PASS", () => {
  blocked();
  const real = join(work, "b2-real");
  mkdirSync(real, { mode: 0o700 });
  const link = join(work, "b2-link");
  symlinkSync(real, link);
  const target = createDb("qa_rg5_b2");
  const out = join(work, "rep-b2");
  const r = restore(target, `${link}/`, out);
  assert.equal(r.status, 0, r.out);
  assert.ok(lstatSync(link).isSymbolicLink());
  assertRestoredInto(real, out, "trailing slash");
});

test("QA-RG5-c (F-DG7-1101): a link to a NON-EMPTY directory is refused (exit 2) before the database is touched; contents kept", () => {
  blocked();
  const real = join(work, "c-real");
  mkdirSync(real, { mode: 0o700 });
  writeFileSync(join(real, "keep.txt"), "synthetic\n", { mode: 0o600 });
  const link = join(work, "c-link");
  symlinkSync(real, link);
  const target = createDb("qa_rg5_c");
  const r = restore(target, link, join(work, "rep-c"));
  console.log(`non-empty via link: exit ${r.status}: ${r.out.trim()}`);
  assert.equal(r.status, 2, r.out);
  assert.match(r.out, /^restore: refused: the target evidence store is not empty/m);
  assert.equal(tableCount(target), 0);
  assert.deepEqual(readdirSync(real), ["keep.txt"]);
  assert.equal(readFileSync(join(real, "keep.txt"), "utf8"), "synthetic\n");
});

test("QA-RG5-d (F-DG7-1101): a dangling CHAIN (link -> link -> missing) is refused (exit 2); nothing is created", () => {
  blocked();
  const missing = join(work, "d-missing");
  const l1 = join(work, "d-link1");
  const l2 = join(work, "d-link2");
  symlinkSync(missing, l1);
  symlinkSync(l1, l2);
  const target = createDb("qa_rg5_d");
  const r = restore(target, l2, join(work, "rep-d"));
  console.log(`dangling chain: exit ${r.status}: ${r.out.trim()}`);
  assert.equal(r.status, 2, r.out);
  assert.match(r.out, /^restore: refused: the target evidence path .* is a symbolic link whose target does not exist/m);
  assert.equal(tableCount(target), 0);
  assert.equal(existsSync(missing), false);
});

test("QA-RG5-e (DO-D14 Q3, T-E15d's rule executed with an id shim): non-root + --evidence-owner of another account -> exit 2, database empty", () => {
  blocked();
  const shim = idShim();
  const ev = join(work, "e-evidence");
  mkdirSync(ev, { mode: 0o700 });
  const target = createDb("qa_rg5_e");
  const r = restore(target, ev, join(work, "rep-e"), ["--evidence-owner", "10001:10001"], shim);
  console.log(`non-root other owner: exit ${r.status}: ${r.out.trim()}`);
  assert.equal(r.status, 2, r.out);
  assert.match(r.out, /^restore: refused: the evidence owner 10001:10001 is not the account running restore\.sh \(1000:1000\)/m);
  assert.equal(tableCount(target), 0);
  assert.deepEqual(readdirSync(ev), []);
});

test("QA-RG5-f (DO-D14 Q3, id shim): non-root, no --evidence-owner, an existing empty root owned by another account (here 0:0) -> exit 2", () => {
  blocked();
  const shim = idShim();
  const ev = join(work, "f-evidence");
  mkdirSync(ev, { mode: 0o700 }); // owned by the real runner (uid 0), i.e. another account than the shim's 1000
  const target = createDb("qa_rg5_f");
  const r = restore(target, ev, join(work, "rep-f"), [], shim);
  console.log(`non-root default owner of another account: exit ${r.status}: ${r.out.trim()}`);
  assert.equal(r.status, 2, r.out);
  assert.match(r.out, /^restore: refused: the evidence owner \d+:\d+ is not the account running restore\.sh \(1000:1000\)/m);
  assert.equal(tableCount(target), 0);
});

test("QA-RG5-g (DO-D14 Q3, id shim): non-root, the owner's gid not among the runner's groups -> exit 2", () => {
  blocked();
  const shim = idShim();
  const target = createDb("qa_rg5_g");
  const ev = join(work, "g-evidence-missing");
  const r = restore(target, ev, join(work, "rep-g"), ["--evidence-owner", "1000:2000"], shim);
  console.log(`non-root foreign gid: exit ${r.status}: ${r.out.trim()}`);
  assert.equal(r.status, 2, r.out);
  assert.match(r.out, /is not the account running restore\.sh/);
  assert.equal(tableCount(target), 0);
  assert.equal(existsSync(ev), false);
});
