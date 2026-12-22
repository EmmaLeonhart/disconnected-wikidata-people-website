"""Find people on Wikidata who have a genealogical identifier but no link to any relative.

Queries the Wikidata Query Service and writes docs/data/. Any query that still
fails after its retries fails the whole run, so a partial list is never published.

    python tools/build.py                    every identifier
    python tools/build.py --only P4638,P1819 a quick test
"""
import argparse, collections, csv, datetime, io, json, pathlib, sys, time
import urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ENDPOINT = "https://query.wikidata.org/sparql"
UA = "disconnected-wikidata-people-query/1.0 (emma@order.life)"
OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "data"
SHOWN = 2000    # rows per list on the page; the CSV has everyone
BATCH = 400     # people per details query
WORKERS = 3     # the service allows five queries at once per client

# property: (name, link to a profile or None, number of slices)
PROPS = {
    "P2889": ("FamilySearch", "https://www.familysearch.org/tree/person/details/$1", 1),
    "P2949": ("WikiTree", "https://www.wikitree.com/wiki/$1", 10),
    "P2600": ("Geni", None, 10),
    "P1185": ("Rodovid", None, 1),
    "P1819": ("Genealogics", None, 1),
    "P3051": ("Kindred Britain", None, 1),
    "P4108": ("GEDBAS", None, 1),
    "P4116": ("JewAge", None, 1),
    "P4159": ("WeRelate", None, 1),
    "P4193": ("Familypedia", None, 1),
    "P4620": ("Merkelstiftung", None, 1),
    "P4638": ("The Peerage", None, 1),
    "P7929": ("Roglo", None, 1),
    "P7931": ("Adelsvapen", None, 1),
    "P7969": ("DAR", None, 1),
    "P8094": ("GeneaStar", None, 1),
    "P8143": ("SAR", None, 1),
    "P8172": ("Sejm-Wielki.pl", None, 1),
    "P8857": ("CRGPG", None, 1),
    "P9129": ("Hungarian Peerage", None, 1),
}
# father, mother, child, spouse, sibling, relative, partner, stepparent, parent
RELATIVES = "|".join("wdt:" + p for p in
    "P22 P25 P40 P26 P3373 P1038 P451 P3448 P8810".split())


def sparql(query, tries=5):
    body = urllib.parse.urlencode({"query": query}).encode()
    for attempt in range(tries):
        try:
            req = urllib.request.Request(ENDPOINT, body, {"User-Agent": UA, "Accept": "text/csv"})
            with urllib.request.urlopen(req, timeout=90) as r:
                text = r.read().decode("utf-8")
            if "java.util.concurrent.TimeoutException" in text:
                raise OSError("query timed out part way through its results")
            return list(csv.DictReader(io.StringIO(text)))
        except (OSError, urllib.error.HTTPError) as e:
            if attempt == tries - 1:
                raise
            wait = 15 * (attempt + 1)
            if isinstance(e, urllib.error.HTTPError):
                after = e.headers.get("Retry-After", "")
                wait = max(wait, int(after) if after.isdigit() else 0)
            print(f"  {e}; retrying in {wait}s", file=sys.stderr, flush=True)
            time.sleep(wait)


def find(job):
    """People with this identifier whose QID ends in `end`. A query that keeps failing is cut into ten."""
    prop, end = job
    part = f'FILTER(STRENDS(STR(?x), "{end}"))' if end else ""
    query = f"""SELECT ?x ?id WHERE {{
      ?x wdt:{prop} ?id . {part} ?x wdt:P31 wd:Q5 .
      FILTER NOT EXISTS {{ ?x {RELATIVES} ?r }}
      FILTER NOT EXISTS {{ ?y {RELATIVES} ?x }} }}"""
    if len(end) == 2:
        return prop, sparql(query)
    try:
        return prop, sparql(query, 3)
    except OSError as e:
        print(f"  {prop} {end or 'all'}: {e}; cutting it into ten", file=sys.stderr, flush=True)
    # No person has a QID of one digit, so the ten cover everyone.
    return prop, [row for digit in "0123456789" for row in find((prop, digit + end))[1]]


def details(qids):
    return sparql(f"""SELECT ?x (SAMPLE(?n) AS ?name) (MIN(YEAR(?b)) AS ?born)
      (MIN(YEAR(?d)) AS ?died) (SAMPLE(?s) AS ?links) (SAMPLE(?w) AS ?enwiki) WHERE {{
      VALUES ?x {{ {" ".join("wd:" + q for q in qids)} }}
      OPTIONAL {{ ?x rdfs:label ?en . FILTER(LANG(?en) = "en") }}
      OPTIONAL {{ ?x rdfs:label ?mul . FILTER(LANG(?mul) = "mul") }}
      BIND(COALESCE(?en, ?mul) AS ?n)
      OPTIONAL {{ ?x wdt:P569 ?b }} OPTIONAL {{ ?x wdt:P570 ?d }}
      OPTIONAL {{ ?x wikibase:sitelinks ?s }}
      OPTIONAL {{ ?w schema:about ?x ; schema:isPartOf <https://en.wikipedia.org/> }}
    }} GROUP BY ?x""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated properties, for a quick test")
    args = ap.parse_args()
    props = args.only.split(",") if args.only else list(PROPS)

    ids = collections.defaultdict(dict)
    jobs = [(p, str(i) if PROPS[p][2] > 1 else "") for p in props for i in range(PROPS[p][2])]
    with ThreadPoolExecutor(WORKERS) as pool:
        for prop, rows in pool.map(find, jobs):
            for r in rows:
                ids[r["x"].rsplit("/", 1)[1]].setdefault(prop, r["id"])
        print(f"{len(ids)} people found", flush=True)
        qids = sorted(ids, key=lambda q: int(q[1:]))
        info = {}
        batches = [qids[i:i + BATCH] for i in range(0, len(qids), BATCH)]
        for n, rows in enumerate(pool.map(details, batches), 1):
            for r in rows:
                info[r["x"].rsplit("/", 1)[1]] = r
            if n % 50 == 0:
                print(f"  details {n}/{len(batches)}", flush=True)

    people = []
    for q in qids:
        r = info.get(q, {})
        people.append({"q": q, "name": r.get("name") or q, "born": r.get("born", ""),
                       "died": r.get("died", ""), "links": int(r.get("links") or 0),
                       "wiki": r.get("enwiki", ""), "ids": ids[q]})
    # Most identifiers first, then most Wikipedia coverage: the likeliest to have findable parents.
    people.sort(key=lambda p: (-len(p["ids"]), -p["links"], int(p["q"][1:])))

    OUT.mkdir(parents=True, exist_ok=True)
    lists = []
    for key in ["all"] + props:
        group = people if key == "all" else [p for p in people if key in p["ids"]]
        with open(OUT / f"{key}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["qid", "name", "born", "died", "sitelinks", "enwiki"] + props)
            for p in group:
                w.writerow([p["q"], p["name"], p["born"], p["died"], p["links"], p["wiki"]]
                           + [p["ids"].get(x, "") for x in props])
        (OUT / f"{key}.json").write_text(
            json.dumps(group[:SHOWN], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        lists.append({"key": key, "name": "All identifiers" if key == "all" else PROPS[key][0],
                      "count": len(group)})
    (OUT / "summary.json").write_text(json.dumps({
        "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
        "shown": SHOWN, "lists": lists,
        "props": {p: {"name": PROPS[p][0], "url": PROPS[p][1]} for p in props},
    }), encoding="utf-8")
    for entry in lists:
        print(f"{entry['name']}: {entry['count']}")


if __name__ == "__main__":
    main()
