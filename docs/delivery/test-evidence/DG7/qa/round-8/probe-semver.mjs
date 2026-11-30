// qa-verifier DG7 round 8 (F-DG7-1141): offline probe of scripts/verify-dependency-pins.mjs.
// Usage: node probe-semver.mjs <path-to-verify-dependency-pins.mjs>
// Extracts the semverSatisfies arrow function and ALLOWED_LICENCES set verbatim from the script source (the script
// itself calls `npm view` at top level, so it is not imported) and evaluates them on fixed cases. No network.
import { readFileSync } from "node:fs";

const src = readFileSync(process.argv[2], "utf8");
const fn = /const semverSatisfies = \(v, range\) => \{[\s\S]*?\n\};\n/.exec(src);
const lic = /const ALLOWED_LICENCES = new Set\(\[[\s\S]*?\]\);/.exec(src);
if (!fn || !lic) {
  console.error("could not extract semverSatisfies / ALLOWED_LICENCES");
  process.exit(3);
}
const { semverSatisfies, ALLOWED_LICENCES } = new Function(
  `${fn[0]}\n${lic[0]}\nreturn { semverSatisfies, ALLOWED_LICENCES };`,
)();

// [version, range, correct semver answer]
const cases = [
  ["6.0.2", ">=4.8.4 <6.1.0", true], // the F-DG7-1141 row (typescript-eslint 8.71.0 peer)
  ["6.0.9", ">=4.8.4 <6.1.0", true],
  ["6.1.0", ">=4.8.4 <6.1.0", false],
  ["5.9.3", ">=4.8.4 <6.1.0", true],
  ["4.8.3", ">=4.8.4 <6.1.0", false], // major-only comparison also accepts this (wrong in the other direction)
  ["7.0.0", ">=4.8.4 <6.1.0", false],
  ["10.0.0", "^9.0.0 || ^10.0.0", true],
];
let wrong = 0;
for (const [v, r, want] of cases) {
  const got = semverSatisfies(v, r);
  const ok = got === want;
  if (!ok) wrong++;
  console.log(`${ok ? "agree   " : "DISAGREE"} semverSatisfies(${JSON.stringify(v)}, ${JSON.stringify(r)}) = ${got}; full semver = ${want}`);
}
for (const l of ["MIT", "MIT-0", "(MIT OR GPL-3.0-or-later)"])
  console.log(`ALLOWED_LICENCES.has(${JSON.stringify(l)}) = ${ALLOWED_LICENCES.has(l)}`);
console.log(`disagreements: ${wrong}`);
process.exit(0);
