# qa-verifier DG7 round 15: the 54 assigned DG7-final rows of docs/delivery/requirements.csv at the candidate source e50825082
# and their equality with the round-5..13 candidate source 453af0ead. Read-only.
import csv, io, subprocess, sys
IDS = """REQ-DLV-005 REQ-DLV-008 REQ-DLV-009 REQ-DLV-010 REQ-DLV-011 REQ-DLV-012 REQ-DLV-014 REQ-DLV-018 REQ-DLV-021 REQ-DLV-024
REQ-DLV-027 REQ-DLV-028 REQ-DLV-030 REQ-DLV-031 REQ-DLV-039 REQ-DLV-040 REQ-DLV-041 REQ-S01-001 REQ-S01-006 REQ-S02-003
REQ-S02-005 REQ-S16-008 REQ-S16-009 REQ-S16-024 REQ-S16-031 REQ-S16-033 REQ-S17-004 REQ-S19-001 REQ-S19-002 REQ-S19-003
REQ-S19-005 REQ-S19-007 REQ-S19-008 REQ-S19-009 REQ-S19-010 REQ-S19-011 REQ-S19-012 REQ-S19-013 REQ-S19-014 REQ-S19-015
REQ-S19-016 REQ-S19-017 REQ-S19-018 REQ-S19-019 REQ-S20-018 REQ-S20-019 REQ-S20-023 REQ-S20-026 REQ-S20-027 REQ-S20-028
REQ-S20-031 REQ-S21-002 REQ-S21-003 REQ-S21-004""".split()
def load(rev):
    t = subprocess.run(["git", "show", f"{rev}:docs/delivery/requirements.csv"], capture_output=True, text=True, check=True).stdout
    return list(csv.DictReader(io.StringIO(t)))
cur = load("e508250829395fe2694ed54ca3bad031880c34f1"); old = load("453af0ead")
print("assigned ids:", len(IDS), "distinct:", len(set(IDS)))
print("columns:", list(cur[0].keys()))
idk = [k for k in cur[0] if k.lower() in ("id", "req_id", "requirement_id")][0]
byid = {r[idk]: r for r in cur}; oldby = {r[idk]: r for r in old}
dg7 = sorted(r[idk] for r in cur if r.get("final_gate") == "DG7")
print("rows total:", len(cur), "DG7-final rows:", len(dg7), "status counts:", {s: sum(1 for r in cur if r.get("status") == s) for s in set(r.get("status") for r in cur)})
print("assigned == DG7-final set:", set(IDS) == set(dg7), "missing:", sorted(set(dg7) - set(IDS)), "extra:", sorted(set(IDS) - set(dg7)))
bad = 0
for i in IDS:
    r = byid.get(i)
    if not r: print("MISSING", i); bad += 1; continue
    same = r == oldby.get(i)
    if r.get("status") != "IMPLEMENTED" or r.get("final_gate") != "DG7" or not same: bad += 1
    print(f"{i} final_gate={r.get('final_gate')} status={r.get('status')} unchanged_vs_453af0ead={same} acceptance={r.get('acceptance','')[:150]!r}")
print("rows identical overall vs 453af0ead:", cur == old)
print("problems:", bad); sys.exit(1 if bad else 0)
