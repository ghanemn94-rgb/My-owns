
// ---- qa-verifier DG7 round 16 (T-DG7-REV-QA-RG16): adversarial probes of the D-291 re-listing rule (rules.mjs l.498-503).
// Evidence-only test: appended to a TEMPORARY copy of tools/gates/tests/validator.test.mjs in a disposable clone (it needs
// that file's module-local fixture helpers) and run with --test-name-pattern QA-RG16. Never part of the candidate.
const QA_R1 = "docs/delivery/reviews/DG0/round-1/code-security-reviewer.findings.json";
const qaOrig = (repo) => get(repo, QA_R1).findings.find((f) => f.id === "F-DG0-101");
const qaErrs = (repo, label) => { const e = validateGate(repo, "DG0"); console.log(`## ${label}: ${e.length} error(s)`); for (const x of e) console.log(`   - ${x}`); return e; };
const REPORTER = /reported_by .* but the sidecar belongs to/;
const IMMUT = (k) => new RegExp(`F-DG0-101 ${k} .* differs from its first raising sidecar`);

test("QA-RG16-A verbatim re-listing in a later (gate) round: reporter check passes; the planted file is still caught as an unbound gate-round output", () => {
  const { repo } = buildValidRepo(); approveAndCommit(repo);
  put(repo, "docs/delivery/reviews/DG0/round-2/domain-reviewer.findings.json", { findings: [qaOrig(repo)] });
  const e = qaErrs(repo, "A verbatim");
  assert.ok(!e.some((x) => REPORTER.test(x)));
});
for (const [k, v] of [["severity", "Low"], ["mandatory_violation", false], ["title", "harmless wording"], ["requirement", "REQ-PB-001"], ["stage_id", "DG0x"]]) {
  test(`QA-RG16-B re-listing that changes immutable ${k} is rejected`, () => {
    const { repo } = buildValidRepo(); approveAndCommit(repo);
    put(repo, "docs/delivery/reviews/DG0/round-2/domain-reviewer.findings.json", { findings: [{ ...qaOrig(repo), [k]: v }] });
    const e = qaErrs(repo, `B ${k}`);
    assert.ok(e.some((x) => IMMUT(k).test(x)) || (k === "stage_id" && e.some((x) => /labelled DG0x/.test(x))), `changed ${k} must be rejected`);
  });
}
test("QA-RG16-C re-listing that changes mutable text (reproduction/actual/evidence/owner/status/reported_in) cannot reach findings.json: the FIRST version stays the reference", () => {
  const { repo } = buildValidRepo(); approveAndCommit(repo);
  const o = qaOrig(repo);
  put(repo, "docs/delivery/reviews/DG0/round-2/domain-reviewer.findings.json", { findings: [{ ...o, reproduction: "LAUNDERED", actual: "fine", evidence: ["x"], owner: "qa-verifier", status: "CLOSED_VERIFIED", reported_in: "docs/delivery/reviews/DG0/round-2/domain-reviewer.json" }] });
  const e = qaErrs(repo, "C mutable");
  assert.ok(!e.some((x) => REPORTER.test(x) || IMMUT("severity").test(x)));
  // findings.json must still compare against the round-1 version: edit findings.json to the laundered text and see if anything notices
  edit(repo, "docs/delivery/findings.json", (d) => { d.findings[0].reproduction = "LAUNDERED"; d.findings[0].severity = "Low"; });
  const e2 = qaErrs(repo, "C findings.json severity edited to Low");
  assert.ok(e2.some((x) => /severity in findings.json \("Low"\) differs from the reviewer's \("High"\)/.test(x)), "findings.json must still be held to the first raising version");
});
test("QA-RG16-D a NEW id with a foreign reporter is rejected (an invented finding cannot ride on the rule)", () => {
  const { repo } = buildValidRepo(); approveAndCommit(repo);
  put(repo, "docs/delivery/reviews/DG0/round-2/domain-reviewer.findings.json", { findings: [{ ...qaOrig(repo), id: "F-DG0-555", title: "invented" }] });
  const e = qaErrs(repo, "D invented");
  assert.ok(e.some((x) => /F-DG0-555 reported_by code-security-reviewer but the sidecar belongs to domain-reviewer/.test(x)));
});
test("QA-RG16-E a foreign-reporter listing placed BEFORE the real raising (earlier round) is rejected", () => {
  const { repo } = buildValidRepo(); approveAndCommit(repo);
  const o = { ...qaOrig(repo), id: "F-DG0-556", reported_by: "qa-verifier" };
  put(repo, "docs/delivery/reviews/DG0/round-1/domain-reviewer.findings.json", { findings: [o] });
  put(repo, "docs/delivery/reviews/DG0/round-2/qa-verifier.findings.json", { findings: [o] });
  const e = qaErrs(repo, "E pre-dated foreign listing");
  assert.ok(e.some((x) => /round-1\/domain-reviewer\.findings\.json: finding F-DG0-556 reported_by qa-verifier but the sidecar belongs to domain-reviewer/.test(x)));
});
test("QA-RG16-F a forged round-0 sidecar (sorts before round-1) with the real reporter but a DOWNGRADED severity is caught", () => {
  const { repo } = buildValidRepo(); approveAndCommit(repo);
  put(repo, "docs/delivery/reviews/DG0/round-0/domain-reviewer.findings.json", { findings: [{ ...qaOrig(repo), severity: "Low" }] });
  const e = qaErrs(repo, "F round-0 forged");
  assert.ok(e.some((x) => /round-0\/domain-reviewer\.findings\.json: finding F-DG0-101 reported_by code-security-reviewer but the sidecar belongs to domain-reviewer/.test(x)));
});
test("QA-RG16-G same-round: a domain sidecar re-lists a code-security finding of the SAME round with another severity", () => {
  const { repo } = buildValidRepo(); approveAndCommit(repo);
  put(repo, "docs/delivery/reviews/DG0/round-1/domain-reviewer.findings.json", { findings: [{ ...qaOrig(repo), severity: "Medium" }] });
  const e = qaErrs(repo, "G same-round");
  assert.ok(e.some((x) => IMMUT("severity").test(x)));
});
