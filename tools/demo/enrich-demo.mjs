// Demo-only enrichment, entirely through the product HTTP API (never direct SQL writes). Synthetic numbers and text:
// illustrative examples, not Mobily actual performance. Two parts:
//   1. ROAMING: enters and accepts synthetic KPI actuals for the open periods (Oct, Nov 2026), so the executive home
//      shows current readings.
//   2. Three more synthetic transformations (FTTH, CARE, WBB; data in ./demo-projects.mjs), each with a North Star,
//      team roles, KPIs (active versions, approved trajectories, accepted actuals), initiatives with milestones, RAID
//      entries, an executive decision ask and, where the API allows it with the demo roles, approved product gates.
// Idempotent: every record is found (by code, name or title) before it is created, so a re-run only reads.
// Usage: node tools/demo/enrich-demo.mjs [baseUrl]   (default http://localhost:3000)
import { gateSteps } from "./demo-gates.mjs";
import { PLAN_DATES, PROJECTS, SYN } from "./demo-projects.mjs";

const BASE = process.argv[2] ?? `http://localhost:${process.env.PORT ?? 3000}`;
// The API checks Origin against APP_BASE_URL (e.g. a Tailscale address); the calls themselves go to localhost.
const ORIGIN = process.env.APP_BASE_URL ?? BASE;
const T = "01995000-0000-7000-8000-000000000001";
const K = (n) => `01995000-4102-7000-8000-00000000000${n}`;
const PERIOD = { "2026-10": "01995000-4101-7000-8000-000000000005", "2026-11": "01995000-4101-7000-8000-000000000006" };
const ROWS = [
  [1, "2026-10", "47150", "230000", null, "2026-10-31"],
  [1, "2026-11", "50290", "235000", null, "2026-11-30"],
  [2, "2026-10", "7360", "230000", null, "2026-10-31"],
  [2, "2026-11", "7050", "235000", null, "2026-11-30"],
  [3, "2026-10", "868400", "83500000", "SAR", "2026-10-31"],
  [3, "2026-11", "861200", "85270000", "SAR", "2026-11-30"],
];
async function login(username) {
  const r = await fetch(`${BASE}/api/v1/auth/dev-login`, {
    method: "POST", headers: { "content-type": "application/json", origin: ORIGIN }, body: JSON.stringify({ username }),
  });
  if (!r.ok) throw new Error(`login ${username}: ${r.status} ${await r.text()}`);
  return r.headers.getSetCookie().map((c) => c.split(";")[0]).join("; ");
}

// ------------------------------------------------------------------------------------------------ part 1: ROAMING
async function enrichRoaming() {
  const cookie = await login("roaming.user.kds");
  const me = await (await fetch(`${BASE}/api/v1/me`, { headers: { cookie } })).json();
  const csrf = me.csrfToken ?? me.csrf ?? me.session?.csrfToken;
  const h = (extra = {}) => ({ cookie, origin: ORIGIN, "content-type": "application/json", ...(csrf ? { "x-csrf-token": csrf } : {}), ...extra });
  const existing = new Set();
  for (const n of [1, 2, 3]) {
    const list = await (await fetch(`${BASE}/api/v1/transformations/${T}/kpi-definitions/${K(n)}/actuals?limit=100`, { headers: { cookie } })).json();
    for (const a of list.items ?? []) existing.add(`${n}:${a.reportingPeriodId}`);
  }
  for (const [k, period, num, den, cur, asOf] of ROWS) {
    if (existing.has(`${k}:${PERIOD[period]}`)) { console.log(`ROAMING K${k} ${period}: already entered`); continue; }
    const body = { scopeKind: "transformation", scopeId: T, reportingPeriodId: PERIOD[period], action: "submit",
      numerator: num, denominator: den, currency: cur, dataAsOf: asOf,
      comment: "Synthetic demonstration actual (illustrative example; not Mobily actual performance).", evidenceIds: [] };
    const r = await fetch(`${BASE}/api/v1/transformations/${T}/kpi-definitions/${K(k)}/actuals`, { method: "POST", headers: h(), body: JSON.stringify(body) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { console.log(`ROAMING K${k} ${period} submit ${r.status}`, JSON.stringify(j).slice(0, 300)); continue; }
    console.log(`ROAMING K${k} ${period} submitted`);
  }
  // Accept the submitted values as the business owner (kpi_actual.accept; segregation of duties from the submitter).
  const boCookie = await login("roaming.user.bo");
  const boMe = await (await fetch(`${BASE}/api/v1/me`, { headers: { cookie: boCookie } })).json();
  const hb = (extra = {}) => ({ cookie: boCookie, origin: ORIGIN, "content-type": "application/json", "x-csrf-token": boMe.csrfToken, ...extra });
  for (const n of [1, 2, 3]) {
    const list = await (await fetch(`${BASE}/api/v1/transformations/${T}/kpi-definitions/${K(n)}/actuals?limit=100`, { headers: { cookie: boCookie } })).json();
    for (const a of list.items ?? list) {
      if (a.status !== "submitted") continue;
      const r = await fetch(`${BASE}/api/v1/transformations/${T}/kpi-actuals/${a.id}/accept`, { method: "POST", headers: hb({ "if-match": `"${a.version}"` }), body: "{}" });
      console.log(`ROAMING K${n} ${a.periodLabel} accept ${r.status}`, r.ok ? "" : (await r.text()).slice(0, 200));
    }
  }
}

// ------------------------------------------------------------------------------------------------ API helpers
const ORG = "01995000-0000-7000-8000-000000000002";
const BU = "01995000-0000-7000-8000-000000000003";
const U = {
  sp: "01995000-0000-7000-8000-000000000011",
  tl: "01995000-0000-7000-8000-000000000012",
  bo: "01995000-0000-7000-8000-000000000013",
  fin: "01995000-0000-7000-8000-000000000014",
  kds: "01995000-0000-7000-8000-000000000015",
  wl: "01995000-0000-7000-8000-000000000016",
};
const who = (k) => `roaming.user.${k}`;
const PERIOD_IDS = {
  "2026-06": "01995000-4101-7000-8000-000000000001",
  "2026-07": "01995000-4101-7000-8000-000000000002",
  "2026-08": "01995000-4101-7000-8000-000000000003",
  "2026-09": "01995000-4101-7000-8000-000000000004",
  "2026-10": "01995000-4101-7000-8000-000000000005",
  "2026-11": "01995000-4101-7000-8000-000000000006",
};
const MONTH_END = { "2026-06": "2026-06-30", "2026-07": "2026-07-31", "2026-08": "2026-08-31", "2026-09": "2026-09-30", "2026-10": "2026-10-31", "2026-11": "2026-11-30" };

const sessions = new Map();
async function session(user) {
  if (!sessions.has(user)) {
    const cookie = await login(user);
    const me = await (await fetch(`${BASE}/api/v1/me`, { headers: { cookie } })).json();
    sessions.set(user, { cookie, csrf: me.csrfToken });
  }
  return sessions.get(user);
}
/** One API call as `user`. `body` undefined = no body; `version` = If-Match. Returns { ok, status, body }. */
async function call(user, method, path, body, version) {
  const s = await session(user);
  const headers = { cookie: s.cookie, origin: ORIGIN };
  if (method !== "GET") headers["x-csrf-token"] = s.csrf;
  if (body !== undefined) headers["content-type"] = "application/json";
  if (version !== undefined) headers["if-match"] = `"${version}"`;
  const r = await fetch(BASE + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  const text = await r.text();
  let json;
  try { json = text ? JSON.parse(text) : null; } catch { json = text; }
  return { ok: r.ok, status: r.status, body: json };
}
async function must(user, method, path, body, version) {
  const r = await call(user, method, path, body, version);
  if (!r.ok) throw new Error(`${method} ${path} as ${user}: ${r.status} ${JSON.stringify(r.body).slice(0, 500)}`);
  return r.body;
}
const items = (b) => (Array.isArray(b) ? b : b?.items ?? []);
const tb = (t) => `/api/v1/transformations/${t}`;

// ------------------------------------------------------------------------------------------------ part 2: projects
async function ensureTransformation(p) {
  const list = await must(who("tl"), "GET", `/api/v1/transformations?q=${encodeURIComponent(p.code)}&limit=50`);
  const found = items(list).find((t) => t.code === p.code);
  if (found) { console.log(`${p.code}: transformation exists ${found.id}`); return found.id; }
  const t = await must(who("tl"), "POST", "/api/v1/transformations", {
    businessUnitId: BU, code: p.code, name: p.name, description: p.description, mode: "end_to_end",
    sponsorUserId: U.sp, leadUserId: U.tl, timezone: "Asia/Riyadh", currency: "SAR",
  });
  console.log(`${p.code}: transformation created ${t.id}`);
  return t.id;
}

// Team roles on the new transformation (the creator, roaming.user.tl, is granted TL automatically). Assigned by the
// synthetic access administrator; a duplicate (409) means the role is already held.
async function ensureRoles(p, tid) {
  for (const [key, roleCode] of [["sp", "SP"], ["bo", "BO"], ["kds", "KDS"], ["wl", "WL"], ["fin", "FIN"]]) {
    const r = await call(who("adm_access"), "POST", "/api/v1/role-assignments", {
      userId: U[key], roleCode, scope: { type: "transformation", id: tid },
      reason: `Synthetic demonstration team for ${p.code} (illustrative; not a real assignment).`,
    });
    if (!r.ok && r.status !== 409) throw new Error(`${p.code}: assign ${roleCode}: ${r.status} ${JSON.stringify(r.body).slice(0, 300)}`);
  }
}

async function ensureNorthStar(p, tid) {
  const cur = await call(who("tl"), "GET", `${tb(tid)}/north-star`);
  if (cur.ok && cur.body?.statement) return;
  await must(who("tl"), "PUT", `${tb(tid)}/north-star`, { statement: p.northStar });
  console.log(`${p.code}: north star set`);
}

const NATURE = { ratio: ["ratio", "weighted_ratio"], flow: ["flow", "sum"], stock: ["stock", "last_value"] };

async function ensureKpi(p, tid, k) {
  // 1. definition (draft -> active)
  const defs = items(await must(who("tl"), "GET", `${tb(tid)}/kpi-definitions?limit=100`));
  let def = defs.find((d) => d.name === k.name);
  if (!def) {
    def = await must(who("tl"), "POST", `${tb(tid)}/kpi-definitions`, {
      name: k.name, description: k.description, businessPurpose: `${p.northStar} ${SYN}`,
      unitKind: k.unitKind, unitLabel: k.unitLabel, polarity: k.polarity, frequency: "monthly", isLeading: false,
      dataSource: "Synthetic operational extract (demonstration)", ownerUserId: U.bo, stewardUserId: U.kds,
    });
  }
  if (def.status === "draft") def = await must(who("tl"), "POST", `${tb(tid)}/kpi-definitions/${def.id}/activate`, undefined, def.version);
  // 2. version (draft -> active); direct_accept so the steward's submission is accepted by the business owner.
  const versions = items(await must(who("tl"), "GET", `${tb(tid)}/kpi-definitions/${def.id}/versions?limit=50`));
  if (!versions.some((v) => v.status === "active")) {
    let v = versions.find((x) => x.status === "draft");
    if (!v) {
      const [valueNature, aggregationRule] = NATURE[k.kind];
      v = await must(who("tl"), "POST", `${tb(tid)}/kpi-definitions/${def.id}/versions`, {
        measureType: k.polarity, valueNature, aggregationRule, entryScopeKind: "transformation",
        ...(k.kind === "ratio" ? { numeratorLabel: k.numeratorLabel, denominatorLabel: k.denominatorLabel } : {}),
        calculationDescription: k.kind === "ratio"
          ? `${k.numeratorLabel} / ${k.denominatorLabel} (weighted ratio). ${SYN}`
          : `Entered monthly value. ${SYN}`,
        baselineValue: k.baseline, baselineDate: "2026-05-31", targetValue: k.target, targetDate: "2026-12-31",
        dataQuality: { staleAfterDays: 45, validMin: k.valid[0], validMax: k.valid[1], evidenceRequired: false },
        submissionRoute: "direct_accept", definitionApproval: "direct",
      });
    }
    await must(who("tl"), "POST", `${tb(tid)}/kpi-versions/${v.id}/activate`, undefined, v.version);
  }
  // 3. target trajectory: proposed by the lead, approved by the Sponsor (never by its creator).
  const trajs = items(await must(who("tl"), "GET", `${tb(tid)}/kpi-definitions/${def.id}/trajectories?limit=50`));
  if (!trajs.some((x) => x.status === "approved")) {
    let tr = trajs.find((x) => x.status === "draft");
    if (!tr) {
      tr = await must(who("tl"), "POST", `${tb(tid)}/kpi-definitions/${def.id}/trajectories`, {
        scopeKind: "transformation", scopeId: tid, basis: "period", interpolation: "linear",
        points: PLAN_DATES.map((d, i) => ({ pointDate: d, expectedValue: k.plan[i] })),
      });
    }
    await must(who("sp"), "POST", `${tb(tid)}/target-trajectories/${tr.id}/approve`, { comment: `Synthetic approval. ${SYN}` }, tr.version);
  }
  // 4. actuals: submitted by the KPI/Data steward, accepted by the business owner.
  const path = `${tb(tid)}/kpi-definitions/${def.id}/actuals`;
  const have = new Set(items(await must(who("kds"), "GET", `${path}?limit=100`)).map((a) => a.reportingPeriodId));
  for (const [label, val] of Object.entries(k.actuals)) {
    const periodId = PERIOD_IDS[label];
    if (have.has(periodId) || !openPeriods.has(periodId)) continue;
    const r = await call(who("kds"), "POST", path, {
      scopeKind: "transformation", scopeId: tid, reportingPeriodId: periodId, action: "submit",
      ...(Array.isArray(val) ? { numerator: val[0], denominator: val[1] } : { value: val }),
      dataAsOf: MONTH_END[label], comment: `Synthetic demonstration actual. ${SYN}`, evidenceIds: [],
    });
    if (!r.ok) console.log(`${p.code} "${k.name}" ${label} submit ${r.status}`, JSON.stringify(r.body).slice(0, 300));
  }
  for (const a of items(await must(who("bo"), "GET", `${path}?limit=100`))) {
    if (a.status !== "submitted") continue;
    const r = await call(who("bo"), "POST", `${tb(tid)}/kpi-actuals/${a.id}/accept`, {}, a.version);
    if (!r.ok) console.log(`${p.code} "${k.name}" ${a.periodLabel} accept ${r.status}`, JSON.stringify(r.body).slice(0, 300));
  }
  console.log(`${p.code}: KPI "${k.name}" ready (${def.id})`);
  return def.id;
}

async function ensureInitiatives(p, tid) {
  const existing = items(await must(who("tl"), "GET", `/api/v1/initiatives?transformationId=${tid}&limit=100`));
  const ids = [];
  for (const ini of p.initiatives) {
    let row = existing.find((x) => x.name === ini.name);
    if (!row) {
      row = await must(who("tl"), "POST", "/api/v1/initiatives", {
        transformationId: tid, name: ini.name, objective: ini.objective, plannedStart: ini.start, plannedEnd: ini.end,
        executiveOwnerUserId: U.sp, workstreamLeadUserId: U.wl,
      });
    }
    ids.push(row.id);
    const ms = items(await must(who("tl"), "GET", `/api/v1/initiatives/${row.id}/milestones?limit=100`));
    for (const [title, date] of ini.milestones) {
      if (ms.some((m) => m.title === title)) continue;
      await must(who("tl"), "POST", `/api/v1/initiatives/${row.id}/milestones`, {
        title, description: SYN, ownerUserId: U.wl, forecastDate: date,
      });
    }
  }
  console.log(`${p.code}: ${ids.length} initiatives with milestones`);
  return ids;
}

async function ensureRaid(p, tid, iniIds) {
  const existing = items(await must(who("tl"), "GET", `${tb(tid)}/raid?limit=100`));
  for (const e of p.raid) {
    if (existing.some((x) => x.description === e.description)) continue;
    const body = { type: e.type, description: e.description, impact: e.impact, ownerUserId: U.tl, dueDate: e.due,
      ...(e.mitigation ? { mitigation: e.mitigation } : {}) };
    if (e.type === "risk") body.probability = e.probability;
    if (e.type === "dependency") Object.assign(body, { fromInitiativeId: iniIds[e.from - 1], toInitiativeId: iniIds[e.to - 1], dependencyType: e.dependencyType });
    const r = await call(who("tl"), "POST", `${tb(tid)}/raid`, body);
    if (!r.ok) console.log(`${p.code}: RAID ${e.type} ${r.status}`, JSON.stringify(r.body).slice(0, 300));
  }
  // The T16 executive ask (an open decision the Sponsor owns).
  const d = p.decision;
  const asks = await call(who("tl"), "GET", `${tb(tid)}/executive-decisions?limit=100`);
  if (!items(asks.body).some((x) => (x.decision ?? x.title) === d.title)) {
    const r = await call(who("tl"), "POST", `${tb(tid)}/executive-decisions`, {
      title: d.title, whyNow: d.whyNow, options: d.options.map((title) => ({ title })), recommendation: d.recommendation,
      impactOfDelay: d.impactOfDelay, ownerUserId: U.sp, requiredDate: d.requiredDate, context: SYN,
    });
    if (!r.ok) console.log(`${p.code}: decision ${r.status}`, JSON.stringify(r.body).slice(0, 300));
  }
  console.log(`${p.code}: RAID entries and decision ask ready`);
}

// One benefit with planned and forecast values (no measurement, no Finance validation: those are longer approval chains).
async function ensureBenefit(p, tid) {
  const b = p.benefit;
  const list = items(await must(who("tl"), "GET", `${tb(tid)}/benefits?limit=100`));
  let row = list.find((x) => x.title === b.title);
  if (!row) {
    row = await must(who("tl"), "POST", `${tb(tid)}/benefits`, {
      title: b.title, description: `${b.title}. ${SYN}`, benefitType: b.type, valueClass: b.valueClass,
      ownerUserId: U.bo, currency: "SAR", financeValidatorUserId: U.fin, financialStatementLine: b.fsLine, targetDate: "2026-12-31", confidence: "M",
    });
  }
  const values = await must(who("tl"), "GET", `${tb(tid)}/benefits/${row.id}/values`);
  const have = JSON.stringify(values);
  for (const kind of ["planned", "forecast"])
    for (const [start, end, amount] of b[kind]) {
      if (have.includes(`"${start}"`) && have.includes(`"${kind}"`) && have.includes(amount)) continue;
      const r = await call(who("tl"), "POST", `${tb(tid)}/benefits/${row.id}/plan-values`, {
        valueKind: kind, periodStart: start, periodEnd: end, amount, note: SYN,
      });
      if (!r.ok) console.log(`${p.code}: benefit ${kind} ${start} ${r.status}`, JSON.stringify(r.body).slice(0, 300));
    }
  console.log(`${p.code}: benefit with planned and forecast values ready`);
}

// Product gates: complete each gate's criteria, then a synthetic submission (lead) and decision (Sponsor).
async function advanceGates(p, tid, kpiIds) {
  const steps = gateSteps({ call, must, items, tb, U, SYN });
  for (const code of p.gatesToApprove) {
    try {
      if (code === "G1") await steps.g1(p, tid, kpiIds);
      if (code === "G2") await steps.g2(p, tid, kpiIds);
      if (code === "G3") await steps.g3(p, tid);
      if (!(await steps.decide(p, tid, code))) return;
    } catch (e) {
      console.log(`${p.code} ${code}: skipped: ${e.message}`);
      return;
    }
  }
}

// ------------------------------------------------------------------------------------------------ main
let openPeriods = new Set();
async function main() {
  await enrichRoaming().catch((e) => console.log("ROAMING enrichment skipped:", e.message));
  const periods = items(await must(who("kds"), "GET", `${tb(T)}/reporting-periods?limit=50`));
  openPeriods = new Set(periods.filter((x) => x.status === "open").map((x) => x.id));
  for (const p of PROJECTS) {
    try {
      const tid = await ensureTransformation(p);
      await ensureRoles(p, tid);
      await ensureNorthStar(p, tid);
      const kpiIds = [];
      for (const k of p.kpis) kpiIds.push(await ensureKpi(p, tid, k));
      const iniIds = await ensureInitiatives(p, tid);
      await ensureRaid(p, tid, iniIds);
      await ensureBenefit(p, tid).catch((e) => console.log(`${p.code}: benefit skipped: ${e.message}`));
      await advanceGates(p, tid, kpiIds);
    } catch (e) {
      console.log(`${p.code}: stopped: ${e.message}`);
    }
  }
}
await main();
