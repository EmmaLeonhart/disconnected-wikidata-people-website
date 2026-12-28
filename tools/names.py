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


# Titles and places are left out of labels (Emma, 2026-12-26: "They should get the plain names [...] The titles are not
# supposed to be included. They should be put in place as subject named as from family search", a qualifier on the ID).
# "Mrs" is not here: "Mrs. William Edwards" is her husband's name. Jr, Sr and numerals are part of the name.
TITLE = (r"(?:Sir|Lady|Lord|Dame|Rev|Reverend|Dr|Doctor|Deacon|Capt|Cpt|Captain|Col|Colonel|Gen|General|Maj|Major|Lt|Lieut|"
         r"Lieutenant|Sgt|Sergeant|Pvt|Private|Cpl|Corporal|Ensign|Comm|Commander|RN|Rear|Admiral|Hon|Honou?rable|Judge|Gov|Governor|"
         r"Bishop|Archbishop|Cardinal|Sheriff|Most|Right|Rt|Very|Prof|Professor|Chief|Elder|Baron|Baroness|Count|Countess|Earl|Graf|Gräfin|"
         r"Reichsgraf|Reichsgräfin|Freiherr|Freiin|Reichsfreiherr|Markgraf|Markgräfin)")
FRONT = re.compile(TITLE + r"\.?\s+(?![a-z])(?=\S+\s+\S)")  # at least two words must be left: "Major Smith" is a name; so is "Baron de Zeolkenstein"
GERMAN = re.compile(r"(?<=\S)\s+(?:Reichs)?(?:Graf|Gräfin|Freiherr|Freiin|freiherr)\s+(?=\S)")
RANK = r"(?:Earl|Countess|Count|Duke|Duchess|Baron|Baroness|Baronet|Viscount|Viscountess|Marquess|Marchioness|Lord|Lady)"
OFFICE = r"(?:Lord Mayor|Sheriff|Builder|Master|Archbishop|Bishop|Governor)"
NTH = r"\d+(?:st|nd|rd|th)"
PEER = re.compile(rf"(?:,\s+(?:{NTH}\s+)?{RANK}\b|,?\s+{NTH}\s+\S|\s+(?:Laird|Larid)\s+\S|\s+(?i:{RANK})\s+[Oo]f\b|\s+{RANK}\s+\S+\s+[Oo]f\b"
                  rf"|,?\s+Herr\s+(?:von|zu)\b|,?\s+(?:Esq\.?,?\s+)?{OFFICE}\s+[Oo]f\b).*$")
PLACE = re.compile(r",?\s+[Oo]f\s.*$")
RANK_OF = re.compile(rf"^(\S+)\s+(?:{RANK}|Duchesse|Comtesse|Pan)\s+[Oo]f\s+")  # "Elisabeth Countess of Guttenstein": no surname, so the place stays
TITLE_WORD = re.compile(rf"(?:{TITLE}|{RANK}|Knight|Duchesse|Comtesse|Pan)\.?,?")
AFTER = re.compile(r",?\s+(?:Esq(?:uire)?|Kt|Knight|M\.?D|D\.?D|M\.?P)\.?$")
KIN = re.compile(r"\b(?:widow|wife|daughter|son|mother|father|child)$", re.I)


def plain(name):
    """'Sir Thomas Scrope 5th Baron Scrope of Masham' -> 'Thomas Scrope'. What would leave a single word is left alone."""
    while (m := FRONT.match(name)):
        name = name[m.end():]
    name = GERMAN.sub(" ", name)
    name = re.sub(r"\s*\*+$", "", name)  # a researcher's mark: "Sarah Hull *"
    for cut in (PEER, PLACE, AFTER):
        short = cut.sub("", name)
        words = [w for w in short.split() if not NUMERAL.fullmatch(w.strip(".")) and not TITLE_WORD.fullmatch(w)]
        if len(words) > 1 and not KIN.search(short):
            name = short
    return RANK_OF.sub(r"\1 of ", name)
