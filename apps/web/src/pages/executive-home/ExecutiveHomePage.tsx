// Executive home (UX iteration after DG7; not part of an approved gate candidate): one visual page that answers "how is
// the transformation doing?" at a glance. It reads only existing endpoints (summary, gates, KPI status, actuals and
// trajectories, roadmap, RAID, finance dashboard) and draws them as plain SVG charts (no chart library, no CDN).
// Missing data stays Unknown or Stale, never zero or green (CLAUDE.md).
import { useQueries, useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";
import { api } from "../../api/client.ts";
import { useMe } from "../../auth/session.tsx";
import { useLocale } from "../../app/locale.ts";
import { PageHeader, usePageTitle } from "../../components/Page.tsx";
import { LoadingState } from "../../components/States.tsx";
import { formatDate, intlLocale } from "../../lib/format.ts";
import type { Locale } from "@mth/shared";

// ---------- data shapes (only the fields this page reads) ----------
interface Money {
  state: string;
  value: string | null;
  currency?: string | null;
}
interface Summary {
  transformationId: string;
  code: string;
  name: string;
  phase: { currentPhase: string | null };
  gateReadiness: { state: string; gateCode?: string; status?: string; missingMandatoryCount?: number };
  northStar: { state: string; statement?: string };
  owners: { sponsor?: { displayName: string } | null; lead?: { displayName: string } | null };
  keyDecisions: {
    items: { code: string | null; label: string; rag: string; dueDate: string | null }[];
    overdueCount: number;
  };
}
interface GateItem {
  gate: { gateCode: string; status: string };
}
interface KpiStatus {
  kpiDefinitionId: string;
  kpiName: string;
  unitKind: string;
  currency: string | null;
  periodLabel: string;
  finalTarget: string | null;
  finalTargetDate: string | null;
  actual: string | null;
  actualStatus: string;
  displayedRag: string;
  reportingPeriodId: string;
  freshness: { status: string } | null;
}
interface KpiActual {
  reportingPeriodId: string;
  periodLabel: string;
  periodEnd: string;
  status: string;
  values: { valueNo: number; value: string | null; numerator: string | null; denominator: string | null }[];
  acceptedValueNo: number | null;
}
interface Trajectory {
  status: string;
  points: { pointDate: string; expectedValue: string }[];
}
interface Roadmap {
  initiatives: { id: string; code: string; name: string; plannedStart: string | null; plannedEnd: string | null; status: string }[];
  milestones: {
    id: string;
    initiativeId: string;
    title: string;
    forecastDate: string | null;
    approvedDate: string | null;
    actualDate: string | null;
    status: string;
  }[];
}
interface RaidItem {
  id: string;
  type: string;
  code: string | null;
  description: string;
  impact: string | null;
  probability: string | null;
  status: string;
}
interface FinanceLine {
  valueClass: string;
  state: string;
  currency: string;
  total: Money;
}
interface FinanceDashboard {
  lines: FinanceLine[];
  headlines: { metric: string; labelKey: string; value: Money }[];
}
interface Page<T> {
  items: T[];
}

const v1 = "/api/v1";
const tb = (tid: string) => `${v1}/transformations/${tid}`;
const opts = { staleTime: 30_000, retry: 1 } as const;

// ---------- small helpers ----------
const num = (s: string | null | undefined): number | null => {
  if (s === null || s === undefined || s === "") return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
};
function actualValue(a: KpiActual): number | null {
  const v = a.values.find((x) => x.valueNo === (a.acceptedValueNo ?? a.values[0]?.valueNo)) ?? a.values[0];
  if (!v) return null;
  const direct = num(v.value);
  if (direct !== null) return direct;
  const n = num(v.numerator);
  const d = num(v.denominator);
  return n !== null && d ? n / d : null;
}
function compact(n: number, locale: Locale): string {
  return new Intl.NumberFormat(intlLocale(locale), { notation: "compact", maximumFractionDigits: 1 }).format(n);
}
function kpiFmt(v: number | null, unitKind: string, locale: Locale, currency?: string | null): string {
  if (v === null) return "—";
  if (unitKind === "percentage") {
    return new Intl.NumberFormat(intlLocale(locale), { maximumFractionDigits: 1 }).format(v * 100) + " %";
  }
  const n = new Intl.NumberFormat(intlLocale(locale), { maximumSignificantDigits: 3 }).format(v);
  return currency ? `${n} ${currency}` : n;
}
const ragClass = (r: string) =>
  r === "green" ? "on-track" : r === "amber" ? "at-risk" : r === "red" ? "off-track" : r === "stale" ? "stale" : "unknown";

// ---------- page ----------
export function ExecutiveHomePage() {
  const { t } = useTranslation();
  usePageTitle(t("home.title"));
  const me = useMe();
  const orgId = me.organization?.id;
  const list = useQuery({
    queryKey: ["home", "transformations"],
    queryFn: ({ signal }) => api.get<Page<{ id: string; name: string }>>(`${v1}/transformations`, { limit: "20" }, signal),
    ...opts,
  });
  const [params, setParams] = useSearchParams();
  const items = list.data?.items ?? [];
  const wanted = params.get("t");
  const tid = items.find((x) => x.id === wanted)?.id ?? items[0]?.id;
  return (
    <div className="page eh" data-page="executive-home">
      <PageHeader title={t("home.title")} subtitle={t("home.subtitle")} />
      {items.length > 1 ? (
        <nav className="eh-switch" aria-label={t("home.switchLabel")}>
          {items.map((x) => (
            <button
              key={x.id}
              type="button"
              className="eh-switch__btn"
              aria-pressed={x.id === tid}
              onClick={() => setParams(x.id === items[0]?.id ? {} : { t: x.id }, { replace: true })}
            >
              {x.name}
            </button>
          ))}
        </nav>
      ) : null}
      {list.isPending ? (
        <LoadingState />
      ) : !tid ? (
        <p className="banner banner--info" role="note">
          {t("home.noTransformation")}
        </p>
      ) : (
        <HomeBody tid={tid} orgId={orgId} />
      )}
    </div>
  );
}

function HomeBody({ tid, orgId }: { tid: string; orgId: string | undefined }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const summary = useQuery({
    queryKey: ["home", "summary", tid],
    queryFn: ({ signal }) => api.get<Summary>(`${tb(tid)}/summary`, {}, signal),
    ...opts,
  });
  const gates = useQuery({
    queryKey: ["home", "gates", tid],
    queryFn: ({ signal }) => api.get<Page<GateItem>>(`${tb(tid)}/gates`, {}, signal),
    ...opts,
  });
  const kpis = useQuery({
    queryKey: ["home", "kpi-status", tid],
    queryFn: ({ signal }) => api.get<Page<KpiStatus>>(`${tb(tid)}/kpi-status`, {}, signal),
    ...opts,
  });
  const roadmap = useQuery({
    queryKey: ["home", "roadmap", tid],
    queryFn: ({ signal }) => api.get<Roadmap>(`${tb(tid)}/roadmap`, {}, signal),
    ...opts,
  });
  const raid = useQuery({
    queryKey: ["home", "raid", tid],
    queryFn: ({ signal }) => api.get<Page<RaidItem>>(`${tb(tid)}/raid`, {}, signal),
    ...opts,
  });
  const finance = useQuery({
    queryKey: ["home", "finance", orgId, tid],
    queryFn: ({ signal }) =>
      api.get<FinanceDashboard>(`${v1}/dashboards/finance`, { organizationId: orgId ?? "", transformationId: tid }, signal),
    enabled: Boolean(orgId),
    ...opts,
  });

  const s = summary.data;
  return (
    <>
      {/* Hero: north star, phase, owners and the gate path */}
      <section className="eh-hero" aria-labelledby="eh-hero-title">
        <div className="eh-hero__text">
          <p className="eh-eyebrow">{s ? `${s.code} · ${t(`home.phase.${s.phase.currentPhase ?? "unknown"}`, { defaultValue: s.phase.currentPhase ?? "—" })}` : "—"}</p>
          <h2 id="eh-hero-title" className="eh-hero__title">
            {s?.name ?? "—"}
          </h2>
          <p className="eh-hero__star">{s?.northStar.statement ?? t("home.unknown")}</p>
          <p className="eh-hero__owners">
            {t("home.sponsor")}: <strong>{s?.owners.sponsor?.displayName ?? "—"}</strong> · {t("home.lead")}:{" "}
            <strong>{s?.owners.lead?.displayName ?? "—"}</strong>
          </p>
        </div>
        <GatePath items={gates.data?.items ?? null} />
      </section>

      {/* KPI cards with trend lines */}
      <section aria-labelledby="eh-kpis" className="eh-section">
        <div className="eh-section__head">
          <h2 id="eh-kpis">{t("home.kpis.title")}</h2>
          <Link className="link" to={`/transformations/${tid}/kpis`}>
            {t("home.viewAll")}
          </Link>
        </div>
        {kpis.isPending ? (
          <LoadingState />
        ) : (
          <div className="eh-grid eh-grid--3">
            {(kpis.data?.items ?? []).map((k) => (
              <KpiCard key={k.kpiDefinitionId} tid={tid} k={k} />
            ))}
          </div>
        )}
      </section>

      <div className="eh-grid eh-grid--2">
        {/* Value funnel */}
        <section aria-labelledby="eh-value" className="eh-card">
          <div className="eh-section__head">
            <h2 id="eh-value">{t("home.value.title")}</h2>
            <Link className="link" to="/dashboards">
              {t("home.viewAll")}
            </Link>
          </div>
          <p className="eh-muted">{t("home.value.intro")}</p>
          {finance.isPending ? <LoadingState /> : <ValueChart lines={finance.data?.lines ?? []} locale={locale} />}
          {finance.data ? <Investment data={finance.data} locale={locale} /> : null}
        </section>

        {/* Decisions, risks and dependencies */}
        <section aria-labelledby="eh-attention" className="eh-card">
          <div className="eh-section__head">
            <h2 id="eh-attention">{t("home.attention.title")}</h2>
          </div>
          <Attention summary={s} raid={raid.data?.items ?? []} locale={locale} />
        </section>
      </div>

      {/* Roadmap timeline */}
      <section aria-labelledby="eh-roadmap" className="eh-card">
        <div className="eh-section__head">
          <h2 id="eh-roadmap">{t("home.roadmap.title")}</h2>
          <Link className="link" to={`/transformations/${tid}/roadmap`}>
            {t("home.viewAll")}
          </Link>
        </div>
        {roadmap.isPending ? <LoadingState /> : roadmap.data ? <Timeline data={roadmap.data} locale={locale} /> : null}
      </section>
      <p className="eh-muted eh-foot">{t("home.footnote")}</p>
    </>
  );
}

// ---------- gate path ----------
function GatePath({ items }: { items: GateItem[] | null }) {
  const { t } = useTranslation();
  const order = ["G1", "G2", "G3", "G4", "G5", "G6"];
  const byCode = new Map((items ?? []).map((g) => [g.gate.gateCode, g.gate.status]));
  const approved = order.filter((c) => byCode.get(c) === "approved").length;
  return (
    <div className="eh-gates" aria-label={t("home.gates.label", { approved, total: order.length })}>
      <p className="eh-gates__title">
        {t("home.gates.title")} <span className="eh-gates__count">{approved}/{order.length}</span>
      </p>
      <ol className="eh-gates__list">
        {order.map((c) => {
          const st = byCode.get(c) ?? "unknown";
          const cls = st === "approved" ? "done" : st === "submitted" || st === "in_review" ? "active" : "todo";
          return (
            <li key={c} className={`eh-gate eh-gate--${cls}`} title={`${c}: ${t(`home.gates.status.${cls}`)}`}>
              <span className="eh-gate__dot" aria-hidden="true">
                {cls === "done" ? "✓" : ""}
              </span>
              <span className="eh-gate__code">{c}</span>
            </li>
          );
        })}
      </ol>
      <p className="eh-gates__note">{t("home.gates.note")}</p>
    </div>
  );
}

// ---------- KPI card ----------
function KpiCard({ tid, k }: { tid: string; k: KpiStatus }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const [acts, traj] = useQueries({
    queries: [
      {
        queryKey: ["home", "kpi-actuals", tid, k.kpiDefinitionId],
        queryFn: ({ signal }: { signal: AbortSignal }) =>
          api.get<Page<KpiActual>>(`${tb(tid)}/kpi-definitions/${k.kpiDefinitionId}/actuals`, {}, signal),
        ...opts,
      },
      {
        queryKey: ["home", "kpi-traj", tid, k.kpiDefinitionId],
        queryFn: ({ signal }: { signal: AbortSignal }) =>
          api.get<Page<Trajectory>>(`${tb(tid)}/kpi-definitions/${k.kpiDefinitionId}/trajectories`, {}, signal),
        ...opts,
      },
    ],
  });
  const series = (acts.data?.items ?? [])
    .filter((a) => a.status === "accepted")
    .map((a) => ({ date: a.periodEnd, label: a.periodLabel, periodId: a.reportingPeriodId, v: actualValue(a) }))
    .filter((p): p is { date: string; label: string; periodId: string; v: number } => p.v !== null)
    .sort((a, b) => (a.date < b.date ? -1 : 1));
  const plan =
    (traj.data?.items ?? [])
      .find((x) => x.status === "approved")
      ?.points.map((p) => ({ date: p.pointDate, v: Number(p.expectedValue) }))
      .sort((a, b) => (a.date < b.date ? -1 : 1)) ?? [];
  const last = series[series.length - 1] ?? null;
  const target = num(k.finalTarget);
  // The RAG of the latest reading's own period (the current period may have no reading yet: that is Unknown, not Stale).
  const lastStatus = useQuery({
    queryKey: ["home", "kpi-status-at", tid, k.kpiDefinitionId, last?.periodId ?? null],
    queryFn: ({ signal }) =>
      api.get<KpiStatus>(
        `${tb(tid)}/kpi-definitions/${k.kpiDefinitionId}/status`,
        { reportingPeriodId: last!.periodId },
        signal,
      ),
    enabled: last !== null && last.periodId !== k.reportingPeriodId,
    ...opts,
  });
  const shown = last !== null && last.periodId !== k.reportingPeriodId ? lastStatus.data ?? null : k;
  const currentRag = shown?.displayedRag ?? "unknown";
  const stale = shown?.freshness?.status === "stale";
  return (
    <article className="eh-card eh-kpi" aria-labelledby={`k-${k.kpiDefinitionId}`}>
      <div className="eh-kpi__top">
        <h3 id={`k-${k.kpiDefinitionId}`} className="eh-kpi__name">
          {k.kpiName}
        </h3>
        <span className={`status-chip status-chip--${ragClass(stale ? "stale" : currentRag)}`}>
          {stale ? t("home.kpis.stale") : t(`home.rag.${ragClass(currentRag)}`)}
        </span>
      </div>
      <p className="eh-kpi__value">{kpiFmt(last?.v ?? null, k.unitKind, locale, k.currency)}</p>
      <p className="eh-muted eh-small">
        {last ? t("home.kpis.lastReading", { period: last.label }) : t("home.kpis.noReading")} · {t("home.kpis.target")}{" "}
        <strong>{kpiFmt(target, k.unitKind, locale, k.currency)}</strong>
      </p>
      <Spark series={series} plan={plan} target={target} unitKind={k.unitKind} locale={locale} name={k.kpiName} />
      <p className="eh-legend">
        <span className="eh-legend__item">
          <i className="eh-swatch eh-swatch--actual" /> {t("home.kpis.actual")}
        </span>
        <span className="eh-legend__item">
          <i className="eh-swatch eh-swatch--plan" /> {t("home.kpis.plan")}
        </span>
      </p>
    </article>
  );
}

function Spark({
  series,
  plan,
  target,
  unitKind,
  locale,
  name,
}: {
  series: { date: string; label: string; v: number }[];
  plan: { date: string; v: number }[];
  target: number | null;
  unitKind: string;
  locale: Locale;
  name: string;
}) {
  const W = 320;
  const H = 120;
  const m = { t: 10, r: 10, b: 20, l: 10 };
  const dates = [...series.map((p) => p.date), ...plan.map((p) => p.date)].sort();
  if (dates.length === 0) return <div className="eh-spark eh-spark--empty">—</div>;
  const t0 = Date.parse(dates[0]!);
  const t1 = Date.parse(dates[dates.length - 1]!);
  const vals = [...series.map((p) => p.v), ...plan.map((p) => p.v), ...(target !== null ? [target] : [])];
  let lo = Math.min(...vals);
  let hi = Math.max(...vals);
  if (hi === lo) {
    hi += 1;
    lo -= 1;
  }
  const pad = (hi - lo) * 0.15;
  lo -= pad;
  hi += pad;
  const x = (d: string) => m.l + ((Date.parse(d) - t0) / Math.max(1, t1 - t0)) * (W - m.l - m.r);
  const y = (v: number) => m.t + (1 - (v - lo) / (hi - lo)) * (H - m.t - m.b);
  const path = (pts: { date: string; v: number }[]) =>
    pts.map((p, i) => `${i === 0 ? "M" : "L"}${x(p.date).toFixed(1)},${y(p.v).toFixed(1)}`).join(" ");
  const monthFmt = new Intl.DateTimeFormat(intlLocale(locale), { month: "short", timeZone: "UTC" });
  const ticks = [dates[0]!, dates[dates.length - 1]!];
  const label = `${name}: ${series.map((p) => `${p.label} ${kpiFmt(p.v, unitKind, locale)}`).join(", ")}`;
  return (
    <svg className="eh-spark" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} direction="ltr">
      {target !== null ? (
        <line x1={m.l} x2={W - m.r} y1={y(target)} y2={y(target)} className="eh-spark__target" />
      ) : null}
      {plan.length > 1 ? <path d={path(plan)} className="eh-spark__plan" /> : null}
      {series.length > 1 ? <path d={path(series)} className="eh-spark__actual" /> : null}
      {series.map((p, i) => (
        <circle key={p.date} cx={x(p.date)} cy={y(p.v)} r={i === series.length - 1 ? 4.5 : 3} className="eh-spark__dot">
          <title>{`${p.label}: ${kpiFmt(p.v, unitKind, locale)}`}</title>
        </circle>
      ))}
      {ticks.map((d, i) => (
        <text key={d + i} x={x(d)} y={H - 4} textAnchor={i === 0 ? "start" : "end"} className="eh-axis">
          {monthFmt.format(new Date(d))}
        </text>
      ))}
    </svg>
  );
}

// ---------- value funnel ----------
const VALUE_CLASSES = ["revenue_uplift", "margin_uplift", "avoided_cost"] as const;
const VALUE_STATES = ["planned", "measured", "validated"] as const;

function ValueChart({ lines, locale }: { lines: FinanceLine[]; locale: Locale }) {
  const { t } = useTranslation();
  const get = (cls: string, st: string) => {
    const l = lines.find((x) => x.valueClass === cls && x.state === st);
    return l && l.total.state === "value" ? num(l.total.value) : null;
  };
  const rows = VALUE_CLASSES.map((c) => ({ c, vals: VALUE_STATES.map((s) => get(c, s)) })).filter((r) =>
    r.vals.some((v) => v !== null),
  );
  if (rows.length === 0) return <p className="eh-muted">{t("home.unknown")}</p>;
  const max = Math.max(1, ...rows.flatMap((r) => r.vals.map((v) => v ?? 0)));
  return (
    <div className="eh-value" role="table" aria-label={t("home.value.title")}>
      <div className="eh-legend" role="presentation">
        {VALUE_STATES.map((s) => (
          <span key={s} className="eh-legend__item">
            <i className={`eh-swatch eh-swatch--${s}`} /> {t(`home.value.state.${s}`)}
          </span>
        ))}
      </div>
      {rows.map((r) => (
        <div key={r.c} className="eh-value__row" role="row">
          <div className="eh-value__label" role="rowheader">
            {t(`home.value.class.${r.c}`)}
          </div>
          <div className="eh-value__bars" role="cell">
            {r.vals.map((v, i) => (
              <div key={VALUE_STATES[i]} className="eh-value__bar">
                <span
                  className={`eh-value__fill eh-swatch--${VALUE_STATES[i]}`}
                  style={{ inlineSize: `${v === null ? 0 : Math.max(1.5, (v / max) * 100)}%` }}
                />
                <span className="eh-value__num">{v === null ? "—" : compact(v, locale)}</span>
              </div>
            ))}
          </div>
        </div>
      ))}
      <p className="eh-muted eh-small">{t("home.value.currency")}</p>
    </div>
  );
}

function Investment({ data, locale }: { data: FinanceDashboard; locale: Locale }) {
  const { t } = useTranslation();
  const inv = data.headlines.find((h) => h.metric === "value.investment");
  const v = inv && inv.value.state === "value" ? num(inv.value.value) : null;
  if (v === null) return null;
  return (
    <p className="eh-invest">
      {t("home.value.investment")}: <strong>{compact(v, locale)}</strong> {t("home.value.sar")}
    </p>
  );
}

// ---------- attention list ----------
function Attention({ summary, raid, locale }: { summary: Summary | undefined; raid: RaidItem[]; locale: Locale }) {
  const { t } = useTranslation();
  const decisions = summary?.keyDecisions.items ?? [];
  const open = raid.filter((r) => r.status !== "closed");
  if (decisions.length === 0 && open.length === 0) return <p className="eh-muted">{t("home.attention.none")}</p>;
  return (
    <ul className="eh-attn">
      {decisions.map((d, i) => (
        <li key={`d${i}`} className="eh-attn__item">
          <span className={`status-chip status-chip--${ragClass(d.rag)}`}>{t("home.attention.decision")}</span>
          <div>
            <p className="eh-attn__text">{d.label}</p>
            <p className="eh-muted eh-small">
              {d.code ?? ""} {d.dueDate ? `· ${t("home.attention.due")} ${formatDate(d.dueDate, locale) ?? d.dueDate}` : ""}
            </p>
          </div>
        </li>
      ))}
      {open.map((r) => (
        <li key={r.id} className="eh-attn__item">
          <span className={`status-chip status-chip--${r.impact === "high" ? "off-track" : "at-risk"}`}>
            {t(`home.attention.type.${r.type}`, { defaultValue: r.type })}
          </span>
          <div>
            <p className="eh-attn__text">{r.description}</p>
            <p className="eh-muted eh-small">
              {r.code ?? ""} · {t("home.attention.impact")}: {t(`home.level.${r.impact ?? "unknown"}`, { defaultValue: r.impact ?? "—" })}
              {r.probability ? ` · ${t("home.attention.probability")}: ${t(`home.level.${r.probability}`, { defaultValue: r.probability })}` : ""}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}

// ---------- roadmap timeline ----------
function Timeline({ data, locale }: { data: Roadmap; locale: Locale }) {
  const { t } = useTranslation();
  const inis = data.initiatives.filter((i) => i.plannedStart && i.plannedEnd);
  if (inis.length === 0) return <p className="eh-muted">{t("home.unknown")}</p>;
  const msDates = data.milestones.map((m) => m.actualDate ?? m.forecastDate ?? m.approvedDate).filter(Boolean) as string[];
  const all = [...inis.flatMap((i) => [i.plannedStart!, i.plannedEnd!]), ...msDates].sort();
  const start = Date.parse(all[0]!.slice(0, 7) + "-01");
  const endD = new Date(Date.parse(all[all.length - 1]!));
  const end = Date.UTC(endD.getUTCFullYear(), endD.getUTCMonth() + 1, 1);
  const pct = (d: string | number) => ((typeof d === "number" ? d : Date.parse(d)) - start) / (end - start) * 100;
  const months: number[] = [];
  for (let d = new Date(start); d.getTime() < end; d = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1))) {
    months.push(d.getTime());
  }
  const monthFmt = new Intl.DateTimeFormat(intlLocale(locale), { month: "short", timeZone: "UTC" });
  const today = Date.now();
  const todayPct = today >= start && today <= end ? pct(today) : null;
  return (
    <div className="eh-tl">
      <div className="eh-tl__head" aria-hidden="true">
        <span />
        <div className="eh-tl__scale">
          {months.map((mo) => (
            <span key={mo} style={{ insetInlineStart: `${pct(mo)}%` }}>
              {monthFmt.format(new Date(mo))}
            </span>
          ))}
        </div>
      </div>
      {inis.map((i) => (
        <div key={i.id} className="eh-tl__row">
          <div className="eh-tl__name">
            <strong>{i.code}</strong> <span>{i.name}</span>
          </div>
          <div className="eh-tl__track">
            {todayPct !== null ? <span className="eh-tl__today" style={{ insetInlineStart: `${todayPct}%` }} /> : null}
            <span
              className="eh-tl__bar"
              style={{ insetInlineStart: `${pct(i.plannedStart!)}%`, inlineSize: `${pct(i.plannedEnd!) - pct(i.plannedStart!)}%` }}
              title={`${i.code}: ${formatDate(i.plannedStart, locale)} – ${formatDate(i.plannedEnd, locale)}`}
            />
            {data.milestones
              .filter((m) => m.initiativeId === i.id)
              .map((m) => {
                const d = m.actualDate ?? m.forecastDate ?? m.approvedDate;
                if (!d) return null;
                return (
                  <span
                    key={m.id}
                    className={`eh-tl__ms${m.actualDate ? " eh-tl__ms--done" : ""}`}
                    style={{ insetInlineStart: `${pct(d)}%` }}
                    title={`${m.title} · ${formatDate(d, locale) ?? d}`}
                  />
                );
              })}
          </div>
        </div>
      ))}
      <p className="eh-legend">
        <span className="eh-legend__item">
          <i className="eh-swatch eh-swatch--bar" /> {t("home.roadmap.plan")}
        </span>
        <span className="eh-legend__item">
          <i className="eh-swatch eh-swatch--ms" /> {t("home.roadmap.milestone")}
        </span>
        {todayPct !== null ? (
          <span className="eh-legend__item">
            <i className="eh-swatch eh-swatch--today" /> {t("home.roadmap.today")}
          </span>
        ) : null}
      </p>
    </div>
  );
}
