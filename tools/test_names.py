import csv, pathlib, tempfile, unittest
from names import regular_case
from quickstatements import MATCHES, named, read_matches


class Test(unittest.TestCase):
    def test_capitals_become_regular(self):
        for given, want in {
            "Jeanne MARICQ": "Jeanne Maricq", "JEANNE ALLIOT": "Jeanne Alliot", "Joanna Maria VAN LOOY": "Joanna Maria Van Looy",
            "Charles DE KERVELEC DE KERSAUSON": "Charles de Kervelec de Kersauson", "Michel LE CORDELÉ": "Michel Le Cordelé",
            "José FEBRES-FUENTES": "José Febres-Fuentes", "Robert McDUFF": "Robert McDuff", "Ann MCDONALD": "Ann McDonald",
            "RENée GALLARD": "Renée Gallard", "John O'BRIEN": "John O'Brien", "Sir Thomas Gresham KT": "Sir Thomas Gresham Kt",
            "Philippe Plamondon Dit LaFleur JR": "Philippe Plamondon Dit LaFleur Jr", "N DUGUE": "N Dugue",
        }.items():
            self.assertEqual(regular_case(given), want)

    def test_everything_else_is_left_alone(self):
        for name in ("Thomas Leete III of Oakington", "Karl VIII", "David Lane Kendall MD", "Dr. William Bramwell M.D.", "Samuel Pytts MP",
                     "A. J. Arkell", "NN", "Archibald McDonald", "Marie Anne DeVinciennes", "Anne claire Lebon", "朱建", "Jan Zrzavý", "Ch’ing-Yuen"):
            self.assertEqual(regular_case(name), name)

    def test_the_match_list_is_read_with_regular_capitals_and_keeps_the_original(self):
        with open(MATCHES, encoding="utf-8", newline="") as f:
            fields = csv.DictReader(f).fieldnames
        row = dict.fromkeys(fields, "") | {"fsid": "KID1-AAA", "name": "Jeanne MARICQ", "sex": "F"}
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "people.csv"
            with open(path, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fields)
                w.writeheader()
                w.writerow(row)
            p = read_matches(path)["KID1-AAA"]
        self.assertEqual((p["name"], p["fs_name"], named(p)), ("Jeanne Maricq", "Jeanne MARICQ", "Jeanne MARICQ"))

    def test_no_label_in_the_match_list_is_in_capitals(self):
        with open(MATCHES, encoding="utf-8", newline="") as f:
            self.assertEqual([r["name"] for r in csv.DictReader(f) if regular_case(r["name"]) != r["name"]], [])


if __name__ == "__main__":
    unittest.main()
