"""
Exact Hindi, Hinglish, Devanagari & English number, quantity, rate, and phone-digit parser.

Preserves exact non-round figures (250, 230, 140, 145, 165, 75, 125, 99, decimals, etc.)
without snapping or rounding to nearest tens/hundreds.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Auxiliary verb stems after which Hindi "do" / "दो" is a verb ("likh do", "jod do", "kaat do"), NOT the number 2.
HINDI_VERB_BEFORE_DO = {
    "likh", "likho", "jod", "jodo", "de", "kar", "karo", "karwa", "bhej", "bhejo",
    "bata", "batao", "rakh", "rakho", "daal", "dal", "chada", "chadha",
    "banao", "bana", "hata", "hatao", "hatane", "nikal", "nikaal", "nikalne", "nikaalne",
    "bhar", "laga", "khol", "band", "cancel", "undo", "add", "save", "update", "rehne", "chhod",
    "jane", "jaane", "maaf", "clear", "delete", "send", "mark", "flag",
    "kaat", "kat", "kaato", "kaatne", "katne", "katwa", "ghata", "ghatao", "ghatane", "ghatana",
    "chuka", "chukane", "chukta", "lauta", "lautane",
    "लिख", "जोड़", "दे", "कर", "करा", "भेज", "बता", "रख", "डाल", "चढ़ा",
    "बना", "हटा", "हटाने", "निकाल", "निकालने", "भर", "लगा", "खोल", "बंद", "रहने", "छोड़",
    "काट", "काटने", "घटा", "घटाने", "लौटा", "लौटाने", "चुका", "चुकाने", "माफ", "माफ़",
}

# Complete Hindi/Hinglish/Devanagari number word table (0–99)
HINDI_BASE_NUMBERS: Dict[str, int] = {
    # 0–9
    "shunya": 0, "sunya": 0, "zero": 0, "शून्य": 0, "जीरो": 0, "ज़ीरो": 0,
    "ek": 1, "aik": 1, "एक": 1,
    "do": 2, "दो": 2,
    "teen": 3, "tin": 3, "तीन": 3,
    "char": 4, "chaar": 4, "चार": 4,
    "panch": 5, "paanch": 5, "पांच": 5, "पाँच": 5,
    "che": 6, "chhe": 6, "chhah": 6, "chah": 6, "छह": 6, "छे": 6, "छः": 6,
    "saat": 7, "sat": 7, "सात": 7,
    "aath": 8, "ath": 8, "आठ": 8,
    "nau": 9, "नौ": 9,
    # 10–19
    "das": 10, "dus": 10, "दस": 10,
    "gyarah": 11, "gyara": 11, "ग्यारह": 11,
    "barah": 12, "bara": 12, "बारह": 12,
    "terah": 13, "tera": 13, "तेरह": 13,
    "chaudah": 14, "chauda": 14, "chodah": 14, "चौदह": 14,
    "pandrah": 15, "pandra": 15, "पंद्रह": 15, "पन्द्रह": 15,
    "solah": 16, "sola": 16, "सोलह": 16,
    "satrah": 17, "satra": 17, "सत्रह": 17,
    "atharah": 18, "athara": 18, "attharah": 18, "अठारह": 18, "अट्ठारह": 18,
    "unnis": 19, "unees": 19, "उन्नीस": 19,
    # 20–29
    "bees": 20, "bis": 20, "बीस": 20,
    "ikkis": 21, "ekis": 21, "ekkees": 21, "इक्कीस": 21,
    "bais": 22, "baees": 22, "बाईस": 22,
    "teis": 23, "teees": 23, "तेईस": 23,
    "chaubis": 24, "chobis": 24, "चौबीस": 24,
    "pachees": 25, "pachis": 25, "pachchis": 25, "पच्चीस": 25,
    "chhabbis": 26, "chhabis": 26, "छब्बीस": 26,
    "sattais": 27, "satais": 27, "सत्ताईस": 27,
    "atthais": 28, "athais": 28, "अट्ठाईस": 28,
    "untis": 29, "unatis": 29, "unnatis": 29, "उनतीस": 29,
    # 30–39
    "tees": 30, "tis": 30, "तीस": 30,
    "ikattis": 31, "iktis": 31, "इकतीस": 31, "इकत्तीस": 31,
    "battis": 32, "batis": 32, "बत्तीस": 32,
    "taintis": 33, "tetis": 33, "तैंतीस": 33,
    "chauntis": 34, "chautis": 34, "chontis": 34, "चौंतीस": 34,
    "paintis": 35, "pentis": 35, "पैंतीस": 35,
    "chhattis": 36, "chatis": 36, "छत्तीस": 36,
    "saintis": 37, "setis": 37, "सैंतीस": 37,
    "adtis": 38, "artis": 38, "अड़तीस": 38,
    "untalis": 39, "unchalis": 39, "उनतालीस": 39,
    # 40–49
    "chalis": 40, "chaalis": 40, "चालीस": 40,
    "iktalis": 41, "ektalis": 41, "इकतालीस": 41,
    "bayalis": 42, "byalis": 42, "बयालीस": 42,
    "taintalis": 43, "tetalis": 43, "तैंतालीस": 43,
    "chauwalis": 44, "chawalis": 44, "chavalis": 44, "chavaalis": 44, "चवालीस": 44,
    "paintalis": 45, "pentalis": 45, "पैंतालीस": 45,
    "chhiyalis": 46, "chiyalis": 46, "छियालीस": 46,
    "saintalis": 47, "setalis": 47, "सैंतालीस": 47,
    "adtalis": 48, "artalis": 48, "अड़तालीस": 48,
    "unchas": 49, "unanchas": 49, "उनचास": 49,
    # 50–59
    "pachas": 50, "pachaas": 50, "पचास": 50,
    "ikyawan": 51, "ekyawan": 51, "ikawan": 51, "इक्यावन": 51,
    "bawan": 52, "baawan": 52, "बावन": 52,
    "tirpan": 53, "trepan": 53, "तिरेपन": 53, "तिरपन": 53,
    "chauwan": 54, "chowan": 54, "चौवन": 54,
    "pachpan": 55, "पचपन": 55,
    "chhappan": 56, "chapan": 56, "छप्पन": 56,
    "sattawan": 57, "satawan": 57, "सत्तावन": 57,
    "atthawan": 58, "athawan": 58, "अट्ठावन": 58,
    "unsath": 59, "unasath": 59, "उनसठ": 59,
    # 60–69
    "saath": 60, "साठ": 60,
    "iksath": 61, "eksath": 61, "इकसठ": 61,
    "basath": 62, "baasath": 62, "बासठ": 62,
    "tirsath": 63, "tresath": 63, "तिरेसठ": 63, "तिरसठ": 63,
    "chaunsath": 64, "chausath": 64, "chonsath": 64, "चौंसठ": 64,
    "painsath": 65, "pesath": 65, "pensath": 65, "पैंसठ": 65,
    "chhiyasath": 66, "chiyasath": 66, "छियासठ": 66,
    "sadsath": 67, "sarsath": 67, "सड़सठ": 67,
    "adsath": 68, "arsath": 68, "अड़सठ": 68,
    "unhattar": 69, "unhatar": 69, "उनहत्तर": 69,
    # 70–79
    "sattar": 70, "satar": 70, "सत्तर": 70,
    "ikhattar": 71, "ekhattar": 71, "इकहत्तर": 71,
    "bahattar": 72, "bahatar": 72, "बहत्तर": 72,
    "tihattar": 73, "tihatar": 73, "तिहत्तर": 73,
    "chauhattar": 74, "chohattar": 74, "चौहत्तर": 74,
    "pachhattar": 75, "pichhattar": 75, "pachhatar": 75, "पचहत्तर": 75,
    "chhihattar": 76, "chihattar": 76, "छिहत्तर": 76,
    "sathattar": 77, "satahattar": 77, "सतहत्तर": 77,
    "athhattar": 78, "athatar": 78, "अठहत्तर": 78,
    "unyasi": 79, "unasi": 79, "उनासी": 79,
    # 80–89
    "assi": 80, "asee": 80, "अस्सी": 80,
    "ikyasi": 81, "ekyasi": 81, "इक्यासी": 81,
    "bayasi": 82, "byasi": 82, "बयासी": 82,
    "tirasi": 83, "terasi": 83, "तिरासी": 83,
    "chaurasi": 84, "chorasi": 84, "चौरासी": 84,
    "pachasi": 85, "pachaasi": 85, "पचासी": 85,
    "chhiyasi": 86, "chiyasi": 86, "छियासी": 86,
    "sattasi": 87, "satasi": 87, "सत्तासी": 87,
    "athasi": 88, "atthasi": 88, "अट्ठासी": 88,
    "nawasi": 89, "navasi": 89, "नवासी": 89,
    # 90–99
    "nabbe": 90, "nabe": 90, "नब्बे": 90,
    "ikyanwe": 91, "ikyanbe": 91, "ekyanwe": 91, "इक्यानवे": 91,
    "banwe": 92, "baanwe": 92, "banbe": 92, "बानवे": 92,
    "tiranwe": 93, "tiranbe": 93, "तिरानवे": 93,
    "chauranwe": 94, "choranwe": 94, "chauranbe": 94, "चौरानवे": 94,
    "pachanwe": 95, "pachaanwe": 95, "pachanbe": 95, "पचानवे": 95,
    "chhiyanwe": 96, "chiyanwe": 96, "chhiyanbe": 96, "छियानवे": 96,
    "sattanwe": 97, "satanwe": 97, "sattanbe": 97, "सत्तानवे": 97,
    "atthanwe": 98, "athanwe": 98, "atthanbe": 98, "अट्ठानवे": 98,
    "ninyanwe": 99, "ninanwe": 99, "ninyanbe": 99, "ninanbe": 99, "निन्यानवे": 99,
}

ENGLISH_UNITS: Dict[str, int] = {
    "zero": 0, "oh": 0,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}

ENGLISH_TENS: Dict[str, int] = {
    "twenty": 20, "thirty": 30, "forty": 40, "fourty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

SCALE_WORDS: Dict[str, int] = {
    "sau": 100, "सौ": 100, "hundred": 100, "hundreds": 100,
    "hazaar": 1000, "hazar": 1000, "हजार": 1000, "हज़ार": 1000, "thousand": 1000,
    "lakh": 100000, "lac": 100000, "लाख": 100000,
}

STANDALONE_FRACTIONS: Dict[str, float] = {
    "aadha": 0.5, "adha": 0.5, "आधा": 0.5, "half": 0.5,
    "paav": 0.25, "pav": 0.25, "पाव": 0.25, "quarter": 0.25,
    "dedh": 1.5, "डेढ़": 1.5, "डेढ": 1.5,
    "dhai": 2.5, "dhaai": 2.5, "ढाई": 2.5,
}

FRACTION_PREFIX_MODIFIERS: Dict[str, float] = {
    "sawa": 0.25, "sava": 0.25, "सवा": 0.25,
    "saadhe": 0.5, "sadhe": 0.5, "sade": 0.5, "साढ़े": 0.5, "साढे": 0.5,
    "paune": -0.25, "pauna": -0.25, "पौने": -0.25, "पौना": -0.25,
}

# Words that indicate a numeric context (currency or units) around ambiguous words like "saath" or "do"
NUMERIC_CONTEXT_WORDS = {
    "rupaye", "rupae", "rupee", "rupees", "rupaya", "rs", "inr", "₹",
    "रुपये", "रुपए", "रुपया",
    "kg", "kilo", "kilogram", "gram", "gm", "g", "litre", "liter", "ltr", "l",
    "ml", "packet", "pkt", "pack", "piece", "pcs", "pc", "dozen", "dz", "cup", "plate",
    "किलो", "ग्राम", "लीटर", "पैकेट", "पीस", "कप", "प्लेट",
    "ka", "ke", "ki", "per", "each", "rate", "bhav", "price", "daam", "udhaar", "udhar",
    "wapas", "jama", "paid", "credit", "cash", "upi",
}

CURRENCY_ONLY_WORDS = {
    "rupaye", "rupae", "rupee", "rupees", "rupaya", "rs", "inr", "₹",
    "रुपये", "रुपए", "रुपया",
}

ALL_NUMBER_ATOMS: Dict[str, float] = {
    **{k: float(v) for k, v in HINDI_BASE_NUMBERS.items()},
    **{k: float(v) for k, v in ENGLISH_UNITS.items() if k != "oh"},
    **{k: float(v) for k, v in ENGLISH_TENS.items()},
    **STANDALONE_FRACTIONS,
}


def format_exact_number(val: float | int | Decimal | None) -> str:
    """Format a number preserving exact decimals (250 -> '250', 145.5 -> '145.5', 99.75 -> '99.75')."""
    if val is None:
        return "0"
    d = Decimal(str(val)).normalize()
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s or "0"


def strip_numeric_thousands_commas(text: str) -> str:
    """Convert '1,250' -> '1250' and '1,25,000.50' -> '125000.50' without touching list commas."""
    out = text.translate(DEVANAGARI_DIGITS)
    prev = None
    while prev != out:
        prev = out
        out = re.sub(r"(?<=\d),(?=\d{2,3}(?:\.\d+)?\b)", "", out)
    return out


def _is_numeric_literal(tok: str) -> bool:
    return bool(re.fullmatch(r"\d+(?:\.\d+)?", tok))


def _token_word_key(tok: str) -> str:
    return tok.strip().lower()


def _is_protected_verb_do(tokens: List[Tuple[str, str]], idx: int) -> bool:
    """Return True when 'do' / 'दो' at tokens[idx] is acting as a Hindi verb rather than number 2."""
    prev_word = ""
    for j in range(idx - 1, -1, -1):
        kind, val = tokens[j]
        if kind == "word":
            prev_word = val.lower()
            break
        if kind == "punct":
            break
    if prev_word in HINDI_VERB_BEFORE_DO:
        return True

    # If at end of clause/utterance (no following numeric/noun word), treat bare "do" as verb ("... de do", "... jod do")
    next_word = ""
    for j in range(idx + 1, len(tokens)):
        kind, val = tokens[j]
        if kind == "word":
            next_word = val.lower()
            break
        if kind == "punct":
            break
    if not next_word:
        return True
    if next_word in {"aur", "or", "and", "phir", "then", "hai", "h", "hain", "tha", "ji", "bhai", "please"}:
        return True
    return False


def _is_ambiguous_saath_preposition(tokens: List[Tuple[str, str]], idx: int) -> bool:
    """Protect 'ke saath' / 'mere saath' ('with') from becoming 60."""
    prev_word = ""
    for j in range(idx - 1, -1, -1):
        kind, val = tokens[j]
        if kind == "word":
            prev_word = val.lower()
            break
        if kind == "punct":
            break
    if prev_word in {"ke", "mere", "unke", "uske", "iske", "hamare", "apne", "tumhare", "sabke"}:
        return True
    return False


def _tokenize_with_separators(text: str) -> List[Tuple[str, str]]:
    """Split text into ('word'|'num'|'space'|'punct', value) tokens preserving punctuation."""
    pattern = re.compile(
        r"(\d+(?:\.\d+)?|[A-Za-z\u0900-\u097f]+|\s+|[^\s\w\u0900-\u097f]+)",
        re.UNICODE,
    )
    out: List[Tuple[str, str]] = []
    for m in pattern.finditer(text):
        val = m.group(0)
        if val.isspace():
            out.append(("space", val))
        elif _is_numeric_literal(val):
            out.append(("num", val))
        elif re.fullmatch(r"[A-Za-z\u0900-\u097f]+", val):
            out.append(("word", val))
        else:
            out.append(("punct", val))
    return out


def _next_non_space(tokens: List[Tuple[str, str]], idx: int) -> Optional[int]:
    j = idx + 1
    while j < len(tokens) and tokens[j][0] == "space":
        j += 1
    return j if j < len(tokens) else None


def _is_subject_name_before_postposition(tokens: List[Tuple[str, str]], idx: int) -> bool:
    """
    Protect a word like 'Panch ne mujhe ₹120 wapas kar diye' (an STT mishearing of customer
    'Ansh' or proper name) when it sits at subject position right before 'ne' / 'ने' or
    'ke khaate', instead of blindly turning 'Panch' into digit '5'.
    """
    _, val = tokens[idx]
    w = val.lower()
    if w not in ("panch", "paanch", "पांच", "पाँच", "saat", "aath", "nau", "ek", "do", "teen", "char"):
        return False
    prev_word = ""
    for j in range(idx - 1, -1, -1):
        kind, pval = tokens[j]
        if kind == "word":
            prev_word = pval.lower()
            break
        if kind == "num":
            return False  # Preceded by another number -> part of compound number
        if kind == "punct":
            break
    if prev_word and prev_word not in {"aur", "and", "phir", "then", "aaj", "kal", "customer", "grahak"}:
        return False

    nxt = _next_non_space(tokens, idx)
    if nxt is None or tokens[nxt][0] != "word":
        return False
    nw = tokens[nxt][1].lower()
    if nw in ("ne", "ने"):
        return True
    if nw in ("ke", "ka", "के", "का"):
        nxt2 = _next_non_space(tokens, nxt)
        if nxt2 is not None and tokens[nxt2][0] == "word" and tokens[nxt2][1].lower() in (
            "khaate", "khate", "khaata", "khata", "खाते", "खाता", "account"
        ):
            return True
    return False


def _is_number_token(tokens: List[Tuple[str, str]], idx: int) -> bool:
    kind, val = tokens[idx]
    if kind == "num":
        return True
    if kind != "word":
        return False
    w = val.lower()
    if w in ("do", "दो") and _is_protected_verb_do(tokens, idx):
        return False
    if w == "saath" and _is_ambiguous_saath_preposition(tokens, idx):
        return False
    if _is_subject_name_before_postposition(tokens, idx):
        return False
    if w in ("sawa", "sava", "सवा", "saadhe", "sadhe", "sade", "साढ़े", "साढे", "paune", "pauna", "पौने", "पौना"):
        return True
    if w in ALL_NUMBER_ATOMS or w in SCALE_WORDS:
        return True
    return False


def _parse_number_span(tokens: List[Tuple[str, str]], start_idx: int) -> Tuple[Optional[float], int, bool]:
    """
    Parse a contiguous numeric expression starting at start_idx.
    Returns (value, end_idx_exclusive, converted_any_word).
    Handles:
      - Exact digits (250, 145.5, 99)
      - Hindi 0-99 + compound scales ("do sau tees" -> 230, "ek sau paintalis" -> 145, "ek sau painsath" -> 165)
      - Mixed digits + scales ("2 sau 50" -> 250, "1 sau 45" -> 145, "2 hazaar 350" -> 2350)
      - English compounds ("two hundred fifty" -> 250, "one hundred sixty five" -> 165, "two thirty" -> 230, "one forty five" -> 145)
      - Fractional Hindi modifiers ("sawa sau" -> 125, "dhai sau" -> 250, "dedh sau" -> 150, "paune do sau" -> 175, "saadhe teen" -> 3.5)
      - Spoken decimals ("145 point 5" -> 145.5, "two point five" -> 2.5)
      - Spaced STT digits before currency ("2 30 rupaye" -> 230, "1 45 rupaye" -> 145)
    """
    if not _is_number_token(tokens, start_idx):
        return None, start_idx, False

    total = 0.0
    current = 0.0
    has_value = False
    converted_word = False
    seen_scale = False
    last_consumed = start_idx

    i = start_idx
    n = len(tokens)

    # Track whether the expression started with a bare digit (to avoid merging separate list numbers like "25 60")
    started_with_digit = tokens[start_idx][0] == "num"
    digit_tokens_only = started_with_digit

    while i < n:
        kind, val = tokens[i]
        w = val.lower()

        # Skip single "and" / "aur" only between a scale word (hundred/thousand) and a smaller number
        if kind == "word" and w in ("and", "aur") and has_value and seen_scale:
            nxt = _next_non_space(tokens, i)
            if nxt is not None and _is_number_token(tokens, nxt):
                i = nxt
                continue
            break

        # Handle decimal point word ("point" / "dashamlav")
        if kind == "word" and w in ("point", "dot", "dashamlav", "दशमलव") and has_value:
            nxt = _next_non_space(tokens, i)
            if nxt is not None:
                dec_digits: List[str] = []
                cur_j = nxt
                while cur_j is not None and cur_j < n:
                    dk, dv = tokens[cur_j]
                    dw = dv.lower()
                    if dk == "num" and "." not in dv:
                        dec_digits.append(dv)
                        last_consumed = cur_j + 1
                        converted_word = True
                        cur_j = _next_non_space(tokens, cur_j)
                        break
                    elif dk == "word" and dw in ENGLISH_UNITS and ENGLISH_UNITS[dw] < 10:
                        dec_digits.append(str(ENGLISH_UNITS[dw]))
                        last_consumed = cur_j + 1
                        converted_word = True
                        cur_j = _next_non_space(tokens, cur_j)
                    elif dk == "word" and dw in HINDI_BASE_NUMBERS and HINDI_BASE_NUMBERS[dw] < 10:
                        if dw in ("do", "दो") and _is_protected_verb_do(tokens, cur_j):
                            break
                        dec_digits.append(str(HINDI_BASE_NUMBERS[dw]))
                        last_consumed = cur_j + 1
                        converted_word = True
                        cur_j = _next_non_space(tokens, cur_j)
                    else:
                        break
                if dec_digits:
                    frac = float(f"0.{''.join(dec_digits)}")
                    current += frac
                    i = _next_non_space(tokens, last_consumed - 1) or n
                    continue
            break

        if not _is_number_token(tokens, i):
            break

        # 1. Fractional prefix modifier: sawa / saadhe / paune
        if kind == "word" and w in FRACTION_PREFIX_MODIFIERS:
            mod = FRACTION_PREFIX_MODIFIERS[w]
            converted_word = True
            nxt = _next_non_space(tokens, i)
            if nxt is not None and _is_number_token(tokens, nxt):
                nk, nv = tokens[nxt]
                nw = nv.lower()
                # e.g. "sawa sau" -> 1.25 * 100 = 125; "sawa hazaar" -> 1250; "paune sau" -> 75
                if nk == "word" and nw in SCALE_WORDS:
                    base_mult = 1.0 + mod
                    total += base_mult * SCALE_WORDS[nw]
                    has_value = True
                    seen_scale = True
                    digit_tokens_only = False
                    last_consumed = nxt + 1
                    i = _next_non_space(tokens, nxt) or n
                    continue
                # e.g. "sawa do" -> 2.25; "saadhe teen" -> 3.5; "paune do" -> 1.75
                base_val: Optional[float] = None
                if nk == "num":
                    base_val = float(nv)
                elif nw in ALL_NUMBER_ATOMS:
                    base_val = ALL_NUMBER_ATOMS[nw]
                if base_val is not None:
                    adjusted = base_val + mod
                    current += adjusted
                    has_value = True
                    digit_tokens_only = False
                    last_consumed = nxt + 1
                    # Check if followed by scale ("saadhe teen sau" -> 350, "paune do sau" -> 175)
                    after_nxt = _next_non_space(tokens, nxt)
                    if after_nxt is not None and tokens[after_nxt][0] == "word" and tokens[after_nxt][1].lower() in SCALE_WORDS:
                        scale = SCALE_WORDS[tokens[after_nxt][1].lower()]
                        total += current * scale
                        current = 0.0
                        seen_scale = True
                        last_consumed = after_nxt + 1
                        i = _next_non_space(tokens, after_nxt) or n
                        continue
                    i = after_nxt or n
                    continue
            # Standalone "sawa" (1.25) or "pauna" (0.75)
            current += 1.0 + mod
            has_value = True
            digit_tokens_only = False
            last_consumed = i + 1
            i = _next_non_space(tokens, i) or n
            continue

        # 2. Scale multiplier (sau / hundred / hazaar / thousand / lakh)
        if kind == "word" and w in SCALE_WORDS:
            scale = SCALE_WORDS[w]
            converted_word = True
            digit_tokens_only = False
            if not has_value:
                # Bare "sau" -> 100, "hazaar" -> 1000
                current = 1.0
                has_value = True
            if scale >= 1000:
                if current == 0:
                    total = (total if total > 0 else 1.0) * scale
                else:
                    total += current * scale
                    current = 0.0
            else:
                # hundred / sau
                if current == 0:
                    current = 1.0
                current = current * scale
                total += current
                current = 0.0
            seen_scale = True
            last_consumed = i + 1
            i = _next_non_space(tokens, i) or n
            continue

        # 3. Numeric literal token
        if kind == "num":
            num_val = float(val)
            if not has_value:
                current = num_val
                has_value = True
                last_consumed = i + 1
                i = _next_non_space(tokens, i) or n
                continue

            # Already have a value before this numeric literal!
            if seen_scale and num_val < 1000:
                # e.g., "2 sau 30" -> 200 + 30 = 230, "1 sau 45" -> 145
                current += num_val
                digit_tokens_only = False
                last_consumed = i + 1
                i = _next_non_space(tokens, i) or n
                continue

            # Spaced STT digits directly before currency word: "2 30 rupaye" -> 230, "1 65 rupees" -> 165
            if (
                digit_tokens_only
                and current in (1, 2, 3, 4, 5, 6, 7, 8, 9)
                and "." not in val
                and 10 <= num_val <= 99
            ):
                after = _next_non_space(tokens, i)
                if after is not None and tokens[after][0] == "word" and tokens[after][1].lower() in CURRENCY_ONLY_WORDS:
                    current = current * 100 + num_val
                    converted_word = True
                    last_consumed = i + 1
                    i = after
                    break
            break

        # 4. Word atom (Hindi or English number)
        if kind == "word" and w in ALL_NUMBER_ATOMS:
            atom_val = ALL_NUMBER_ATOMS[w]
            converted_word = True
            digit_tokens_only = False

            if not has_value:
                current = atom_val
                has_value = True
                last_consumed = i + 1
                i = _next_non_space(tokens, i) or n
                continue

            # English tens + units: "forty" + "five" -> 45, "seventy" + "five" -> 75, "ninety" + "nine" -> 99
            if current in (20, 30, 40, 50, 60, 70, 80, 90) and 1 <= atom_val <= 9:
                current += atom_val
                last_consumed = i + 1
                i = _next_non_space(tokens, i) or n
                continue

            # English spoken shorthand hundreds: "two thirty" -> 230, "one forty five" -> 145, "one sixty five" -> 165
            if (
                not seen_scale
                and current in (1, 2, 3, 4, 5, 6, 7, 8, 9)
                and (atom_val in (10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 30, 40, 50, 60, 70, 80, 90) or (10 <= atom_val <= 99))
            ):
                total += current * 100
                current = atom_val
                seen_scale = True
                last_consumed = i + 1
                i = _next_non_space(tokens, i) or n
                continue

            # After a scale (hundred / sau / thousand): "do sau tees" -> 200 + 30, "one hundred forty five" -> 100 + 40 + 5
            if seen_scale:
                if current in (20, 30, 40, 50, 60, 70, 80, 90) and 1 <= atom_val <= 9:
                    current += atom_val
                    last_consumed = i + 1
                    i = _next_non_space(tokens, i) or n
                    continue
                elif current == 0 and atom_val < 1000:
                    current = atom_val
                    last_consumed = i + 1
                    i = _next_non_space(tokens, i) or n
                    continue
                elif current < 100 and atom_val < 10:
                    # Handle "ek sau pachaas" already complete, don't merge unrelated trailing number
                    break
            break

        break

    if not has_value:
        return None, start_idx, False

    final_val = total + current
    return final_val, last_consumed, converted_word


def normalize_numbers_in_text(text: str) -> str:
    """
    Replace spoken Hindi, Hinglish, Devanagari & English number phrases with exact numeric strings.
    Preserves non-round values (250, 230, 140, 145, 165, 75, 125, 99, 145.5, etc.)
    and never alters Hindi auxiliary verb 'do' ('likh do', 'jod do').
    """
    cleaned = strip_numeric_thousands_commas(text)
    tokens = _tokenize_with_separators(cleaned)
    out: List[str] = []
    i = 0
    n = len(tokens)

    while i < n:
        if _is_number_token(tokens, i):
            val, end_idx, converted_word = _parse_number_span(tokens, i)
            if val is not None and end_idx > i:
                # If a single bare digit wasn't combined with any word, preserve original token formatting
                if not converted_word and end_idx == i + 1 and tokens[i][0] == "num":
                    out.append(tokens[i][1])
                else:
                    # Guard single ambiguous words like "ek"/"one" when used non-numerically ("ek minute", "ek baat")
                    # Still convert if multi-token compound OR followed by currency/unit/scale OR numeric context
                    if end_idx == i + 1 and tokens[i][0] == "word" and tokens[i][1].lower() in ("ek", "one"):
                        nxt = _next_non_space(tokens, i)
                        nxt_w = tokens[nxt][1].lower() if (nxt is not None and tokens[nxt][0] == "word") else ""
                        if nxt_w not in NUMERIC_CONTEXT_WORDS:
                            out.append(tokens[i][1])
                            i += 1
                            continue
                    out.append(format_exact_number(val))
                i = end_idx
                continue

        out.append(tokens[i][1])
        i += 1

    return "".join(out)


def parse_single_number(text: str) -> Optional[float]:
    """Parse a standalone number string (spoken or written) into its exact float value."""
    norm = normalize_numbers_in_text(text).strip()
    m = re.search(r"(\d+(?:\.\d+)?)", norm)
    if m:
        return float(m.group(1))
    return None


# Phone digit dictionary for spoken phone number capture (handles pauses, single digits, 2-digit chunks, double/triple)
PHONE_DIGIT_WORDS: Dict[str, str] = {
    "0": "0", "zero": "0", "shunya": "0", "sunya": "0", "shoonya": "0", "soona": "0", "zeroh": "0",
    "शून्य": "0", "जीरो": "0", "ज़ीरो": "0",
    "1": "1", "one": "1", "ek": "1", "aik": "1", "ik": "1", "एक": "1",
    "2": "2", "two": "2", "do": "2", "du": "2", "दो": "2",
    "3": "3", "three": "3", "teen": "3", "tin": "3", "theen": "3", "तीन": "3",
    "4": "4", "four": "4", "char": "4", "chaar": "4", "चार": "4",
    "5": "5", "five": "5", "panch": "5", "paanch": "5", "paach": "5", "pach": "5", "पांच": "5", "पाँच": "5",
    "6": "6", "six": "6", "che": "6", "chhe": "6", "chhah": "6", "chah": "6", "chhey": "6", "cheh": "6",
    "छह": "6", "छे": "6", "छः": "6",
    "7": "7", "seven": "7", "saat": "7", "sat": "7", "सात": "7",
    "8": "8", "eight": "8", "aath": "8", "ath": "8", "aat": "8", "आठ": "8",
    "9": "9", "nine": "9", "nau": "9", "नौ": "9",
}

# Ambiguous English homophones ("to", "for", "oh", "o", "ate") only map to digits when adjacent
# to another digit/repeat cue so phrases like "for Ramesh" or "to save" never inject wrong digits!
CONTEXTUAL_PHONE_HOMOPHONES: Dict[str, str] = {
    "oh": "0", "o": "0",
    "to": "2", "too": "2",
    "for": "4",
    "ate": "8",
}

PHONE_NON_DIGIT_BEFORE_DO = HINDI_VERB_BEFORE_DO | {
    "number", "phone", "mobile", "contact", "no", "num", "नंबर", "मोबाइल", "फोन",
}

REPEAT_MULTIPLIERS: Dict[str, int] = {
    "double": 2, "dabal": 2, "डबल": 2,
    "triple": 3, "tripal": 3, "ट्रिपल": 3,
}


def _is_clear_phone_token(tok: str) -> bool:
    low = tok.lower()
    return (
        tok.isdigit()
        or low in PHONE_DIGIT_WORDS
        or low in REPEAT_MULTIPLIERS
        or (low in HINDI_BASE_NUMBERS and 10 <= HINDI_BASE_NUMBERS[low] <= 99)
        or (low in ENGLISH_UNITS and 10 <= ENGLISH_UNITS[low] <= 19)
        or low in ENGLISH_TENS
    )


def extract_phone_digits(text: str) -> str:
    """
    Extract spoken or typed phone digits cleanly across pauses, spaces, hyphens,
    Hindi/Hinglish/Devanagari single digits, double/triple repeats, and 2-digit spoken chunks
    (e.g. '98765 43210', 'nine eight double seven ...', 'nau aath saat chhah paanch chaar teen do ek shunya').
    Protects against accidental verbs/prepositions like 'likh do', 'for Ramesh', 'to khata'.
    """
    cleaned = text.translate(DEVANAGARI_DIGITS)
    tokens = re.findall(r"\d+|[A-Za-z\u0900-\u097f]+", cleaned)
    digits: List[str] = []
    pending_repeat = 1

    for idx, tok in enumerate(tokens):
        low = tok.lower()
        if low in REPEAT_MULTIPLIERS:
            pending_repeat = REPEAT_MULTIPLIERS[low]
            continue

        if tok.isdigit():
            if pending_repeat > 1 and len(tok) == 1:
                digits.append(tok * pending_repeat)
            else:
                digits.append(tok)
            pending_repeat = 1
            continue

        # Skip Hindi verb 'do' / 'दो' if preceded by verb stem or 'number'/'phone'/'mobile'
        if low in ("do", "दो") and idx > 0 and tokens[idx - 1].lower() in PHONE_NON_DIGIT_BEFORE_DO:
            pending_repeat = 1
            continue

        if low in CONTEXTUAL_PHONE_HOMOPHONES:
            prev_is_num = idx > 0 and _is_clear_phone_token(tokens[idx - 1])
            next_is_num = idx + 1 < len(tokens) and _is_clear_phone_token(tokens[idx + 1])
            if prev_is_num or next_is_num or pending_repeat > 1:
                d = CONTEXTUAL_PHONE_HOMOPHONES[low]
                digits.append(d * pending_repeat)
            pending_repeat = 1
            continue

        if low in PHONE_DIGIT_WORDS:
            d = PHONE_DIGIT_WORDS[low]
            digits.append(d * pending_repeat)
            pending_repeat = 1
            continue

        # Two-digit Hindi/English spoken chunks (e.g. "98" spoken as "atthanwe" or "ninety eight")
        if low in HINDI_BASE_NUMBERS and 10 <= HINDI_BASE_NUMBERS[low] <= 99:
            digits.append(str(HINDI_BASE_NUMBERS[low]))
            pending_repeat = 1
            continue
        if low in ENGLISH_UNITS and 10 <= ENGLISH_UNITS[low] <= 19:
            digits.append(str(ENGLISH_UNITS[low]))
            pending_repeat = 1
            continue
        if low in ENGLISH_TENS:
            val = ENGLISH_TENS[low]
            if idx + 1 < len(tokens) and tokens[idx + 1].lower() in ENGLISH_UNITS and 1 <= ENGLISH_UNITS[tokens[idx + 1].lower()] <= 9:
                digits.append(str(val // 10))
            else:
                digits.append(str(val))
            pending_repeat = 1
            continue

        pending_repeat = 1

    return "".join(digits)


def normalize_indian_mobile(digits: str) -> str:
    """Normalize a 10-to-12 digit Indian phone string to its 10-digit mobile number if possible."""
    only = "".join(ch for ch in digits if ch.isdigit())
    if len(only) == 12 and only.startswith("91"):
        return only[2:]
    if len(only) == 11 and only.startswith("0"):
        return only[1:]
    if len(only) > 10 and only.startswith("91"):
        candidate = only[2:]
        if len(candidate) == 10:
            return candidate
    return only


def is_valid_indian_mobile(digits: str) -> bool:
    """Return True iff normalized mobile has exactly 10 digits and starts with 6, 7, 8, or 9."""
    clean = normalize_indian_mobile(digits)
    return len(clean) == 10 and clean[0] in ("6", "7", "8", "9")
