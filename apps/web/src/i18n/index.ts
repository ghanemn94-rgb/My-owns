// i18n (ADR-0009 §2, REQ-S15-007). Two catalogues with identical key sets (tested): Arabic (RTL, default) and English
// (LTR). Each locale is split into namespace files that are merged into one resource per locale.
// The locale choice: /me `preferredLocale` after sign-in (persisted with PUT /me/preferences), and localStorage as
// the pre-sign-in hint. `public/locale-boot.js` applies the stored hint to <html lang dir> before first paint.
import i18next, { type i18n as I18n } from "i18next";
import { initReactI18next } from "react-i18next";
import { DEFAULTS, LOCALES, type Locale } from "@mth/shared";
import { formatBusinessDate } from "../lib/format.ts";
import arAdmin from "./ar/admin.json" with { type: "json" };
import arDecisions from "./ar/decisions.json" with { type: "json" };
import arDefine from "./ar/define.json" with { type: "json" };
import arDesign from "./ar/design.json" with { type: "json" };
import arDiagnose from "./ar/diagnose.json" with { type: "json" };
import arEvidence from "./ar/evidence.json" with { type: "json" };
import arGates from "./ar/gates.json" with { type: "json" };
import arKpi from "./ar/kpi.json" with { type: "json" };
import arAuth from "./ar/auth.json" with { type: "json" };
import arCommon from "./ar/common.json" with { type: "json" };
import arNav from "./ar/nav.json" with { type: "json" };
import arProblems from "./ar/problems.json" with { type: "json" };
import arTeam from "./ar/team.json" with { type: "json" };
import arTransformations from "./ar/transformations.json" with { type: "json" };
// P3 (DG3) namespaces: one per page area, each owned by its FE task (p3-work-split §4).
import arPortfolio from "./ar/portfolio.json" with { type: "json" };
import arReadiness from "./ar/readiness.json" with { type: "json" };
import arDispensations from "./ar/dispensations.json" with { type: "json" };
import arPrioritization from "./ar/prioritization.json" with { type: "json" };
import arRoadmap from "./ar/roadmap.json" with { type: "json" };
import arDependencies from "./ar/dependencies.json" with { type: "json" };
import arCapacity from "./ar/capacity.json" with { type: "json" };
import arBusinessCases from "./ar/businessCases.json" with { type: "json" };
import arBenefitFormulas from "./ar/benefitFormulas.json" with { type: "json" };
import enAdmin from "./en/admin.json" with { type: "json" };
import enDecisions from "./en/decisions.json" with { type: "json" };
import enDefine from "./en/define.json" with { type: "json" };
import enDesign from "./en/design.json" with { type: "json" };
import enDiagnose from "./en/diagnose.json" with { type: "json" };
import enEvidence from "./en/evidence.json" with { type: "json" };
import enGates from "./en/gates.json" with { type: "json" };
import enKpi from "./en/kpi.json" with { type: "json" };
import enAuth from "./en/auth.json" with { type: "json" };
import enCommon from "./en/common.json" with { type: "json" };
import enNav from "./en/nav.json" with { type: "json" };
import enProblems from "./en/problems.json" with { type: "json" };
import enTeam from "./en/team.json" with { type: "json" };
import enTransformations from "./en/transformations.json" with { type: "json" };
import enPortfolio from "./en/portfolio.json" with { type: "json" };
import enReadiness from "./en/readiness.json" with { type: "json" };
// P4 slices I and C namespaces (T-DG4-FE-A).
import arMyWorkP4 from "./ar/myWork.json" with { type: "json" };
import arApprovalsP4 from "./ar/approvals.json" with { type: "json" };
import arDelegationsP4 from "./ar/delegations.json" with { type: "json" };
import arCalendarP4 from "./ar/calendar.json" with { type: "json" };
import arGroupsP4 from "./ar/groups.json" with { type: "json" };
import arDecisionRightsP4 from "./ar/decisionRights.json" with { type: "json" };
import arRaciP4 from "./ar/raci.json" with { type: "json" };
import enMyWorkP4 from "./en/myWork.json" with { type: "json" };
import enApprovalsP4 from "./en/approvals.json" with { type: "json" };
import enDelegationsP4 from "./en/delegations.json" with { type: "json" };
import enCalendarP4 from "./en/calendar.json" with { type: "json" };
import enGroupsP4 from "./en/groups.json" with { type: "json" };
import enDecisionRightsP4 from "./en/decisionRights.json" with { type: "json" };
import enRaciP4 from "./en/raci.json" with { type: "json" };
// P4 slice A namespace (T-DG4-FE-B): the KPI engine screens (pages/kpi).
import arKpiP4 from "./ar/kpiP4.json" with { type: "json" };
import enKpiP4 from "./en/kpiP4.json" with { type: "json" };
import arBenefitsP4 from "./ar/benefitsP4.json" with { type: "json" };
import enBenefitsP4 from "./en/benefitsP4.json" with { type: "json" };
import arRaidP4 from "./ar/raidP4.json" with { type: "json" };
import enRaidP4 from "./en/raidP4.json" with { type: "json" };
import arGovernanceP4 from "./ar/governanceP4.json" with { type: "json" };
import enGovernanceP4 from "./en/governanceP4.json" with { type: "json" };
import arAdoptionP4 from "./ar/adoptionP4.json" with { type: "json" };
import enAdoptionP4 from "./en/adoptionP4.json" with { type: "json" };
import arSustainP4 from "./ar/sustainP4.json" with { type: "json" };
import enSustainP4 from "./en/sustainP4.json" with { type: "json" };
// P4 slice J namespace (T-DG4-FE-G): dashboards, Executive Overview, workspace header, My Work sections.
import arDashboards from "./ar/dashboards.json" with { type: "json" };
import arHome from "./ar/home.json" with { type: "json" };
import enHome from "./en/home.json" with { type: "json" };
import enDashboards from "./en/dashboards.json" with { type: "json" };
// P4 slice E execution panels on the initiative page (T-DG4-FE-D2): budget lines, execution, schedule network.
import arExecutionP4 from "./ar/executionP4.json" with { type: "json" };
import enExecutionP4 from "./en/executionP4.json" with { type: "json" };
// P4 slice G closure namespace (T-DG4-FE-F): status model, closure and transition decisions (pages/closure).
import arClosureP4 from "./ar/closureP4.json" with { type: "json" };
import enClosureP4 from "./en/closureP4.json" with { type: "json" };
// P4 slice H change control and phase workspace namespaces (T-DG4-FE-F2): pages/change-requests, pages/phases.
import arChangeRequestsP4 from "./ar/changeRequestsP4.json" with { type: "json" };
import enChangeRequestsP4 from "./en/changeRequestsP4.json" with { type: "json" };
import arPhasesP4 from "./ar/phasesP4.json" with { type: "json" };
import enPhasesP4 from "./en/phasesP4.json" with { type: "json" };
// P4 slice K and the RAG policy (T-DG4-FE-G2).
import arTraceability from "./ar/traceability.json" with { type: "json" };
import enTraceability from "./en/traceability.json" with { type: "json" };
import enDispensations from "./en/dispensations.json" with { type: "json" };
import enPrioritization from "./en/prioritization.json" with { type: "json" };
import enRoadmap from "./en/roadmap.json" with { type: "json" };
import enDependencies from "./en/dependencies.json" with { type: "json" };
import enCapacity from "./en/capacity.json" with { type: "json" };
import enBusinessCases from "./en/businessCases.json" with { type: "json" };
import enBenefitFormulas from "./en/benefitFormulas.json" with { type: "json" };
// P5 slice A namespace (T-DG5-FE-B): the Playbook Studio, methodology-migration and source-coverage screens.
import arStudio from "./ar/studio.json" with { type: "json" };
import enStudio from "./en/studio.json" with { type: "json" };
// P5 slice B namespace (T-DG5-FE-C): the form builder and the common form framework (ADR-0041).
import arForms from "./ar/forms.json" with { type: "json" };
import enForms from "./en/forms.json" with { type: "json" };
// P5 slices C, D and E namespace (T-DG5-FE-D): procedures, automation, jobs operations, approval routes, gate conditions,
// notification preferences and the meeting cut-off pack.
import arWorkflowsP5 from "./ar/workflowsP5.json" with { type: "json" };
import enWorkflowsP5 from "./en/workflowsP5.json" with { type: "json" };
// P5 slice F namespace (T-DG5-FE-E): reports and snapshots, exports, presentation mode, owner updates, evidence register.
import arReportsP5 from "./ar/reportsP5.json" with { type: "json" };
import enReportsP5 from "./en/reportsP5.json" with { type: "json" };
// P5 slices G and H namespace (T-DG5-FE-F): the 90-day launch plan, the Day-90 leadership test, the health check and
// its scoring schemes, KPI restatement, formula preview and the optional financial metrics.
import arLaunchHealthP5 from "./ar/launchHealthP5.json" with { type: "json" };
import enLaunchHealthP5 from "./en/launchHealthP5.json" with { type: "json" };
// P5 slices I and J namespace (T-DG5-FE-G): the playbook reader, provenance badges and question tags, Branding Settings,
// the demo labels, the environment screen and the guided walkthrough.
import arPlaybookP5 from "./ar/playbookP5.json" with { type: "json" };
import enPlaybookP5 from "./en/playbookP5.json" with { type: "json" };
// P6 slice E (T-DG6-FE-A; ADR-0051 §2): the restricted-records label of totals (`access.includesRestrictedRecords`).
// All Arabic of the P6 blocks (here, nav, problems, myWork) is provisional: see ./provisional-ar-p6.ts (JSON has no comments).
import arAccess from "./ar/access.json" with { type: "json" };
import enAccess from "./en/access.json" with { type: "json" };
// P6 slice D (T-DG6-FE-E; ADR-0059): the optional assistant panel and Administration > AI assistant. Its Arabic is
// provisional (components/assistant/provisional-ar.ts; ADR-0059 §1, §8, §10).
import arAssistant from "./ar/assistant.json" with { type: "json" };
import enAssistant from "./en/assistant.json" with { type: "json" };
// P6 slices E, F, J and C screens (T-DG6-FE-B): Administration > Audit, Security, Sensitive grants, Operations, Identity,
// Storage, Notifications; the sensitivity panel, the evidence preview and the deep-link landing. Arabic provisional.
import arAdminP6 from "./ar/adminP6.json" with { type: "json" };
import enAdminP6 from "./en/adminP6.json" with { type: "json" };
// P6 slice H (T-DG6-FE-D; ADR-0057): search, saved views, filter chips and contextual help. Its Arabic is provisional
// (components/saved-views/provisional-ar.ts).
import arProductivity from "./ar/productivity.json" with { type: "json" };
import enProductivity from "./en/productivity.json" with { type: "json" };
// P6 slices B and A (T-DG6-FE-C; ADR-0055, ADR-0056): Administration > Integrations, Strategy and KPIs > Imports and the
// deliverable's external-change confirmation. Their Arabic is provisional (pages/integrations/provisional-ar.ts).
import arIntegrations from "./ar/integrations.json" with { type: "json" };
import enIntegrations from "./en/integrations.json" with { type: "json" };
import arImports from "./ar/imports.json" with { type: "json" };
import enImports from "./en/imports.json" with { type: "json" };
import arExternalChange from "./ar/externalChange.json" with { type: "json" };
import enExternalChange from "./en/externalChange.json" with { type: "json" };
// P6 slice I (T-DG6-FE-F; ADR-0061 §8): the explanation panels (E1, E2, E4, E5) and the Branding Settings contrast
// report. Its Arabic is provisional (./provisional-ar-p6.ts, source "fe-f").
import arExplanations from "./ar/explanations.json" with { type: "json" };
import enExplanations from "./en/explanations.json" with { type: "json" };
// P7 (DG7) Administration screens of slices C and D (T-DG7-FE-B; p7-work-split §C.8, §D.2).
import arTransfer from "./ar/transfer.json" with { type: "json" };
import enTransfer from "./en/transfer.json" with { type: "json" };
// P7 (DG7) Administration > Requirement register and About this release (T-DG7-FE-C; p7-work-split §I.2, §I.3).
import arRelease from "./ar/release.json" with { type: "json" };
import enRelease from "./en/release.json" with { type: "json" };
// P7 (DG7) Administration > Retention (T-DG7-FE-C2; p7-work-split §E.6).
import arRetention from "./ar/retention.json" with { type: "json" };
import enRetention from "./en/retention.json" with { type: "json" };

/** Namespace files per locale; the key-parity test walks exactly these. */
export const catalogues = {
  ar: {
    common: arCommon,
    nav: arNav,
    auth: arAuth,
    transformations: arTransformations,
    admin: arAdmin,
    problems: arProblems,
    diagnose: arDiagnose,
    kpi: arKpi,
    define: arDefine,
    design: arDesign,
    decisions: arDecisions,
    gates: arGates,
    evidence: arEvidence,
    team: arTeam,
    portfolio: arPortfolio,
    readiness: arReadiness,
    dispensations: arDispensations,
    prioritization: arPrioritization,
    roadmap: arRoadmap,
    dependencies: arDependencies,
    capacity: arCapacity,
    businessCases: arBusinessCases,
    benefitFormulas: arBenefitFormulas,
    myWork: arMyWorkP4,
    approvals: arApprovalsP4,
    delegations: arDelegationsP4,
    calendar: arCalendarP4,
    groups: arGroupsP4,
    decisionRights: arDecisionRightsP4,
    raci: arRaciP4,
    kpiP4: arKpiP4,
    benefitsP4: arBenefitsP4,
    raidP4: arRaidP4,
    governanceP4: arGovernanceP4,
    adoptionP4: arAdoptionP4,
    sustainP4: arSustainP4,
    dashboards: arDashboards,
    home: arHome,
    executionP4: arExecutionP4,
    closureP4: arClosureP4,
    changeRequestsP4: arChangeRequestsP4,
    phasesP4: arPhasesP4,
    traceability: arTraceability,
    studio: arStudio,
    forms: arForms,
    workflowsP5: arWorkflowsP5,
    reportsP5: arReportsP5,
    launchHealthP5: arLaunchHealthP5,
    playbookP5: arPlaybookP5,
    access: arAccess,
    assistant: arAssistant,
    adminP6: arAdminP6,
    productivity: arProductivity,
    integrations: arIntegrations,
    imports: arImports,
    externalChange: arExternalChange,
    explanations: arExplanations,
    transfer: arTransfer,
    release: arRelease,
    retention: arRetention,
  },
  en: {
    common: enCommon,
    nav: enNav,
    auth: enAuth,
    transformations: enTransformations,
    admin: enAdmin,
    problems: enProblems,
    diagnose: enDiagnose,
    kpi: enKpi,
    define: enDefine,
    design: enDesign,
    decisions: enDecisions,
    gates: enGates,
    evidence: enEvidence,
    team: enTeam,
    portfolio: enPortfolio,
    readiness: enReadiness,
    dispensations: enDispensations,
    prioritization: enPrioritization,
    roadmap: enRoadmap,
    dependencies: enDependencies,
    capacity: enCapacity,
    businessCases: enBusinessCases,
    benefitFormulas: enBenefitFormulas,
    myWork: enMyWorkP4,
    approvals: enApprovalsP4,
    delegations: enDelegationsP4,
    calendar: enCalendarP4,
    groups: enGroupsP4,
    decisionRights: enDecisionRightsP4,
    raci: enRaciP4,
    kpiP4: enKpiP4,
    benefitsP4: enBenefitsP4,
    raidP4: enRaidP4,
    governanceP4: enGovernanceP4,
    adoptionP4: enAdoptionP4,
    sustainP4: enSustainP4,
    dashboards: enDashboards,
    home: enHome,
    executionP4: enExecutionP4,
    closureP4: enClosureP4,
    changeRequestsP4: enChangeRequestsP4,
    phasesP4: enPhasesP4,
    traceability: enTraceability,
    studio: enStudio,
    forms: enForms,
    workflowsP5: enWorkflowsP5,
    reportsP5: enReportsP5,
    launchHealthP5: enLaunchHealthP5,
    playbookP5: enPlaybookP5,
    access: enAccess,
    assistant: enAssistant,
    adminP6: enAdminP6,
    productivity: enProductivity,
    integrations: enIntegrations,
    imports: enImports,
    externalChange: enExternalChange,
    explanations: enExplanations,
    transfer: enTransfer,
    release: enRelease,
    retention: enRetention,
  },
} as const;

export const LOCALE_STORAGE_KEY = "mth.locale";

export function isLocale(value: unknown): value is Locale {
  return typeof value === "string" && (LOCALES as readonly string[]).includes(value);
}

export function directionOf(locale: Locale): "rtl" | "ltr" {
  return locale === "ar" ? "rtl" : "ltr";
}

export function storedLocale(): Locale | null {
  try {
    const v = globalThis.localStorage?.getItem(LOCALE_STORAGE_KEY);
    return isLocale(v) ? v : null;
  } catch {
    return null;
  }
}

export function rememberLocale(locale: Locale): void {
  try {
    globalThis.localStorage?.setItem(LOCALE_STORAGE_KEY, locale);
  } catch {
    // Storage may be disabled; the server preference still persists the choice after sign-in.
  }
}

/** Sets <html lang dir> (ADR-0009: logical CSS then mirrors the whole layout). */
export function applyDocumentLocale(locale: Locale, doc: Document = document): void {
  doc.documentElement.lang = locale;
  doc.documentElement.dir = directionOf(locale);
}

export function initialLocale(): Locale {
  return storedLocale() ?? (DEFAULTS.locale satisfies Locale);
}

export function createI18n(locale: Locale = initialLocale()): I18n {
  const instance = i18next.createInstance();
  void instance.use(initReactI18next).init({
    resources: {
      ar: { translation: catalogues.ar },
      en: { translation: catalogues.en },
    },
    lng: locale,
    fallbackLng: false, // a missing key must be visible in tests, never silently English in an Arabic screen
    supportedLngs: [...LOCALES],
    interpolation: { escapeValue: false }, // React escapes
    returnNull: false,
    initAsync: false,
  });
  // ADR-0038 Q1 (T-DG4-FE-R3): "{{date, businessDate}}" formats a "YYYY-MM-DD" business date for the text's own
  // language, as every other business date is shown (lib/format.ts; never shifted by a time-zone offset). A value that
  // is not a business date is shown as it was sent.
  instance.services.formatter?.add("businessDate", (value: unknown, lng: string | undefined) => {
    const raw = typeof value === "string" ? value : String(value ?? "");
    return formatBusinessDate(raw, isLocale(lng) ? lng : DEFAULTS.locale) ?? raw;
  });
  instance.on("languageChanged", (lng) => {
    if (isLocale(lng) && typeof document !== "undefined") applyDocumentLocale(lng);
  });
  if (typeof document !== "undefined") applyDocumentLocale(locale);
  return instance;
}

export function currentLocale(instance: I18n): Locale {
  return isLocale(instance.language) ? instance.language : DEFAULTS.locale;
}
