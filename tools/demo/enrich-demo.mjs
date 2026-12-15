// Demo-only enrichment: enters and accepts synthetic KPI actuals for the open periods (Oct, Nov 2026) through the
// product API, so the executive home shows current readings. Synthetic numbers, not Mobily performance.
// Usage: node tools/demo/enrich-demo.mjs [baseUrl]   (default http://localhost:3000)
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
const cookie = await login("roaming.user.kds");
const me = await (await fetch(`${BASE}/api/v1/me`, { headers: { cookie } })).json();
const csrf = me.csrfToken ?? me.csrf ?? me.session?.csrfToken;
const h = (extra = {}) => ({ cookie, origin: ORIGIN, "content-type": "application/json", ...(csrf ? { "x-csrf-token": csrf } : {}), ...extra });
for (const [k, period, num, den, cur, asOf] of ROWS) {
  const body = { scopeKind: "transformation", scopeId: T, reportingPeriodId: PERIOD[period], action: "submit",
    numerator: num, denominator: den, currency: cur, dataAsOf: asOf,
    comment: "Synthetic demonstration actual (illustrative example; not Mobily actual performance).", evidenceIds: [] };
  const r = await fetch(`${BASE}/api/v1/transformations/${T}/kpi-definitions/${K(k)}/actuals`, { method: "POST", headers: h(), body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { console.log(`K${k} ${period} submit ${r.status}`, JSON.stringify(j).slice(0, 300)); continue; }
  console.log(`K${k} ${period} submitted`);
}
// Accept the submitted values as the business owner (kpi_actual.accept; segregation of duties from the submitter).
{
  const boCookie = await login("roaming.user.bo");
  const boMe = await (await fetch(`${BASE}/api/v1/me`, { headers: { cookie: boCookie } })).json();
  const hb = (extra = {}) => ({ cookie: boCookie, origin: ORIGIN, "content-type": "application/json", "x-csrf-token": boMe.csrfToken, ...extra });
  for (const n of [1, 2, 3]) {
    const list = await (await fetch(`${BASE}/api/v1/transformations/${T}/kpi-definitions/${K(n)}/actuals`, { headers: { cookie: boCookie } })).json();
    for (const a of list.items ?? list) {
      if (a.status !== "submitted") continue;
      const r = await fetch(`${BASE}/api/v1/transformations/${T}/kpi-actuals/${a.id}/accept`, { method: "POST", headers: hb({ "if-match": `"${a.version}"` }), body: "{}" });
      console.log(`K${n} ${a.periodLabel} accept ${r.status}`, r.ok ? "" : (await r.text()).slice(0, 200));
    }
  }
}
