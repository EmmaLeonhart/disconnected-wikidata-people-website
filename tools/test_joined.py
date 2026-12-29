import unittest
from joined import closed, counted, stopped


def person(q, father="", mother=""):
    return {"qid": q, "father": father, "mother": mother}


PEOPLE = {"a": person("Q1", "b", "c"), "b": person("Q2", "d"), "c": person("Q3"), "d": person("Q4"),
          "x": person("Q5", "y"), "y": person("Q3044")}


class Test(unittest.TestCase):
    def test_a_merged_ancestor_stops_every_line(self):
        stops = stopped(PEOPLE, {"d"})
        self.assertEqual(list(stops), ["a"])
        self.assertEqual(closed(PEOPLE, stops), {"a", "b", "c", "d"})

    def test_only_a_merge_stops(self):
        """x descends from Charlemagne (Q3044), who had an item long before us: that is no reason to stop."""
        self.assertEqual(stopped(PEOPLE, set()), {})

    def test_the_starting_persons_own_item_being_merged_does_not_stop(self):
        self.assertEqual(stopped(PEOPLE, {"a"}), {})
        self.assertEqual(closed(PEOPLE, {}), set())

    def test_a_double_of_our_own_making_does_not_count(self):
        """Emma, 2026-12-29. A later merge of the same person, from another item, still does."""
        self.assertEqual(counted([{"fsid": "d", "from": "Q143271077", "to": "Q8"}]), set())
        self.assertEqual(counted([{"fsid": "d", "from": "Q143271077", "to": "Q8"}, {"fsid": "d", "from": "Q9", "to": "Q8"}]), {"d"})

    def test_emmas_merges_of_the_parallel_trees_do_not_count(self):
        """Whichever way round she merges them (Q143276981 is the second Brian Lathrope)."""
        self.assertEqual(counted([{"fsid": "d", "from": "Q143276981", "to": "Q8"}, {"fsid": "b", "from": "Q8", "to": "Q143276981"}]), set())


if __name__ == "__main__":
    unittest.main()
