# Disconnected Wikidata people

People on Wikidata who have a genealogical identifier (FamilySearch, WikiTree, Geni and others)
but no link to any relative, in either direction.

- `tools/build.py` queries Wikidata and writes `docs/data/` (not committed).
- `matches/people.csv` holds people confirmed on FamilySearch, and their parents. `tools/quickstatements.py`
  compares it with Wikidata and writes QuickStatements for what is missing, shown on `docs/quickstatements.html`.
- `docs/index.html` is the page. Each list shows its first 2,000 people; the CSVs hold everyone.
- `.github/workflows/pages.yml` rebuilds and publishes daily at 04:17 BCDT, and on every push.
  If a query fails, nothing is published and the previous day's site stays up.
