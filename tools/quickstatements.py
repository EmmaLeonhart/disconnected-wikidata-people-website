"""Write QuickStatements for the confirmed FamilySearch matches in matches/people.csv.

Each run compares the matches with live Wikidata and writes only what is still missing:
  - the FamilySearch ID on a matched person's item;
  - the multi-language label ("mul"), the same as the English one, on items labelled only in English;
  - a new item for a parent who has none, linked to the child (P40). Only a child who already has an
    item: that parent's own parents wait for the next run, because a batch cannot link to somebody it is
    creating (Ted Bundy's grandparents, 2026-12-27);
  - the child's father or mother link, in the same run as the parent's creation.
LAST works as a value once per creation: "CHILD P22 LAST S2889 ..." right after the new parent's own lines links the child
back, source included, and LAST then turns into the child (Emma, 2026-12-25; all 58 such lines of 2026-12-22 read back
right). Couples, and a second child of the same parent, are linked in the build after, when the QIDs are in the qid column.

Existing statements are never removed or replaced. Anything that disagrees goes in the
"to check" list instead. People who may be living are never created.
"""
import collections, csv, datetime, json, pathlib, re, sys, time
import urllib.parse, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build import OUT, UA, sparql
from names import CYRILLIC, plain, regular_case, romanize

MATCHES = pathlib.Path(__file__).resolve().parent.parent / "matches" / "people.csv"
SEX = {"M": "Q6581097", "F": "Q6581072"}
# Goes in the edit summary of every edit (Emma, 2026-12-25; "semi-automated not semi-automatic", 2026-12-26).
SUMMARY = " /* semi-automated FamilySearch import */"
FSID = re.compile(r"[A-Z0-9]{4}-[A-Z0-9]{3,4}")
FIRST_OURS = 142_800_000
DATE = re.compile(r"~?\d{4}(-\d\d(-\d\d)?)?")


def read_matches(path=MATCHES):
    people = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            assert None not in r and None not in r.values(), f"wrong number of columns: {r}"
            assert FSID.fullmatch(r["fsid"]) and r["fsid"] not in people, f"bad or repeated fsid: {r}"
            assert not r["qid"] or re.fullmatch(r"Q\d+", r["qid"]), f"bad qid: {r}"
            r.setdefault("fs_name", "")
            label = plain(regular_case(r["name"]))
            if label != r["name"]:  # "Jeanne MARICQ", "Sir John Lee": FamilySearch's own form is kept for "subject named as"
                r["fs_name"] = r["fs_name"] or r["name"]
                r["name"] = label
            assert r["sex"] in SEX and r["name"] and '"' not in r["name"] + r["name_hu"] + r["fs_name"], f"bad row: {r}"
            assert all(not r[k] or DATE.fullmatch(r[k]) for k in ("born", "died")), f"bad date: {r}"
            people[r["fsid"]] = r
    for r in people.values():
        for k, sex in (("father", "M"), ("mother", "F")):
            assert not r[k] or people[r[k]]["sex"] == sex, f"wrong sex for {k} of {r['fsid']}"
    return people


def named(p):
    """The name FamilySearch gives, for the "subject named as" qualifier on the FamilySearch ID (Emma, 2026-12-23)."""
    return p["fs_name"] or p["name"]


def english(p):
    """The English label: a Cyrillic name romanized. None when it cannot be."""
    return romanize(p["name"]) if CYRILLIC.search(p["name"]) else p["name"]


def api(**params):
    """One GET from the live Wikidata API."""
    url = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode({"format": "json", "maxlag": 30, **params})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                data = json.load(r)
            if "error" not in data:
                return data
            problem = data["error"].get("info")
        except OSError as e:
            problem = e
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"Wikidata API failed: {problem}")


def chunks(values, size):
    values = sorted(values)
    return [values[i:i + size] for i in range(0, len(values), size)]


def known_merges(path=None):
    """{old item: surviving item} from matches/merged.csv, following an item merged more than once."""
    path = path or MATCHES.parent / "merged.csv"
    with open(path, encoding="utf-8", newline="") as f:
        to = {r[1]: r[2] for r in csv.reader(f) if len(r) > 2 and re.fullmatch(r"Q\d+", r[1])}
    def last(q):
        seen = set()
        while q in to and q not in seen:
            seen.add(q)
            q = to[q]
        return q
    return {q: last(q) for q in to}


def parallel_copies(path=None):
    """{second copy: older item} from matches/parallel.csv: one person on two items until Emma merges them by hand (2026-12-29).
    A link to either one is a link to that person, so it is not written a second time."""
    path = path or MATCHES.parent / "parallel.csv"
    with open(path, encoding="utf-8", newline="") as f:
        return {r["qid"]: r["older_qid"] for r in csv.DictReader(f) if r["older_qid"]}


def follow(facts, merged):
    """Links can still name an item that was merged away; read them as naming the surviving one."""
    for props in facts.values():
        for prop in ("P22", "P25", "P40", "P26"):
            if prop in props:
                props[prop] = {merged.get(v, v) for v in props[prop]}


def read_wikidata(people):
    """({fsid: items holding it}, {item: {property: values}})

    The query service can run behind, and a parent it has not seen yet would be created twice.
    So IDs are also looked up in the live search index, and statements are read from the items.
    """
    holders = collections.defaultdict(set)
    ids = " ".join(f'"{f}"' for f in people)
    for r in sparql(f"SELECT ?x ?id WHERE {{ VALUES ?id {{ {ids} }} ?x wdt:P2889 ?id }}"):
        holders[r["id"]].add(r["x"].rsplit("/", 1)[1])
    items = {p["qid"] for p in people.values() if p["qid"]} | {q for s in holders.values() for q in s}
    for part in chunks([f for f, p in people.items() if not p["qid"]], 10):
        found = api(action="query", list="search", srnamespace=0, srlimit=50,
                    srsearch="haswbstatement:" + "|".join("P2889=" + f for f in part))
        items |= {r["title"] for r in found["query"]["search"]}
    facts = collections.defaultdict(lambda: collections.defaultdict(set))
    merged = {}
    for part in chunks(items, 50):
        entities = api(action="wbgetentities", ids="|".join(part), props="claims|labels")["entities"]
        for q, e in entities.items():
            if "claims" not in e:
                raise RuntimeError(f"{q} is missing: update matches/people.csv")
            if e["id"] != q:  # merged by another editor: carry on with the surviving item
                merged[q] = q = e["id"]
            for lang, label in e["labels"].items():
                facts[q]["L" + lang].add(label["value"])
                facts[q]["languages"].add(lang)
            for prop in ("P31", "P2889", "P22", "P25", "P40", "P26"):
                for c in e["claims"].get(prop, []):
                    if c["rank"] != "deprecated" and "datavalue" in c["mainsnak"]:
                        v = c["mainsnak"]["datavalue"]["value"]
                        facts[q][prop].add(v if isinstance(v, str) else v["id"])
                        if prop == "P2889" and "P1810" in c.get("qualifiers", {}):
                            facts[q]["named"].add(v)
    if merged:  # matches/people.csv itself is brought up to date by follow_merges.py
        print(f"{len(merged)} items were merged by other editors; following them")
        for p in people.values():
            p["qid"] = merged.get(p["qid"], p["qid"])
    earlier = {**known_merges(), **parallel_copies()}
    follow(facts, {**{old: merged.get(new, new) for old, new in earlier.items()}, **merged})  # earlier merges too: a link keeps the old number until someone edits it
    holders.clear()
    for q in list(facts):
        for f in facts[q]["P2889"]:
            holders[f].add(q)
    return holders, facts


def dated_descendants(kids, people, kids_of):
    """The nearest generation below that has any date: a grandchild born long ago settles it as well as a child does."""
    seen = set()
    while kids and not any(people[k]["born"] or people[k]["died"] for k in kids):
        seen |= set(kids)
        kids = [g for k in kids for g in kids_of.get(k, ()) if g not in seen]
    return [people[k] for k in kids]


# Marked deceased on FamilySearch with no death date, and the death is known from elsewhere. No date is written for them.
KNOWN_DEAD = {"PS3D-ZDM"}  # Kate Cropley: died 29 April 1981 in Leeds, in Cometan's Ancestry tree


def may_be_living(p, year, children=()):
    if p["died"] or p.get("fsid") in KNOWN_DEAD:
        return False
    # With no birth year of their own, a child born long enough ago settles it.
    births = [p["born"]] if p["born"] else [c["born"] for c in children if c["born"]]
    # A child who died that long ago settles it too.
    if not births:
        births = [c["died"] for c in children if c["died"]]
    return not births or min(int(b.strip("~")[:4]) for b in births) > year - 110


def date(prop, value, source):
    parts = value.strip("~").split("-")
    y, m, d = parts + ["00"] * (3 - len(parts))
    circa = ["P1480", "Q5727902"] if value.startswith("~") else []
    julian = "/J" if int(y) < 1583 else ""  # the Gregorian calendar began in October 1582
    return ["LAST", prop, f"+{y}-{m}-{d}T00:00:00Z/{8 + len(parts)}{julian}"] + circa + source


def created_by_us(p, q):
    """Made by one of our batches (the first was on 2026-12-22), and not an older item ours was merged into."""
    return int(q[1:]) >= FIRST_OURS and re.match(r"(Father|Mother|Ancestor) of ", p.get("evidence", "")) is not None


def described(p, child):
    """'father of X (1800–1870)', the English description of a parent we create."""
    born, died = (v.strip("~")[:4] for v in (p["born"], p["died"]))
    years = f"{born}–{died}" if born and died else f"born {born}" if born else f"died {died}" if died else ""
    return f'{"father" if p["sex"] == "M" else "mother"} of {english(child)}' + (f" ({years})" if years else "")


def wives(people):
    """{fsid: "wife of HUSBAND"} for everyone FamilySearch only calls "Mrs. HUSBAND" (Emma, 2026-12-29: 'Anyone that is "Mrs. NAME" is a
    familysearch named unknown name wife and should get mul label NN, and "wife of HUSBAND NAME"'). The husband is her child's father."""
    out = {}
    for p in people.values():
        m, h = people.get(p["mother"]), people.get(p["father"])
        if m and h and m["name"] == "NN" and re.match(r"mrs\b", named(m), re.I) and h["name"] != "NN" and english(h):
            out.setdefault(p["mother"], f"wife of {english(h)}")
    return out


def make(people, holders, facts, year):
    lines, check, qid = [], [], {}
    wife = wives(people)
    matched = {p["qid"]: f for f, p in people.items() if p["qid"]}
    for f, p in people.items():
        if p["qid"]:
            qid[f] = p["qid"]
            kinds = facts[p["qid"]]["P31"] if p["qid"] in facts else set()
            if kinds and "Q5" not in kinds:  # a wrong number in the list (a journal, 2026-12-26)
                qid[f] = None
                check.append(f"{p['name']} ({f}): {p['qid']} is not a person ({', '.join(sorted(kinds))}). Nothing written.")
        else:
            # An item matched to somebody else holds this ID by mistake; it is not this person.
            found = sorted(q for q in holders.get(f, ()) if q not in matched)
            if len(found) == 1:
                qid[f] = found[0]
            elif found:
                qid[f] = None
                check.append(f"{p['name']} ({f}) is on several items: {', '.join(found)}. Nothing written.")

    for f, q in qid.items():
        if not q:
            continue
        have = facts[q]["P2889"] if q in facts else set()
        if f not in have:
            lines.append([q, "P2889", f'"{f}"', "P1810", f'"{named(people[f])}"'])
        # Items with names in other languages are left to the people who wrote those.
        languages = facts[q]["languages"] if q in facts else set()
        # On an item we created, an editor removed it (titles, 2026-12-26): it comes back as the plain name only (Emma).
        ours = created_by_us(people[f], q)
        if ours and people[f]["name"] != "NN":  # labels from before the plain-name rule, as they are now on Wikidata
            wrong = [lang for lang in ("en", "mul") if any(plain(x) != x for x in facts[q]["L" + lang])]
            for lang in wrong:
                lines.append([q, "L" + lang, f'"{plain(min(facts[q]["L" + lang]))}"'])
            if (wrong or plain(named(people[f])) != named(people[f])) and f in have and f not in facts[q]["named"]:
                lines.append([q, "P2889", f'"{f}"', "P1810", f'"{named(people[f])}"'])
        if ours and f in wife and q in facts:
            old = re.sub(r"^mrs\b\.?\s*", "", named(people[f]), flags=re.I).lower()
            en = min(facts[q]["Len"], default="")
            # Only a label we wrote; one an editor has changed to her real name stays.
            if en.startswith("wife of ") or not en or re.match(r"(mother of|mrs)\b", en, re.I) or en.lower() == old:
                if not en.startswith("wife of "):
                    lines.append([q, "Len", f'"{wife[f]}"'])
                if "NN" not in facts[q]["Lmul"]:
                    lines.append([q, "Lmul", '"NN"'])
        elif CYRILLIC.search(people[f]["name"]) and q in facts:  # "multi-language is always Latin" (Emma, 2026-12-29)
            latin = min(facts[q]["Len"], default="") or english(people[f])
            if latin and (not facts[q]["Lmul"] or any(CYRILLIC.search(x) for x in facts[q]["Lmul"])):
                lines.append([q, "Lmul", f'"{latin}"'])
            if "en" not in languages and english(people[f]):
                lines.append([q, "Len", f'"{english(people[f])}"'])
        elif "en" in languages and languages <= {"en", "hu"}:
            label = min(facts[q]["Len"])
            lines.append([q, "Lmul", f'"{plain(label) if ours else label}"'])
        for other in sorted(have - {f}):
            whose = f", which belongs to {people[other]['name']}" if other in people else ""
            check.append(f"{people[f]['name']} ({q}) has the FamilySearch ID {other}{whose}; the match is {f}.")

    children = collections.defaultdict(list)
    kids_of = collections.defaultdict(list)
    for f, p in people.items():
        for parent in (p["father"], p["mother"]):
            if parent:
                kids_of[parent].append(f)
    for f, p in people.items():
        for role, prop in (("father", "P22"), ("mother", "P25")):
            parent = p[role]
            if not parent or not qid.get(f):
                continue
            child, now = qid[f], facts[qid[f]][prop]
            if parent not in qid:
                if now:
                    check.append(f"{p['name']} ({child}) already has a {role} ({', '.join(sorted(now))}). "
                                 f"{people[parent]['name']} ({parent}) not created.")
                else:
                    children[parent].append(f)
            elif qid[parent]:
                if not now:
                    lines.append([child, prop, qid[parent], "S2889", f'"{f}"'])
                elif qid[parent] not in now:
                    check.append(f"{p['name']} ({child}) has a different {role}: {', '.join(sorted(now))}, "
                                 f"not {qid[parent]}.")
                    continue
                if child not in facts[qid[parent]]["P40"]:
                    lines.append([qid[parent], "P40", child, "S2889", f'"{parent}"'])

    # Each child's father and mother are married to each other: linked both ways, first in the batch
    # (Emma, 2026-12-22: "a big spouse connecting thing at the beginning").
    spouses, couples = [], set()
    for f, p in people.items():
        fa, mo = p["father"], p["mother"]
        if not (fa and mo and qid.get(fa) and qid.get(mo)) or (fa, mo) in couples:
            continue
        couples.add((fa, mo))
        a, b = qid[fa], qid[mo]
        if b not in facts[a]["P26"]:
            spouses.append([a, "P26", b, "S2889", f'"{fa}"'])
        if a not in facts[b]["P26"]:
            spouses.append([b, "P26", a, "S2889", f'"{mo}"'])
    lines[:0] = spouses

    # Wikidata refuses a second item with the same label and description: two Marys, each the mother of a Ralph Lovatt
    # (round 26, 2026-12-29). The later one gets her FamilySearch ID in the description.
    used = {(english(people[f]), described(people[f], people[k])) for f, q in qid.items() if q for k in kids_of.get(f, ())}

    # One generation a run: every parent created has a child with an item, so gets its one link back.
    for parent in list(children):
        kids = children[parent]
        p = people[parent]
        if may_be_living(p, year, dated_descendants(kids, people, kids_of)):
            check.append(f"{p['name']} ({parent}) may be living. Not created.")
            continue
        if not english(p) or not english(people[kids[0]]):
            check.append(f"{p['name']} ({parent}): the name cannot be romanized. Not created.")
            continue
        src = ["S2889", f'"{parent}"']
        relation = f'{"father" if p["sex"] == "M" else "mother"} of {english(people[kids[0]])}'
        if p["name"] == "NN":
            # A parent FamilySearch gives no real name for (Emma, 2026-12-23): multi-language label "NN",
            # English label the relationship with no years ("wife of HUSBAND" for a "Mrs. HUSBAND", 2026-12-29), English description "FamilySearch <ID>".
            lines += [["CREATE"], ["LAST", "Lmul", '"NN"'], ["LAST", "Len", f'"{wife.get(parent, relation)}"'],
                      ["LAST", "Den", f'"FamilySearch {parent}"']]
        else:
            lines += [["CREATE"], ["LAST", "Len", f'"{english(p)}"'], ["LAST", "Lmul", f'"{english(p)}"']]
            if p["name_hu"]:
                lines.append(["LAST", "Lhu", f'"{p["name_hu"]}"'])
            about = described(p, people[kids[0]])
            if (english(p), about) in used:
                about += f", FamilySearch {parent}"
            used.add((english(p), about))
            lines.append(["LAST", "Den", f'"{about}"'])
        lines += [["LAST", "P31", "Q5"], ["LAST", "P21", SEX[p["sex"]]] + src]
        for prop, value in (("P569", p["born"]), ("P570", p["died"])):
            if value:
                lines.append(date(prop, value, src))
        lines.append(["LAST", "P2889", f'"{parent}"', "P1810", f'"{named(p)}"'])
        lines += [["LAST", "P40", qid[k]] + src for k in kids if qid.get(k)]
        back = next((k for k in children[parent] if qid.get(k)), None)
        if back:  # last line of the block: after it, LAST is the child
            lines.append([qid[back], "P22" if p["sex"] == "M" else "P25", "LAST", "S2889", f'"{back}"'])
    return lines, check


def text(lines):
    """The batch as QuickStatements reads it, one command a line, each with the edit summary."""
    return "".join("\t".join(l) + SUMMARY + "\n" for l in lines)


def main():
    people = read_matches()
    today = datetime.datetime.now(datetime.timezone.utc)
    lines, check = make(people, *read_wikidata(people), today.year)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "quickstatements.txt").write_text(text(lines), encoding="utf-8")
    (OUT / "quickstatements.json").write_text(json.dumps({
        "updated": today.isoformat(timespec="minutes"), "matches": sum(1 for p in people.values() if p["father"] or p["mother"]),
        "lines": len(lines), "created": lines.count(["CREATE"]), "check": check}, ensure_ascii=False), encoding="utf-8")
    print(f"{len(lines)} QuickStatements lines, {lines.count(['CREATE'])} new items, {len(check)} to check")
    for c in check:
        print("  check:", c)


if __name__ == "__main__":
    main()
