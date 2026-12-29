"""Whose ancestors we stop adding: starting people with an ancestor somebody merged (Emma, 2026-12-25).
"we add people until somebody in their ancestry gets merged"; "it's just related to merging". A starting person stops,
on all their lines, once an ancestor was merged into another item (matches/merged.csv, written by follow_merges.py).
Reaching someone who already had an item, or Charlemagne, does not stop anyone.
Our own two batches creating the same person, and the pair being merged, does not count (Emma, 2026-12-29): NOT_COUNTED.
Usage: joined.py  -> matches/stopped.csv"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "matches"
# Items emptied by merging a double of our own making. Listed by item, so a later merge of the same person by someone else counts.
NOT_COUNTED = {"Q143271077", "Q143271080", "Q143271082", "Q143271086", "Q143271096", "Q143271099",
               "Q143269415"}  # the last is Joan Hughes, the same collision


def parallel():
    """The second copies of the step-parents' trees (pipeline/rebuild_tree.py), made for Emma to merge by hand (2026-12-29)."""
    with open(HERE / "parallel.csv", encoding="utf-8") as f:
        return {r["qid"] for r in csv.DictReader(f)}


def counted(rows):
    """FamilySearch IDs of the people whose merge stops a line."""
    ours = NOT_COUNTED | parallel()
    return {r["fsid"] for r in rows if r["from"] not in ours and r["to"] not in ours}


def ancestors(f, people):
    """f and everyone recorded above them."""
    seen, todo = set(), [f]
    while todo:
        x = todo.pop()
        if x in people and x not in seen:
            seen.add(x)
            todo += [people[x]["father"], people[x]["mother"]]
    return seen


def starting(people):
    parents = {p[k] for p in people.values() for k in ("father", "mother")}
    return [f for f in people if f not in parents]


def stopped(people, merged):
    """{starting person: reason}. merged: FamilySearch IDs of people whose item was merged."""
    out = {}
    for s in starting(people):
        n = sum(f in merged for f in ancestors(s, people) if f != s)
        if n:
            out[s] = f"{n} ancestor{'s' if n > 1 else ''} merged into other items"
    return out


def closed(people, stops):
    """Everyone nobody is added above."""
    return set().union(*(ancestors(s, people) for s in stops)) if stops else set()


if __name__ == "__main__":
    people = {r["fsid"]: r for r in csv.DictReader(open(HERE / "people.csv", encoding="utf-8"))}
    merged = counted(csv.DictReader(open(HERE / "merged.csv", encoding="utf-8")))
    stops = stopped(people, merged)
    with open(HERE / "stopped.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["fsid", "qid", "name", "reason"])
        w.writerows([s, people[s]["qid"], people[s]["name"], why] for s, why in stops.items())
    print(len(stops), "of", len(starting(people)), "starting people stopped")
