from joined import closed, descendants, stopped


def person(q, father="", mother=""):
    return {"qid": q, "father": father, "mother": mother}


PEOPLE = {"a": person("Q1", "b", "c"), "b": person("Q2", "d"), "c": person("Q3"), "d": person("Q4"),
          "x": person("Q5", "y"), "y": person("Q6")}


def test_a_merged_ancestor_stops_every_line():
    stops = stopped(PEOPLE, {"d"}, set())
    assert list(stops) == ["a"] and closed(PEOPLE, stops) == {"a", "b", "c", "d"}


def test_reaching_charlemagne_through_an_ancestor_stops():
    hit = descendants("Q3044", {"Q5": {"Q6"}, "Q6": {"Q99"}, "Q99": {"Q3044"}, "Q1": {"Q2"}})
    assert list(stopped(PEOPLE, set(), hit)) == ["x"]


def test_the_starting_persons_own_item_being_merged_does_not_stop():
    assert stopped(PEOPLE, {"a"}, set()) == {} and closed(PEOPLE, {}) == set()
