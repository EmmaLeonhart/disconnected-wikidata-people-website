import csv, pathlib, tempfile, unittest
from names import plain, regular_case, romanize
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

    def test_cyrillic_names_are_romanized(self):
        """The first three are the labels their Wikidata items already have (Emma, 2026-12-29)."""
        for given, want in {
            "Анисья Макаровна Макаровская Попова": "Anisya Makarovna Makarovskaya Popova", "Иван Тимофеевич Балабин": "Ivan Timofeevich Balabin",
            "Николай Фёдорович Фёдоров": "Nikolai Fyodorovich Fyodorov", "Князь Павел Иванович Гагарин": "Pavel Ivanovich Gagarin",
            "Макар Егорович Макаровский": "Makar Yegorovich Makarovsky",
        }.items():
            self.assertEqual(romanize(plain(given)), want)
        self.assertIsNone(romanize("Николај Фјодоров"))  # Serbian letters: not guessed

    def test_everything_else_is_left_alone(self):
        for name in ("Thomas Leete III of Oakington", "Karl VIII", "David Lane Kendall MD", "Dr. William Bramwell M.D.", "Samuel Pytts MP",
                     "A. J. Arkell", "NN", "Archibald McDonald", "Marie Anne DeVinciennes", "Anne claire Lebon", "朱建", "Jan Zrzavý", "Ch’ing-Yuen"):
            self.assertEqual(regular_case(name), name)

    def test_titles_and_places_are_left_out_of_labels(self):
        for given, want in {
            "Rev. Samuel Ellis Wishard D.D.": "Samuel Ellis Wishard", "Samuel Smith of Darjeeling and Calcutta": "Samuel Smith",
            "Comm RN John Lloyd of New South Wales": "John Lloyd", "Deacon Nathaniel Jones Sr.": "Nathaniel Jones Sr.",
            "Most Reverend Joseph Deane Bourke 3rd Earl of Mayo": "Joseph Deane Bourke", "Elizabeth Meade Countess of Mayo": "Elizabeth Meade",
            "Sir Thomas Scrope 5th Baron Scrope of Masham": "Thomas Scrope", "Colin Campbell Laird Sunderland": "Colin Campbell",
            "William Fraser 11th of Philorth, 12th Lord Saltoun": "William Fraser", "Archibald Campbell III Laird of Sunderland": "Archibald Campbell III",
            "Daniel Osborne of Silverspring, Co. Kilkenny": "Daniel Osborne", "Johann Graf zu Oettingen": "Johann zu Oettingen",
            "Harold Davies, Baron Davies of Leek": "Harold Davies", "Sir Henry Wilson, 1st Baronet": "Henry Wilson",
            "Gräfin Anna von Salm und Neuburg": "Anna von Salm und Neuburg",
            "John Gerrard Lord Mayor of London": "John Gerrard", "Sir John Thynne Builder of Longleat": "John Thynne",
            "Sir John Lennard, Esq. Sheriff of Kent": "John Lennard", "Rt Hon John Bourke Earl of Mayo": "John Bourke",
            "Gräfin Elisabeth Countess Of Guttenstein": "Elisabeth of Guttenstein", "Gisele Duchesse of France": "Gisele of France",
            "Ulrich III von Schaunberg count of Schaunberg": "Ulrich III von Schaunberg", "Georg Freiherr von Lamberg Herr von Schneeberg": "Georg von Lamberg",
            "Sheriff John Aylesbury MP": "John Aylesbury", "Sarah Hull *": "Sarah Hull", "William Cole*": "William Cole",
            "Most Rev. James Sharp Archbishop of St Andrews": "James Sharp", "Bishop Christian Herr": "Christian Herr",
            "Friedrich der Ältere Breunner, Herr zu Stübing": "Friedrich der Ältere Breunner", "Vratislav Pan Of Pernstejna": "Vratislav of Pernstejna",
            "Charles John Geddes Lord Geddes Of Epsom (Life Peer)": "Charles John Geddes",
        }.items():
            self.assertEqual(plain(given), want)

    def test_round_27_titles_and_stray_accented_capitals(self):
        for given, wanted in {"Ten.-Cel. Raimundo Ferreira dos Santos Caminha": "Raimundo Ferreira dos Santos Caminha",
                              "contesa Anna Vittoria Vacca": "Anna Vittoria Vacca", "Commodore James Moodie": "James Moodie",
                              "James Traill Ist of Westove": "James Traill I", "Sargento môr Francisco Rodrigues da Silva": "Francisco Rodrigues da Silva"}.items():
            self.assertEqual(plain(given), wanted)
        for given, wanted in {"MarkÉta JonÁkovÁ": "Markéta Jonáková", "VojtĚch BĚlÁČ": "Vojtěch Běláč", "ANNA SoukupovÁ": "Anna Soukupová",
                              "Émile Moreau": "Émile Moreau", "Mikuláš Janský": "Mikuláš Janský"}.items():
            self.assertEqual(regular_case(given), wanted)

    def test_names_that_only_look_like_titles_are_kept(self):
        for name in ("Thomas Lord", "Peter King", "Major Smith", "George Deacon", "Margaret Major", "Lady Gresham", "William of Orange", "NN",
                     "Mrs. William Edwards", "Eliza widow of Richard Morris", "Edith le Scrope", "John Atkinson I", "Steffi Graf",
                     "Wilhelm von Rogendorf", "Edward III of England", "John Stebbins 2nd", "Baron de Zeolkenstein", "William, Sir Knight"):
            self.assertEqual(plain(name), name)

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
