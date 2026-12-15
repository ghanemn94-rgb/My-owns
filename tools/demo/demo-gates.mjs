// Demo-only: completes the product-gate criteria of a synthetic transformation through the product HTTP API and records
// SYNTHETIC business decisions by demo users (roaming.user.tl submits, roaming.user.sp decides; never the same person).
// These are illustrative demonstration approvals in a disposable local database, not real business approvals, and no
// product gate (G1-G6) implies an engineering delivery gate (DG0-DG7).
const tl = "roaming.user.tl";
const sp = "roaming.user.sp";
const bo = "roaming.user.bo";

export function gateSteps({ call, must, items, tb, U, SYN }) {
  const ok = (r, what) => {
    if (!r.ok && r.status !== 409) throw new Error(`${what}: ${r.status} ${JSON.stringify(r.body).slice(0, 400)}`);
    return r.body;
  };

  /** A note evidence item linked to a record and verified by the business owner (never its creator). */
  async function verifiedEvidence(tid, title, noteBody, recordType, recordId) {
    const all = items(await must(tl, "GET", `${tb(tid)}/evidence?limit=100`));
    let ev = all.find((e) => e.title === title);
    if (!ev) {
      ev = await must(tl, "POST", `${tb(tid)}/evidence`, {
        kind: "note", title, evidenceType: "data_extract", source: "Synthetic demonstration extract",
        ownerUserId: U.tl, noteBody: `${noteBody} ${SYN}`,
      });
    }
    const links = items(await must(tl, "GET", `${tb(tid)}/evidence-links?recordType=${recordType}&recordId=${recordId}`));
    if (!links.some((l) => l.evidenceId === ev.id))
      ok(await call(tl, "POST", `${tb(tid)}/evidence-links`, { evidenceId: ev.id, recordType, recordId }), "evidence link");
    if (ev.reviewStatus !== "verified")
      await must(bo, "POST", `${tb(tid)}/evidence/${ev.id}/review`,
        { result: "verified", accessibilityStatus: "accessible", note: `Synthetic review. ${SYN}` }, ev.version);
  }

  async function g1(p, tid, kpiIds) {
    const g = p.g1;
    // Charter (with the thesis G2 reads).
    const ch = await call(tl, "GET", `${tb(tid)}/charter`);
    if (ch.status === 404) {
      await must(tl, "POST", `${tb(tid)}/charter`, {
        transformationName: p.name, executiveSponsorUserId: U.sp, transformationLeadUserId: U.tl,
        caseForChange: g.caseForChange, inScope: g.inScope, outOfScope: g.outOfScope, baselineDate: "2026-05-31",
        targetHorizonValue: 12, targetHorizonUnit: "months", governanceForum: "Synthetic transformation steering committee",
        decisionRights: `Sponsor decides gates; lead runs delivery. ${SYN}`, successDefinition: `${p.northStar} ${SYN}`,
        thesisChange: g.thesis[0], thesisOutcomes: g.thesis[1], thesisBenefits: g.thesis[2], thesisBecause: g.thesis[3],
      });
    }
    // One measurable baseline (the first KPI's) with verified evidence; it backs every T01 row.
    const bls = items(await must(tl, "GET", `${tb(tid)}/baselines?limit=100`));
    const k0 = p.kpis[0];
    let bl = bls.find((b) => b.metric === k0.name);
    if (!bl) {
      bl = await must(tl, "POST", `${tb(tid)}/baselines`, {
        metric: k0.name, unit: k0.unitLabel, scope: "operational", kpiDefinitionId: kpiIds[0], value: k0.baseline,
        source: "Synthetic operational extract (demonstration)", baselineDate: "2026-05-31", ownerUserId: U.kds,
      });
    }
    await verifiedEvidence(tid, `Baseline extract: ${k0.name}`, `Baseline ${k0.baseline} at 2026-05-31.`, "baseline", bl.id);
    // The six seeded T01 rows.
    for (const d of items(await must(tl, "GET", `${tb(tid)}/diagnostic-items?limit=100`))) {
      if (d.currentState && d.rootCause && d.impactText && d.confidence && d.baselineId) continue;
      const text = g.diagnostic[d.dimensionCode] ?? g.diagnostic.default;
      await must(tl, "PATCH", `${tb(tid)}/diagnostic-items/${d.id}`, {
        currentState: `${text[0]} (synthetic)`, rootCause: `${text[1]} (synthetic)`, impactText: `${text[2]} (synthetic)`,
        confidence: "M", baselineId: bl.id, ownerUserId: U.tl,
      }, d.version);
    }
    const findings = items(await must(tl, "GET", `${tb(tid)}/diagnostic-findings?limit=100`));
    if (!findings.some((f) => f.kind === "root_cause" && f.status === "confirmed"))
      await must(tl, "POST", `${tb(tid)}/diagnostic-findings`, {
        workstreamCode: "process_operations", kind: "root_cause", statement: g.finding, confidence: "M",
        status: "confirmed", ownerUserId: U.tl,
      });
    const pools = items(await must(tl, "GET", `${tb(tid)}/value-pools?limit=100`));
    if (pools.length === 0)
      await must(tl, "POST", `${tb(tid)}/value-pools`, {
        name: g.valuePool[0], driver: g.valuePool[1], workstreamCode: "business_financial", quantificationStatus: "quantified",
        upsideAmount: g.valuePool[2], downsideAmount: g.valuePool[3], currency: "SAR", materiality: "material",
        confidence: "M", ownerUserId: U.bo,
      });
  }

  async function g2(p, tid, kpiIds) {
    const outcomes = items(await must(tl, "GET", `${tb(tid)}/outcomes?limit=100`));
    let o = outcomes.find((x) => x.isTopOutcome && x.status !== "archived");
    if (!o) {
      o = await must(tl, "POST", `${tb(tid)}/outcomes`, {
        statement: p.outcome, description: SYN, ownerUserId: U.bo, isTopOutcome: true, topRank: 1,
        specificConfirmed: true, strategicallyRelevantConfirmed: true, causalChain: p.g1.thesis.join(" "),
      });
    }
    const t02 = items(await must(tl, "GET", `${tb(tid)}/outcome-kpis?limit=100`));
    for (const [i, k] of p.kpis.entries()) {
      let row = t02.find((x) => x.kpiDefinitionId === kpiIds[i] && x.status !== "archived");
      if (!row) {
        row = await must(tl, "POST", `${tb(tid)}/outcome-kpis`, {
          outcomeId: o.id, kpiDefinitionId: kpiIds[i], baselineValue: k.baseline, targetValue: k.target,
          targetDate: "2026-12-31", ownerUserId: U.bo, ordinal: i + 1,
          trajectoryPoints: k.plan.map((v, j) => ({ date: ["2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30", "2026-12-31"][j], value: v })),
        });
      }
      if (row.trajectoryStatus !== "approved")
        await must(sp, "POST", `${tb(tid)}/outcome-kpis/${row.id}/trajectory-approval`, { note: `Synthetic approval. ${SYN}` }, row.version);
    }
    const guards = items(await must(tl, "GET", `${tb(tid)}/strategic-guardrails?limit=100`));
    if (!guards.some((x) => x.status === "active"))
      await must(tl, "POST", `${tb(tid)}/strategic-guardrails`, {
        title: p.guardrail[0], category: p.guardrail[1], statement: `${p.guardrail[2]} ${SYN}`, ownerUserId: U.sp,
      });
  }

  async function g3(p, tid) {
    const cells = async () => ((await must(tl, "GET", `${tb(tid)}/tom-canvas`)).cells ?? []).map((x) => x.cell);
    for (const c of await cells()) {
      if (c.status === "ready") continue;
      const label = c.dimensionCode.replace(/_/g, " ");
      await must(tl, "PATCH", `${tb(tid)}/tom-canvas/${c.dimensionCode}`, {
        currentDesign: `Current ${label} for the ${p.code} scope (synthetic).`,
        targetDesign: `Target ${label} that supports: ${p.northStar}`, ownerUserId: U.tl, status: "ready",
      }, c.version);
    }
    const dims = (await cells()).map((c) => c.dimensionCode);
    if (items(await must(tl, "GET", `${tb(tid)}/tom-gaps?limit=100`)).length === 0)
      await must(tl, "POST", `${tb(tid)}/tom-gaps`, {
        dimensionCode: dims.includes("processes") ? "processes" : dims[0], currentState: p.g3.gap[0], targetState: p.g3.gap[1],
        gap: p.g3.gap[2], ownerUserId: U.wl,
      });
    if (items(await must(tl, "GET", `${tb(tid)}/capability-heatmap?limit=100`)).length === 0)
      await must(tl, "POST", `${tb(tid)}/capability-heatmap`, {
        name: p.g3.capability, description: SYN, currentLevel: 2, targetLevel: 4, sourcingNeed: "build", ownerUserId: U.wl,
      });
    if (!items(await must(tl, "GET", `${tb(tid)}/journeys?limit=100`)).some((j) => j.state === "future"))
      await must(tl, "POST", `${tb(tid)}/journeys`, {
        name: p.g3.journey, kind: "journey", state: "future", description: SYN, ownerUserId: U.wl, status: "active",
      });
  }

  /** Submits the gate (lead) and approves it (Sponsor), unless it is already approved. */
  async function decide(p, tid, code) {
    let view = await must(tl, "GET", `${tb(tid)}/gates/${code}`);
    if (view.gate.status === "approved") return true;
    const missing = view.criteria.filter((c) => c.mandatory && c.completeness !== "complete");
    if (missing.length) {
      console.log(`${p.code} ${code}: not submitted, incomplete:`, missing.map((c) => `${c.key} ${JSON.stringify(c.missing).slice(0, 300)}`).join(" | "));
      return false;
    }
    if (view.gate.status !== "submitted" && view.gate.status !== "in_review") {
      await must(tl, "POST", `${tb(tid)}/gates/${code}/submissions`, { submissionNote: `Synthetic submission. ${SYN}` }, view.gate.version);
      view = await must(tl, "GET", `${tb(tid)}/gates/${code}`);
    }
    await must(sp, "POST", `${tb(tid)}/gates/${code}/decision`, {
      submissionNo: view.gate.latestSubmissionNo, outcome: "approved",
      rationale: `Synthetic demonstration decision by a demo user (illustrative; not a real business approval). ${SYN}`,
      ...(code === "G1" ? { agreements: { problem: true, baseline: true, materialValuePools: true } } : {}),
    }, view.gate.version);
    console.log(`${p.code}: ${code} approved (synthetic)`);
    return true;
  }

  return { g1, g2, g3, decide };
}
