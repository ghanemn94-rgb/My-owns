// Demo-only data for tools/demo/enrich-demo.mjs: three synthetic transformations (FTTH, CARE, WBB) entered through the
// product HTTP API. EVERY NUMBER AND TEXT HERE IS SYNTHETIC: an illustrative example, not Mobily actual performance.
// Percentages are fractions (0.26 = 26 %); every value is a decimal string.
export const SYN = "Synthetic demonstration (illustrative; not Mobily actual performance).";

// Monthly trajectory dates (Jun..Dec 2026) and the months that get accepted actuals (the open periods).
export const PLAN_DATES = ["2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30", "2026-12-31"];

// kind: ratio  -> actuals are [numerator, denominator] (weighted ratio); flow -> value (sum); stock -> value (last value).
// plan: 7 values on PLAN_DATES. actuals: by period label.
export const PROJECTS = [
  {
    code: "FTTH",
    benefit: { title: "FTTH subscription revenue uplift (synthetic)", type: "revenue", valueClass: "revenue_uplift", fsLine: "Revenue - fixed broadband (synthetic)",
      planned: [["2026-07-01", "2026-09-30", "6500000"], ["2026-10-01", "2026-12-31", "9800000"]],
      forecast: [["2026-07-01", "2026-09-30", "5900000"], ["2026-10-01", "2026-12-31", "8100000"]] },
    outcome: "FTTH take-up reaches 32 % of homes passed by December 2026 (synthetic)",
    guardrail: ["No installation without a confirmed appointment (synthetic)", "cx", "Every installation is booked in a confirmed time slot; no unannounced visits."],
    g3: {
      gap: ["Three field visits per installation (synthetic)", "One visit from survey to activation (synthetic)", "Field scheduling and crew skills (synthetic)"],
      capability: "Field workforce scheduling (synthetic)",
      journey: "Order-to-activation in one visit (synthetic)",
    },
    g1: {
      caseForChange: `Fiber passes many homes that never connect: take-up is low and installations take too long. ${SYN}`,
      inScope: `FTTH build in priority districts, installation, activation and take-up campaigns. ${SYN}`,
      outOfScope: `Enterprise fiber, wholesale access and mobile backhaul. ${SYN}`,
      thesis: [
        "If we accelerate the build and move to one-visit installation (synthetic),",
        "then take-up and net additions will rise and lead time will fall (synthetic),",
        "which will create fixed-broadband revenue growth (synthetic),",
        "because passed homes convert when installation is fast and offers reach them (synthetic).",
      ],
      diagnostic: {
        customer: ["Customers wait about 9.5 days for installation", "Multi-visit installation process", "Orders cancelled before activation"],
        process: ["Survey, civil work and activation are separate visits", "Field scheduling is manual", "Lead time and cost per install"],
        technology: ["Homes-passed inventory is updated monthly", "No real-time network inventory feed", "Sales target homes that are not ready"],
        default: ["Fiber take-up is 22 % of homes passed", "Rollout focused on build, not conversion", "Low return on fiber capex"],
      },
      finding: "Installation needs three separate field visits, which drives lead time and cancellations (synthetic).",
      valuePool: ["Fiber take-up uplift (synthetic)", "Convert passed homes to paying FTTH subscribers", "42000000", "18000000"],
    },
    name: "FTTH Transformation (synthetic)",
    description: `Fiber-to-the-home rollout and activation: pass more homes, connect them faster and grow take-up. ${SYN}`,
    northStar: "Connect more homes to fiber, faster (synthetic).",
    gatesToApprove: ["G1", "G2", "G3"],
    kpis: [
      {
        name: "FTTH take-up rate (synthetic)",
        description: `Homes connected as a share of homes passed by fiber. ${SYN}`,
        unitKind: "percentage", unitLabel: "%", polarity: "higher_is_better", kind: "ratio",
        numeratorLabel: "Homes connected (synthetic)", denominatorLabel: "Homes passed (synthetic)",
        baseline: "0.22", target: "0.32", valid: ["0", "1"],
        plan: ["0.23", "0.245", "0.26", "0.275", "0.29", "0.305", "0.32"],
        // on track
        actuals: { "2026-08": ["104400", "400000"], "2026-09": ["111520", "410000"], "2026-10": ["120960", "420000"], "2026-11": ["129430", "430000"] },
      },
      {
        name: "FTTH installation lead time (synthetic)",
        description: `Average calendar days from order to activated fiber connection. ${SYN}`,
        unitKind: "duration", unitLabel: "days", polarity: "lower_is_better", kind: "ratio",
        numeratorLabel: "Total installation days (synthetic)", denominatorLabel: "Installations completed (synthetic)",
        baseline: "9.5", target: "5", valid: ["0", "60"],
        plan: ["9", "8.3", "7.6", "6.9", "6.2", "5.6", "5"],
        // at risk (Nov 6.0 vs plan 5.6)
        actuals: { "2026-08": ["78000", "10000"], "2026-09": ["75600", "10500"], "2026-10": ["72600", "11000"], "2026-11": ["69000", "11500"] },
      },
      {
        name: "FTTH net additions (synthetic)",
        description: `Net new FTTH subscribers in the month (connections minus disconnections). ${SYN}`,
        unitKind: "count", unitLabel: "homes", polarity: "higher_is_better", kind: "flow",
        baseline: "8500", target: "12000", valid: ["-100000", "1000000"],
        plan: ["9000", "9500", "10000", "10500", "11000", "11500", "12000"],
        // off track (Nov 9800 vs plan 11500)
        actuals: { "2026-08": "9100", "2026-09": "9300", "2026-10": "9600", "2026-11": "9800" },
      },
    ],
    initiatives: [
      {
        name: "Fiber build acceleration (synthetic)", start: "2026-03-01", end: "2026-10-31",
        objective: `Pass 120k additional homes with FTTH in priority districts. ${SYN}`,
        milestones: [["Priority districts design approved (synthetic)", "2026-04-15"], ["120k homes passed (synthetic)", "2026-10-15"]],
      },
      {
        name: "One-visit installation (synthetic)", start: "2026-05-01", end: "2026-12-31",
        objective: `Cut installation lead time to 5 days with one-visit field scheduling. ${SYN}`,
        milestones: [["Field scheduling tool live (synthetic)", "2026-08-31"], ["Lead time at 5 days (synthetic)", "2026-12-15"]],
      },
      {
        name: "Fiber take-up campaigns (synthetic)", start: "2026-07-01", end: "2027-03-31",
        objective: `Convert passed homes to connected homes through door-to-door and digital offers. ${SYN}`,
        milestones: [["Door-to-door wave 1 complete (synthetic)", "2026-11-30"]],
      },
    ],
    raid: [
      { type: "risk", impact: "high", probability: "medium", due: "2027-01-31",
        description: "Municipal permit delays could slow fiber build in two districts (synthetic).",
        mitigation: "Joint permit desk with the municipality; re-sequence the build plan (synthetic)." },
      { type: "issue", impact: "medium", due: "2026-12-31",
        description: "Installer capacity shortfall in the central region in November (synthetic).",
        mitigation: "Add two partner installation crews for December (synthetic)." },
      { type: "dependency", impact: "medium", due: "2027-02-28", from: 2, to: 1, dependencyType: "tech",
        description: "Take-up campaigns depend on the homes-passed inventory from the build programme (synthetic)." },
    ],
    decision: {
      title: "Approve a second installation partner for the central region (synthetic)",
      whyNow: "Installer capacity is the main constraint on take-up in Q1 (synthetic).",
      options: ["Add a second installation partner", "Extend overtime for the current partner"],
      recommendation: "Option A: add a second partner for six months (synthetic).",
      impactOfDelay: "About 2,000 fewer connections per month while the shortfall lasts (synthetic).",
      requiredDate: "2027-01-15",
    },
  },
  {
    code: "CARE",
    benefit: { title: "Care cost-to-serve saving (synthetic)", type: "cost", valueClass: "cash_saving", fsLine: "Opex - customer care (synthetic)",
      planned: [["2026-07-01", "2026-09-30", "3200000"], ["2026-10-01", "2026-12-31", "4500000"]],
      forecast: [["2026-07-01", "2026-09-30", "2900000"], ["2026-10-01", "2026-12-31", "3700000"]] },
    outcome: "Eight in ten customer issues resolved at the first contact by December 2026 (synthetic)",
    guardrail: ["Agent handling time may not rise more than 10 % (synthetic)", "cx", "First-contact resolution must not be bought with long calls."],
    g3: {
      gap: ["Agents search several tools for answers (synthetic)", "Guided resolution in one agent desktop (synthetic)", "Knowledge content and desktop integration (synthetic)"],
      capability: "Guided troubleshooting (synthetic)",
      journey: "Report a fault in the app (synthetic)",
    },
    g1: {
      caseForChange: `Too many customer issues need more than one contact, and most requests still go through agents. ${SYN}`,
      inScope: `Contact centre, digital self-service journeys, NPS follow-up. ${SYN}`,
      outOfScope: `Retail stores and enterprise account management. ${SYN}`,
      thesis: [
        "If we give agents guided resolution and move top requests to the app (synthetic),",
        "then first-contact resolution, self-service share and NPS will improve (synthetic),",
        "which will create lower cost to serve and lower churn (synthetic),",
        "because most repeat calls come from unresolved or unclear first answers (synthetic).",
      ],
      diagnostic: {
        customer: ["Care NPS is 18 points", "Issues not resolved at first contact", "Detractors churn twice as often"],
        process: ["First-contact resolution is 68 %", "No guided troubleshooting for agents", "Repeat calls at 19 % of callers"],
        technology: ["Only 31 % of requests complete digitally", "Key journeys missing in the app", "Agent cost per request"],
        default: ["Care cost grows with volume", "Contact reasons are not analysed", "Cost to serve"],
      },
      finding: "Agents lack guided troubleshooting, so the same issue returns as a repeat call (synthetic).",
      valuePool: ["Cost-to-serve reduction (synthetic)", "Fewer repeat calls and more digital requests", "26000000", "9000000"],
    },
    name: "Care Transformation (synthetic)",
    description: `Customer-care experience: resolve issues first time, shift to digital self-service and cut repeat calls. ${SYN}`,
    northStar: "Resolve every customer issue right the first time (synthetic).",
    gatesToApprove: ["G1", "G2"],
    kpis: [
      {
        name: "First-contact resolution (synthetic)",
        description: `Share of care contacts resolved in the first contact. ${SYN}`,
        unitKind: "percentage", unitLabel: "%", polarity: "higher_is_better", kind: "ratio",
        numeratorLabel: "Contacts resolved first time (synthetic)", denominatorLabel: "Care contacts (synthetic)",
        baseline: "0.68", target: "0.8", valid: ["0", "1"],
        plan: ["0.69", "0.7", "0.72", "0.74", "0.76", "0.78", "0.8"],
        // on track
        actuals: { "2026-08": ["876000", "1200000"], "2026-09": ["871200", "1170000"], "2026-10": ["872100", "1140000"], "2026-11": ["871155", "1110000"] },
      },
      {
        name: "Care NPS (synthetic)",
        description: `Net Promoter Score of customers after a care interaction. ${SYN}`,
        unitKind: "score", unitLabel: "NPS points", polarity: "higher_is_better", kind: "stock",
        baseline: "18", target: "35", valid: ["-100", "100"],
        plan: ["20", "22", "24", "27", "30", "32", "35"],
        // at risk (Nov 29.5 vs plan 32)
        actuals: { "2026-08": "23", "2026-09": "25", "2026-10": "27", "2026-11": "29.5" },
      },
      {
        name: "Digital self-service share (synthetic)",
        description: `Share of service requests completed in the app or web without an agent. ${SYN}`,
        unitKind: "percentage", unitLabel: "%", polarity: "higher_is_better", kind: "ratio",
        numeratorLabel: "Requests completed digitally (synthetic)", denominatorLabel: "Service requests (synthetic)",
        baseline: "0.31", target: "0.45", valid: ["0", "1"],
        plan: ["0.32", "0.34", "0.36", "0.38", "0.4", "0.42", "0.45"],
        // off track (Nov 0.37 vs plan 0.42)
        actuals: { "2026-08": ["700000", "2000000"], "2026-09": ["727200", "2020000"], "2026-10": ["744600", "2040000"], "2026-11": ["762200", "2060000"] },
      },
      {
        name: "Repeat-call rate (synthetic)",
        description: `Share of customers calling again within 7 days about the same issue. ${SYN}`,
        unitKind: "percentage", unitLabel: "%", polarity: "lower_is_better", kind: "ratio",
        numeratorLabel: "Repeat callers within 7 days (synthetic)", denominatorLabel: "Unique callers (synthetic)",
        baseline: "0.19", target: "0.12", valid: ["0", "1"],
        plan: ["0.185", "0.175", "0.165", "0.155", "0.145", "0.135", "0.12"],
        // on track
        actuals: { "2026-08": ["114100", "700000"], "2026-09": ["103360", "680000"], "2026-10": ["93060", "660000"], "2026-11": ["84480", "640000"] },
      },
    ],
    initiatives: [
      {
        name: "Agent knowledge base and guided resolution (synthetic)", start: "2026-04-01", end: "2026-11-30",
        objective: `Give agents guided troubleshooting to lift first-contact resolution. ${SYN}`,
        milestones: [["Top-50 intents scripted (synthetic)", "2026-06-30"], ["Guided resolution in all queues (synthetic)", "2026-11-15"]],
      },
      {
        name: "Digital self-service journeys (synthetic)", start: "2026-06-01", end: "2027-02-28",
        objective: `Move the ten highest-volume requests into the app. ${SYN}`,
        milestones: [["Bill and plan journeys live (synthetic)", "2026-09-30"], ["Fault reporting journey live (synthetic)", "2027-01-31"]],
      },
      {
        name: "Closed-loop NPS follow-up (synthetic)", start: "2026-08-01", end: "2026-12-31",
        objective: `Call back detractors within 48 hours and fix root causes. ${SYN}`,
        milestones: [["Detractor call-back team in place (synthetic)", "2026-09-15"]],
      },
    ],
    raid: [
      { type: "risk", impact: "high", probability: "high", due: "2027-01-15",
        description: "App release freeze in December may delay the fault-reporting journey (synthetic).",
        mitigation: "Agree a release exception for the journey with IT (synthetic)." },
      { type: "issue", impact: "medium", due: "2026-12-20",
        description: "Self-service adoption below plan for the last three months (synthetic).",
        mitigation: "In-call nudges to the app and a simplified login (synthetic)." },
      { type: "dependency", impact: "low", due: "2027-01-31", from: 3, to: 1, dependencyType: "data",
        description: "NPS follow-up needs the contact-reason data from the knowledge base rollout (synthetic)." },
    ],
    decision: {
      title: "Decide whether to make app login optional for bill payment (synthetic)",
      whyNow: "Login friction is the top drop-off reason in self-service journeys (synthetic).",
      options: ["Allow guest bill payment with OTP", "Keep mandatory login"],
      recommendation: "Option A, with OTP verification and a fraud review after 90 days (synthetic).",
      impactOfDelay: "Self-service share stays about 5 points below plan (synthetic).",
      requiredDate: "2027-01-20",
    },
  },
  {
    code: "WBB",
    benefit: { title: "WBB revenue retained through lower churn (synthetic)", type: "revenue", valueClass: "revenue_uplift", fsLine: "Revenue - wireless broadband (synthetic)",
      planned: [["2026-07-01", "2026-09-30", "4100000"], ["2026-10-01", "2026-12-31", "6300000"]],
      forecast: [["2026-07-01", "2026-09-30", "4300000"], ["2026-10-01", "2026-12-31", "5200000"]] },
    outcome: "WBB monthly churn falls to 2.2 % by December 2026 (synthetic)",
    guardrail: ["No new WBB sales at congested sites (synthetic)", "brand", "Sales are blocked where the busy-hour speed is below the promised minimum."],
    g3: {
      gap: ["Store-only buying (synthetic)", "Online buying with coverage check (synthetic)", "Digital journey and logistics (synthetic)"],
      capability: "Coverage-aware online sales (synthetic)",
      journey: "Buy WBB online with next-day delivery (synthetic)",
    },
    g1: {
      caseForChange: `WBB is hard to buy online and churn is high where sites are congested. ${SYN}`,
      inScope: `5G fixed-wireless capacity, online buying journey, churn early warning. ${SYN}`,
      outOfScope: `Mobile broadband plans and FTTH. ${SYN}`,
      thesis: [
        "If we add capacity at congested sites and simplify online buying (synthetic),",
        "then net additions and throughput will rise and churn will fall (synthetic),",
        "which will create home-internet revenue growth (synthetic),",
        "because customers leave when busy-hour speeds drop and give up when buying is complex (synthetic).",
      ],
      diagnostic: {
        customer: ["WBB churn is 3.2 % a month", "Busy-hour speed drops at congested sites", "Lost subscribers and revenue"],
        process: ["Buying needs a store visit", "No online coverage check", "Lost sales"],
        technology: ["Average throughput 85 Mbps", "Capacity not matched to demand", "Speed complaints"],
        default: ["WBB growth below plan", "No churn prediction", "Revenue at risk"],
      },
      finding: "Churn concentrates at sites that are congested in the busy hour (synthetic).",
      valuePool: ["WBB churn reduction and growth (synthetic)", "Retain subscribers and grow net additions", "31000000", "12000000"],
    },
    name: "WBB Transformation (synthetic)",
    description: `Wireless broadband / 5G fixed-wireless access: simpler buying, better speeds, lower churn. ${SYN}`,
    northStar: "Make WBB the easiest home internet to buy and keep (synthetic).",
    gatesToApprove: ["G1"],
    kpis: [
      {
        name: "WBB net additions (synthetic)",
        description: `Net new wireless broadband subscribers in the month. ${SYN}`,
        unitKind: "count", unitLabel: "subscribers", polarity: "higher_is_better", kind: "flow",
        baseline: "5800", target: "8500", valid: ["-100000", "1000000"],
        plan: ["6000", "6400", "6800", "7200", "7600", "8000", "8500"],
        // on track
        actuals: { "2026-08": "6900", "2026-09": "7350", "2026-10": "7700", "2026-11": "8150" },
      },
      {
        name: "WBB churn rate (synthetic)",
        description: `Monthly share of the WBB base that disconnects. ${SYN}`,
        unitKind: "percentage", unitLabel: "%", polarity: "lower_is_better", kind: "ratio",
        numeratorLabel: "Subscribers disconnected (synthetic)", denominatorLabel: "Opening subscriber base (synthetic)",
        baseline: "0.032", target: "0.022", valid: ["0", "1"],
        plan: ["0.031", "0.03", "0.029", "0.027", "0.026", "0.024", "0.022"],
        // off track (Nov 0.0285 vs plan 0.024)
        actuals: { "2026-08": ["9300", "300000"], "2026-09": ["9180", "306000"], "2026-10": ["9019", "311000"], "2026-11": ["9006", "316000"] },
      },
      {
        name: "WBB average throughput (synthetic)",
        description: `Average busy-hour downlink throughput per WBB subscriber. ${SYN}`,
        unitKind: "other", unitLabel: "Mbps", polarity: "higher_is_better", kind: "stock",
        baseline: "85", target: "120", valid: ["0", "10000"],
        plan: ["88", "92", "96", "100", "105", "110", "120"],
        // at risk (Nov 102.5 vs plan 110)
        actuals: { "2026-08": "95", "2026-09": "98", "2026-10": "100", "2026-11": "102.5" },
      },
    ],
    initiatives: [
      {
        name: "5G FWA capacity upgrade (synthetic)", start: "2026-05-01", end: "2026-12-31",
        objective: `Add 5G capacity at the 300 most congested FWA sites. ${SYN}`,
        milestones: [["First 150 sites upgraded (synthetic)", "2026-09-30"], ["All 300 sites upgraded (synthetic)", "2026-12-20"]],
      },
      {
        name: "Online WBB buying journey (synthetic)", start: "2026-07-01", end: "2027-01-31",
        objective: `Coverage check, order and next-day router delivery in one online flow. ${SYN}`,
        milestones: [["Coverage checker live (synthetic)", "2026-09-15"], ["Next-day delivery in 5 cities (synthetic)", "2026-12-31"]],
      },
      {
        name: "Churn early-warning programme (synthetic)", start: "2026-09-01", end: "2027-03-31",
        objective: `Predict churn from speed and usage signals and act before customers leave. ${SYN}`,
        milestones: [["Churn model in pilot (synthetic)", "2026-11-30"]],
      },
    ],
    raid: [
      { type: "risk", impact: "high", probability: "medium", due: "2027-02-28",
        description: "Router supply constraints could cap Q1 net additions (synthetic).",
        mitigation: "Second router vendor qualification and safety stock (synthetic)." },
      { type: "issue", impact: "high", due: "2026-12-31",
        description: "Churn above plan where sites are congested in the busy hour (synthetic).",
        mitigation: "Prioritise the congested sites in the capacity upgrade (synthetic)." },
      { type: "dependency", impact: "medium", due: "2027-01-31", from: 3, to: 1, dependencyType: "data",
        description: "The churn model needs per-site throughput feeds from the capacity programme (synthetic)." },
    ],
    decision: {
      title: "Choose the second router vendor for WBB (synthetic)",
      whyNow: "Supply constraints put Q1 net additions at risk (synthetic).",
      options: ["Qualify vendor X", "Qualify vendor Y", "Stay single-vendor with safety stock"],
      recommendation: "Option A: shorter qualification and existing logistics (synthetic).",
      impactOfDelay: "Up to 3,000 fewer net additions in Q1 (synthetic).",
      requiredDate: "2027-01-31",
    },
  },
];
