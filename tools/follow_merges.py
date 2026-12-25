"""Items other editors have merged: put the surviving item's number in matches/people.csv
and the merge in matches/merged.csv, which joined.py reads to stop adding ancestors there."""
import csv, io
from quickstatements import MATCHES, api, chunks, read_matches

people = read_matches()
by = {p["qid"]: p for p in people.values() if p["qid"]}
moved, both, log = 0, [], []
for part in chunks(by, 50):
    for r in api(action="query", titles="|".join(part), redirects=1)["query"].get("redirects", []):
        p = by[r["from"]]
        log.append([p["fsid"], r["from"], r["to"], p["name"]])
        if r["to"] in by:  # two people in the list are now one item: not decided here
            both.append(f"{p['name']} ({p['fsid']}) and {by[r['to']]['name']} ({by[r['to']]['fsid']}) are both {r['to']}")
            continue
        print(p["name"], p["fsid"], r["from"], "->", r["to"])
        p["qid"] = r["to"]
        moved += 1
out = io.StringIO()
w = csv.DictWriter(out, fieldnames=list(next(iter(people.values()))), lineterminator="\n")
w.writeheader()
w.writerows(people.values())
MATCHES.write_text(out.getvalue(), encoding="utf-8", newline="")
path = MATCHES.parent / "merged.csv"
seen = {tuple(x[:3]) for x in csv.reader(open(path, encoding="utf-8"))}
with open(path, "a", encoding="utf-8", newline="") as f:
    csv.writer(f, lineterminator="\n").writerows(x for x in log if tuple(x[:3]) not in seen)
print(moved, "merged items followed; left for a decision:", both or "none")
