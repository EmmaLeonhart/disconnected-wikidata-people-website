import unittest
from joined import closed, stopped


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


if __name__ == "__main__":
    unittest.main()
