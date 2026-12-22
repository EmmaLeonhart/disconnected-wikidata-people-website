"""A failing query is cut into ten, and nobody is lost or repeated."""
import build

PEOPLE = [12, 23, 100, 105, 9999, 142865837]


def answer(fails):
    def sparql(query, tries=5):
        end = query.split('STRENDS(STR(?x), "')[1].split('"')[0] if "STRENDS" in query else ""
        if fails(end):
            raise OSError("HTTP Error 500")
        return [{"x": f"Q{n}", "id": "i"} for n in PEOPLE if str(n).endswith(end)]
    return sparql


for fails in (lambda e: False, lambda e: e == "", lambda e: len(e) < 2):
    build.sparql = answer(fails)
    prop, rows = build.find(("P2889", ""))
    assert sorted(r["x"] for r in rows) == sorted(f"Q{n}" for n in PEOPLE), rows

build.sparql = answer(lambda e: True)
try:
    build.find(("P2889", ""))
    raise SystemExit("a query that fails at every size must fail the build")
except OSError:
    print("OK")
