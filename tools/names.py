"""Names FamilySearch gives in capitals, in regular capitalization for labels (Emma, 2026-12-25).

"Jeanne MARICQ" becomes "Jeanne Maricq". The name as FamilySearch writes it stays in the fs_name column,
for the "subject named as" qualifier."""
import re

NUMERAL = re.compile(r"(?=.)X{0,3}(IX|IV|V?I{0,3})")
KEEP = {"MD", "MP", "DD", "NN", "JP", "QC", "KC", "VC", "OBE", "CBE", "KBE", "KCB", "GCB", "USA", "USN", "RN"}
LOWER = {"de", "du", "des", "von", "zu", "zum", "zur", "und", "of", "et", "der", "den", "di", "da", "dos", "das", "y", "e"}
PREFIX = re.compile(r"(Mc|Mac|Fitz|De|Du|La|Le|Van|Von)([^\W\d_a-z]{2,})")
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")


def one(word, first):
    letters = re.sub(r"\W", "", word)
    if len(letters) < 2 or NUMERAL.fullmatch(word) or word in KEEP:
        return word
    m = PREFIX.fullmatch(word)
    if m and m[2].isupper():
        return m[1] + m[2].capitalize()
    if not word.isupper() and not re.match(r"[^\W\d_a-z]{3,}", word[:3] if word[:3].isupper() else ""):
        return word
    if not first and word.lower() in LOWER:
        return word.lower()
    if word.startswith("MC") and len(word) > 4:
        return "Mc" + word[2:].capitalize()
    return re.sub(r"[^\W\d_]+", lambda p: p[0].capitalize(), word)


def regular_case(name):
    return WORD.sub(lambda m: one(m[0], m.start() == 0), name)
