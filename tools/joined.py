"""Whose ancestors we stop adding: starting people whose family has joined the world tree (Emma, 2026-12-25).
"if a person has their ancestors merged in somewhere, we no longer do ancestor. We just drop the entire thing."
A starting person stops, on all their lines, if an ancestor was merged into another item (matches/merged.csv,
written by follow_merges.py) or if they or an ancestor descend from Charlemagne (Q3044) on Wikidata.
Usage: joined.py  -> matches/stopped.csv"""
import collections, csv, json, time, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "matches"
CHARLEMAGNE = "Q3044"
OURS_FROM = 142860000  # items numbered from here up were made by this project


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


def descendants(top, up):
    down = collections.defaultdict(set)
    for x, ys in up.items():
        for y in ys:
            down[y].add(x)
    hit, todo = set(), [top]
    while todo:
        for c in down[todo.pop()]:
            if c not in hit:
                hit.add(c)
                todo.append(c)
    return hit


def stopped(people, merged, charlemagne):
    """{starting person: reason}. merged: FamilySearch IDs; charlemagne: item numbers descending from him."""
    out = {}
    for s in starting(people):
        above = ancestors(s, people)
        m = [f for f in above if f in merged and f != s]
        if m:
            out[s] = f"{len(m)} ancestors merged into other items"
        elif any(people[f]["qid"] in charlemagne for f in above):
            out[s] = "line reaches Charlemagne on Wikidata"
    return out


def closed(people, stops):
    """Everyone nobody is added above."""
    return set().union(*(ancestors(s, people) for s in stops)) if stops else set()


def ask(ids):
    q = "SELECT ?x ?y WHERE { VALUES ?x { %s } ?x wdt:P22|wdt:P25 ?y }" % " ".join("wd:" + i for i in ids)
    data = urllib.parse.urlencode({"format": "json", "query": q}).encode()
    for t in range(5):
        try:
            r = urllib.request.Request("https://query.wikidata.org/sparql", data=data,
                                       headers={"User-Agent": "disconnected-wikidata-people-query/1.0"})
            rows = json.load(urllib.request.urlopen(r, timeout=60))["results"]["bindings"]
            return [(b["x"]["value"].rsplit("/", 1)[1], b["y"]["value"].rsplit("/", 1)[1]) for b in rows]
        except Exception as e:
            print("  retry:", e, flush=True)
            time.sleep(5 * (t + 1))
    raise RuntimeError("the query service did not answer: no list written")


def lines_up(people):
    """Parent links on Wikidata above everyone who was there before us, plus our own."""
    up = {}
    front = {p["qid"] for p in people.values() if p["qid"] and int(p["qid"][1:]) < OURS_FROM}
    while front:
        ids = sorted(front)
        up.update((i, set()) for i in ids)
        for k in range(0, len(ids), 400):
            for x, y in ask(ids[k:k + 400]):
                if y.startswith("Q"):
                    up[x].add(y)
        front = {y for i in ids for y in up[i]} - set(up)
    for p in people.values():
        up.setdefault(p["qid"], set()).update(people[p[k]]["qid"] for k in ("father", "mother") if p[k] in people)
    return up


if __name__ == "__main__":
    people = {r["fsid"]: r for r in csv.DictReader(open(HERE / "people.csv", encoding="utf-8"))}
    merged = {r["fsid"] for r in csv.DictReader(open(HERE / "merged.csv", encoding="utf-8"))}
    up = lines_up(people)
    stops = stopped(people, merged, descendants(CHARLEMAGNE, up))
    with open(HERE / "stopped.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["fsid", "qid", "name", "reason"])
        w.writerows([s, people[s]["qid"], people[s]["name"], why] for s, why in stops.items())
    print(len(up), "items read;", len(stops), "of", len(starting(people)), "starting people stopped")
