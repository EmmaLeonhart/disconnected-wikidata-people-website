import collections, sys, pathlib, unittest
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import quickstatements
from quickstatements import date, follow, known_merges, make, read_matches, read_wikidata


def person(fsid, qid="", sex="M", born="1850", died="1900", father="", mother=""):
    return fsid, dict(fsid=fsid, qid=qid, name=fsid, name_hu="", fs_name="", sex=sex, born=born, died=died,
                      father=father, mother=mother)


def run(rows, holders=None, facts=None):
    f = collections.defaultdict(lambda: collections.defaultdict(set))
    for q, props in (facts or {}).items():
        for p, v in props.items():
            f[q][p] = set(v)
    return make(dict(rows), holders or {}, f, 2026)


CHILD, DAD = person("KID1-AAA", "Q1", father="DAD1-AAA"), person("DAD1-AAA")


class Test(unittest.TestCase):
    def test_creation_ends_by_linking_the_child_back(self):
        lines, check = run([CHILD, DAD])
        self.assertIn(["Q1", "P2889", '"KID1-AAA"', "P1810", '"KID1-AAA"'], lines)
        self.assertEqual(lines.count(["CREATE"]), 1)
        self.assertIn(["LAST", "P40", "Q1", "S2889", '"DAD1-AAA"'], lines)
        self.assertEqual(lines[-1], ["Q1", "P22", "LAST", "S2889", '"KID1-AAA"'])
        self.assertEqual(check, [])

    def test_one_link_back_per_creation(self):
        # LAST turns into the child after that line, so a second child waits for the next build.
        mum = person("MUM1-AAA", sex="F")
        kids = [person(f"KID{n}-AAA", f"Q{n}", father="DAD1-AAA", mother="MUM1-AAA") for n in (1, 2)]
        lines, _ = run(kids + [DAD, mum])
        starts = [i for i, l in enumerate(lines) if l == ["CREATE"]] + [len(lines)]
        for a, b, prop in ((starts[0], starts[1], "P22"), (starts[1], starts[2], "P25")):
            back = [l for l in lines[a:b] if l[0] != "LAST" and l != ["CREATE"]]
            self.assertEqual(back, [["Q1", prop, "LAST", "S2889", '"KID1-AAA"']])
            self.assertEqual(lines[b - 1], back[0])

    def test_second_round_links_child_only(self):
        lines, _ = run([CHILD, DAD], {"DAD1-AAA": {"Q2"}},
                       {"Q1": {"P2889": ["KID1-AAA"]}, "Q2": {"P2889": ["DAD1-AAA"], "P40": ["Q1"]}})
        self.assertEqual(lines, [["Q1", "P22", "Q2", "S2889", '"KID1-AAA"']])

    def test_an_item_merged_by_someone_else_is_followed(self):
        def item(q, **links):
            claims = {p: [{"rank": "normal", "mainsnak": {"datavalue": {"value": v if p == "P2889" else {"id": v}}}}] for p, v in links.items()}
            return {"id": q, "labels": {}, "claims": claims}
        # Q2 was merged into Q9, and the child's item still names Q2.
        entities = {"Q1": item("Q1", P2889="KID1-AAA", P22="Q2"), "Q2": item("Q9", P2889="DAD1-AAA", P40="Q1")}
        people = dict([person("KID1-AAA", "Q1", father="DAD1-AAA"), person("DAD1-AAA", "Q2")])
        with mock.patch.object(quickstatements, "sparql", lambda q: []), \
                mock.patch.object(quickstatements, "api", lambda **k: {"entities": entities}):
            holders, facts = read_wikidata(people)
        self.assertEqual(people["DAD1-AAA"]["qid"], "Q9")
        self.assertEqual(make(people, holders, facts, 2026), ([], []))

    def test_nothing_left_when_done(self):
        lines, check = run([CHILD, DAD], {"DAD1-AAA": {"Q2"}},
                           {"Q1": {"P2889": ["KID1-AAA"], "P22": ["Q2"]}, "Q2": {"P2889": ["DAD1-AAA"], "P40": ["Q1"]}})
        self.assertEqual((lines, check), ([], []))

    def test_parent_id_on_the_childs_item_is_not_the_parent(self):
        lines, check = run([CHILD, DAD], {"DAD1-AAA": {"Q1"}}, {"Q1": {"P2889": ["DAD1-AAA"]}})
        self.assertIn(["CREATE"], lines)
        self.assertEqual(len(check), 1)

    def test_existing_parent_is_left_alone(self):
        lines, check = run([CHILD, DAD], {}, {"Q1": {"P2889": ["KID1-AAA"], "P22": ["Q9"]}})
        self.assertEqual(lines, [])
        self.assertEqual(len(check), 1)

    def test_possibly_living_parent_is_not_created(self):
        lines, check = run([CHILD, person("DAD1-AAA", born="1940", died="")])
        self.assertNotIn(["CREATE"], lines)
        self.assertEqual(len(check), 1)

    def test_undated_parent_of_someone_long_dead_is_created(self):
        dad = person("DAD1-AAA", born="", died="")
        lines, _ = run([person("KID1-AAA", "Q1", born="1827", father="DAD1-AAA"), dad])
        self.assertIn(["CREATE"], lines)
        lines, check = run([person("KID1-AAA", "Q1", born="1960", father="DAD1-AAA"), dad])
        self.assertNotIn(["CREATE"], lines)
        self.assertEqual(len(check), 1)

    def test_undated_parent_of_an_undated_child_who_died_long_ago_is_created(self):
        dad = person("DAD1-AAA", born="", died="")
        for died, created in (("1585", True), ("1960", False)):
            lines, _ = run([person("KID1-AAA", "Q1", born="", died=died, father="DAD1-AAA"), dad])
            self.assertEqual(["CREATE"] in lines, created)

    def test_a_grandchild_born_long_ago_settles_it(self):
        dad = person("DAD1-AAA", born="", died="")
        kid = person("KID1-AAA", "Q1", born="", died="", father="DAD1-AAA")
        for born, created in (("1750", True), ("1960", False), ("", False)):
            lines, _ = run([person("GKD1-AAA", "Q3", born=born, died="", father="KID1-AAA"), kid, dad])
            self.assertEqual(["CREATE"] in lines, created)

    def test_description_says_which_year_is_known(self):
        for born, died, words in (("1778", "", "(born 1778)"), ("", "1802-01-05", "(died 1802)"), ("1764", "1831", "(1764–1831)")):
            lines, _ = run([CHILD, person("DAD1-AAA", born=born, died=died)])
            self.assertIn(words, next(l[2] for l in lines if l[1:2] == ["Den"]))

    def test_multi_language_label_is_the_english_one(self):
        lines, _ = run([CHILD, DAD])
        self.assertIn(["LAST", "Lmul", '"DAD1-AAA"'], lines)
        for languages, wanted in ((["en"], True), (["en", "mul"], False), (["en", "fr"], False)):
            facts = {"Q1": {"P2889": ["KID1-AAA"], "languages": languages, "Len": ["Ann Lee"]}}
            lines, _ = run([person("KID1-AAA", "Q1")], {}, facts)
            self.assertEqual(lines, [["Q1", "Lmul", '"Ann Lee"']] if wanted else [])

    def test_labels_we_wrote_with_a_title_become_plain_and_nobody_elses_do(self):
        f, p = person("DAD1-AAA", "Q143000000")
        p |= {"name": "John Lee", "fs_name": "Rev. John Lee D.D.", "evidence": "Father of Ann Lee on FamilySearch; dates from their FamilySearch page"}
        def lines(q="Q143000000", evidence=p["evidence"], **facts):
            return run([(f, p | {"qid": q, "evidence": evidence})], {}, {q: {"P2889": [f], "named": [f], "languages": ["en", "mul"]} | facts})[0]
        old = {"Len": ["Rev. John Lee D.D."], "Lmul": ["Rev. John Lee D.D."]}
        both = [["Q143000000", "Len", '"John Lee"'], ["Q143000000", "Lmul", '"John Lee"']]
        self.assertEqual(lines(**old), both)
        self.assertEqual(lines(**old, named=[]), both + [["Q143000000", "P2889", '"DAD1-AAA"', "P1810", '"Rev. John Lee D.D."']])
        self.assertEqual(lines(Len=["John Lee"], Lmul=["John Lee"]), [])
        self.assertEqual(lines(Len=["Rev. John Lee D.D."], languages=["en"]), both)  # an editor removed the mul label
        self.assertEqual(lines(q="Q6281628", **old), [])  # merged into somebody else's item
        self.assertEqual(lines(evidence="Exact dates match Wikidata", **old), [])

    def test_mrs_husbands_name_is_nn_and_wife_of_him(self):
        """Emma, 2026-12-29, as she labelled Q143283416."""
        kid = person("KID1-AAA", "Q1", father="DAD1-AAA", mother="MUM1-AAA")
        dad = person("DAD1-AAA", "Q2")
        dad[1]["name"] = "William B. Hoswell"
        def mum(qid):
            f, p = person("MUM1-AAA", qid, "F")
            return f, p | {"name": "NN", "fs_name": "Mrs Wm Hoswell", "evidence": "Mother of William Hoswell on FamilySearch"}
        lines, _ = run([kid, dad, mum("")])
        self.assertIn(["LAST", "Len", '"wife of William B. Hoswell"'], lines)
        self.assertIn(["LAST", "Lmul", '"NN"'], lines)
        q = "Q143283416"
        def labels(**facts):
            return [l for l in run([kid, dad, mum(q)], {}, {q: {"P2889": ["MUM1-AAA"], "languages": ["en", "mul"]} | facts})[0] if l[0] == q and l[1][0] == "L"]
        both = [[q, "Len", '"wife of William B. Hoswell"'], [q, "Lmul", '"NN"']]
        self.assertEqual(labels(Len=["Wm Hoswell"], Lmul=["Wm Hoswell"]), both)
        self.assertEqual(labels(Len=["mother of William Hoswell"], Lmul=["NN"]), both[:1])
        self.assertEqual(labels(Len=["wife of William B. Hoswell"], Lmul=["NN"]), [])
        self.assertEqual(labels(Len=["Mary Smith"], Lmul=["Mary Smith"]), [])  # an editor found her name

    def test_nothing_is_written_to_an_item_that_is_not_a_person(self):
        lines, check = run([CHILD, DAD], {}, {"Q1": {"P31": ["Q737498"]}})
        self.assertEqual([l for l in lines if "Q1" in l], [])
        self.assertIn("Q1 is not a person", check[0])
        lines, _ = run([CHILD, DAD], {}, {"Q1": {"P31": ["Q5"]}})
        self.assertTrue(lines)

    def test_a_line_goes_up_one_generation_a_run_and_every_creation_has_a_child_to_link(self):
        rows = [CHILD, person("DAD1-AAA", father="GRAN-AAA"), person("GRAN-AAA", mother="GREA-AAA"), person("GREA-AAA", sex="F")]
        lines, _ = run(rows)
        self.assertEqual(lines.count(["CREATE"]), 1)
        self.assertEqual([l for l in lines if "P40" in l], [["LAST", "P40", "Q1", "S2889", '"DAD1-AAA"']])
        lines, _ = run(rows, {"DAD1-AAA": {"Q2"}},
                       {"Q1": {"P2889": ["KID1-AAA"], "P22": ["Q2"]}, "Q2": {"P2889": ["DAD1-AAA"], "P40": ["Q1"]}})
        self.assertEqual(lines.count(["CREATE"]), 1)
        self.assertEqual([l for l in lines if "P40" in l], [["LAST", "P40", "Q2", "S2889", '"GRAN-AAA"']])
        self.assertEqual(lines[-1], ["Q2", "P22", "LAST", "S2889", '"DAD1-AAA"'])
        lines, _ = run(rows, {"DAD1-AAA": {"Q2"}, "GRAN-AAA": {"Q3"}, "GREA-AAA": {"Q4"}},
                       {"Q1": {"P2889": ["KID1-AAA"], "P22": ["Q2"]}, "Q2": {"P2889": ["DAD1-AAA"], "P40": ["Q1"]},
                        "Q3": {"P2889": ["GRAN-AAA"]}, "Q4": {"P2889": ["GREA-AAA"]}})
        self.assertEqual([l[:3] for l in lines], [["Q2", "P22", "Q3"], ["Q3", "P40", "Q2"], ["Q3", "P25", "Q4"], ["Q4", "P40", "Q3"]])

    def test_nobody_is_created_above_a_possibly_living_person(self):
        lines, _ = run([CHILD, person("DAD1-AAA", born="1950", died="", father="GRAN-AAA"), person("GRAN-AAA")])
        self.assertNotIn(["CREATE"], lines)

    def test_shared_parent_created_once(self):
        lines, _ = run([CHILD, person("KID2-AAA", "Q3", father="DAD1-AAA"), DAD])
        self.assertEqual(lines.count(["CREATE"]), 1)
        self.assertEqual(sum(l[:2] == ["LAST", "P40"] for l in lines), 2)

    def test_dates_before_the_gregorian_calendar_are_julian(self):
        self.assertEqual(date("P569", "1480-07-08", [])[2], "+1480-07-08T00:00:00Z/11/J")
        self.assertEqual(date("P569", "~1582", [])[2], "+1582-00-00T00:00:00Z/9/J")
        self.assertEqual(date("P569", "1589-07-06", [])[2], "+1589-07-06T00:00:00Z/11")

    def test_links_naming_an_item_merged_earlier_are_not_written_again(self):
        """2026-12-25: links to the old numbers of merged people looked missing, and would have been written twice."""
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "merged.csv"
            path.write_text("fsid,from,to,name\nDAD1-AAA,Q20,Q21,Dad\nDAD1-AAA,Q21,Q2,Dad\n", encoding="utf-8")
            merges = known_merges(path)
        self.assertEqual(merges, {"Q20": "Q2", "Q21": "Q2"})
        facts = {"Q1": {"P2889": {"KID1-AAA"}, "P22": {"Q20"}}, "Q2": {"P2889": {"DAD1-AAA"}, "P40": {"Q1"}}}
        follow(facts, merges)
        self.assertEqual(run([CHILD, DAD], {"DAD1-AAA": {"Q2"}}, facts), ([], []))

    def test_a_link_to_a_second_copy_is_a_link_to_that_person(self):
        """2026-12-29: 131 lines of round 26 would have linked the step-parents' copies to people they were already linked to."""
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "parallel.csv"
            path.write_text("fsid,qid,older_qid\nDAD1-AAA,Q20,Q2\nMUM1-AAA,Q30,\n", encoding="utf-8")
            copies = quickstatements.parallel_copies(path)
        self.assertEqual(copies, {"Q20": "Q2"})
        facts = {"Q1": {"P2889": {"KID1-AAA"}, "P22": {"Q20"}}, "Q2": {"P2889": {"DAD1-AAA"}, "P40": {"Q1"}}}
        follow(facts, copies)
        self.assertEqual(run([CHILD, DAD], {"DAD1-AAA": {"Q2"}}, facts), ([], []))

    def test_a_cyrillic_name_is_the_mul_label_and_english_is_romanized(self):
        kid = {**CHILD[1], "name": "Анисья Попова"}
        dad = {**DAD[1], "name": "Макар Попов"}
        facts = {kid["qid"]: {"languages": {"en", "mul", "ru"}, "Len": {"Anisya Popova"}, "Lmul": {"Anisya Popova"}, "P2889": {kid["fsid"]}}}
        lines, _ = run([(kid["fsid"], kid), (dad["fsid"], dad)], {}, facts)
        self.assertIn([kid["qid"], "Lmul", '"Анисья Попова"'], lines)
        self.assertIn(["LAST", "Len", '"Makar Popov"'], lines)
        self.assertIn(["LAST", "Lmul", '"Макар Попов"'], lines)
        self.assertTrue(any(l[:2] == ["LAST", "Den"] and "father of Anisya Popova" in l[2] for l in lines))

    def test_two_people_never_get_the_same_label_and_description(self):
        """Round 26: 'Mary', 'mother of Ralph Lovatt' twice, for a father and a son of one name; Wikidata refused the second."""
        def p(f, q, name, sex="M", mother=""):
            return f, {**person(f, q, sex=sex, born="", died="1800", mother=mother)[1], "name": name}
        rows = [p("SON1-AAA", "Q1", "Ralph Lovatt", mother="MUM1-AAA"), p("MUM1-AAA", "Q2", "Mary", "F"),
                p("DAD1-AAA", "Q3", "Ralph Lovatt", mother="MUM2-AAA"), p("MUM2-AAA", "", "Mary", "F")]
        lines, _ = run(rows)
        self.assertIn(["LAST", "Den", '"mother of Ralph Lovatt (died 1800), FamilySearch MUM2-AAA"'], lines)

    def test_every_line_carries_the_edit_summary(self):
        lines = quickstatements.text([["CREATE"], ["LAST", "P31", "Q5"], ["Q1", "P22", "LAST"]]).splitlines()
        self.assertEqual(lines, [c + " /* semi-automated FamilySearch import */" for c in ("CREATE", "LAST\tP31\tQ5", "Q1\tP22\tLAST")])

    def test_real_file_is_valid(self):
        read_matches()

    def test_a_known_death_without_a_date_is_not_living(self):
        """Kate Cropley (PS3D-ZDM): deceased on FamilySearch with no date, so only the list of known deaths lets her in."""
        import quickstatements as qs
        self.assertFalse(qs.may_be_living({"fsid": "PS3D-ZDM", "born": "1921-07-07", "died": ""}, 2026))
        self.assertTrue(qs.may_be_living({"fsid": "AAAA-AAA", "born": "1921-07-07", "died": ""}, 2026))


if __name__ == "__main__":
    unittest.main()
