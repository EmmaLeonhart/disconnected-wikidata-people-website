"""Fill in the qid column of matches/people.csv for parents whose items now exist on Wikidata."""
import csv
import io
from quickstatements import MATCHES, read_matches, read_wikidata

people = read_matches()
taken = {p["qid"] for p in people.values() if p["qid"]}
holders, _ = read_wikidata(people)
missing = []
for f, p in people.items():
    if not p["qid"]:
        found = [q for q in holders.get(f, ()) if q not in taken]
        if len(found) == 1:
            p["qid"] = found[0]
            print(p["name"], f, found[0])
        else:
            missing.append(f"{p['name']} ({f}): {found or 'no item yet'}")
# Written in one go at the end, so an error cannot leave half a file.
out = io.StringIO()
w = csv.DictWriter(out, fieldnames=list(next(iter(people.values()))), lineterminator="\n")
w.writeheader()
w.writerows(people.values())
MATCHES.write_text(out.getvalue(), encoding="utf-8", newline="")
print("Not recorded:", missing or "none")
