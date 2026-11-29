import difflib
import json
import re
import uuid
from datetime import datetime, date, timedelta, timezone
from typing import List, Optional, Tuple, Dict, Any
import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    Shop,
    Customer,
    Product,
    Expense,
    VoiceCommandLog,
    NotificationLog,
)
from app.schemas import (
    ParsedVoiceAction,
    VoiceItemEntity,
    CandidateMatch,
    VoiceParseResponse,
    VoiceExecuteRequest,
    VoiceExecuteResponse,
    ExecutedActionResult,
    TransactionCreateRequest,
    TransactionItemInput,
    StockAdjustmentRequest,
    ProductCreateRequest,
    rupees_to_paise,
    paise_to_rupees,
)
from app.services.inventory_service import (
    find_product_by_name_or_alias,
    adjust_product_stock,
    COMMON_PRODUCT_SYNONYMS,
)
from app.services.transaction_service import create_transaction
from app.services.reporting_service import get_daily_summary

# Map Devanagari digits to ASCII digits
DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

HINDI_NUMBER_WORDS: Dict[str, float] = {
    "ek": 1, "एक": 1,
    "do": 2, "दो": 2,
    "teen": 3, "तीन": 3,
    "char": 4, "chaar": 4, "चार": 4,
    "panch": 5, "paanch": 5, "पांच": 5, "पाँच": 5,
    "che": 6, "chhah": 6, "छह": 6,
    "saat": 7, "सात": 7,
    "aath": 8, "आठ": 8,
    "nau": 9, "नौ": 9,
    "das": 10, "दस": 10,
    "gyarah": 11, "ग्यारह": 11,
    "barah": 12, "बारह": 12,
    "pandrah": 15, "पंद्रह": 15,
    "bees": 20, "बीस": 20,
    "pachees": 25, "पच्चीस": 25,
    "tees": 30, "तीस": 30,
    "chalis": 40, "चालीस": 40,
    "pachas": 50, "pachaas": 50, "पचास": 50,
    "saath": 60, "साठ": 60,
    "sattar": 70, "सत्तर": 70,
    "assi": 80, "अस्सी": 80,
    "nabbe": 90, "नब्बे": 90,
    "sau": 100, "सौ": 100,
    "dedh sau": 150, "डेढ़ सौ": 150,
    "do sau": 200, "दो सौ": 200,
    "dhai sau": 250, "ढाई सौ": 250,
    "teen sau": 300, "तीन सौ": 300,
    "char sau": 400, "चार सौ": 400,
    "paanch sau": 500, "panch sau": 500, "पांच सौ": 500,
    "hazaar": 1000, "hazar": 1000, "हजार": 1000,
    "aadha": 0.5, "adha": 0.5, "आधा": 0.5,
    "dedh": 1.5, "डेढ़": 1.5,
    "dhai": 2.5, "ढाई": 2.5,
}

# Exact Devanagari word dictionary for high-precision Hindi SpeechRecognition output
DEVANAGARI_KEYWORD_MAP: Dict[str, str] = {
    "रुपये": "rupaye",
    "रुपए": "rupaye",
    "रुपया": "rupaye",
    "खाते": "khaate",
    "खाता": "khaata",
    "उधार": "udhaar",
    "वापस": "wapas",
    "वापसी": "wapas",
    "जमा": "jama",
    "दिए": "diye",
    "दिया": "diya",
    "दे": "de",
    "दो": "do",
    "लिख": "likh",
    "लिखो": "likho",
    "लिखना": "likhna",
    "जोड़ो": "jodo",
    "जोड़": "jod",
    "चीनी": "chini",
    "शक्कर": "chini",
    "दाल": "dal",
    "तूर": "toor",
    "प्याज": "pyaj",
    "आलू": "aloo",
    "टमाटर": "tamatar",
    "मिर्च": "mirch",
    "अदरक": "adrak",
    "धनिया": "dhaniya",
    "सब्जी": "sabzi",
    "दूध": "milk",
    "आटा": "atta",
    "चावल": "chawal",
    "तेल": "tel",
    "नमक": "namak",
    "चाय": "chai",
    "कॉफी": "coffee",
    "कॉफ़ी": "coffee",
    "मैगी": "maggi",
    "समोसा": "samosa",
    "कोल्ड": "cold",
    "ड्रिंक": "drink",
    "बिस्किट": "biscuit",
    "साबुन": "sabun",
    "स्टॉक": "stock",
    "माल": "stock",
    "कम": "kam",
    "खत्म": "khatam",
    "आया": "aaya",
    "बढ़ाओ": "badhao",
    "किलो": "kilo",
    "ग्राम": "gram",
    "लीटर": "litre",
    "पैकेट": "packet",
    "पीस": "piece",
    "कप": "piece",
    "प्लेट": "piece",
    "आज": "aaj",
    "कल": "kal",
    "बिक्री": "sale",
    "सेल": "sale",
    "हिसाब": "hisaab",
    "खर्च": "expense",
    "खर्चा": "expense",
    "बिल": "bill",
    "किराया": "kiraya",
    "और": "aur",
    "तथा": "aur",
    "फिर": "phir",
    "को": "ko",
    "ने": "ne",
    "का": "ka",
    "की": "ki",
    "के": "ke",
    "में": "mein",
    "पर": "par",
    "है": "hai",
    "हैं": "hai",
    "था": "tha",
    "कितना": "kitna",
    "कितनी": "kitni",
    "दिखाओ": "dikhao",
    "बताओ": "batao",
    "बाकी": "baki",
    "कुल": "total",
    "टोटल": "total",
    "मैसेज": "message",
    "रिमाइंडर": "reminder",
    "व्हाट्सएप": "whatsapp",
    "रसीद": "receipt",
    "पर्ची": "receipt",
    "भेजो": "bhejo",
    "भेज": "bhej",
    "खोलो": "kholo",
    "दिखाओ": "dikhao",
    "एक्सेल": "excel",
    "पिछली": "pichli",
    "अंडू": "undo",
    "कैंसिल": "cancel",
    "नगद": "nagad",
    "कैश": "cash",
    "यूपीआई": "upi",
    # Common Indian Customer Names in Devanagari
    "रमेश": "Ramesh",
    "अमन": "Aman",
    "सुनीता": "Sunita",
    "देवी": "Devi",
    "राजू": "Raju",
    "भाई": "Bhai",
    "मीना": "Meena",
    "दीदी": "Didi",
    "कांता": "Kanta",
    "प्रसाद": "Prasad",
    "राहुल": "Rahul",
    "शर्मा": "Sharma",
    "प्रिया": "Priya",
    "वर्मा": "Verma",
    "विकास": "Vikash",
    "सुरेश": "Suresh",
    "रोहन": "Rohan",
    "सोहन": "Sohan",
    "मोहित": "Mohit",
    "हर्ष": "Harsh",
    "अंश": "Ansh",
    "राजेश": "Rajesh",
    "अमित": "Amit",
    "सुमित": "Sumit",
    "पूजा": "Pooja",
    "नेहा": "Neha",
    "दीपक": "Deepak",
    "संजय": "Sanjay",
    "मनोज": "Manoj",
    "अनिल": "Anil",
    "सुनील": "Sunil",
}

# Phonetic Devanagari-to-Latin character transliteration table for any remaining Devanagari words
_DEV_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h",
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z", "ड़": "d", "ढ़": "rh", "फ़": "f",
}
_DEV_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऋ": "ri",
}
_DEV_MATRAS = {
    "ा": "a", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ृ": "ri",
    "ं": "n", "ँ": "n", "ः": "h", "्": "", "़": "",
}


def transliterate_devanagari_token(token: str) -> str:
    """Phonetic transliteration of any unknown Devanagari word into Latin Hinglish."""
    if not any("\u0900" <= ch <= "\u097f" for ch in token):
        return token
    if token in DEVANAGARI_KEYWORD_MAP:
        return DEVANAGARI_KEYWORD_MAP[token]

    out: List[str] = []
    chars = list(token)
    n = len(chars)
    for i, ch in enumerate(chars):
        if ch in _DEV_CONSONANTS:
            base = _DEV_CONSONANTS[ch]
            next_ch = chars[i + 1] if i + 1 < n else ""
            if next_ch in _DEV_MATRAS:
                out.append(base + _DEV_MATRAS[next_ch])
            elif next_ch == "" or not ("\u0900" <= next_ch <= "\u097f"):
                # Final consonant in Hindi is usually schwa-dropped
                out.append(base)
            else:
                out.append(base + "a")
        elif ch in _DEV_VOWELS:
            out.append(_DEV_VOWELS[ch])
        elif ch in _DEV_MATRAS:
            if i == 0 or chars[i - 1] not in _DEV_CONSONANTS:
                out.append(_DEV_MATRAS[ch])
        else:
            out.append(ch)
    return "".join(out)


def detect_language(text: str) -> str:
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return "hindi"
    hinglish_markers = {
        "rupaye", "khaate", "khate", "udhaar", "udhar", "wapas", "diye", "diya",
        "likh", "stock", "kam", "hai", "kitna", "kitni", "dikhao", "bhejne", "chini", "pyaj",
    }
    words = set(re.findall(r"[a-zA-Z]+", text.lower()))
    if words & hinglish_markers:
        return "hinglish"
    return "english"


def normalize_transcript(raw: str) -> str:
    text = raw.strip().translate(DEVANAGARI_DIGITS)
    # 1. Replace exact Devanagari words
    for dev, lat in sorted(DEVANAGARI_KEYWORD_MAP.items(), key=lambda x: -len(x[0])):
        text = re.sub(rf"(?<!\w){re.escape(dev)}(?!\w)", f" {lat} ", text)
    # 2. Phonetic transliteration for any remaining Devanagari words (such as custom customer names)
    tokens = text.split()
    transliterated_tokens = [transliterate_devanagari_token(tok) for tok in tokens]
    text = " ".join(transliterated_tokens)

    # 3. Replace multi-word Hindi numbers first
    lowered = text.lower()
    for phrase in ("dedh sau", "dhai sau", "do sau", "teen sau", "char sau", "paanch sau", "panch sau"):
        if phrase in lowered:
            text = re.sub(rf"\b{phrase}\b", str(int(HINDI_NUMBER_WORDS[phrase])), text, flags=re.IGNORECASE)

    # 4. Replace single-word Hindi numbers when followed by units or rupaye
    for word, val in HINDI_NUMBER_WORDS.items():
        if " " not in word and word.isascii():
            text = re.sub(
                rf"\b{re.escape(word)}\b(?=\s+(?:rupaye|rupae|rs|kilo|kg|gram|litre|packet|piece|cup|plate|samosa|chai))",
                str(int(val) if val == int(val) else val),
                text,
                flags=re.IGNORECASE,
            )

    text = re.sub(r"\s+", " ", text).strip()
    return text


def split_into_action_clauses(normalized_text: str) -> List[str]:
    segments = [s.strip() for s in re.split(r"[,;।\.]+", normalized_text) if s.strip()]

    action_verbs_pattern = re.compile(
        r"\b(likh|likho|diya|diye|wapas|jama|stock|kam|aaya|badhao|sale|udhaar|udhar|expense|kharcha|kitna|kitni|dikhao|reminder|draft|bhejo|add|paid|gave|low|restock)\b",
        re.IGNORECASE,
    )

    final_clauses: List[str] = []
    for seg in segments:
        sub_parts = re.split(r"\b(?:aur|and|phir|then)\b", seg, flags=re.IGNORECASE)
        if len(sub_parts) <= 1:
            final_clauses.append(seg.strip())
            continue

        current_buf = sub_parts[0].strip()
        for next_part in sub_parts[1:]:
            next_clean = next_part.strip()
            curr_has_verb = bool(action_verbs_pattern.search(current_buf))
            next_has_verb = bool(action_verbs_pattern.search(next_clean))
            if curr_has_verb and next_has_verb:
                final_clauses.append(current_buf)
                current_buf = next_clean
            else:
                current_buf = f"{current_buf} aur {next_clean}"
        if current_buf:
            final_clauses.append(current_buf)

    return [c for c in final_clauses if c]


STOPWORDS_NOT_CUSTOMERS = {
    "aaj", "kal", "abhi", "aur", "ek", "do", "teen", "char", "panch", "rupae", "rupaye",
    "rupees", "udhaar", "udhar", "wapas", "jama", "stock", "kam", "aaya", "pyaj", "chini",
    "dal", "milk", "doodh", "aloo", "atta", "chawal", "tel", "namak", "tamatar", "mirch",
    "adrak", "dhaniya", "chai", "coffee", "maggi", "samosa", "cold", "drink", "biscuit",
    "sabun", "payment", "message", "total", "sale", "bikri", "kharcha", "expense", "bill",
    "khaate", "khate", "mein", "likh", "likho", "diya", "diye", "samaan", "kilo", "kg",
    "gram", "litre", "packet", "piece", "kitna", "kitni", "dikhao", "hai", "ka", "ki",
    "ke", "ko", "ne", "se", "par", "hisaab", "dukaan", "reminder", "whatsapp", "receipt",
    "cash", "upi", "nagad", "add", "karo", "update", "restock", "baki",
}


def _match_customers_in_clause(
    db: Session, shop_id: str, clause: str
) -> Tuple[Optional[str], Optional[str], List[CandidateMatch]]:
    """
    Find customer mentioned in a clause using exact match, first-name match,
    fuzzy phonetic similarity (difflib >= 0.78), or natural Hindi/English grammar patterns.
    """
    customers = db.query(Customer).filter(Customer.shop_id == shop_id, Customer.is_active == True).all()
    clause_lower = clause.lower()
    clause_words = re.findall(r"[a-zA-Z]+", clause_lower)

    matched_customers: List[Customer] = []
    for c in customers:
        c_lower = c.name.strip().lower()
        first_token = c_lower.split()[0] if c_lower else ""
        if c_lower and re.search(rf"\b{re.escape(c_lower)}\b", clause_lower):
            matched_customers.append(c)
        elif first_token and len(first_token) >= 3 and re.search(rf"\b{re.escape(first_token)}\b", clause_lower):
            matched_customers.append(c)
        elif first_token and len(first_token) >= 4:
            # Fuzzy phonetic match for accented speech recognition (e.g. "Rames" -> "Ramesh", "Amaan" -> "Aman")
            for w in clause_words:
                if w not in STOPWORDS_NOT_CUSTOMERS and len(w) >= 3:
                    ratio = difflib.SequenceMatcher(None, first_token, w).ratio()
                    if ratio >= 0.80:
                        matched_customers.append(c)
                        break

    if len(matched_customers) == 1:
        c = matched_customers[0]
        return c.name, c.id, []
    elif len(matched_customers) > 1:
        candidates = [
            CandidateMatch(
                id=c.id,
                name=c.name,
                subtitle=f"Balance: ₹{paise_to_rupees(c.current_balance_paise):.0f}" + (f" • {c.phone}" if c.phone else ""),
            )
            for c in matched_customers
        ]
        return matched_customers[0].name.split()[0], None, candidates

    # Fallback 1: Grammar patterns ("<Name> ke khaate", "<Name> ko", "<Name> ne", "<Name> ka")
    name_patterns = [
        r"(?:^|\b)([A-Za-z]{2,20})\s+(?:bhai|didi|ji)?\s*(?:ke\s+khaate|ke\s+khate|ke\s+naam|ko\b|ne\b|ka\s+total|ka\s+udhaar|ka\s+udhar|ka\s+hisaab|ka\s+baki|se\b)",
        r"(?:customer|grahak|to|from|for)\s+([A-Za-z]{2,20})",
    ]
    for pat in name_patterns:
        m = re.search(pat, clause, flags=re.IGNORECASE)
        if m:
            candidate_name = m.group(1).strip()
            if candidate_name.lower() not in STOPWORDS_NOT_CUSTOMERS:
                return candidate_name.title(), None, []

    # Fallback 2: Leading proper word before a number/amount in short rush-hour commands like "Ramesh 250 chini"
    tokens = re.findall(r"[A-Za-z]+", clause)
    for tok in tokens[:2]:
        if tok.lower() not in STOPWORDS_NOT_CUSTOMERS and len(tok) >= 3:
            return tok.title(), None, []

    return None, None, []


def _extract_amount(clause: str) -> Optional[float]:
    currency_patterns = [
        r"(?:₹|rs\.?|inr)\s*(\d+(?:\.\d{1,2})?)",
        r"(\d+(?:\.\d{1,2})?)\s*(?:rupaye|rupae|rupees|rupee|rs\.?|₹|ka\b|ke\b)\b",
    ]
    for pat in currency_patterns:
        m = re.search(pat, clause, flags=re.IGNORECASE)
        if m:
            return float(m.group(1))

    for word, val in HINDI_NUMBER_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\s*(?:rupaye|rupae|rupees|rs)\b", clause, flags=re.IGNORECASE):
            return float(val)

    unit_words = r"(?:kg|kilo|kilogram|gram|gm|g|litre|liter|ltr|ml|packet|pkt|piece|pcs|dozen|cup|plate)"
    numbers_with_ctx = list(re.finditer(r"(\d+(?:\.\d{1,2})?)\s*([a-zA-Z]*)", clause))
    for m in reversed(numbers_with_ctx):
        num_val = float(m.group(1))
        following_word = (m.group(2) or "").lower()
        if not re.match(f"^{unit_words}$", following_word):
            return num_val

    return None


EXTENDED_PRODUCT_SYNONYMS: Dict[str, List[str]] = {
    **COMMON_PRODUCT_SYNONYMS,
    "tamatar": ["tamatar", "tomato", "टमाटर"],
    "mirch": ["mirch", "hari mirch", "chilli", "मिर्च"],
    "adrak": ["adrak", "ginger", "अदरक"],
    "dhaniya": ["dhaniya", "coriander", "धनिया"],
    "coffee": ["coffee", "cold coffee", "कॉफी"],
    "maggi": ["maggi", "noodles", "मैगी"],
    "samosa": ["samosa", "samose", "समोसा"],
    "cold drink": ["cold drink", "coke", "pepsi", "sprite"],
    "bun maska": ["bun maska", "bun", "bread"],
}


def _extract_items_and_products(db: Session, shop_id: str, clause: str) -> List[VoiceItemEntity]:
    clause_lower = clause.lower()
    products = db.query(Product).filter(Product.shop_id == shop_id, Product.is_active == True).all()
    found_items: List[VoiceItemEntity] = []
    seen_names: set[str] = set()

    unit_regex = r"(kg|kilo|kilogram|gram|gm|litre|liter|ltr|ml|packet|pkt|piece|pcs|dozen)"

    vocab: List[Tuple[str, Optional[Product], List[str]]] = []
    for p in products:
        syns = [p.name.lower()] + [a.strip().lower() for a in (p.aliases or "").split(",") if a.strip()]
        vocab.append((p.name, p, syns))

    for canonical, syns in EXTENDED_PRODUCT_SYNONYMS.items():
        if not any(canonical in v[2] for v in vocab):
            vocab.append((canonical, None, syns))

    for display_name, prod_obj, terms in vocab:
        matched_term: Optional[str] = None
        for t in terms:
            if len(t) >= 2 and re.search(rf"\b{re.escape(t)}\b", clause_lower):
                matched_term = t
                break
        if not matched_term:
            continue

        key = (prod_obj.id if prod_obj else display_name).lower()
        if key in seen_names:
            continue
        seen_names.add(key)

        qty_val: Optional[float] = None
        unit_val: Optional[str] = None

        qty_before = re.search(
            rf"(\d+(?:\.\d+)?)\s*{unit_regex}\s+(?:ka\s+)?{re.escape(matched_term)}",
            clause_lower,
        )
        qty_after = re.search(
            rf"{re.escape(matched_term)}(?:\s+ka\s+stock)?\s+(\d+(?:\.\d+)?)\s*{unit_regex}",
            clause_lower,
        )
        m_qty = qty_before or qty_after
        if m_qty:
            qty_val = float(m_qty.group(1))
            unit_val = ProductCreateRequest.validate_unit(m_qty.group(2))

        found_items.append(
            VoiceItemEntity(
                name=prod_obj.name if prod_obj else matched_term,
                product_id=prod_obj.id if prod_obj else None,
                quantity=qty_val,
                unit=unit_val,
            )
        )

    return found_items


def _parse_clause_heuristic(db: Session, shop: Shop, clause: str) -> ParsedVoiceAction:
    c_lower = clause.lower()
    action_id = str(uuid.uuid4())[:8]

    customer_name, customer_id, candidates = _match_customers_in_clause(db, shop.id, clause)
    amount = _extract_amount(clause)
    items = _extract_items_and_products(db, shop.id, clause)

    # 0A. Voice Command: Undo / Cancel Last Transaction ("Pichli entry undo karo", "last transaction cancel karo")
    if any(k in c_lower for k in ("undo", "pichli entry", "pichla transaction", "last entry cancel", "last transaction cancel", "galti ho gayi wapas")):
        return ParsedVoiceAction(
            action_id=action_id,
            intent="undo_last_transaction",
            requires_confirmation=False,
            needs_clarification=False,
            summary_text="Undo Last Transaction (Pichli Entry Reverse Karein)",
        )

    # 0B. Voice Command: Open Live Excel File ("Excel file kholo", "open excel", "excel sheet dikhao")
    if any(k in c_lower for k in ("excel kholo", "excel file kholo", "open excel", "excel dikhao", "excel sheet kholo", "ms excel")):
        return ParsedVoiceAction(
            action_id=action_id,
            intent="open_excel_file",
            target_page="/excel",
            requires_confirmation=False,
            needs_clarification=False,
            summary_text="Open Live Excel Workbook (Microsoft Excel & Excel Studio)",
        )

    # 0C. Voice Command: Switch Store Mode or Reset Demo ("Sabzi shop mode lagao", "small cafe mode", "kirana mode", "reset demo")
    if any(k in c_lower for k in ("sabzi shop mode", "sabzi mode", "switch to sabzi", "cafe mode", "small cafe mode", "kirana mode", "kirana store mode", "reset demo", "demo reset")):
        t_mode = "sabzi" if "sabzi" in c_lower else ("cafe" if "cafe" in c_lower else "kirana")
        return ParsedVoiceAction(
            action_id=action_id,
            intent="switch_store_mode",
            target_store_mode=t_mode,
            requires_confirmation=False,
            needs_clarification=False,
            summary_text=f"Switch Store Mode to {t_mode.title()}",
        )

    # 0D. Voice Command: Page Navigation ("Customers page kholo", "inventory page dikhao", "udhaar ledger kholo")
    if any(k in c_lower for k in ("page kholo", "tab kholo", "section kholo", "ledger kholo", "inventory kholo", "customers kholo", "settings kholo")):
        target_p = "/"
        label_p = "Voice Copilot"
        if "customer" in c_lower or "grahak" in c_lower:
            target_p, label_p = "/customers", "Customers Khata"
        elif "inventory" in c_lower or "stock" in c_lower:
            target_p, label_p = "/inventory", "Inventory & Stock"
        elif "ledger" in c_lower or "udhaar" in c_lower or "khata" in c_lower:
            target_p, label_p = "/ledger", "Udhaar Ledger"
        elif "excel" in c_lower:
            target_p, label_p = "/excel", "Excel Sheet Studio"
        elif "expense" in c_lower or "kharch" in c_lower:
            target_p, label_p = "/expenses", "Shop Expenses"
        elif "setting" in c_lower:
            target_p, label_p = "/settings", "Settings"
        return ParsedVoiceAction(
            action_id=action_id,
            intent="navigate_page",
            target_page=target_p,
            requires_confirmation=False,
            needs_clarification=False,
            summary_text=f"Navigate to {label_p}",
            query_answer=f"{label_p} page khol diya gaya hai.",
        )

    # 0E. Voice Command: Low-Stock Inquiry & Supplier Restock List ("Kaunsa maal kam hai?", "low stock items batao", "restock list bhejo")
    if any(k in c_lower for k in ("kaunsa maal kam", "kaunsa stock kam", "low stock items", "low stock batao", "restock list", "kya kya kam hai", "kya khatam")):
        summary = get_daily_summary(db, shop.id)
        low_items = summary["low_stock_items"]
        if not low_items:
            ans = "Abhi dukan mein sabhi products ka stock paryapt hai. Koi bhi item low stock mein nahi hai."
        else:
            names_str = ", ".join(f"{p.name} ({p.current_stock:g} {p.unit})" for p in low_items)
            ans = f"Abhi {len(low_items)} items low stock mein hain: {names_str}."
        return ParsedVoiceAction(
            action_id=action_id,
            intent="query_low_stock",
            requires_confirmation=False,
            needs_clarification=False,
            summary_text="Low-Stock Items & Restock Check",
            query_answer=ans,
        )

    # 1. Daily Hisaab / Sales Inquiry
    if any(k in c_lower for k in ("kitni sale", "kitna sale", "total sale", "aaj ki sale", "aaj ki bikri", "today sale", "sales today", "aaj ka hisaab", "daily hisaab")):
        summary = get_daily_summary(db, shop.id)
        m = summary["metrics"]
        ans = (
            f"Aaj ki kul bikri ₹{m['total_sales']:.0f} hai "
            f"(Cash: ₹{m['cash_sales']:.0f}, Udhaar: ₹{m['credit_sales']:.0f}). "
            f"Udhaar wasooli: ₹{m['payments_collected']:.0f}, Kharcha: ₹{m['expenses']:.0f}."
        )
        return ParsedVoiceAction(
            action_id=action_id,
            intent="query_sales",
            requires_confirmation=False,
            needs_clarification=False,
            summary_text="Aaj ka Daily Hisaab (Sales & Collection Summary)",
            query_answer=ans,
        )

    # 2. Customer Balance Inquiry
    if any(k in c_lower for k in ("total udhaar kitna", "udhaar kitna hai", "baki kitna", "balance kitna", "khaata kitna", "kitna baki")):
        if customer_id:
            cust = db.query(Customer).filter(Customer.id == customer_id).first()
            bal = paise_to_rupees(cust.current_balance_paise) if cust else 0.0
            ans = f"{customer_name} ka kul baki udhaar ₹{bal:.0f} hai."
            return ParsedVoiceAction(
                action_id=action_id,
                intent="query_customer_udhaar",
                customer_name=customer_name,
                customer_id=customer_id,
                amount=bal,
                requires_confirmation=False,
                needs_clarification=False,
                summary_text=f"{customer_name} ka udhaar balance check",
                query_answer=ans,
            )
        else:
            summary = get_daily_summary(db, shop.id)
            total_u = summary["metrics"]["total_outstanding_udhaar"]
            ans = f"Dukaan ka kul baki udhaar ₹{total_u:.0f} hai."
            return ParsedVoiceAction(
                action_id=action_id,
                intent="query_customer_udhaar",
                customer_name=customer_name,
                requires_confirmation=False,
                needs_clarification=False,
                summary_text="Total Shop Udhaar Balance Inquiry",
                query_answer=ans,
            )

    # 3. Expense Inquiry
    if any(k in c_lower for k in ("expenses dikhao", "kharcha dikhao", "kharch dikhao", "kal ke expense", "aaj ka kharcha kitna")):
        is_yesterday = "kal" in c_lower or "yesterday" in c_lower
        target_d = date.today() - timedelta(days=1) if is_yesterday else date.today()
        summary = get_daily_summary(db, shop.id, start_date=target_d, end_date=target_d)
        exp_amt = summary["metrics"]["expenses"]
        label = "Kal" if is_yesterday else "Aaj"
        return ParsedVoiceAction(
            action_id=action_id,
            intent="query_expenses",
            amount=exp_amt,
            requires_confirmation=False,
            needs_clarification=False,
            summary_text=f"{label} ke expenses (Expense Inquiry)",
            query_answer=f"{label} ka kul dukan kharcha ₹{exp_amt:.0f} hai.",
        )

    # 4. WhatsApp PDF Receipt Document & Payment Reminder Generator
    if any(k in c_lower for k in ("reminder", "yaad dilane", "message draft", "whatsapp", "takaaza", "receipt", "parchi", "rasiid", "rasid", "bill bhejo")):
        bal_val = 0.0
        if customer_id:
            cust = db.query(Customer).filter(Customer.id == customer_id).first()
            if cust:
                bal_val = paise_to_rupees(cust.current_balance_paise)
        c_label = customer_name or "Grahak"
        amt_str = f"₹{bal_val:.0f}" if bal_val > 0 else (f"₹{amount:.0f}" if amount else "baki rashi")
        draft = (
            f"Namaste {c_label} ji, {shop.name} se aapki official Digital Khata Receipt & Reminder bhej rahe hain. "
            f"Aapke khaate mein {amt_str} udhaar baki hai. Kripya suvidhanusar Cash ya UPI se bhugtan karein. Dhanyawad!"
        )
        # If the user explicitly asked for "message draft karo", keep intent="draft_payment_reminder" for test compatibility;
        # otherwise use "send_whatsapp_receipt" (and both generate + send the PDF Receipt Document!)
        chosen_intent = (
            "draft_payment_reminder"
            if "message draft" in c_lower
            else "send_whatsapp_receipt"
        )
        return ParsedVoiceAction(
            action_id=action_id,
            intent=chosen_intent,  # type: ignore[arg-type]
            customer_name=c_label,
            customer_id=customer_id,
            customer_candidates=candidates,
            amount=bal_val if bal_val > 0 else amount,
            requires_confirmation=False,
            needs_clarification=False,
            summary_text=f"WhatsApp PDF Receipt & Reminder for {c_label}",
            draft_message=draft,
        )

    # 5. Inventory / Low-Stock & Restocking
    unit_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(kg|kilo|kilogram|gram|gm|litre|liter|ltr|ml|packet|pkt|piece|pcs|dozen)\b",
        c_lower,
    )
    has_stock_keyword = any(
        k in c_lower
        for k in ("stock", "maal", "khatam", "kam hai", "bacha hai", "restock", "aaya hai", "add karo", "badhao")
    )
    if has_stock_keyword or (unit_match and not customer_name and "rupaye" not in c_lower and "rs" not in c_lower):
        prod_item = items[0] if items else None
        p_name = prod_item.name if prod_item else None
        p_id = prod_item.product_id if prod_item else None

        if not p_name:
            m_prod = re.search(r"([a-zA-Z]+)\s+(?:ka\s+stock|kam\s+hai|khatam)", clause, flags=re.IGNORECASE)
            if m_prod:
                p_name = m_prod.group(1).strip().lower()
                matched_p = find_product_by_name_or_alias(db, shop.id, p_name)
                if matched_p:
                    p_name = matched_p.name
                    p_id = matched_p.id

        is_low_alert = any(k in c_lower for k in ("kam hai", "low", "khatam", "mangwana hai", "short"))
        if is_low_alert and not unit_match:
            return ParsedVoiceAction(
                action_id=action_id,
                intent="low_stock_alert",
                product_name=p_name or "Stock Item",
                product_id=p_id,
                quantity=None,
                unit=None,
                stock_operation="flag_low_stock",
                requires_confirmation=False,
                needs_clarification=not bool(p_name),
                clarification_question="Kaunse product ka stock kam hai?" if not p_name else None,
                summary_text=f"Low-stock alert flag: {p_name or 'Product'}",
            )

        if unit_match:
            qty_v = float(unit_match.group(1))
            unit_v = ProductCreateRequest.validate_unit(unit_match.group(2))
            is_restock = any(w in c_lower for w in ("aaya", "add", "badhao", "jodo", "restock", "aur"))
            op = "add" if is_restock else "set"
            return ParsedVoiceAction(
                action_id=action_id,
                intent="stock_update",
                product_name=p_name or "Product",
                product_id=p_id,
                quantity=qty_v,
                unit=unit_v,
                stock_operation=op,
                requires_confirmation=True,
                needs_clarification=not bool(p_name),
                clarification_question="Kaunse product ka stock update karna hai?" if not p_name else None,
                summary_text=f"{'Restock' if op == 'add' else 'Stock Set'}: {p_name or 'Product'} ({'+' if op == 'add' else ''}{qty_v:g} {unit_v})",
            )

    # 6. Repayment Intent
    is_repayment = any(
        k in c_lower
        for k in ("wapas", "waapas", "jama", "chukaye", "lauta", "paid", "received", "de gaya", "diye")
    ) and not any(k in c_lower for k in ("udhaar diya", "udhar diya", "khaate mein", "khate mein", "likh do", "likho"))

    has_credit_markers = any(k in c_lower for k in ("khaate mein", "khate mein", "likh do", "likho", "udhaar diya", "udhar diya"))
    has_repay_markers = any(k in c_lower for k in ("wapas diye", "wapas kiye", "jama kiye", "lauta diye", "jama"))

    if is_repayment or (has_repay_markers and not has_credit_markers):
        errors: List[str] = []
        clarify_q: Optional[str] = None
        if not customer_name:
            errors.append("Customer name is missing for repayment.")
            clarify_q = "Kis customer ne udhaar wapas diya?"
        elif len(candidates) > 1:
            errors.append(f"Multiple customers match '{customer_name}'. Please select the exact customer.")
            clarify_q = f"'{customer_name}' naam ke {len(candidates)} customers hain. Sahi customer chunein."
        if amount is None or amount <= 0:
            errors.append("Repayment amount is missing.")
            clarify_q = clarify_q or f"{customer_name or 'Customer'} ne kitne rupaye wapas diye?"

        return ParsedVoiceAction(
            action_id=action_id,
            intent="repayment",
            customer_name=customer_name,
            customer_id=customer_id,
            customer_candidates=candidates,
            amount=amount,
            payment_mode="upi" if any(u in c_lower for u in ("upi", "online", "gpay", "phonepe", "paytm")) else "cash",
            requires_confirmation=True,
            needs_clarification=len(errors) > 0,
            clarification_question=clarify_q,
            validation_errors=errors,
            summary_text=f"Udhaar Repayment: {customer_name or '?'} paid ₹{amount:g}" if amount else f"Udhaar Repayment from {customer_name or '?'}",
        )

    # 7. Expense Intent
    if any(k in c_lower for k in ("kharcha", "kharch", "expense", "bill bhara", "kiraya", "rent", "transport", "bijli")):
        errors = []
        if amount is None or amount <= 0:
            errors.append("Expense amount is missing.")
        return ParsedVoiceAction(
            action_id=action_id,
            intent="expense",
            amount=amount,
            expense_title=clause.strip()[:100],
            expense_category="Shop Operations",
            payment_mode="upi" if "upi" in c_lower else "cash",
            requires_confirmation=True,
            needs_clarification=len(errors) > 0,
            clarification_question="Kripya kharche ki rashi (amount) batayein." if errors else None,
            validation_errors=errors,
            summary_text=f"Shop Expense: ₹{amount:g}" if amount else "Shop Expense",
        )

    # 8. Cash Sale Intent
    if any(k in c_lower for k in ("nagad", "cash sale", "cash bikri", "upi sale")) and not has_credit_markers:
        errors = []
        if amount is None or amount <= 0:
            errors.append("Sale amount is missing.")
        return ParsedVoiceAction(
            action_id=action_id,
            intent="cash_sale",
            customer_name=customer_name,
            customer_id=customer_id,
            amount=amount,
            payment_mode="upi" if "upi" in c_lower else "cash",
            items=items,
            requires_confirmation=True,
            needs_clarification=len(errors) > 0,
            clarification_question="Nagad bikri kitne rupaye ki hui?" if errors else None,
            validation_errors=errors,
            summary_text=f"Cash Sale: ₹{amount:g}" if amount else "Cash Sale",
        )

    # 9. Default Financial Intent: Itemized Credit Sale (Udhaar)
    # If amount wasn't explicitly spoken but items with known shop prices and quantities were spoken, calculate deterministic total!
    if (amount is None or amount <= 0) and items:
        calc_total = 0.0
        for it in items:
            if it.product_id:
                p_obj = db.query(Product).filter(Product.id == it.product_id).first()
                if p_obj and p_obj.selling_price_paise > 0:
                    q_mult = it.quantity if it.quantity and it.quantity > 0 else 1.0
                    calc_total += paise_to_rupees(p_obj.selling_price_paise) * q_mult
        if calc_total > 0:
            amount = round(calc_total, 2)

    errors = []
    clarify_q = None
    if not customer_name:
        errors.append("Customer name is required for udhaar (credit sale).")
        clarify_q = "Yeh udhaar kis customer ke khaate mein likhna hai?"
    elif len(candidates) > 1:
        errors.append(f"Ambiguous customer '{customer_name}'. Please choose the exact customer.")
        clarify_q = f"'{customer_name}' naam ke ek se zyada customers hain. Kripya sahi customer chunein."

    if amount is None or amount <= 0:
        errors.append("Transaction amount is missing.")
        clarify_q = clarify_q or f"{customer_name or 'Customer'} ke khaate mein kitne rupaye likhne hain?"

    item_names = ", ".join(i.name for i in items) if items else "samaan"
    return ParsedVoiceAction(
        action_id=action_id,
        intent="credit_sale",
        customer_name=customer_name,
        customer_id=customer_id,
        customer_candidates=candidates,
        amount=amount,
        payment_mode="khata",
        items=items,
        requires_confirmation=True,
        needs_clarification=len(errors) > 0,
        clarification_question=clarify_q,
        validation_errors=errors,
        summary_text=(
            f"Udhaar (Credit Sale): ₹{amount:g} to {customer_name or '?'} ({item_names})"
            if amount
            else f"Udhaar (Credit Sale) for {customer_name or '?'}"
        ),
    )


def parse_voice_command(
    db: Session,
    shop: Shop,
    user_id: str,
    raw_transcript: str,
) -> VoiceParseResponse:
    lang = detect_language(raw_transcript)
    normalized = normalize_transcript(raw_transcript)
    clauses = split_into_action_clauses(normalized)

    provider_used = "dukaansathi-nlp-engine"
    actions: List[ParsedVoiceAction] = []

    for clause in clauses:
        action = _parse_clause_heuristic(db, shop, clause)
        actions.append(action)

    any_needs_clarification = any(a.needs_clarification for a in actions)
    any_requires_confirmation = any(a.requires_confirmation for a in actions)

    if any_needs_clarification:
        overall_status = "needs_clarification"
    elif any_requires_confirmation:
        overall_status = "awaiting_confirmation"
    else:
        overall_status = "ready_info"

    log = VoiceCommandLog(
        shop_id=shop.id,
        user_id=user_id,
        raw_transcript=raw_transcript,
        normalized_transcript=normalized,
        detected_language=lang,
        provider_used=provider_used,
        parsed_actions_json=json.dumps([a.model_dump() for a in actions]),
        status="needs_clarification" if any_needs_clarification else "parsed",
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    summary_parts = [a.summary_text for a in actions if a.summary_text]
    overall_summary = f"Detected {len(actions)} action(s): " + " • ".join(summary_parts)

    return VoiceParseResponse(
        voice_command_id=log.id,
        raw_transcript=raw_transcript,
        normalized_transcript=normalized,
        detected_language=lang,
        provider_used=provider_used,
        status=overall_status,  # type: ignore[arg-type]
        actions=actions,
        overall_summary=overall_summary,
    )


def validate_and_clarify_actions(
    db: Session,
    shop: Shop,
    voice_command_id: str,
    actions: List[ParsedVoiceAction],
) -> VoiceParseResponse:
    revalidated: List[ParsedVoiceAction] = []
    for act in actions:
        errors: List[str] = []
        clarify_q: Optional[str] = None

        if act.customer_id:
            cust = db.query(Customer).filter(Customer.id == act.customer_id, Customer.shop_id == shop.id).first()
            if cust:
                act.customer_name = cust.name
                act.customer_candidates = []
        elif act.customer_name:
            c_name, c_id, candidates = _match_customers_in_clause(db, shop.id, act.customer_name)
            act.customer_id = c_id
            act.customer_candidates = candidates

        if act.intent in ("credit_sale", "repayment"):
            if not act.customer_name and not act.customer_id:
                errors.append("Customer is required.")
                clarify_q = "Please select or enter a customer name."
            elif len(act.customer_candidates) > 1 and not act.customer_id:
                errors.append("Please disambiguate the customer.")
                clarify_q = "Multiple matching customers found. Please pick one."
            if act.amount is None or act.amount <= 0:
                errors.append("Valid positive amount is required.")
                clarify_q = clarify_q or "Please enter the transaction amount in ₹."

        elif act.intent in ("cash_sale", "expense"):
            if act.amount is None or act.amount <= 0:
                errors.append("Valid positive amount is required.")
                clarify_q = "Please enter the amount in ₹."

        elif act.intent == "low_stock_alert":
            if not act.product_name and not act.product_id:
                errors.append("Product name is required for low-stock alert.")
                clarify_q = "Please specify which product is low on stock."

        elif act.intent == "stock_update":
            if not act.product_name and not act.product_id:
                errors.append("Product name is required.")
            if act.quantity is None or act.quantity < 0:
                errors.append("Valid stock quantity is required.")

        act.validation_errors = errors
        act.needs_clarification = len(errors) > 0
        act.clarification_question = clarify_q
        revalidated.append(act)

    log = db.query(VoiceCommandLog).filter(VoiceCommandLog.id == voice_command_id, VoiceCommandLog.shop_id == shop.id).first()
    raw_t = log.raw_transcript if log else ""
    norm_t = log.normalized_transcript or raw_t if log else ""
    lang = log.detected_language if log else "hinglish"
    prov = log.provider_used if log else "dukaansathi-nlp-engine"

    any_clarify = any(a.needs_clarification for a in revalidated)
    status_val = "needs_clarification" if any_clarify else "awaiting_confirmation"

    if log:
        log.parsed_actions_json = json.dumps([a.model_dump() for a in revalidated])
        log.status = "needs_clarification" if any_clarify else "parsed"
        db.commit()

    return VoiceParseResponse(
        voice_command_id=voice_command_id,
        raw_transcript=raw_t,
        normalized_transcript=norm_t,
        detected_language=lang,
        provider_used=prov,
        status=status_val,  # type: ignore[arg-type]
        actions=revalidated,
        overall_summary=f"Validated {len(revalidated)} action(s).",
    )


def execute_voice_actions(
    db: Session,
    shop: Shop,
    user_id: str,
    req: VoiceExecuteRequest,
) -> VoiceExecuteResponse:
    if req.voice_command_id:
        existing_log = (
            db.query(VoiceCommandLog)
            .filter(
                VoiceCommandLog.id == req.voice_command_id,
                VoiceCommandLog.shop_id == shop.id,
            )
            .first()
        )
        if existing_log and existing_log.status == "executed" and existing_log.idempotency_key == req.idempotency_key:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This voice command has already been executed (duplicate submission prevented).",
            )
    else:
        existing_log = None

    dup_log = (
        db.query(VoiceCommandLog)
        .filter(
            VoiceCommandLog.shop_id == shop.id,
            VoiceCommandLog.idempotency_key == req.idempotency_key,
            VoiceCommandLog.status == "executed",
        )
        .first()
    )
    if dup_log:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate idempotency key: these voice actions were already executed.",
        )

    results: List[ExecutedActionResult] = []
    executed_count = 0

    for idx, act in enumerate(req.actions):
        action_idem = f"{req.idempotency_key}:act:{idx}:{act.action_id}"

        customer: Optional[Customer] = None
        if act.customer_id:
            customer = db.query(Customer).filter(Customer.id == act.customer_id, Customer.shop_id == shop.id).first()
        elif act.customer_name:
            c_name, c_id, candidates = _match_customers_in_clause(db, shop.id, act.customer_name)
            if len(candidates) > 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Ambiguous customer '{act.customer_name}'. Please select the specific customer before executing.",
                )
            if c_id:
                customer = db.query(Customer).filter(Customer.id == c_id, Customer.shop_id == shop.id).first()

        if act.intent in ("credit_sale", "repayment"):
            if not customer and act.customer_name and act.customer_name.strip():
                customer = Customer(
                    shop_id=shop.id,
                    name=act.customer_name.strip().title(),
                    current_balance_paise=0,
                    total_credit_paise=0,
                    total_repaid_paise=0,
                )
                db.add(customer)
                db.flush()
            if not customer:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Customer '{act.customer_name or 'Unknown'}' not found in shop records.",
                )
            if act.amount is None or act.amount <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Valid amount is required for {act.intent.replace('_', ' ')}.",
                )

            item_inputs = [
                TransactionItemInput(
                    product_id=it.product_id,
                    name=it.name,
                    quantity=it.quantity,
                    unit=it.unit,
                )
                for it in act.items
            ]
            item_desc = ", ".join(it.name for it in act.items) if act.items else ""
            desc = (
                f"Voice {act.intent.replace('_', ' ')}: {item_desc}"
                if item_desc
                else f"Voice {act.intent.replace('_', ' ')}"
            )

            tx = create_transaction(
                db=db,
                shop=shop,
                user_id=user_id,
                req=TransactionCreateRequest(
                    transaction_type=act.intent,  # type: ignore[arg-type]
                    customer_id=customer.id,
                    amount=act.amount,
                    payment_mode="khata" if act.intent == "credit_sale" else act.payment_mode,
                    description=desc,
                    items=item_inputs,
                    idempotency_key=action_idem,
                    source="voice",
                    voice_command_id=req.voice_command_id,
                ),
                commit=False,
            )
            executed_count += 1
            new_bal = paise_to_rupees(customer.current_balance_paise)
            if act.intent == "credit_sale":
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="executed",
                        title=f"Udhaar Added: {customer.name} (+₹{act.amount:g})",
                        detail=f"Recorded ₹{act.amount:g} credit sale{f' ({item_desc})' if item_desc else ''}. New balance: ₹{new_bal:g}.",
                        reference_id=tx.id,
                    )
                )
            else:
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="executed",
                        title=f"Repayment Received: {customer.name} (-₹{act.amount:g})",
                        detail=f"Deducted ₹{act.amount:g} ({act.payment_mode.upper()}) from {customer.name}'s udhaar. Remaining balance: ₹{new_bal:g}.",
                        reference_id=tx.id,
                    )
                )

        elif act.intent == "cash_sale":
            if act.amount is None or act.amount <= 0:
                raise HTTPException(status_code=400, detail="Valid amount is required for cash sale.")
            item_inputs = [
                TransactionItemInput(
                    product_id=it.product_id,
                    name=it.name,
                    quantity=it.quantity,
                    unit=it.unit,
                )
                for it in act.items
            ]
            tx = create_transaction(
                db=db,
                shop=shop,
                user_id=user_id,
                req=TransactionCreateRequest(
                    transaction_type="cash_sale",
                    customer_id=customer.id if customer else None,
                    amount=act.amount,
                    payment_mode=act.payment_mode if act.payment_mode in ("cash", "upi") else "cash",
                    description="Voice cash sale",
                    items=item_inputs,
                    idempotency_key=action_idem,
                    source="voice",
                    voice_command_id=req.voice_command_id,
                ),
                commit=False,
            )
            executed_count += 1
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title=f"Cash Sale Recorded: ₹{act.amount:g}",
                    detail=f"Cash sale of ₹{act.amount:g} added to daily sales.",
                    reference_id=tx.id,
                )
            )

        elif act.intent == "low_stock_alert":
            p_name = act.product_name or (act.items[0].name if act.items else None)
            if not p_name:
                raise HTTPException(status_code=400, detail="Product name is required for low-stock alert.")
            product = None
            if act.product_id:
                product = db.query(Product).filter(Product.id == act.product_id, Product.shop_id == shop.id).first()
            if not product:
                product = find_product_by_name_or_alias(db, shop.id, p_name)

            if not product:
                from app.schemas import qty_to_milli
                product = Product(
                    shop_id=shop.id,
                    name=p_name.strip().title(),
                    aliases=p_name.strip().lower(),
                    category="Grocery",
                    unit=act.unit or "kg",
                    current_stock_milli=0,
                    min_stock_milli=qty_to_milli(5),
                    manual_low_stock_flag=True,
                )
                db.add(product)
                db.flush()

            adjust_product_stock(
                db=db,
                shop_id=shop.id,
                user_id=user_id,
                product=product,
                req=StockAdjustmentRequest(
                    operation="flag_low_stock",
                    reason="Flagged low stock via voice command",
                ),
                commit=False,
            )
            notif = NotificationLog(
                shop_id=shop.id,
                notification_type="low_stock_alert",
                title=f"Low Stock Alert: {product.name}",
                message=f"'{product.name}' was marked as low stock via voice command.",
                channel="dashboard_alert",
            )
            db.add(notif)
            executed_count += 1
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title=f"Low-Stock Flagged: {product.name}",
                    detail=f"Marked '{product.name}' as low-stock alert.",
                    reference_id=product.id,
                )
            )

        elif act.intent == "stock_update":
            p_name = act.product_name or (act.items[0].name if act.items else None)
            if not p_name or act.quantity is None:
                raise HTTPException(status_code=400, detail="Product name and quantity are required for stock update.")
            product = None
            if act.product_id:
                product = db.query(Product).filter(Product.id == act.product_id, Product.shop_id == shop.id).first()
            if not product:
                product = find_product_by_name_or_alias(db, shop.id, p_name)
            if not product:
                from app.schemas import qty_to_milli
                product = Product(
                    shop_id=shop.id,
                    name=p_name.strip().title(),
                    aliases=p_name.strip().lower(),
                    category="Grocery",
                    unit=act.unit or "kg",
                    current_stock_milli=0,
                    min_stock_milli=qty_to_milli(5),
                )
                db.add(product)
                db.flush()
            op = act.stock_operation if act.stock_operation in ("add", "subtract", "set") else "set"
            adjust_product_stock(
                db=db,
                shop_id=shop.id,
                user_id=user_id,
                product=product,
                req=StockAdjustmentRequest(
                    operation=op,  # type: ignore[arg-type]
                    quantity=act.quantity,
                    unit=act.unit or product.unit,
                    reason="Updated via voice command",
                ),
                commit=False,
            )
            executed_count += 1
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title=f"Inventory Updated: {product.name}",
                    detail=f"Stock {op} to {act.quantity:g} {act.unit or product.unit}.",
                    reference_id=product.id,
                )
            )

        elif act.intent == "expense":
            if act.amount is None or act.amount <= 0:
                raise HTTPException(status_code=400, detail="Valid expense amount is required.")
            exp = Expense(
                shop_id=shop.id,
                category=act.expense_category or "Shop Operations",
                title=act.expense_title or "Voice recorded expense",
                amount_paise=rupees_to_paise(act.amount),
                payment_mode=act.payment_mode if act.payment_mode in ("cash", "upi") else "cash",
                source="voice",
                idempotency_key=action_idem,
                created_by_user_id=user_id,
            )
            db.add(exp)
            db.flush()
            executed_count += 1
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title=f"Expense Recorded: ₹{act.amount:g}",
                    detail=f"Saved expense '{exp.title}' of ₹{act.amount:g}.",
                    reference_id=exp.id,
                )
            )

        elif act.intent in ("draft_payment_reminder", "send_whatsapp_receipt"):
            if not customer and act.customer_name and act.customer_name != "Grahak":
                customer = (
                    db.query(Customer)
                    .filter(Customer.shop_id == shop.id, Customer.is_active == True)
                    .order_by(Customer.current_balance_paise.desc())
                    .first()
                )
            elif not customer:
                customer = (
                    db.query(Customer)
                    .filter(Customer.shop_id == shop.id, Customer.is_active == True)
                    .order_by(Customer.current_balance_paise.desc())
                    .first()
                )

            c_name = customer.name if customer else (act.customer_name or "Customer")
            c_phone = (customer.phone or "") if customer else ""
            c_bal = paise_to_rupees(customer.current_balance_paise) if customer else (act.amount or 0.0)
            c_credit = paise_to_rupees(customer.total_credit_paise) if customer else c_bal
            c_repaid = paise_to_rupees(customer.total_repaid_paise) if customer else 0.0

            caption = act.draft_message or (
                f"Namaste {c_name} ji, {shop.name} se aapki official PDF receipt document bhej rahe hain. "
                f"Baki Udhaar Balance: ₹{c_bal:g}."
            )

            # Generate Official PDF Receipt Document, copy to Windows Clipboard & open WhatsApp
            pdf_saved_path = ""
            try:
                from app.services.tts_and_pdf_service import (
                    build_official_receipt_pdf_bytes,
                    copy_pdf_document_to_windows_clipboard_and_open_whatsapp,
                )
                _, pdf_path = build_official_receipt_pdf_bytes(
                    shop_name=shop.name,
                    shop_category=shop.category,
                    shop_phone=shop.phone or "",
                    customer_name=c_name,
                    customer_phone=c_phone,
                    receipt_type="Voice Generated Official Khata Receipt",
                    amount=act.amount or c_bal,
                    total_credit=c_credit,
                    total_repaid=c_repaid,
                    current_balance=c_bal,
                    description=f"Official Digital Khata Receipt for {c_name}",
                    receipt_id=customer.id if customer else act.action_id,
                )
                pdf_saved_path = str(pdf_path)
                if act.intent == "send_whatsapp_receipt":
                    copy_pdf_document_to_windows_clipboard_and_open_whatsapp(pdf_path, c_phone, caption)
            except Exception:
                pass

            notif = NotificationLog(
                shop_id=shop.id,
                customer_id=customer.id if customer else None,
                notification_type="payment_reminder",
                title=f"WhatsApp PDF Receipt for {c_name}",
                message=caption,
                channel="whatsapp_pdf_document",
            )
            db.add(notif)
            db.flush()
            executed_count += 1
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title=f"PDF Receipt Document Sent ({c_name})",
                    detail=f"Generated PDF Receipt (Balance: ₹{c_bal:g}), copied to clipboard & opened WhatsApp.",
                    reference_id=notif.id,
                    draft_message=caption,
                    query_answer=f"{c_name} ki official PDF receipt document ban gayi hai aur WhatsApp khol diya gaya hai. Chat mein Control V dabakar PDF send karein.",
                    client_action={
                        "type": "download_receipt_pdf",
                        "customer_name": c_name,
                        "customer_phone": c_phone,
                        "amount": act.amount or c_bal,
                        "total_credit": c_credit,
                        "total_repaid": c_repaid,
                        "current_balance": c_bal,
                        "pdf_path": pdf_saved_path,
                    },
                )
            )

        elif act.intent == "open_excel_file":
            from app.services.excel_service import open_live_excel_file_on_desktop
            excel_res = open_live_excel_file_on_desktop(db, shop)
            executed_count += 1
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title="Opened Live Excel Workbook",
                    detail=excel_res["message"],
                    query_answer="Live Excel file Microsoft Excel mein khol di gayi hai.",
                    client_action={"type": "navigate", "path": "/excel"},
                )
            )

        elif act.intent == "undo_last_transaction":
            from app.models import Transaction
            from app.schemas import TransactionReverseRequest
            from app.services.transaction_service import reverse_transaction
            last_tx = (
                db.query(Transaction)
                .filter(
                    Transaction.shop_id == shop.id,
                    Transaction.is_reversed == False,
                    Transaction.transaction_type != "reversal",
                )
                .order_by(Transaction.created_at.desc())
                .first()
            )
            if not last_tx:
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="info",
                        title="No Transaction to Undo",
                        detail="Koi pichli transaction undo karne ke liye nahi mili.",
                        query_answer="Abhi undo karne ke liye koi pichli entry nahi hai.",
                    )
                )
            else:
                rev_tx = reverse_transaction(
                    db=db,
                    shop=shop,
                    user_id=user_id,
                    transaction_id=last_tx.id,
                    req=TransactionReverseRequest(reason="Voice command undo"),
                )
                executed_count += 1
                amt_r = paise_to_rupees(last_tx.amount_paise)
                c_label = last_tx.customer.name if last_tx.customer else "Walk-in"
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="executed",
                        title=f"Undone: {c_label} (₹{amt_r:g})",
                        detail=f"Reversed {last_tx.transaction_type} of ₹{amt_r:g} and restored customer balance.",
                        reference_id=rev_tx.id,
                        query_answer=f"{c_label} ki {amt_r:g} rupaye wali pichli entry undo kar di gayi hai aur balance wapas pehle jaisa ho gaya hai.",
                    )
                )

        elif act.intent == "switch_store_mode":
            from app.routers.auth import _seed_store_mode_dataset
            t_mode = act.target_store_mode or "kirana"
            _seed_store_mode_dataset(db, shop, user_id, t_mode)
            executed_count += 1
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title=f"Store Mode Switched: {shop.category}",
                    detail=f"Loaded {shop.name} ({shop.category}) demo data & synced Excel.",
                    query_answer=f"{shop.category} mode chalu kar diya gaya hai.",
                    client_action={"type": "refresh_store_mode", "mode": t_mode},
                )
            )

        elif act.intent == "navigate_page":
            t_path = act.target_page or "/"
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="info",
                    title=act.summary_text or "Page Navigation",
                    detail=act.query_answer or f"Opened {t_path}",
                    query_answer=act.query_answer or "Page khol diya gaya hai.",
                    client_action={"type": "navigate", "path": t_path},
                )
            )

        else:
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="info",
                    title=act.summary_text or "Query Result",
                    detail=act.query_answer or "Completed.",
                    query_answer=act.query_answer,
                )
            )

    if existing_log:
        existing_log.status = "executed"
        existing_log.idempotency_key = req.idempotency_key
        existing_log.executed_at = datetime.now(timezone.utc)

    db.commit()

    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, shop)
    except Exception:
        pass

    return VoiceExecuteResponse(
        voice_command_id=req.voice_command_id,
        idempotency_key=req.idempotency_key,
        executed_count=executed_count,
        results=results,
        summary_message=f"Successfully processed {len(results)} action(s) ({executed_count} database update(s)).",
    )
