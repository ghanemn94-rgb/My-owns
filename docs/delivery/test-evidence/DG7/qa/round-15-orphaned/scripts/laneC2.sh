#!/usr/bin/env bash
# qa-verifier DG7 round 15, lane C (after lane A): gate-tool tests, release/licence/deploy tool tests, dependency and
# SBOM checks, secret scans, generated-document checks, handover tools, the protocol audit, OpenAPI coverage over the
# contract suite, the A26 regression test on the candidate, and the A27 resumption re-drill. Ports 32520-32539.
set -u
. "$(dirname "$0")/env.sh"
R="bash $S/run.sh"
M=/home/user/My-owns
# C2: the PostgreSQL-backed part, after lane A (ports 32520-32539 overlap lane A's integration pool).
QA_PG_PORT=32521 MTH_PORT_POOL=32522-32539 $R 78-openapi-coverage bash -c 'tests/qa/support/with-pg.sh npx vitest run --project integration apps/api/test/integration/contract --reporter=json --outputFile.json="$TMPDIR/contract.json" > "$TMPDIR/contract.out" 2>&1; echo "contract suite exit=$?"; node -e "const j=require(process.argv[1]);console.log(\"files\",j.numTotalTestSuites,\"tests\",j.numTotalTests,\"passed\",j.numPassedTests,\"failed\",j.numFailedTests,\"pending\",j.numPendingTests,\"todo\",j.numTodoTests)" "$TMPDIR/contract.json"; node tools/release/openapi-coverage.mjs --vitest-json "$TMPDIR/contract.json" 2>&1 | tail -6; c=${PIPESTATUS[0]}; rm -f "$TMPDIR/contract.json" "$TMPDIR/contract.out"; exit $c'
cp "$M/docs/delivery/test-evidence/DG7/orchestrator/a26/reviewers/qa/qa-a26-bu-update-authz.test.ts" "$C/tests/qa/integration/zz-qa-a26-bu-update-authz.test.ts"
QA_PG_PORT=32523 $R 58b-a26-regression-on-candidate bash tests/qa/support/with-pg.sh npx vitest run --project integration tests/qa/integration/zz-qa-a26-bu-update-authz.test.ts
rm -f "$C/tests/qa/integration/zz-qa-a26-bu-update-authz.test.ts"; echo "copy removed; business_unit.manage on PATCH: $(grep -n 'business_unit.manage' "$C/apps/api/src/modules/organization/routes.ts" | head -3 | tr '\n' ' ')" >> "$E/58b-a26-regression-on-candidate.log"
echo "laneC2 done $(date -u +%FT%TZ)"
