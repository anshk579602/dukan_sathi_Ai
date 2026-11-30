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
    VoiceSession,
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
    VoiceConversationState,
    WhatsAppReceiptOutcome,
    TransactionCreateRequest,
    TransactionItemInput,
    StockAdjustmentRequest,
    ProductCreateRequest,
    rupees_to_paise,
    paise_to_rupees,
    qty_to_milli,
    milli_to_qty,
)
from app.services.inventory_service import (
    find_product_by_name_or_alias,
    adjust_product_stock,
    infer_category_and_unit_for_shop,
    COMMON_PRODUCT_SYNONYMS,
)
from app.services.transaction_service import create_transaction
from app.services.reporting_service import get_daily_summary
from app.services.number_parser import (
    DEVANAGARI_DIGITS,
    normalize_numbers_in_text,
    format_exact_number,
    extract_phone_digits,
    normalize_indian_mobile,
    is_valid_indian_mobile,
    parse_single_number,
)
from app.services.whatsapp_receipt_service import trigger_khata_whatsapp_receipt


# Exact Devanagari word dictionary for high-precision Hindi SpeechRecognition output
DEVANAGARI_KEYWORD_MAP: Dict[str, str] = {
    "रुपये": "rupaye",
    "रुपए": "rupaye",
    "रुपया": "rupaye",
    "रुपयों": "rupaye",
    "रूपये": "rupaye",
    "रूपए": "rupaye",
    "रूपया": "rupaye",
    "रूपयों": "rupaye",
    "पैसे": "paise",
    "खाते": "khaate",
    "खाता": "khaata",
    "ख़ाते": "khaate",
    "ख़ाता": "khaata",
    "उधार": "udhaar",
    "वापस": "wapas",
    "वापसी": "wapas",
    "जमा": "jama",
    "भुगतान": "bhugtan",
    "वसूली": "wasooli",
    "चुकता": "chukta",
    "चुका": "chuka",
    "चुकाए": "chukaye",
    "चुकाया": "chukaya",
    "लौटा": "lauta",
    "लौटाए": "lautaye",
    "लौटाया": "lautaya",
    "दिए": "diye",
    "दिया": "diya",
    "दे": "de",
    "दो": "do",
    "दें": "dein",
    "देना": "dena",
    "दीजिए": "dijiye",
    "दीजिये": "dijiye",
    "ली": "li",
    "लिया": "liya",
    "लिए": "liye",
    "बनाओ": "banao",
    "बना": "bana",
    "लिख": "likh",
    "लिखो": "likho",
    "लिखना": "likhna",
    "जोड़ो": "jodo",
    "जोड़": "jod",
    "जोड़ना": "jodna",
    "काट": "kaat",
    "काटो": "kaato",
    "काटों": "kaato",
    "काटना": "kaatna",
    "काटने": "kaatne",
    "काटिए": "kaatiye",
    "काटें": "kaatein",
    "कटा": "kata",
    "कटाओ": "katao",
    "कटवा": "katwa",
    "कटवाओ": "katwao",
    "घटा": "ghata",
    "घाटा": "ghata",
    "घटाओ": "ghatao",
    "घाटाओ": "ghatao",
    "घटाओं": "ghatao",
    "घटाना": "ghatana",
    "घटाने": "ghatane",
    "घटाइए": "ghataiye",
    "घटाएं": "ghatayein",
    "घटाएँ": "ghatayein",
    "घटाया": "ghataya",
    "घटवा": "ghatwa",
    "हटा": "hata",
    "हटाओ": "hatao",
    "हटाना": "hatana",
    "हटाइए": "hataiye",
    "निकाल": "nikal",
    "निकालो": "nikalo",
    "निकालना": "nikalna",
    "निकालिए": "nikaliye",
    "माफ": "maaf",
    "माफ़": "maaf",
    "माफी": "maafi",
    "माफ़ी": "maafi",
    "माइनस": "minus",
    "माईनस": "minus",
    "डिडक्ट": "deduct",
    "सब्ट्रैक्ट": "subtract",
    "रिड्यूस": "reduce",
    "कर": "kar",
    "करो": "karo",
    "करें": "karein",
    "करिए": "kariye",
    "करिये": "kariye",
    "कीजिए": "kijiye",
    "कीजिये": "kijiye",
    "करना": "karna",
    "करने": "karne",
    "मेरे": "mere",
    "मेरा": "mera",
    "मुझे": "mujhe",
    "मुझको": "mujhko",
    "दिये": "diye",
    "दी": "di",
    "गया": "gaya",
    "गई": "gayi",
    "गए": "gaye",
    "नया": "naya",
    "नई": "nayi",
    "नये": "naye",
    "अंश": "Ansh",
    "सुहानी": "Suhani",
    "पंच": "Panch",
    "पास": "paas",
    "उसमें": "usme",
    "उसमे": "usme",
    "उसका": "uska",
    "उसके": "uske",
    "उनके": "unke",
    "उनका": "unka",
    "नहीं": "nahi",
    "पता": "pata",
    "याद": "yaad",
    "नंबर": "number",
    "मोबाइल": "mobile",
    "फोन": "phone",
    "रेट": "rate",
    "भाव": "bhav",
    "दाम": "daam",
    "खरीदा": "kharida",
    "खरीदी": "kharidi",
    "खरीद": "kharid",
    "खरीदना": "kharidna",
    "बेचना": "bechna",
    "बेचनी": "bechni",
    "बेचने": "bechne",
    "बेचूंगा": "bechunga",
    "पड़ा": "pada",
    "पड़ी": "padi",
    "लागत": "cost",
    "कॉस्ट": "cost",
    "सेलिंग": "selling",
    "चीनी": "chini",
    "शक्कर": "chini",
    "दाल": "dal",
    "तूर": "toor",
    "प्याज": "pyaj",
    "आलू": "aloo",
    "भिंडी": "bhindi",
    "भिन्डी": "bhindi",
    "गोभी": "gobi",
    "गोबी": "gobi",
    "फूलगोभी": "gobi",
    "टमाटर": "tamatar",
    "मिर्च": "mirch",
    "अदरक": "adrak",
    "लहसुन": "lehsun",
    "धनिया": "dhaniya",
    "बैंगन": "baingan",
    "लौकी": "lauki",
    "पालक": "palak",
    "मटर": "matar",
    "गाजर": "gajar",
    "मूली": "mooli",
    "खीरा": "kheera",
    "नींबू": "nimbu",
    "सब्जी": "sabzi",
    "दूध": "milk",
    "दही": "dahi",
    "पनीर": "paneer",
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
    "आए": "aaye",
    "बढ़ाओ": "badhao",
    "किलो": "kilo",
    "ग्राम": "gram",
    "लीटर": "litre",
    "पैकेट": "packet",
    "पीस": "piece",
    "कप": "cup",
    "प्लेट": "plate",
    "दर्जन": "dozen",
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
    "से": "se",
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
    "एक्सेल": "excel",
    "पिछली": "pichli",
    "अंडू": "undo",
    "कैंसिल": "cancel",
    "नगद": "nagad",
    "कैश": "cash",
    "यूपीआई": "upi",
    "बाद": "baad",
    "छोड़ो": "chhodo",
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
    """Detect vendor language/register: 'hindi' (Devanagari), 'hinglish', or 'english'."""
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return "hindi"
    hinglish_markers = {
        "rupaye", "rupae", "rupaya", "khaate", "khate", "khaata", "khata",
        "udhaar", "udhar", "wapas", "waapas", "jama", "diye", "diya", "li", "liya", "liye",
        "likh", "likho", "jod", "jodo", "banao", "kam", "hai", "hain", "h",
        "kitna", "kitni", "dikhao", "batao", "bhejo", "bhejne", "kholo", "karo",
        "mere", "mera", "paas", "pas", "aaj", "kal", "usme", "uska", "uske", "unke",
        "aur", "nahi", "nhi", "pata", "yaad", "baad", "mein", "ka", "ki", "ke", "ko", "ne", "se",
        "chini", "pyaj", "aloo", "bhindi", "gobi", "gobhi", "dhaniya", "tamatar",
        "bhav", "daam", "samaan", "maal", "pichli", "dukaan", "dukan", "hisaab",
        "kharida", "kharidi", "kharide", "khareeda", "khareedi", "bechna", "bechni", "bechunga", "bechungi",
        "sau", "hazaar", "hazar", "pachas", "pachaas", "tees", "chalis", "sawa", "dhai", "dedh",
    }
    words = set(re.findall(r"[a-zA-Z]+", text.lower()))
    # Require a clear Hinglish marker (ignoring ambiguous single-letter 'h' unless paired or standalone)
    strong_hits = words & (hinglish_markers - {"h"})
    if strong_hits:
        return "hinglish"
    if "h" in words and (words & {"or", "rupee", "kg", "kilo"}):
        return "hinglish"
    return "english"


def _strip_hesitation_fillers(text: str) -> str:
    return re.sub(r"\b(?:umm+|uhh+|err+|hmm+|ahh+)\b", " ", text, flags=re.IGNORECASE)


def normalize_transcript(raw: str) -> str:
    """
    Normalize raw speech/text transcripts across Hindi, Hinglish & English while preserving
    exact non-round numbers (250, 230, 140, 145, 165, 75, 125, 99, decimals, etc.).
    """
    text = _strip_hesitation_fillers(raw.strip().translate(DEVANAGARI_DIGITS))

    # 1. Parse Devanagari & English compound numbers BEFORE Devanagari keyword replacement
    text = normalize_numbers_in_text(text)

    # 2. Replace exact Devanagari words (include Devanagari block in boundary so matras are never split mid-word)
    for dev, lat in sorted(DEVANAGARI_KEYWORD_MAP.items(), key=lambda x: -len(x[0])):
        text = re.sub(rf"(?<![\w\u0900-\u097f]){re.escape(dev)}(?![\w\u0900-\u097f])", f" {lat} ", text)

    # 3. Phonetic transliteration for any remaining Devanagari words (custom names/items)
    tokens = text.split()
    transliterated_tokens = [transliterate_devanagari_token(tok) for tok in tokens]
    text = " ".join(transliterated_tokens)

    # 4. Run exact number parser again on Romanized/Hinglish/mixed forms ("2 sau 30" -> "230", "ek sau paintalis" -> "145")
    text = normalize_numbers_in_text(text)

    # 5. Normalize common Hinglish contractions, ASR khata typos & currency spellings
    text = re.sub(r"\b(?:rupay|rupae|rupaya|rupayon|rupee|rupees)\b", "rupaye", text, flags=re.IGNORECASE)
    text = re.sub(r"\bnhi\b", "nahi", text, flags=re.IGNORECASE)
    text = re.sub(r"\bh\b(?=\s*(?:[,;।\.!?]|$))", "hai", text, flags=re.IGNORECASE)
    text = re.sub(r"\bpas\b", "paas", text, flags=re.IGNORECASE)
    text = re.sub(r"\bkhata\b", "khaata", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(?:khate|khady|khatay|khatey)\b", "khaate", text, flags=re.IGNORECASE)

    # Normalize Hinglish "or" -> "aur" (Indian vendors very commonly type/speak "or" for "aur")
    if detect_language(raw) in ("hindi", "hinglish") or re.search(
        r"\bor\s+(?:usme|uska|unke|isme|\d+|mere|aaj|kal)\b", text, flags=re.IGNORECASE
    ):
        text = re.sub(r"\bor\b", "aur", text, flags=re.IGNORECASE)

    text = re.sub(r"\s+", " ", text).strip()
    return text


def split_into_action_clauses(normalized_text: str) -> List[str]:
    segments = [
        s.strip()
        for s in re.split(r"(?:[;।]|[,\.](?=\s|$)|(?<!\d)[,\.](?!\d))+", normalized_text)
        if s.strip()
    ]

    action_verbs_pattern = re.compile(
        r"\b(likh|likho|jod\w*|kaat\w*|kat\w*|ghata\w*|minus\w*|deduct\w*|reduc\w*|subtract\w*|less|nikal\w*|nikaal\w*|hata\w*|maaf\w*|settle\w*|banao|bana|daal|chada\w*|chadha\w*|diya|diye|li|liya|liye|wapas\w*|waapas\w*|jama\w*|chuk\w*|lauta\w*|stock|kam|aaya|aaye|badha\w*|sale|udhaar|udhar|expense|kharcha|kitna|kitni|dikhao|reminder|draft|bhejo|add|paid|gave|low|restock|create|account)\b",
        re.IGNORECASE,
    )

    final_clauses: List[str] = []
    for seg in segments:
        sub_parts = [sp.strip() for sp in re.split(r"\b(?:aur|and|phir|then)\b", seg, flags=re.IGNORECASE) if sp.strip()]
        if not sub_parts:
            continue
        if len(sub_parts) == 1:
            final_clauses.append(sub_parts[0])
            continue

        current_buf = sub_parts[0]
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
    # Pronouns, fillers, connectors, verbs
    "aaj", "kal", "abhi", "aur", "or", "and", "phir", "then", "also", "the", "a", "an",
    "mere", "mera", "meri", "hamare", "apne", "apna", "paas", "pas", "usme", "usmein", "uska", "uske",
    "uski", "unme", "unmein", "unka", "unke", "unki", "isme", "ismein", "iska", "iske", "him", "her", "their", "them",
    "mujhe", "mujhko", "mujhse", "hum", "humko", "hume", "humne", "ham", "aap", "aapko", "tum", "tumko",
    "maine", "main", "mai", "wo", "woh", "yeh", "ye", "isne", "usne", "unhone", "inhone",
    "have", "has", "had", "got", "today", "yesterday", "please", "ji", "bhai", "didi", "sir", "madam",
    "ek", "do", "teen", "char", "chaar", "panch", "paanch", "sau", "hazaar", "hazar",
    "rupae", "rupaye", "rupay", "rupayon", "rupees", "rupee", "rupaya", "rs", "inr", "paise",
    "udhaar", "udhar", "credit", "wapas", "waapas", "jama", "paid", "gave", "received", "bought", "took",
    "bhugtan", "vasooli", "wasooli", "chukta", "chuka", "chukaye", "chukaya", "lauta", "lautaye", "lautaya", "settled", "returned",
    "kaat", "kat", "kaato", "kaatdo", "kaatna", "kaatne", "kaatiye", "kaatein", "katdo", "kato", "katna", "katne", "katwa", "katwao", "kata", "katao", "katado",
    "ghata", "ghatao", "ghatado", "ghatana", "ghatane", "ghataye", "ghataiye", "ghataya", "ghatwa", "ghatav", "ghataon", "gata", "gatao", "gatado", "ghaata",
    "minus", "minused", "less", "deduct", "deducted", "deducting", "reduce", "reduced", "reducing", "subtract", "subtracted", "subtracting",
    "nikal", "nikalo", "nikaldo", "nikalna", "nikaal", "nikaalo", "nikaaldo",
    "hata", "hatao", "hatado", "hatana", "hataiye", "maaf", "maafi", "clear", "adjust",
    "stock", "inventory", "maal", "kam", "khatam", "aaya", "aaye", "bacha", "low", "restock",
    "payment", "message", "total", "sale", "sales", "bikri", "kharcha", "kharch", "expense", "expenses", "bill",
    "khaate", "khate", "khady", "khatay", "khatey", "khaata", "khata", "account", "naam", "name", "customer", "grahak",
    "naya", "nayi", "naye", "new",
    "mein", "me", "par", "pe", "se", "ko", "ne", "ka", "ki", "ke", "to", "from", "for", "of", "in", "on", "at", "with",
    "likh", "likho", "jod", "jodo", "daal", "chada", "chadha", "banao", "bana", "banana", "create", "open",
    "diya", "diye", "de", "di", "dena", "dein", "dijiye", "li", "liya", "liye", "le", "lena", "gaya", "gayi", "gaye",
    "samaan", "saman", "item", "items", "kilo", "kg", "kilogram", "gram", "gm", "g", "litre", "liter", "ltr", "l",
    "ml", "packet", "pkt", "pack", "piece", "pcs", "pc", "cup", "cups", "plate", "plates", "dozen", "dz",
    "kitna", "kitni", "dikhao", "batao", "bata", "hai", "hain", "h", "tha", "thi", "the", "ho", "bhi", "toh",
    "kar", "karo", "kardo", "krdo", "karde", "karna", "karne", "kariye", "kijiye", "karein", "karwa",
    "hisaab", "hisab", "dukaan", "dukan", "shop", "store", "reminder", "whatsapp", "receipt", "parchi",
    "cash", "upi", "nagad", "online", "add", "karo", "karna", "update", "baki", "baaki", "balance",
    "rate", "rates", "price", "prices", "bhav", "daam", "per", "each", "mobile", "phone", "number",
    "kharida", "kharidi", "kharide", "kharid", "khareeda", "khareedi", "khareed",
    "bechna", "bechni", "bechne", "bechunga", "bechungi", "bech",
    "cost", "purchase", "buying", "buy", "cp", "sell", "selling", "sp", "mrp", "pada", "padi",
    "nahi", "nhi", "na", "no", "not", "dont", "don", "know", "pata", "yaad", "skip", "later", "baad",
    "sabzi", "cafe", "kirana", "mode", "excel", "undo", "cancel", "rehne", "chhodo", "chhod",
    # Common product names (never mistaken for customer names)
    "pyaj", "pyaaz", "onion", "chini", "sugar", "dal", "daal", "milk", "doodh", "dudh",
    "aloo", "alu", "potato", "potatoes", "atta", "aata", "chawal", "rice", "tel", "oil", "namak", "salt",
    "tamatar", "tomato", "tomatoes", "bhindi", "ladyfinger", "okra", "gobi", "gobhi", "cauliflower", "cabbage",
    "mirch", "mirchi", "chilli", "adrak", "ginger", "lehsun", "garlic", "dhaniya", "dhania", "coriander",
    "baingan", "lauki", "palak", "matar", "gajar", "mooli", "kheera", "nimbu", "paneer", "dahi", "butter", "bread",
    "chai", "tea", "coffee", "maggi", "noodles", "samosa", "samose", "cold", "drink", "biscuit", "sabun",
    "sandwich", "burger", "pasta", "momos", "kachori", "patties", "lassi", "juice", "water", "poha", "bun",
}

PRONOUN_COREF_MARKERS = {"usme", "usmein", "uska", "uske", "uski", "unme", "unmein", "unka", "unke", "unki", "isme", "ismein", "him", "her", "their"}

UNIT_REGEX = r"(kg|kilo|kilogram|gram|gm|g|litre|liter|ltr|ml|packet|pkt|pack|piece|pcs|pc|cup|cups|plate|plates|dozen|dz|bunch|gaddi)"

# Stopwords that terminate an open-vocabulary product name
ITEM_BOUNDARY_WORDS = {
    "aur", "or", "and", "hai", "hain", "h", "tha", "thi", "mein", "me", "par", "pe",
    "aaya", "aaye", "aayi", "stock", "inventory", "maal", "add", "karo", "kar", "jod", "jodo",
    "likh", "likho", "diya", "diye", "li", "liya", "liye", "udhaar", "udhar", "wapas", "jama",
    "rupaye", "rupees", "rs", "inr", "ka", "ki", "ke", "ko", "se", "ne", "rate", "price", "bhav", "daam",
    "kharida", "kharidi", "kharide", "kharid", "khareeda", "khareedi", "khareed",
    "bechna", "bechni", "bechne", "bechunga", "bechungi", "bech",
    "cost", "purchase", "buying", "buy", "cp", "sell", "selling", "sp", "mrp", "pada", "padi",
    "aaj", "kal", "abhi", "mere", "paas", "dukaan", "dukan", "today", "in", "to", "for", "at", "per",
    "dal", "daal", "rakh", "rakho", "banao", "save", "update", "do",
}

# Keep "dal" / "daal" out of ITEM_BOUNDARY_WORDS when it refers to pulses! Remove "dal"/"daal" from boundaries.
ITEM_BOUNDARY_WORDS.discard("dal")
ITEM_BOUNDARY_WORDS.discard("daal")


def _indian_phonetic_key(text: str) -> str:
    """
    Build a compact phonetic signature for Indian / Hinglish / ASR names so minor STT confusions
    like 'Ansh' <-> 'Panch' / 'Hansh' / 'Aansh' or 'Suhani' <-> 'Sohani' resolve accurately.
    """
    s = re.sub(r"[^a-z]", "", text.lower())
    if not s:
        return ""
    replacements = (
        ("ph", "f"),
        ("bh", "b"),
        ("dh", "d"),
        ("th", "t"),
        ("kh", "k"),
        ("gh", "g"),
        ("chh", "s"),
        ("ch", "s"),
        ("sh", "s"),
        ("zh", "j"),
        ("aa", "a"),
        ("ee", "i"),
        ("oo", "u"),
        ("au", "o"),
        ("ou", "o"),
        ("ai", "e"),
        ("ei", "e"),
        ("v", "w"),
        ("z", "j"),
        ("q", "k"),
    )
    for src, dst in replacements:
        s = s.replace(src, dst)
    # Collapse consecutive duplicate characters ("ss" -> "s", "nn" -> "n")
    collapsed: List[str] = []
    for ch in s:
        if not collapsed or collapsed[-1] != ch:
            collapsed.append(ch)
    return "".join(collapsed)


def _phonetic_name_score(cust_first: str, word: str) -> float:
    """Return similarity score in [0.0, 1.0] between an existing customer's first name and a spoken word."""
    cf = cust_first.strip().lower()
    wl = word.strip().lower()
    if not cf or not wl:
        return 0.0
    if cf == wl:
        return 1.0
    raw_ratio = difflib.SequenceMatcher(None, cf, wl).ratio()
    pk_c = _indian_phonetic_key(cf)
    pk_w = _indian_phonetic_key(wl)
    phon_ratio = difflib.SequenceMatcher(None, pk_c, pk_w).ratio() if (pk_c and pk_w) else 0.0
    # Boost when one phonetic key contains the other cleanly with >= 3 chars (e.g. 'ans' in 'pans' -> 'Ansh' vs 'Panch')
    contain_bonus = 0.0
    if len(pk_c) >= 3 and len(pk_w) >= 3 and (pk_c in pk_w or pk_w in pk_c) and abs(len(pk_c) - len(pk_w)) <= 2:
        contain_bonus = 0.05
    return min(1.0, max(raw_ratio, phon_ratio) + contain_bonus)


def _match_customers_in_clause(
    db: Session,
    shop_id: str,
    clause: str,
    last_customer: Optional[Tuple[str, Optional[str]]] = None,
) -> Tuple[Optional[str], Optional[str], List[CandidateMatch]]:
    """
    Find customer mentioned in a clause using exact match, first-name match,
    Indian phonetic/STT similarity (e.g. 'Panch ne...' / '5 ne...' -> existing 'Ansh'),
    grammar patterns (ignoring filler words like 'mujhe', 'ne', 'ke', 'ka', 'ko'),
    or pronoun coreference ('usme' -> previous customer).
    """
    customers = db.query(Customer).filter(Customer.shop_id == shop_id, Customer.is_active == True).all()
    clause_lower = clause.lower()
    clause_words = re.findall(r"[a-zA-Z]+", clause_lower)

    # 1. Exact full-name or exact first-token match against shop customers
    exact_matches: List[Customer] = []
    for c in customers:
        c_lower = c.name.strip().lower()
        first_token = c_lower.split()[0] if c_lower else ""
        if c_lower and re.search(rf"\b{re.escape(c_lower)}\b", clause_lower):
            exact_matches.append(c)
        elif first_token and len(first_token) >= 3 and re.search(rf"\b{re.escape(first_token)}\b", clause_lower):
            exact_matches.append(c)

    if len(exact_matches) == 1:
        c = exact_matches[0]
        return c.name, c.id, []
    elif len(exact_matches) > 1:
        candidates = [
            CandidateMatch(
                id=c.id,
                name=c.name,
                subtitle=f"Balance: ₹{format_exact_number(paise_to_rupees(c.current_balance_paise))}" + (f" • {c.phone}" if c.phone else ""),
            )
            for c in exact_matches
        ]
        return exact_matches[0].name.split()[0], None, candidates

    # 2. Phonetic & STT anti-mishearing match against existing customers
    # Also recover subject words if STT output digit '5' right before 'ne' ("5 ne mujhe..." -> candidate 'panch' -> 'Ansh')
    probe_words: List[str] = [
        w for w in clause_words
        if len(w) >= 3 and (w not in STOPWORDS_NOT_CUSTOMERS or w in ("panch", "paanch"))
    ]
    subj_digit_match = re.search(r"(?:^|\b)(\d)\s+(?:ne|ke\s+khaate|ka\s+khaata)\b", clause_lower)
    if subj_digit_match:
        digit_to_word = {"5": "panch", "1": "ek", "2": "do", "7": "saat", "8": "aath", "9": "nau"}
        mapped_w = digit_to_word.get(subj_digit_match.group(1))
        if mapped_w and mapped_w not in probe_words:
            probe_words.insert(0, mapped_w)

    if customers and probe_words:
        scored_customers: List[Tuple[float, Customer]] = []
        for c in customers:
            c_lower = c.name.strip().lower()
            first_token = c_lower.split()[0] if c_lower else ""
            if len(first_token) < 3:
                continue
            best_c_score = 0.0
            for w in probe_words:
                sc = _phonetic_name_score(first_token, w)
                if sc > best_c_score:
                    best_c_score = sc
            if best_c_score >= 0.78:
                scored_customers.append((best_c_score, c))

        if scored_customers:
            scored_customers.sort(key=lambda x: x[0], reverse=True)
            top_score = scored_customers[0][0]
            near_ties = [c for sc, c in scored_customers if (top_score - sc) <= 0.04]
            if len(near_ties) == 1:
                best_c = near_ties[0]
                return best_c.name, best_c.id, []
            else:
                candidates = [
                    CandidateMatch(
                        id=c.id,
                        name=c.name,
                        subtitle=f"Balance: ₹{format_exact_number(paise_to_rupees(c.current_balance_paise))}" + (f" • {c.phone}" if c.phone else ""),
                    )
                    for c in near_ties
                ]
                return near_ties[0].name.split()[0], None, candidates

    # 3. Pronoun coreference ("usme 50 rupaye bhindi ke jod do") or implicit continuation after customer creation ("and add 145 rupees for sugar")
    if last_customer and (
        (set(clause_words) & PRONOUN_COREF_MARKERS)
        or (
            last_customer[1] == "__JUST_CREATED__"
            and any(w in clause_words for w in ("add", "jod", "jodo", "likh", "likho", "rupaye", "udhaar", "udhar", "credit"))
        )
    ):
        inherited_id = None if last_customer[1] == "__JUST_CREATED__" else last_customer[1]
        return last_customer[0], inherited_id, []

    # 4. Grammar patterns ("<Name> ka khaata", "<Name> ke khaate", "<Name> ko", "<Name> ne", "naya khata banao <Name>")
    name_patterns = [
        r"(?:^|\b)([A-Za-z]{2,20})\s+(?:bhai|didi|ji)?\s*(?:ke\s+khaate|ka\s+khaata|ke\s+naam|ko\b|ne\b|ka\s+total|ka\s+udhaar|ka\s+udhar|ka\s+hisaab|ka\s+baki|ka\s+account|ka\s+number|ka\s+naya\s+khaata|se\b)",
        r"(?:naya\s+khaata\s+banao|khaata\s+banao|account\s+banao|new\s+customer|create\s+customer|customer|grahak|account\s+for|khata\s+for|khaata\s+for|to|from|for)\s+([A-Za-z]{2,20})",
        r"\b([A-Za-z]{2,20})'s\s+(?:account|khaata|khata|udhaar|balance)",
    ]
    for pat in name_patterns:
        m = re.search(pat, clause, flags=re.IGNORECASE)
        if m:
            candidate_name = m.group(1).strip()
            if candidate_name.lower() not in STOPWORDS_NOT_CUSTOMERS:
                return candidate_name.title(), None, []

    # 5. Fallback: Leading proper word before a number/amount in short rush-hour commands like "Ramesh 230 chini"
    tokens = re.findall(r"[A-Za-z]+", clause)
    if tokens and not any(w in clause_words for w in ("mere", "paas", "stock", "maal", "aaj")):
        for tok in tokens[:2]:
            if tok.lower() not in STOPWORDS_NOT_CUSTOMERS and len(tok) >= 3:
                return tok.title(), None, []

    return None, None, []


def _extract_amount(clause: str) -> Optional[float]:
    """Extract exact currency amount without rounding or snapping."""
    currency_patterns = [
        r"(?:₹|rs\.?|inr)\s*(\d+(?:\.\d{1,2})?)",
        r"(\d+(?:\.\d{1,2})?)\s*(?:rupaye|rupae|rupees|rupee|rs\.?|₹)\b",
        r"(\d+(?:\.\d{1,2})?)\s*(?:ka\b|ke\b|ki\b)\s*(?:udhaar|udhar|samaan|bill|kharcha|chai|chini|bhindi|[a-zA-Z]+)",
    ]
    for pat in currency_patterns:
        m = re.search(pat, clause, flags=re.IGNORECASE)
        if m:
            # Make sure the number is NOT immediately followed by a quantity unit (e.g. "2 kg ka")
            val_str = m.group(1)
            end_pos = m.end(1)
            trailing = clause[end_pos:].lstrip()
            if re.match(rf"^{UNIT_REGEX}\b", trailing, flags=re.IGNORECASE):
                continue
            return float(val_str)

    # Fallback: scan numbers not followed by a quantity unit (and skip 10-digit phone numbers!)
    numbers_with_ctx = list(re.finditer(r"(\d+(?:\.\d{1,2})?)\s*([a-zA-Z]*)", clause))
    for m in reversed(numbers_with_ctx):
        raw_num = m.group(1)
        if len(raw_num.replace(".", "")) >= 10:
            continue  # Likely a phone number, not an amount
        num_val = float(raw_num)
        following_word = (m.group(2) or "").lower()
        if not re.match(rf"^{UNIT_REGEX}$", following_word, flags=re.IGNORECASE):
            return num_val

    return None


def _build_product_vocab(db: Session, shop_id: str) -> List[Tuple[str, Optional[Product], List[str]]]:
    products = db.query(Product).filter(Product.shop_id == shop_id, Product.is_active == True).all()
    vocab: List[Tuple[str, Optional[Product], List[str]]] = []
    for p in products:
        syns = [p.name.lower()] + [a.strip().lower() for a in (p.aliases or "").split(",") if a.strip()]
        # Also include base word without parenthetical English/Hindi suffix e.g. "Chini (Sugar)" -> "chini", "sugar"
        paren_parts = re.findall(r"[a-zA-Z]+(?:\s+[a-zA-Z]+)?", p.name.lower())
        for pp in paren_parts:
            if pp not in syns and len(pp) >= 2:
                syns.append(pp)
        vocab.append((p.name, p, syns))

    for canonical, syns in COMMON_PRODUCT_SYNONYMS.items():
        if not any(canonical in v[2] for v in vocab):
            vocab.append((canonical.title(), None, syns))

    return vocab


def _extract_open_vocab_item_near_context(clause: str, existing_names: set[str]) -> List[VoiceItemEntity]:
    """
    Category-agnostic fallback extractor so ANY item name in ANY shop type is captured
    even if it is not yet in the shop's inventory or built-in synonym table.
    """
    out: List[VoiceItemEntity] = []
    c_lower = clause.lower()

    # Pattern 1: "<qty> <unit> (of/ka/ke)? <item>"
    for m in re.finditer(
        rf"(\d+(?:\.\d+)?)\s*{UNIT_REGEX}\s+(?:(?:of|ka|ke|ki)\s+)?([a-zA-Z]+(?:\s+[a-zA-Z]+)?)",
        c_lower,
        flags=re.IGNORECASE,
    ):
        qty_v = float(m.group(1))
        unit_v = ProductCreateRequest.validate_unit(m.group(2))
        raw_words = m.group(3).strip().split()
        kept: List[str] = []
        for w in raw_words:
            if w in ITEM_BOUNDARY_WORDS:
                break
            kept.append(w)
        if not kept:
            continue
        cand = " ".join(kept).strip()
        if cand.lower() in existing_names or cand.lower() in STOPWORDS_NOT_CUSTOMERS:
            continue
        existing_names.add(cand.lower())
        out.append(VoiceItemEntity(name=cand.title(), product_id=None, quantity=qty_v, unit=unit_v))

    # Pattern 2: "<amount> rupaye <item> ke/ka/ki" or "<amount> rupaye for <item>"
    for m in re.finditer(
        r"\d+(?:\.\d+)?\s*(?:rupaye|rs\.?|₹)\s+(?:(?:for|ka|ke|ki)\s+)?([a-zA-Z]{2,20})\s+(?:ke|ka|ki|jod|likh|udhaar|udhar)",
        c_lower,
        flags=re.IGNORECASE,
    ):
        cand = m.group(1).strip()
        if cand not in ITEM_BOUNDARY_WORDS and cand not in STOPWORDS_NOT_CUSTOMERS and cand not in existing_names:
            existing_names.add(cand)
            out.append(VoiceItemEntity(name=cand.title(), product_id=None, quantity=None, unit=None))

    # Pattern 3: "<Customer> ne <item> li/liya/liye"
    for m in re.finditer(
        r"\bne\s+(?:\d+(?:\.\d+)?\s*(?:rupaye|rs\.?)\s*(?:ki|ka|ke)?\s+)?([a-zA-Z]{2,20})\s+(?:li|liya|liye|le\s+gaya|le\s+gayi)\b",
        c_lower,
        flags=re.IGNORECASE,
    ):
        cand = m.group(1).strip()
        if cand not in ITEM_BOUNDARY_WORDS and cand not in STOPWORDS_NOT_CUSTOMERS and cand not in existing_names:
            existing_names.add(cand)
            out.append(VoiceItemEntity(name=cand.title(), product_id=None, quantity=None, unit=None))

    return out


def _extract_items_and_products(db: Session, shop_id: str, clause: str) -> List[VoiceItemEntity]:
    clause_lower = clause.lower()
    vocab = _build_product_vocab(db, shop_id)
    found_items: List[VoiceItemEntity] = []
    seen_keys: set[str] = set()
    matched_terms_lower: set[str] = set()

    for display_name, prod_obj, terms in vocab:
        matched_term: Optional[str] = None
        for t in sorted(terms, key=len, reverse=True):
            if len(t) >= 2 and re.search(rf"\b{re.escape(t)}\b", clause_lower):
                matched_term = t
                break
        if not matched_term:
            continue

        key = (prod_obj.id if prod_obj else display_name).lower()
        if key in seen_keys:
            continue
        seen_keys.add(key)
        matched_terms_lower.add(matched_term)
        matched_terms_lower.add(display_name.lower())

        qty_val: Optional[float] = None
        unit_val: Optional[str] = None

        qty_before = re.search(
            rf"(\d+(?:\.\d+)?)\s*{UNIT_REGEX}\s+(?:(?:of|ka|ke|ki)\s+)?{re.escape(matched_term)}\b",
            clause_lower,
        )
        qty_after = re.search(
            rf"\b{re.escape(matched_term)}(?:\s+ka\s+stock)?\s+(\d+(?:\.\d+)?)\s*{UNIT_REGEX}\b",
            clause_lower,
        )
        # Also handle "<count> <item>" without explicit unit word for cafe/countable items e.g. "2 chai", "3 samosa"
        count_before = re.search(
            rf"(?<![\d.])(\d+(?:\.\d+)?)\s+{re.escape(matched_term)}\b",
            clause_lower,
        )
        m_qty = qty_before or qty_after
        if m_qty:
            qty_val = float(m_qty.group(1))
            unit_val = ProductCreateRequest.validate_unit(m_qty.group(2))
        elif count_before:
            # Only treat bare count before item as quantity if it isn't preceded by ₹/rs or followed by rupaye
            num_start = count_before.start(1)
            prefix_ctx = clause_lower[max(0, num_start - 5):num_start]
            if "₹" not in prefix_ctx and "rs" not in prefix_ctx:
                cand_qty = float(count_before.group(1))
                # If a separate currency amount exists elsewhere in clause, or item is countable cafe/piece item
                if prod_obj and prod_obj.unit in ("piece", "packet", "dozen") and cand_qty <= 50:
                    qty_val = cand_qty
                    unit_val = prod_obj.unit

        found_items.append(
            VoiceItemEntity(
                name=prod_obj.name if prod_obj else display_name,
                product_id=prod_obj.id if prod_obj else None,
                quantity=qty_val,
                unit=unit_val,
            )
        )

    # Open-vocabulary fallback so ANY product name in ANY shop type works!
    open_items = _extract_open_vocab_item_near_context(clause, matched_terms_lower)
    found_items.extend(open_items)

    return found_items


# Dual-rate (Purchase/Cost Price vs Selling Price) extraction patterns
_COST_SUFFIX_RE = re.compile(
    r"^\s*(?:rupaye|rs\.?|₹)?\s*(?:per\s+[a-z]+|kilo|kg)?\s*(?:mein|me|par|pe|ka|ki|ke|ko)?\s*(?:kharid\w*|khareed\w*|liya|liye|li\b|aaya|aayi|pada|padi|(?:cost|purchase|buy\w*)(?!\s+(?:rate|price)))",
    re.IGNORECASE,
)
_SELL_SUFFIX_RE = re.compile(
    r"^\s*(?:rupaye|rs\.?|₹)?\s*(?:per\s+[a-z]+|kilo|kg)?\s*(?:mein|me|par|pe|ka|ki|ke|ko)?\s*(?:bech\w*|(?:sell\w*|sale)(?!\s+(?:rate|price))|bikri|mrp)",
    re.IGNORECASE,
)
_EXPLICIT_COST_PREFIX_RE = re.compile(
    r"\b(?:cost(?:\s+(?:rate|price))?|purchase(?:\s+(?:rate|price))?|buy(?:ing)?(?:\s+(?:rate|price))?|c\.?p\.?|kharid(?:i|a|e)?(?:\s+(?:rate|price|bhav|daam))?|laagat|lagat)\s*(?:is|hai|ka|ki|ke|:|=|@|₹|rs\.?)?\s*$",
    re.IGNORECASE,
)
_EXPLICIT_SELL_PREFIX_RE = re.compile(
    r"\b(?:sell(?:ing)?(?:\s+(?:rate|price))?|sale(?:\s+(?:rate|price))?|s\.?p\.?|bech(?:na|ni|ne|unga|ungi)?(?:\s+(?:ka|ki|ke)?\s*(?:rate|price|bhav|daam)?)?|mrp)\s*(?:is|hai|ka|ki|ke|:|=|@|₹|rs\.?)?\s*$",
    re.IGNORECASE,
)
_GENERIC_RATE_PREFIX_RE = re.compile(
    r"\b(?:rate|bhav|daam|price)\s*(?:is|hai|ka|ki|ke|:|=|@|₹|rs\.?)?\s*$",
    re.IGNORECASE,
)
_DUAL_RATE_UTTERANCE_CUE_RE = re.compile(
    r"\b(?:kharid\w*|khareed\w*|bech\w*|cost\s*(?:rate|price)?|purchase\s*(?:rate|price)?|selling\s*(?:rate|price)?|sell\s*(?:rate|price)?|c\.?p\.?|s\.?p\.?|par\s+pada|mein\s+pada|mein\s+liya|rate|bhav|daam)\b",
    re.IGNORECASE,
)


def _extract_dual_rates_from_segment(segment: str) -> Tuple[Optional[float], Optional[float]]:
    """
    Extract (purchase_price, selling_price) from a single product's text slice.
    Skips quantity-unit numbers (e.g. '30 kg') while preserving exact cost & selling rates:
      - 'aloo 20 mein kharida 30 mein bechna hai' -> (20.0, 30.0)
      - 'bhindi cost rate 35 selling rate 50'    -> (35.0, 50.0)
      - 'aloo cost rate 20, selling rate 30'     -> (20.0, 30.0)
      - 'gobi 25 par pada aur 40 bechunga'       -> (25.0, 40.0)
      - 'tamatar 38'                             -> (None, 38.0)
      - 'aloo 20 30'                             -> (20.0, 30.0)
    """
    seg = segment.lower()
    raw_nums = list(re.finditer(r"(\d+(?:\.\d{1,2})?)", seg))
    rate_matches: List[re.Match[str]] = []

    for m in raw_nums:
        after = seg[m.end():]
        # Skip numbers immediately followed by a quantity unit (e.g. '30 kg'),
        # UNLESS preceded by 'per' / '/' or currency ('₹30 kg')
        if re.match(rf"^\s*{UNIT_REGEX}\b", after, flags=re.IGNORECASE):
            before_short = seg[max(0, m.start() - 10):m.start()]
            if not re.search(r"(?:per|prati|/|@|₹|rs\.?)\s*$", before_short):
                continue
        rate_matches.append(m)

    if not rate_matches:
        return None, None

    purchase_price: Optional[float] = None
    selling_price: Optional[float] = None
    unlabeled: List[float] = []

    for idx_m, m in enumerate(rate_matches):
        val = float(m.group(1))
        if val <= 0:
            continue
        prev_end = rate_matches[idx_m - 1].end() if idx_m > 0 else 0
        next_start = rate_matches[idx_m + 1].start() if idx_m + 1 < len(rate_matches) else len(seg)

        suffix = seg[m.end():next_start]
        raw_prefix = seg[prev_end:m.start()]
        # Trim previous number's Hindi post-position verb out of raw_prefix so it cannot leak into this number
        cleaned_prefix = re.sub(
            r"^.*?\b(?:kharida|kharidi|kharide|khareeda|khareedi|bechna|bechni|bechne|bechunga|bechungi|liya|liye|aaya|pada|padi|hai|hain)\b",
            "",
            raw_prefix,
            flags=re.IGNORECASE,
        )

        # 1. Explicit prefix label cues first ("cost rate 20", "selling rate 30", "cp 20", "sp 30")
        if _EXPLICIT_COST_PREFIX_RE.search(cleaned_prefix):
            purchase_price = val
            continue
        if _EXPLICIT_SELL_PREFIX_RE.search(cleaned_prefix):
            selling_price = val
            continue

        # 2. Post-position Hindi/Hinglish suffix cues ("20 mein kharida", "30 mein bechna hai", "25 par pada")
        if _COST_SUFFIX_RE.search(suffix):
            purchase_price = val
            continue
        if _SELL_SUFFIX_RE.search(suffix):
            selling_price = val
            continue

        # 3. Generic rate prefix ("rate 45", "daam 38") -> selling price
        if _GENERIC_RATE_PREFIX_RE.search(cleaned_prefix):
            selling_price = val
            continue

        unlabeled.append(val)

    # Assign remaining unlabeled numbers cleanly
    if unlabeled:
        if purchase_price is None and selling_price is None:
            if len(unlabeled) >= 2:
                purchase_price = unlabeled[0]
                selling_price = unlabeled[1]
            else:
                selling_price = unlabeled[0]
        elif purchase_price is not None and selling_price is None:
            selling_price = unlabeled[0]
        elif selling_price is not None and purchase_price is None:
            purchase_price = unlabeled[0]

    return purchase_price, selling_price


def _resolve_item_name_from_phrase(
    db: Session,
    shop_id: str,
    vocab: List[Tuple[str, Optional[Product], List[str]]],
    raw_phrase: str,
) -> Tuple[Optional[str], Optional[Product]]:
    """Clean boundary words from raw_phrase and resolve against shop catalog, synonyms, or open-vocab title."""
    tokens = re.findall(r"[a-zA-Z]+", raw_phrase.lower())
    kept: List[str] = []
    for w in tokens:
        if w in ITEM_BOUNDARY_WORDS:
            if kept:
                break
            continue
        kept.append(w)
        if len(kept) >= 2:
            break

    if not kept:
        return None, None

    clean_phrase = " ".join(kept).strip()
    if not clean_phrase:
        return None, None

    # 1. Exact/synonym match against vocab (prefer longest matching term)
    best_match: Optional[Tuple[int, str, Optional[Product]]] = None
    for display_name, prod_obj, terms in vocab:
        for t in terms:
            if len(t) >= 2 and re.search(rf"\b{re.escape(t)}\b", clean_phrase):
                score = len(t) + (100 if prod_obj else 0)
                if best_match is None or score > best_match[0]:
                    best_match = (score, prod_obj.name if prod_obj else display_name, prod_obj)
    if best_match:
        return best_match[1], best_match[2]

    # 2. Try single-word lookup in shop products
    for w in kept:
        found_p = find_product_by_name_or_alias(db, shop_id, w)
        if found_p:
            return found_p.name, found_p

    # 3. Open-vocabulary fallback (works for ANY shop type or brand-new item name!)
    return clean_phrase.title(), None


def _extract_bulk_stock_items(db: Session, shop: Shop, normalized_text: str) -> List[VoiceItemEntity]:
    """
    Extract ALL (item, quantity, unit, purchase_price, selling_price) tuples from a multi-item
    inventory command — works identically WITH OR WITHOUT commas and in BOTH 'qty unit item' and
    'item qty unit' orders!
    Examples:
      - '30 kg aloo, 15 kg bhindi, 30 kg gobi, 10 kg dhaniya add karo'
      - '30 kg aloo 15 kg bhindi 30 kg gobi 10 kg dhaniya add karo'
      - 'aloo 30 kg bhindi 15 kg gobi 30 kg dhaniya 10 kg add karo'
      - 'mere paas aaj 30 kg aloo, 15 kg bhindi, 30 kg gobi, 10 kg dhaniya or 30 kg tamatar h'
      - '30 kg aloo 20 mein kharida 30 mein bechna hai, 15 kg bhindi 35 mein kharidi 50 mein bechni hai'
    """
    c_lower = normalized_text.lower()
    vocab = _build_product_vocab(db, shop.id)

    # Split first by explicit delimiters (commas, semicolons, Hindi danda, 'aur'/'and')
    # Then WITHIN every chunk, use finditer over ALL (qty, unit) anchors so unpunctuated speech never drops items!
    explicit_chunks = [ch.strip() for ch in re.split(r"[,;।]+|\b(?:aur|and)\b", c_lower) if ch.strip()]
    results: List[VoiceItemEntity] = []
    seen_keys: set[str] = set()

    anchor_re = re.compile(rf"(\d+(?:\.\d+)?)\s*{UNIT_REGEX}\b", re.IGNORECASE)

    for chunk in explicit_chunks:
        anchors = list(anchor_re.finditer(chunk))
        if not anchors:
            continue

        # Decide whether this chunk is item-before-qty ('aloo 30 kg bhindi 15 kg') or qty-before-item ('30 kg aloo 15 kg bhindi')
        before_first = chunk[:anchors[0].start()].strip()
        after_last = chunk[anchors[-1].end():].strip()
        before_first_name, _ = _resolve_item_name_from_phrase(db, shop.id, vocab, before_first)
        after_last_name, _ = _resolve_item_name_from_phrase(db, shop.id, vocab, after_last)

        item_precedes_qty = bool(before_first_name) and not bool(after_last_name)

        for idx_a, m in enumerate(anchors):
            qty_v = float(m.group(1))
            unit_v = ProductCreateRequest.validate_unit(m.group(2))

            prev_anchor_end = anchors[idx_a - 1].end() if idx_a > 0 else 0
            next_anchor_start = anchors[idx_a + 1].start() if idx_a + 1 < len(anchors) else len(chunk)

            if item_precedes_qty:
                name_slice = chunk[prev_anchor_end:m.start()].strip()
                # Check trailing words after qty unit up to next item's name for inline cost/selling prices
                rate_slice = chunk[prev_anchor_end:next_anchor_start]
            else:
                name_slice = chunk[m.end():next_anchor_start].strip()
                rate_slice = chunk[m.start():next_anchor_start]

            resolved_name, matched_prod = _resolve_item_name_from_phrase(db, shop.id, vocab, name_slice)
            # Fallback to opposite side if a single-item chunk used mixed order (e.g. "bhindi 15 kg")
            if not resolved_name and len(anchors) == 1:
                alt_slice = chunk[m.end():] if item_precedes_qty else chunk[:m.start()]
                resolved_name, matched_prod = _resolve_item_name_from_phrase(db, shop.id, vocab, alt_slice)
                rate_slice = chunk

            if not resolved_name:
                continue

            key = (matched_prod.id if matched_prod else resolved_name).lower()
            if key in seen_keys:
                continue
            seen_keys.add(key)

            cost_p, sell_p = _extract_dual_rates_from_segment(rate_slice)

            results.append(
                VoiceItemEntity(
                    name=resolved_name,
                    product_id=matched_prod.id if matched_prod else None,
                    quantity=qty_v,
                    unit=unit_v,
                    purchase_price=cost_p,
                    selling_price=sell_p,
                )
            )

    return results


_DEDUCTION_CUE_RE = re.compile(
    r"\b(?:"
    r"ghata\w*|ghaata\w*|gata\s*do|gatado|gatao|"
    r"kaat\w*|kat\s*do|katdo|kat\s*kar\w*|kato|katwa\w*|katna|katne|kata\s*do|katado|katao|"
    r"minus\w*|deduct\w*|reduc\w*|subtract\w*|less\b|"
    r"nikal\w*|nikaal\w*|hata\w*|maaf\w*|settle\w*|cut\s+kar\w*|cut\s+do|cutdo"
    r")\b"
    r"|\bkam\s*(?:kar\w*|kr\w*|k[ei]j?iye|hona|hoga|ho\s+gaya|chahiye|de\w*|do)\b"
    r"|\b(?:udha+r|balance|baki|baaki|hisa+b|khaat[ae]|khate|khata)\s+(?:mein\s+(?:se\s+)?)?\bkam\b"
    r"|\b(?:khaat[ae]|khate|khata|khady|account|udha+r|balance|baki|baaki|bill|hisa+b)\s+(?:mein\s+)?se\b",
    re.IGNORECASE,
)

_REPAYMENT_CUE_RE = re.compile(
    r"\b(?:"
    r"wapas\w*|waapas\w*|jama\w*|chukaye|chukta|chuka\w*|chuki|"
    r"lauta\w*|bhugtan|vasooli|wasooli|"
    r"paid|pay\s+(?:kar\w*|ki\w*|kr\w*|do)|received|returned|refund\w*|"
    r"de\s+gaya|de\s+gayi|de\s+gaye|de\s+diye|de\s+diya|de\s+di"
    r")\b",
    re.IGNORECASE,
)

_EXPLICIT_UDHAAR_ADD_RE = re.compile(
    r"\b(?:"
    r"jod\s*do|jodo|jodna|jodne|jod\s*de\w*|jod\b|"
    r"badha\w*|chada\w*|chadha\w*|daal\s+do|"
    r"aur\s+udha+r|udha+r\s+likh\w*|udha+r\s+add|add\s+udha+r|udha+r\s+jod\w*|"
    r"credit\s+sale|new\s+udha+r|extra\s+udha+r"
    r")\b",
    re.IGNORECASE,
)


def _is_deduction_or_repayment_phrase(text: str) -> bool:
    """
    Deterministic direction classifier: returns True whenever a phrase asks to
    deduct, reduce, subtract, or record a repayment against a customer's khata,
    unless an explicit udhaar-addition verb (e.g. 'jod do', 'badhao', 'udhaar add') overrides it.
    """
    t = (text or "").lower()
    if not t.strip():
        return False
    has_explicit_add = bool(_EXPLICIT_UDHAAR_ADD_RE.search(t))
    has_deduction = bool(_DEDUCTION_CUE_RE.search(t))
    has_repayment = bool(_REPAYMENT_CUE_RE.search(t))
    has_money_kam = bool(
        re.search(r"\bkam\b", t)
        and re.search(
            r"(?:\d+(?:\.\d+)?|₹|\brs\.?\b|\brupay\w*|\binr\b|\b(?:khaat[ae]|khate|khata|khady|account|udha+r|balance|baki|baaki|hisa+b)\b)",
            t,
        )
        and not re.search(r"\b(?:stock|maal|inventory|khatam|mangwana)\b", t)
        and not re.search(rf"\b\d+(?:\.\d+)?\s*{UNIT_REGEX}\b", t)
    )
    has_subject_gave = bool(re.search(r"\bne\b.{0,40}\b(?:diye|di|kar\s+diye|kar\s+diya)\b", t)) and not bool(
        re.search(r"\b(?:li|liya|liye|udha+r|khaat[ae]|jod\w*|chada\w*)\b", t)
    )
    return (has_deduction or has_repayment or has_money_kam or has_subject_gave) and not has_explicit_add


def _extract_standalone_rate_updates(
    db: Session,
    shop: Shop,
    normalized_text: str,
) -> List[VoiceItemEntity]:
    """
    Detect standalone rate-setting utterances with cost & selling prices (or rates) across 1+ items, e.g.:
      - 'aloo 20 mein kharida 30 mein bechna hai, bhindi 35 mein kharidi 50 mein bechni hai'
      - 'potato cost rate 20 selling rate 30, tomato cost 25 sell 40'
    """
    c_lower = normalized_text.lower()
    if not _DUAL_RATE_UTTERANCE_CUE_RE.search(c_lower):
        return []
    # Do not intercept customer udhaar / repayment / sales transactions
    if _is_deduction_or_repayment_phrase(c_lower) or any(
        k in c_lower
        for k in ("udhaar", "udhar", "khaate", "khaata", "khata", "wapas", "waapas", "jama", "banao", "receipt", "whatsapp")
    ):
        return []

    vocab = _build_product_vocab(db, shop.id)
    # Find ALL product occurrences across the entire text by position
    occurrences: List[Tuple[int, int, str, Optional[Product]]] = []
    seen_spans: List[Tuple[int, int]] = []

    for display_name, prod_obj, terms in vocab:
        for t in sorted(terms, key=len, reverse=True):
            if len(t) < 2 or not t.isascii():
                continue
            for m in re.finditer(rf"\b{re.escape(t)}\b", c_lower):
                span = (m.start(), m.end())
                if any(not (span[1] <= s[0] or span[0] >= s[1]) for s in seen_spans):
                    continue
                seen_spans.append(span)
                occurrences.append((span[0], span[1], prod_obj.name if prod_obj else display_name, prod_obj))

    if not occurrences:
        # Open-vocabulary fallback for items not yet in shop catalog or synonym table
        # e.g., "croissant cost rate 45 selling rate 90, brownie cost rate 35 selling rate 75"
        clauses = [ch.strip() for ch in re.split(r"[,;।]+", c_lower) if ch.strip()]
        out_open: List[VoiceItemEntity] = []
        seen_open: set[str] = set()
        for cl in clauses:
            cost_p, sell_p = _extract_dual_rates_from_segment(cl)
            if cost_p is None and sell_p is None:
                continue
            first_num = re.search(r"\d", cl)
            prefix_part = cl[:first_num.start()] if first_num else cl
            resolved_name, matched_prod = _resolve_item_name_from_phrase(db, shop.id, vocab, prefix_part)
            if not resolved_name:
                continue
            key = (matched_prod.id if matched_prod else resolved_name).lower()
            if key in seen_open:
                continue
            seen_open.add(key)
            out_open.append(
                VoiceItemEntity(
                    name=resolved_name,
                    product_id=matched_prod.id if matched_prod else None,
                    quantity=None,
                    unit=matched_prod.unit if matched_prod else None,
                    purchase_price=cost_p,
                    selling_price=sell_p,
                )
            )
        return out_open

    occurrences.sort(key=lambda x: x[0])
    out: List[VoiceItemEntity] = []
    seen_keys: set[str] = set()

    for idx_o, (start_pos, end_pos, disp_name, prod_obj) in enumerate(occurrences):
        next_start = occurrences[idx_o + 1][0] if idx_o + 1 < len(occurrences) else len(c_lower)
        seg = c_lower[start_pos:next_start]
        cost_p, sell_p = _extract_dual_rates_from_segment(seg)
        if cost_p is None and sell_p is None:
            continue
        key = (prod_obj.id if prod_obj else disp_name).lower()
        if key in seen_keys:
            continue
        seen_keys.add(key)
        out.append(
            VoiceItemEntity(
                name=disp_name,
                product_id=prod_obj.id if prod_obj else None,
                quantity=None,
                unit=prod_obj.unit if prod_obj else None,
                purchase_price=cost_p,
                selling_price=sell_p,
            )
        )

    return out


def _is_bulk_stock_utterance(normalized_text: str, bulk_items: List[VoiceItemEntity]) -> bool:
    """Detect whether an utterance is adding stock items (multi-item or inventory possession)."""
    if not bulk_items:
        return False
    c_lower = normalized_text.lower()

    has_customer_ledger_markers = _is_deduction_or_repayment_phrase(c_lower) or any(
        k in c_lower
        for k in (
            "udhaar", "udhar", "khaate", "khaata", "khata", "wapas", "waapas", "jama",
            "bikri", "cash sale", "upi sale", "banao", "customer", "grahak",
        )
    )
    if has_customer_ledger_markers:
        return False

    has_inventory_markers = any(
        k in c_lower
        for k in (
            "mere paas", "mere pas", "dukaan mein", "dukan mein", "stock", "inventory",
            "maal", "aaya", "aaye", "restock", "i have", "we have", "add stock", "in stock", "add karo", "add",
        )
    )

    if len(bulk_items) >= 2:
        # 2+ quantified items without customer/rupaye sale verbs -> bulk stock!
        if has_inventory_markers or not re.search(r"\b(?:ne|ko)\b.*\b(?:li|liya|liye|diya|diye|rupaye)\b", c_lower):
            return True

    if len(bulk_items) == 1 and has_inventory_markers and (
        any(k in c_lower for k in ("mere paas", "i have", "we have", "dukaan mein", "dukan mein"))
        or bulk_items[0].purchase_price is not None
        or bulk_items[0].selling_price is not None
    ):
        return True

    return False


def _parse_clause_heuristic(
    db: Session,
    shop: Shop,
    clause: str,
    last_customer: Optional[Tuple[str, Optional[str]]] = None,
    detected_language: str = "hinglish",
) -> ParsedVoiceAction:
    c_lower = clause.lower()
    action_id = str(uuid.uuid4())[:8]

    customer_name, customer_id, candidates = _match_customers_in_clause(db, shop.id, clause, last_customer=last_customer)
    amount = _extract_amount(clause)
    items = _extract_items_and_products(db, shop.id, clause)

    # 0A. Voice Command: Undo / Cancel Last Transaction
    if any(k in c_lower for k in ("undo", "pichli entry", "pichla transaction", "last entry cancel", "last transaction cancel", "galti ho gayi wapas")):
        return ParsedVoiceAction(
            action_id=action_id,
            intent="undo_last_transaction",
            requires_confirmation=False,
            needs_clarification=False,
            summary_text="Undo Last Transaction (Pichli Entry Reverse Karein)",
        )

    # 0B. Voice Command: Open Live Excel File
    if any(k in c_lower for k in ("excel kholo", "excel file kholo", "open excel", "excel dikhao", "excel sheet kholo", "ms excel")):
        return ParsedVoiceAction(
            action_id=action_id,
            intent="open_excel_file",
            target_page="/excel",
            requires_confirmation=False,
            needs_clarification=False,
            summary_text="Open Live Excel Workbook (Microsoft Excel & Excel Studio)",
        )

    # 0C. Voice Command: Switch Store Mode (restricted to demo shops during execution)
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

    # 0D. Voice Command: Page Navigation
    if any(k in c_lower for k in ("page kholo", "tab kholo", "section kholo", "ledger kholo", "inventory kholo", "customers kholo", "settings kholo")):
        target_p = "/"
        label_p = "Voice Copilot"
        if "customer" in c_lower or "grahak" in c_lower:
            target_p, label_p = "/customers", "Customers Khata"
        elif "inventory" in c_lower or "stock" in c_lower:
            target_p, label_p = "/inventory", "Inventory & Stock"
        elif "ledger" in c_lower or "udhaar" in c_lower or "khaata" in c_lower:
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
            query_answer=f"{label_p} page khol diya gaya hai." if detected_language != "english" else f"Opened {label_p} page.",
        )

    # 0E. Voice Command: Low-Stock Inquiry
    if any(k in c_lower for k in ("kaunsa maal kam", "kaunsa stock kam", "low stock items", "low stock batao", "restock list", "kya kya kam hai", "kya khatam", "what is low", "which items are low")):
        summary = get_daily_summary(db, shop.id)
        low_items = summary["low_stock_items"]
        if not low_items:
            ans = (
                "All products currently have sufficient stock. No low-stock alerts."
                if detected_language == "english"
                else "अभी दुकान में सभी प्रोडक्ट्स का स्टॉक पर्याप्त है। कोई भी आइटम लो स्टॉक में नहीं है।"
                if detected_language == "hindi"
                else "Abhi dukan mein sabhi products ka stock paryapt hai. Koi bhi item low stock mein nahi hai."
            )
        else:
            names_str = ", ".join(f"{p.name} ({format_exact_number(p.current_stock)} {p.unit})" for p in low_items)
            ans = (
                f"{len(low_items)} item(s) are low on stock: {names_str}."
                if detected_language == "english"
                else f"अभी {len(low_items)} आइटम लो स्टॉक में हैं: {names_str}।"
                if detected_language == "hindi"
                else f"Abhi {len(low_items)} items low stock mein hain: {names_str}."
            )
        return ParsedVoiceAction(
            action_id=action_id,
            intent="query_low_stock",
            requires_confirmation=False,
            needs_clarification=False,
            summary_text="Low-Stock Items & Restock Check",
            query_answer=ans,
        )

    # 0F. Customer Creation ("Ramesh ka khata banao" / "Create Vikram's account" / "New customer Ramesh")
    is_create_customer = any(
        k in c_lower
        for k in (
            "khaata banao", "khaata bana", "khaata kholo", "account banao", "create account",
            "new customer", "add customer", "naya customer", "naya grahak", "create customer",
        )
    ) or bool(
        re.search(r"\b(?:create|open|make|new|add)\b.{0,25}\b(?:account|khaata|khata|customer|grahak)\b", c_lower)
    )
    if is_create_customer and amount is None:
        extracted_phone = normalize_indian_mobile(extract_phone_digits(clause))
        clean_phone = extracted_phone if len(extracted_phone) == 10 else None
        return ParsedVoiceAction(
            action_id=action_id,
            intent="create_customer",
            customer_name=customer_name,
            customer_id=customer_id,
            customer_phone=clean_phone,
            requires_confirmation=False,
            needs_clarification=not bool(customer_name),
            clarification_question=(
                "What is the customer's name?"
                if detected_language == "english"
                else "ग्राहक का नाम क्या है?"
                if detected_language == "hindi"
                else "Customer ka naam kya hai?"
            ) if not customer_name else None,
            summary_text=f"Create Customer Khata: {customer_name or '?'}",
        )

    # 1. Daily Hisaab / Sales Inquiry
    if any(k in c_lower for k in ("kitni sale", "kitna sale", "total sale", "aaj ki sale", "aaj ki bikri", "today sale", "sales today", "today's sales", "aaj ka hisaab", "daily hisaab")):
        summary = get_daily_summary(db, shop.id)
        m = summary["metrics"]
        ts = format_exact_number(m["total_sales"])
        cs = format_exact_number(m["cash_sales"])
        cr = format_exact_number(m["credit_sales"])
        pc = format_exact_number(m["payments_collected"])
        ex = format_exact_number(m["expenses"])
        ans = (
            f"Today's total sales are ₹{ts} (Cash: ₹{cs}, Udhaar: ₹{cr}). Payments collected: ₹{pc}, Expenses: ₹{ex}."
            if detected_language == "english"
            else f"आज की कुल बिक्री ₹{ts} है (कैश: ₹{cs}, उधार: ₹{cr})। उधार वसूली: ₹{pc}, खर्चा: ₹{ex}।"
            if detected_language == "hindi"
            else f"Aaj ki kul bikri ₹{ts} hai (Cash: ₹{cs}, Udhaar: ₹{cr}). Udhaar wasooli: ₹{pc}, Kharcha: ₹{ex}."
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
    if any(k in c_lower for k in ("total udhaar kitna", "udhaar kitna", "udhar kitna", "baki kitna", "balance kitna", "khaata kitna", "kitna baki", "how much balance", "pending balance", "check balance")):
        if customer_id:
            cust = db.query(Customer).filter(Customer.id == customer_id).first()
            bal = paise_to_rupees(cust.current_balance_paise) if cust else 0.0
            bal_s = format_exact_number(bal)
            ans = (
                f"{customer_name}'s total pending udhaar balance is ₹{bal_s}."
                if detected_language == "english"
                else f"{customer_name} का कुल बाकी उधार ₹{bal_s} है।"
                if detected_language == "hindi"
                else f"{customer_name} ka kul baki udhaar ₹{bal_s} hai."
            )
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
            u_s = format_exact_number(total_u)
            ans = (
                f"Total shop outstanding udhaar is ₹{u_s}."
                if detected_language == "english"
                else f"दुकान का कुल बाकी उधार ₹{u_s} है।"
                if detected_language == "hindi"
                else f"Dukaan ka kul baki udhaar ₹{u_s} hai."
            )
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
    if any(k in c_lower for k in ("expenses dikhao", "kharcha dikhao", "kharch dikhao", "kal ke expense", "aaj ka kharcha kitna", "today's expenses")):
        is_yesterday = "kal" in c_lower or "yesterday" in c_lower
        target_d = date.today() - timedelta(days=1) if is_yesterday else date.today()
        summary = get_daily_summary(db, shop.id, start_date=target_d, end_date=target_d)
        exp_amt = summary["metrics"]["expenses"]
        exp_s = format_exact_number(exp_amt)
        label = "Kal" if is_yesterday else "Aaj"
        return ParsedVoiceAction(
            action_id=action_id,
            intent="query_expenses",
            amount=exp_amt,
            requires_confirmation=False,
            needs_clarification=False,
            summary_text=f"{label} ke expenses (Expense Inquiry)",
            query_answer=f"{label} ka kul dukan kharcha ₹{exp_s} hai.",
        )

    # 4. WhatsApp PDF Receipt Document & Payment Reminder Generator
    if any(k in c_lower for k in ("reminder", "yaad dilane", "message draft", "whatsapp", "takaaza", "receipt", "parchi", "rasiid", "rasid", "bill bhejo")):
        bal_val = 0.0
        if customer_id:
            cust = db.query(Customer).filter(Customer.id == customer_id).first()
            if cust:
                bal_val = paise_to_rupees(cust.current_balance_paise)
        c_label = customer_name or "Grahak"
        amt_str = f"₹{format_exact_number(bal_val)}" if bal_val > 0 else (f"₹{format_exact_number(amount)}" if amount else "baki rashi")
        draft = (
            f"Namaste {c_label} ji, {shop.name} se aapki official Digital Khata Receipt & Reminder bhej rahe hain. "
            f"Aapke khaate mein {amt_str} udhaar baki hai. Kripya suvidhanusar Cash ya UPI se bhugtan karein. Dhanyawad!"
        )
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
    unit_match = re.search(rf"(\d+(?:\.\d+)?)\s*{UNIT_REGEX}\b", c_lower)
    has_repay_or_deduct_words = _is_deduction_or_repayment_phrase(c_lower)
    has_stock_keyword = any(
        k in c_lower
        for k in ("stock", "maal", "khatam", "kam hai", "bacha hai", "restock", "aaya hai", "aaya", "badhao", "mere paas")
    )
    has_customer_purchase_verb = bool(
        re.search(r"\b(?:li|liya|liye|le\s+gaya|le\s+gayi|udhaar|udhar|khaate|khaata|jod\w*|likh|bought|took)\b", c_lower)
    )
    if (has_stock_keyword and not has_customer_purchase_verb and not has_repay_or_deduct_words) or (
        unit_match and not customer_name and "rupaye" not in c_lower and "rs" not in c_lower and not has_customer_purchase_verb and not has_repay_or_deduct_words
    ):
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
            is_restock = any(w in c_lower for w in ("aaya", "aaye", "add", "badhao", "jodo", "restock", "aur", "mere paas"))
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
                summary_text=f"{'Restock' if op == 'add' else 'Stock Set'}: {p_name or 'Product'} ({'+' if op == 'add' else ''}{format_exact_number(qty_v)} {unit_v})",
            )

    # 6. Repayment / Deduction Intent
    # Deductions/reductions ("ghata do", "ghatao", "kaat do", "kam karo", "minus", "deduct", "wapas", "jama")
    # ALWAYS map strictly to `repayment`, even when paired with "khaate mein se" / "khaate se".
    # Only explicit udhaar-addition verbs ("jod do", "badhao", "chada do", "udhaar add") override to `credit_sale`.
    has_explicit_udhaar_add = bool(_EXPLICIT_UDHAAR_ADD_RE.search(c_lower))
    is_repayment = _is_deduction_or_repayment_phrase(c_lower)

    if is_repayment:
        errors: List[str] = []
        clarify_q: Optional[str] = None
        if not customer_name:
            errors.append("Customer name is missing for repayment.")
            clarify_q = (
                "Which customer's repayment or deduction should I record?"
                if detected_language == "english"
                else "किस ग्राहक का उधार कम करना या वापसी लिखनी है?"
                if detected_language == "hindi"
                else "Kis customer ka udhaar wapas ya kam karna hai?"
            )
        elif not customer_id:
            if candidates:
                errors.append(f"Multiple customers match '{customer_name}'. Please select the exact customer.")
                clarify_q = f"'{customer_name}' naam ke {len(candidates)} customers hain. Sahi customer chunein."
            else:
                errors.append(f"Existing customer matching '{customer_name}' not found.")
                clarify_q = (
                    f"No existing customer named '{customer_name}' found in your shop. Please pick the exact customer."
                    if detected_language == "english"
                    else f"'{customer_name}' नाम का कोई ग्राहक खाते में नहीं मिला। कृपया सही ग्राहक चुनें।"
                    if detected_language == "hindi"
                    else f"'{customer_name}' naam ka koi existing customer khata mein nahi mila. Kripya sahi customer chunein."
                )
        if amount is None or amount <= 0:
            errors.append("Repayment amount is missing.")
            clarify_q = clarify_q or f"{customer_name or 'Customer'} ne kitne rupaye wapas diye ya kam karne hain?"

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
            summary_text=f"Udhaar Repayment / Deduction: {customer_name or '?'} -₹{format_exact_number(amount)}" if amount else f"Udhaar Repayment from {customer_name or '?'}",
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
            summary_text=f"Shop Expense: ₹{format_exact_number(amount)}" if amount else "Shop Expense",
        )

    # 8. Cash Sale Intent
    if any(k in c_lower for k in ("nagad", "cash sale", "cash bikri", "upi sale")) and not has_explicit_udhaar_add:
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
            summary_text=f"Cash Sale: ₹{format_exact_number(amount)}" if amount else "Cash Sale",
        )

    # 9. Default Financial Intent: Itemized Credit Sale (Udhaar)
    # Includes natural phrasing like "Rahul ne chini li" or "Ramesh ke khaate mein 145 rupaye jod do"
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
        clarify_q = (
            "Which customer should this udhaar entry be recorded for?"
            if detected_language == "english"
            else "यह उधार किस ग्राहक के खाते में लिखना है?"
            if detected_language == "hindi"
            else "Yeh udhaar kis customer ke khaate mein likhna hai?"
        )
    elif len(candidates) > 1:
        errors.append(f"Ambiguous customer '{customer_name}'. Please choose the exact customer.")
        clarify_q = f"'{customer_name}' naam ke ek se zyada customers hain. Kripya sahi customer chunein."

    item_names = ", ".join(i.name for i in items) if items else ""
    if amount is None or amount <= 0:
        errors.append("Transaction amount is missing.")
        if item_names:
            clarify_q = clarify_q or (
                f"How much should be added to {customer_name or 'the customer'}'s khata for {item_names}?"
                if detected_language == "english"
                else f"{customer_name or 'ग्राहक'} ने कितने रुपये की {item_names} ली? कृपया सही राशि बताएं।"
                if detected_language == "hindi"
                else f"{customer_name or 'Customer'} ne kitne rupaye ki {item_names} li? Kripya exact amount batayein."
            )
        else:
            clarify_q = clarify_q or (
                f"How much should be added to {customer_name or 'the customer'}'s khata?"
                if detected_language == "english"
                else f"{customer_name or 'ग्राहक'} के खाते में कितने रुपये लिखने हैं?"
                if detected_language == "hindi"
                else f"{customer_name or 'Customer'} ke khaate mein kitne rupaye likhne hain?"
            )

    display_items = item_names or "samaan"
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
            f"Udhaar (Credit Sale): ₹{format_exact_number(amount)} to {customer_name or '?'} ({display_items})"
            if amount
            else f"Udhaar (Credit Sale) for {customer_name or '?'}"
        ),
    )


def _format_dual_rate_label(
    purchase_price: Optional[float],
    selling_price: Optional[float],
    unit: str = "kg",
) -> str:
    parts: List[str] = []
    if purchase_price is not None and purchase_price > 0:
        parts.append(f"Buy: ₹{format_exact_number(purchase_price)}/{unit}")
    if selling_price is not None and selling_price > 0:
        parts.append(f"Sell: ₹{format_exact_number(selling_price)}/{unit}")
    return " • ".join(parts)


def _ground_llm_actions(
    db: Session,
    shop: Shop,
    raw_items: List[Dict[str, Any]],
    detected_language: str,
    normalized_transcript: str = "",
) -> List[ParsedVoiceAction]:
    """Deterministically validate & ground structured LLM actions against the shop DB and exact rules."""
    grounded: List[ParsedVoiceAction] = []
    allowed_intents = {
        "credit_sale", "cash_sale", "repayment", "low_stock_alert", "stock_update",
        "bulk_stock_add", "update_stock_rates", "create_customer", "expense",
        "query_sales", "query_customer_udhaar", "query_expenses", "query_low_stock",
        "draft_payment_reminder", "send_whatsapp_receipt", "open_excel_file",
        "undo_last_transaction", "navigate_page",
    }
    clauses = split_into_action_clauses(normalized_transcript) if normalized_transcript else []

    for idx_e, entry in enumerate(raw_items):
        intent = str(entry.get("intent", "")).strip()
        if intent not in allowed_intents:
            continue

        raw_cname = str(entry.get("customer_name") or "").strip() or None
        raw_cid = str(entry.get("customer_id") or "").strip() or None
        c_name, c_id, candidates = (None, None, [])
        if raw_cid:
            c_obj = db.query(Customer).filter(Customer.id == raw_cid, Customer.shop_id == shop.id).first()
            if c_obj:
                c_name, c_id = c_obj.name, c_obj.id
        if not c_id and raw_cname:
            c_name, c_id, candidates = _match_customers_in_clause(db, shop.id, raw_cname)
            if not c_name and raw_cname.lower() not in STOPWORDS_NOT_CUSTOMERS:
                c_name = raw_cname.title()

        # Select matching transcript slice to deterministically enforce deduction vs udhaar-add direction
        ctx_slice = ""
        if len(clauses) == len(raw_items) and idx_e < len(clauses):
            ctx_slice = clauses[idx_e]
        elif c_name and clauses:
            c_tok = c_name.split()[0].lower()
            ctx_slice = next((cl for cl in clauses if c_tok in cl.lower()), "")
        if not ctx_slice and len(raw_items) == 1:
            ctx_slice = normalized_transcript

        ctx_is_deduction = _is_deduction_or_repayment_phrase(ctx_slice) if ctx_slice else False
        if intent == "credit_sale" and ctx_is_deduction:
            intent = "repayment"

        raw_amt = entry.get("amount")
        amt: Optional[float] = None
        if raw_amt is not None:
            try:
                val = float(raw_amt)
                if val < 0 and (intent == "repayment" or ctx_is_deduction):
                    val = abs(val)
                if val > 0:
                    amt = round(val, 2)
            except Exception:
                pass

        p_mode = str(entry.get("payment_mode") or "").lower()
        if p_mode not in ("cash", "upi", "khata"):
            p_mode = "khata" if intent == "credit_sale" else "cash"
        if intent == "repayment" and p_mode == "khata":
            p_mode = "upi" if any(u in ctx_slice.lower() for u in ("upi", "online", "gpay", "phonepe", "paytm")) else "cash"

        items_list: List[VoiceItemEntity] = []
        for it in (entry.get("items") or []):
            if not isinstance(it, dict) or not it.get("name"):
                continue
            it_name = str(it["name"]).strip()
            prod = find_product_by_name_or_alias(db, shop.id, it_name)
            q_val = None
            if it.get("quantity") is not None:
                try:
                    q_val = float(it["quantity"])
                except Exception:
                    q_val = None
            u_val = ProductCreateRequest.validate_unit(str(it["unit"])) if it.get("unit") else (prod.unit if prod else None)
            pp_val = float(it["purchase_price"]) if it.get("purchase_price") else None
            sp_val = float(it["selling_price"]) if it.get("selling_price") else None
            items_list.append(
                VoiceItemEntity(
                    name=prod.name if prod else it_name.title(),
                    product_id=prod.id if prod else None,
                    quantity=q_val,
                    unit=u_val,
                    purchase_price=pp_val,
                    selling_price=sp_val,
                )
            )

        errors: List[str] = []
        clarify_q: Optional[str] = None
        if intent in ("credit_sale", "repayment"):
            if not c_name and not c_id:
                errors.append("Customer name is required.")
                clarify_q = "Customer ka naam batayein."
            elif intent == "repayment" and not c_id:
                errors.append("Existing customer not found for repayment.")
                clarify_q = f"'{c_name}' naam ka koi existing customer nahi mila. Kripya sahi customer chunein."
            if amt is None or amt <= 0:
                errors.append("Amount is required.")
                clarify_q = clarify_q or f"{c_name or 'Customer'} ke liye exact amount batayein."

        raw_phone = extract_phone_digits(str(entry.get("customer_phone") or ""))
        clean_phone = normalize_indian_mobile(raw_phone) if is_valid_indian_mobile(raw_phone) else None

        default_summary = (
            f"Udhaar Repayment / Deduction: {c_name or '?'} -₹{format_exact_number(amt)}"
            if intent == "repayment" and amt
            else f"{intent.replace('_', ' ').title()}: {c_name or ''}"
        )
        raw_summary = str(entry.get("summary_text") or "").strip()
        if intent == "repayment" and (not raw_summary or "credit" in raw_summary.lower() or "udhaar added" in raw_summary.lower()):
            summary_txt = default_summary
        else:
            summary_txt = raw_summary or default_summary

        grounded.append(
            ParsedVoiceAction(
                action_id=str(uuid.uuid4())[:8],
                intent=intent,  # type: ignore[arg-type]
                customer_name=c_name,
                customer_id=c_id,
                customer_phone=clean_phone,
                customer_candidates=candidates,
                amount=amt,
                payment_mode=p_mode,  # type: ignore[arg-type]
                product_name=str(entry.get("product_name") or "").strip() or (items_list[0].name if items_list else None),
                product_id=items_list[0].product_id if items_list else None,
                quantity=items_list[0].quantity if items_list else None,
                unit=items_list[0].unit if items_list else None,
                items=items_list,
                requires_confirmation=intent in ("credit_sale", "repayment", "cash_sale", "expense", "stock_update", "bulk_stock_add"),
                needs_clarification=len(errors) > 0,
                clarification_question=clarify_q,
                validation_errors=errors,
                summary_text=summary_txt,
            )
        )

    return grounded


def _try_llm_semantic_parse(
    db: Session,
    shop: Shop,
    raw_transcript: str,
    normalized: str,
    detected_language: str,
) -> Optional[Tuple[List[ParsedVoiceAction], str]]:
    """
    Semantic LLM parser using configured Gemini / OpenAI API (when AI_PROVIDER != 'heuristic'
    and API keys exist outside tests). Always falls back cleanly on timeout, error, or malformed JSON.
    """
    if settings.ENVIRONMENT == "test" or settings.AI_PROVIDER == "heuristic":
        return None

    use_gemini = bool(settings.GEMINI_API_KEY.strip()) and settings.AI_PROVIDER in ("auto", "gemini")
    use_openai = bool(settings.OPENAI_API_KEY.strip()) and settings.AI_PROVIDER in ("auto", "openai")
    if not use_gemini and not use_openai:
        return None

    customers = db.query(Customer).filter(Customer.shop_id == shop.id, Customer.is_active == True).limit(80).all()
    products = db.query(Product).filter(Product.shop_id == shop.id, Product.is_active == True).limit(100).all()

    cust_ctx = [
        {
            "id": c.id,
            "name": c.name,
            "balance": paise_to_rupees(c.current_balance_paise),
            "has_phone": bool(c.phone),
        }
        for c in customers
    ]
    prod_ctx = [
        {"id": p.id, "name": p.name, "unit": p.unit, "selling_price": paise_to_rupees(p.selling_price_paise)}
        for p in products
    ]

    system_prompt = (
        "You are DukaanSathi AI semantic parser for an Indian merchant voice copilot. "
        "Extract structured business actions as JSON: {\"actions\": [...]}. Rules:\n"
        "1. Deduct/reduce/repayment ('ghata do', 'ghatao', 'ghatana', 'kaat do', 'kam karo', 'kam kardo', 'minus', 'deduct', 'reduce', 'subtract', 'wapas', 'de diye', 'jama', 'maaf', 'khaate mein se') => intent='repayment' with positive amount, NEVER credit_sale.\n"
        "2. Add udhaar ('jod do', 'badhao', 'udhaar likh do', 'udhaar add', '<Name> ne <item> li') => intent='credit_sale'.\n"
        "3. Preserve EXACT numbers (250, 145, 230, 120, 200, decimals) — NEVER round.\n"
        "4. Match STT-misheard customer names (e.g. 'Panch' when 'Ansh' exists) to exact customer_id from shop_customers. Never pick Hindi filler words ('mujhe', 'ne', 'ke', 'ka', 'ko') as names.\n"
        "5. Intents allowed: credit_sale, repayment, cash_sale, expense, create_customer, bulk_stock_add, update_stock_rates, stock_update, low_stock_alert, query_sales, query_customer_udhaar, query_low_stock, send_whatsapp_receipt, open_excel_file, undo_last_transaction.\n"
        "Return strict JSON matching {\"actions\": [{\"intent\": str, \"customer_id\": str|null, \"customer_name\": str|null, \"amount\": number|null, \"payment_mode\": \"cash\"|\"upi\"|\"khata\", \"items\": [{\"name\": str, \"quantity\": number|null, \"unit\": str|null, \"purchase_price\": number|null, \"selling_price\": number|null}]}]}."
    )
    user_payload = json.dumps(
        {
            "shop": {"name": shop.name, "category": shop.category},
            "shop_customers": cust_ctx,
            "shop_products": prod_ctx,
            "raw_transcript": raw_transcript,
            "normalized_transcript": normalized,
        },
        ensure_ascii=False,
    )

    parsed_json: Optional[Dict[str, Any]] = None
    provider_tag = ""

    if use_gemini:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL or 'gemini-2.5-flash'}:generateContent"
            resp = httpx.post(
                url,
                params={"key": settings.GEMINI_API_KEY.strip()},
                json={
                    "contents": [{"role": "user", "parts": [{"text": f"{system_prompt}\n\nInput:\n{user_payload}"}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0},
                },
                timeout=4.5,
            )
            if resp.status_code == 200:
                text_out = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                parsed_json = json.loads(text_out)
                provider_tag = f"gemini-semantic ({settings.GEMINI_MODEL})"
        except Exception:
            parsed_json = None

    if parsed_json is None and use_openai:
        try:
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY.strip()}"},
                json={
                    "model": settings.OPENAI_MODEL or "gpt-4o-mini",
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_payload},
                    ],
                },
                timeout=4.5,
            )
            if resp.status_code == 200:
                text_out = resp.json()["choices"][0]["message"]["content"]
                parsed_json = json.loads(text_out)
                provider_tag = f"openai-semantic ({settings.OPENAI_MODEL})"
        except Exception:
            parsed_json = None

    if parsed_json and isinstance(parsed_json.get("actions"), list):
        grounded = _ground_llm_actions(
            db,
            shop,
            parsed_json["actions"],
            detected_language,
            normalized_transcript=normalized,
        )
        if grounded:
            return grounded, provider_tag

    return None


def parse_voice_command(
    db: Session,
    shop: Shop,
    user_id: str,
    raw_transcript: str,
) -> VoiceParseResponse:
    lang = detect_language(raw_transcript)
    normalized = normalize_transcript(raw_transcript)

    provider_used = "dukaansathi-nlp-engine"
    actions: List[ParsedVoiceAction] = []

    # Check for multi-item bulk stock entry BEFORE clause splitting
    bulk_items = _extract_bulk_stock_items(db, shop, normalized)
    if _is_bulk_stock_utterance(normalized, bulk_items):
        summary_chunks: List[str] = []
        for it in bulk_items:
            u = it.unit or "kg"
            rate_str = _format_dual_rate_label(it.purchase_price, it.selling_price, u)
            if rate_str:
                summary_chunks.append(f"{it.name} ({format_exact_number(it.quantity)} {u}, {rate_str})")
            else:
                summary_chunks.append(f"{it.name} ({format_exact_number(it.quantity)} {u})")
        items_summary = ", ".join(summary_chunks)
        actions.append(
            ParsedVoiceAction(
                action_id=str(uuid.uuid4())[:8],
                intent="bulk_stock_add",
                items=bulk_items,
                stock_operation="add",
                requires_confirmation=True,
                needs_clarification=False,
                summary_text=f"Bulk Stock Add ({len(bulk_items)} items): {items_summary}",
            )
        )
    else:
        # Check for standalone multi-item dual-rate updates (e.g. "aloo 20 mein kharida 30 mein bechna hai, bhindi 35 mein kharidi 50 mein bechni hai")
        standalone_rates = _extract_standalone_rate_updates(db, shop, normalized)
        if standalone_rates:
            rate_parts = [
                f"{it.name} ({_format_dual_rate_label(it.purchase_price, it.selling_price, it.unit or 'kg')})"
                for it in standalone_rates
            ]
            actions.append(
                ParsedVoiceAction(
                    action_id=str(uuid.uuid4())[:8],
                    intent="update_stock_rates",
                    items=standalone_rates,
                    requires_confirmation=False,
                    needs_clarification=False,
                    summary_text=f"Update Stock Rates ({len(standalone_rates)} item{'s' if len(standalone_rates) != 1 else ''}): {', '.join(rate_parts)}",
                )
            )
        else:
            llm_res = _try_llm_semantic_parse(db, shop, raw_transcript, normalized, lang)
            if llm_res is not None:
                actions, provider_used = llm_res
            else:
                clauses = split_into_action_clauses(normalized)
                last_customer: Optional[Tuple[str, Optional[str]]] = None
                for clause in clauses:
                    action = _parse_clause_heuristic(
                        db,
                        shop,
                        clause,
                        last_customer=last_customer,
                        detected_language=lang,
                    )
                    if action.customer_name:
                        last_customer = (
                            action.customer_name,
                            "__JUST_CREATED__" if action.intent == "create_customer" and not action.customer_id else action.customer_id,
                        )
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
            if act.intent == "repayment" and (not act.payment_mode or act.payment_mode == "khata"):
                act.payment_mode = "cash"
            elif act.intent == "credit_sale":
                act.payment_mode = "khata"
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

        elif act.intent == "bulk_stock_add":
            if not act.items:
                errors.append("At least one stock item with quantity is required.")

        elif act.intent == "update_stock_rates":
            if not act.items:
                errors.append("At least one item with purchase or selling price is required.")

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

    lang = req.detected_language or (existing_log.detected_language if existing_log else "hinglish")
    results: List[ExecutedActionResult] = []
    whatsapp_receipts: List[WhatsAppReceiptOutcome] = []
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

        if act.intent == "create_customer":
            if not act.customer_name or not act.customer_name.strip():
                raise HTTPException(status_code=400, detail="Customer name is required.")
            was_created = False
            if not customer:
                customer = Customer(
                    shop_id=shop.id,
                    name=act.customer_name.strip().title(),
                    phone=act.customer_phone,
                    current_balance_paise=0,
                    total_credit_paise=0,
                    total_repaid_paise=0,
                )
                db.add(customer)
                db.flush()
                was_created = True
            elif act.customer_phone and not customer.phone:
                customer.phone = act.customer_phone
                db.flush()

            executed_count += 1
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title=f"Customer Ready: {customer.name}",
                    detail=f"{'Created new khata' if was_created else 'Found existing khata'} for {customer.name}.",
                    reference_id=customer.id,
                    client_action={
                        "type": "customer_created",
                        "customer_id": customer.id,
                        "customer_name": customer.name,
                        "has_phone": bool(customer.phone),
                        "was_created": was_created,
                    },
                )
            )

        elif act.intent in ("credit_sale", "repayment"):
            was_created = False
            if act.intent == "credit_sale" and not customer and act.customer_name and act.customer_name.strip():
                clean_cname = act.customer_name.strip()
                if clean_cname.lower() not in STOPWORDS_NOT_CUSTOMERS:
                    customer = Customer(
                        shop_id=shop.id,
                        name=clean_cname.title(),
                        phone=act.customer_phone,
                        current_balance_paise=0,
                        total_credit_paise=0,
                        total_repaid_paise=0,
                    )
                    db.add(customer)
                    db.flush()
                    was_created = True
            if not customer:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=(
                        f"Customer '{act.customer_name or 'Unknown'}' not found in your shop records. Please pick an existing customer or say '{act.customer_name or 'Customer'} ka khata banao' first."
                        if act.intent == "repayment"
                        else f"Customer '{act.customer_name or 'Unknown'}' not found in shop records."
                    ),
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

            resolved_pmode = (
                "khata"
                if act.intent == "credit_sale"
                else ("cash" if act.payment_mode == "khata" else act.payment_mode)
            )
            tx = create_transaction(
                db=db,
                shop=shop,
                user_id=user_id,
                req=TransactionCreateRequest(
                    transaction_type=act.intent,  # type: ignore[arg-type]
                    customer_id=customer.id,
                    amount=act.amount,
                    payment_mode=resolved_pmode,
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
            amt_s = format_exact_number(act.amount)
            bal_s = format_exact_number(new_bal)

            # Automatic WhatsApp receipt workflow (or non-blocking missing_phone alert) on every khata update!
            wa_outcome = trigger_khata_whatsapp_receipt(
                db=db,
                shop=shop,
                customer=customer,
                entry_type=act.intent,
                amount=act.amount,
                description=item_desc or desc,
                receipt_id=tx.id,
                language=lang,
                open_desktop_whatsapp=True,
                commit=False,
            )
            whatsapp_receipts.append(wa_outcome)

            client_act: Dict[str, Any] = {
                "type": "khata_updated",
                "customer_id": customer.id,
                "customer_name": customer.name,
                "customer_phone": customer.phone or "",
                "has_phone": bool(customer.phone),
                "phone_status": "saved" if customer.phone else "missing",
                "was_created": was_created,
                "transaction_id": tx.id,
                "amount": act.amount,
                "balance_after": new_bal,
                "items_summary": item_desc,
                "description": item_desc,
                "whatsapp_status": wa_outcome.status,
                "pdf_generated": wa_outcome.pdf_generated,
                "delivery_status": wa_outcome.delivery_status,
                "entry_type": act.intent,
            }

            if act.intent == "credit_sale":
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="executed",
                        title=f"Udhaar Added: {customer.name} (+₹{amt_s})",
                        detail=f"Recorded ₹{amt_s} credit sale{f' ({item_desc})' if item_desc else ''}. New balance: ₹{bal_s}.",
                        reference_id=tx.id,
                        client_action=client_act,
                        whatsapp_receipt=wa_outcome,
                    )
                )
            else:
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="executed",
                        title=f"Repayment Received: {customer.name} (-₹{amt_s})",
                        detail=f"Deducted ₹{amt_s} ({act.payment_mode.upper()}) from {customer.name}'s udhaar. Remaining balance: ₹{bal_s}.",
                        reference_id=tx.id,
                        client_action=client_act,
                        whatsapp_receipt=wa_outcome,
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
            amt_s = format_exact_number(act.amount)
            item_desc = ", ".join(it.name for it in act.items) if act.items else ""
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title=f"Cash Sale Recorded: ₹{amt_s}",
                    detail=f"Cash sale of ₹{amt_s} added to daily sales.",
                    reference_id=tx.id,
                    client_action={
                        "type": "cash_sale_recorded",
                        "customer_name": customer.name if customer else "Walk-in Customer",
                        "customer_id": customer.id if customer else None,
                        "customer_phone": customer.phone if customer else "",
                        "has_phone": bool(customer and customer.phone),
                        "phone_status": "saved" if (customer and customer.phone) else "na",
                        "amount": act.amount,
                        "items_summary": item_desc,
                    },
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
                inferred_cat, inferred_unit = infer_category_and_unit_for_shop(shop.category, p_name)
                product = Product(
                    shop_id=shop.id,
                    name=p_name.strip().title(),
                    aliases=p_name.strip().lower(),
                    category=inferred_cat,
                    unit=act.unit or inferred_unit,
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
                inferred_cat, inferred_unit = infer_category_and_unit_for_shop(shop.category, p_name)
                syns = []
                for canonical, s_list in COMMON_PRODUCT_SYNONYMS.items():
                    if p_name.strip().lower() == canonical or p_name.strip().lower() in s_list:
                        syns = s_list
                        break
                product = Product(
                    shop_id=shop.id,
                    name=p_name.strip().title(),
                    aliases=",".join(syns) if syns else p_name.strip().lower(),
                    category=inferred_cat,
                    unit=act.unit or inferred_unit,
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
            if act.rate is not None and act.rate > 0:
                product.selling_price_paise = rupees_to_paise(act.rate)
            executed_count += 1
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title=f"Inventory Updated: {product.name}",
                    detail=f"Stock {op}: {format_exact_number(act.quantity)} {act.unit or product.unit} (Total: {format_exact_number(milli_to_qty(product.current_stock_milli))} {product.unit}).",
                    reference_id=product.id,
                    client_action={
                        "type": "stock_item_added",
                        "product_id": product.id,
                        "name": product.name,
                        "unit": product.unit,
                        "quantity": act.quantity,
                        "has_rate": product.selling_price_paise > 0,
                    },
                )
            )

        elif act.intent == "bulk_stock_add":
            if not act.items:
                raise HTTPException(status_code=400, detail="No stock items found to add.")
            added_records: List[Dict[str, Any]] = []
            for it in act.items:
                qty_val = it.quantity if it.quantity is not None else 0.0
                inferred_cat, inferred_unit = infer_category_and_unit_for_shop(shop.category, it.name)
                unit_val = ProductCreateRequest.validate_unit(it.unit or inferred_unit)
                product = None
                if it.product_id:
                    product = db.query(Product).filter(Product.id == it.product_id, Product.shop_id == shop.id).first()
                if not product:
                    product = find_product_by_name_or_alias(db, shop.id, it.name)
                if not product:
                    syns = []
                    it_l = it.name.strip().lower()
                    for canonical, s_list in COMMON_PRODUCT_SYNONYMS.items():
                        if it_l == canonical or it_l in s_list:
                            syns = s_list
                            break
                    product = Product(
                        shop_id=shop.id,
                        name=it.name.strip().title(),
                        aliases=",".join(syns) if syns else it_l,
                        category=inferred_cat,
                        unit=unit_val,
                        current_stock_milli=0,
                        min_stock_milli=qty_to_milli(5),
                        purchase_price_paise=rupees_to_paise(it.purchase_price) if it.purchase_price and it.purchase_price > 0 else 0,
                        selling_price_paise=rupees_to_paise(it.selling_price) if it.selling_price and it.selling_price > 0 else 0,
                    )
                    db.add(product)
                    db.flush()
                else:
                    if it.purchase_price and it.purchase_price > 0:
                        product.purchase_price_paise = rupees_to_paise(it.purchase_price)
                    if it.selling_price and it.selling_price > 0:
                        product.selling_price_paise = rupees_to_paise(it.selling_price)

                adjust_product_stock(
                    db=db,
                    shop_id=shop.id,
                    user_id=user_id,
                    product=product,
                    req=StockAdjustmentRequest(
                        operation="add",
                        quantity=qty_val,
                        unit=unit_val,
                        reason="Bulk stock added via voice command",
                    ),
                    commit=False,
                )
                has_selling_rate = bool(it.selling_price and it.selling_price > 0)
                rate_detail = _format_dual_rate_label(it.purchase_price, it.selling_price, product.unit)
                added_records.append(
                    {
                        "product_id": product.id,
                        "name": product.name,
                        "aliases": product.aliases or "",
                        "quantity": qty_val,
                        "unit": product.unit,
                        "rate_saved": has_selling_rate,
                        "purchase_price": paise_to_rupees(product.purchase_price_paise),
                        "selling_price": paise_to_rupees(product.selling_price_paise),
                    }
                )
                executed_count += 1
                results.append(
                    ExecutedActionResult(
                        action_id=f"{act.action_id}-{product.id[:6]}",
                        intent="stock_update",
                        status="executed",
                        title=f"Stock Added: {product.name} (+{format_exact_number(qty_val)} {product.unit})",
                        detail=f"Total stock: {format_exact_number(milli_to_qty(product.current_stock_milli))} {product.unit}" + (
                            f" • {rate_detail}"
                            if rate_detail
                            else " • Rate pending"
                        ),
                        reference_id=product.id,
                        client_action={
                            "type": "bulk_stock_item",
                            "items": added_records,
                        },
                    )
                )

        elif act.intent == "update_stock_rates":
            if not act.items:
                raise HTTPException(status_code=400, detail="No items found for rate update.")
            for it in act.items:
                inferred_cat, inferred_unit = infer_category_and_unit_for_shop(shop.category, it.name)
                unit_val = ProductCreateRequest.validate_unit(it.unit or inferred_unit)
                product = None
                if it.product_id:
                    product = db.query(Product).filter(Product.id == it.product_id, Product.shop_id == shop.id).first()
                if not product:
                    product = find_product_by_name_or_alias(db, shop.id, it.name)
                if not product:
                    syns = []
                    it_l = it.name.strip().lower()
                    for canonical, s_list in COMMON_PRODUCT_SYNONYMS.items():
                        if it_l == canonical or it_l in s_list:
                            syns = s_list
                            break
                    product = Product(
                        shop_id=shop.id,
                        name=it.name.strip().title(),
                        aliases=",".join(syns) if syns else it_l,
                        category=inferred_cat,
                        unit=unit_val,
                        current_stock_milli=0,
                        min_stock_milli=qty_to_milli(5),
                        purchase_price_paise=rupees_to_paise(it.purchase_price) if it.purchase_price and it.purchase_price > 0 else 0,
                        selling_price_paise=rupees_to_paise(it.selling_price) if it.selling_price and it.selling_price > 0 else 0,
                    )
                    db.add(product)
                    db.flush()
                else:
                    if it.purchase_price is not None and it.purchase_price > 0:
                        product.purchase_price_paise = rupees_to_paise(it.purchase_price)
                    if it.selling_price is not None and it.selling_price > 0:
                        product.selling_price_paise = rupees_to_paise(it.selling_price)
                    db.flush()

                rate_lbl = _format_dual_rate_label(
                    it.purchase_price if it.purchase_price and it.purchase_price > 0 else None,
                    it.selling_price if it.selling_price and it.selling_price > 0 else None,
                    product.unit,
                )
                executed_count += 1
                results.append(
                    ExecutedActionResult(
                        action_id=f"{act.action_id}-{product.id[:6]}",
                        intent="update_stock_rates",
                        status="executed",
                        title=f"Rate Updated: {product.name} ({rate_lbl})",
                        detail=f"Saved {product.name} rates — {rate_lbl}.",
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
            amt_s = format_exact_number(act.amount)
            results.append(
                ExecutedActionResult(
                    action_id=act.action_id,
                    intent=act.intent,
                    status="executed",
                    title=f"Expense Recorded: ₹{amt_s}",
                    detail=f"Saved expense '{exp.title}' of ₹{amt_s}.",
                    reference_id=exp.id,
                    client_action={
                        "type": "expense_recorded",
                        "amount": act.amount,
                        "items_summary": exp.title,
                        "phone_status": "na",
                    },
                )
            )

        elif act.intent in ("draft_payment_reminder", "send_whatsapp_receipt"):
            if not customer:
                customer = (
                    db.query(Customer)
                    .filter(Customer.shop_id == shop.id, Customer.is_active == True)
                    .order_by(Customer.current_balance_paise.desc())
                    .first()
                )

            if not customer:
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="info",
                        title="No Customer Found",
                        detail="No matching customer found in your shop to send a receipt.",
                        query_answer=(
                            "No matching customer found in your shop."
                            if lang == "english"
                            else "आपकी दुकान में कोई ग्राहक नहीं मिला।"
                            if lang == "hindi"
                            else "Aapki dukan mein koi matching customer nahi mila."
                        ),
                    )
                )
                continue

            c_bal = paise_to_rupees(customer.current_balance_paise)
            wa_outcome = trigger_khata_whatsapp_receipt(
                db=db,
                shop=shop,
                customer=customer,
                entry_type="credit_sale",
                amount=act.amount or c_bal,
                description=f"Official Digital Khata Receipt for {customer.name}",
                receipt_id=customer.id,
                language=lang,
                open_desktop_whatsapp=(act.intent == "send_whatsapp_receipt"),
                commit=False,
            )
            whatsapp_receipts.append(wa_outcome)
            executed_count += 1

            if wa_outcome.status == "missing_phone":
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="info",
                        title=wa_outcome.alert_title or f"Phone Missing ({customer.name})",
                        detail=wa_outcome.alert_message or "Customer phone number is not saved.",
                        reference_id=customer.id,
                        query_answer=wa_outcome.alert_message,
                        whatsapp_receipt=wa_outcome,
                    )
                )
            else:
                bal_s = format_exact_number(c_bal)
                is_attached = bool(wa_outcome.pdf_attached)
                is_clip = bool(wa_outcome.clipboard_copied)
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="executed",
                        title=f"WhatsApp PDF Receipt Ready ({customer.name})",
                        detail=(
                            f"Generated PDF Receipt (Balance: ₹{bal_s}), copied PDF file to clipboard ({wa_outcome.delivery_status}) & opened WhatsApp."
                            if is_clip
                            else f"Generated PDF Receipt (Balance: ₹{bal_s}) ({wa_outcome.delivery_status}) & opened WhatsApp."
                        ),
                        reference_id=customer.id,
                        draft_message=wa_outcome.message,
                        query_answer=(
                            f"Official PDF receipt for {customer.name} is ready, downloaded, and prepared for WhatsApp."
                            if lang == "english"
                            else f"{customer.name} की PDF रसीद बन गई है, डाउनलोड और व्हाट्सएप के लिए तैयार है।"
                            if lang == "hindi"
                            else f"{customer.name} ki official PDF receipt ban gayi hai, download aur WhatsApp ke liye taiyaar hai."
                        ),
                        client_action={
                            "type": "download_receipt_pdf",
                            "customer_name": customer.name,
                            "customer_phone": wa_outcome.customer_phone or "",
                            "amount": wa_outcome.amount,
                            "total_credit": wa_outcome.total_credit,
                            "total_repaid": wa_outcome.total_repaid,
                            "current_balance": wa_outcome.current_balance,
                            "pdf_path": wa_outcome.receipt_pdf_path or "",
                            "pdf_attached": is_attached,
                            "clipboard_copied": is_clip,
                            "delivery_status": wa_outcome.delivery_status,
                            "attachment_method": wa_outcome.attachment_method or "",
                        },
                        whatsapp_receipt=wa_outcome,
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
                    query_answer=(
                        "Opened the live Excel workbook."
                        if lang == "english"
                        else "लाइव एक्सेल फाइल खोल दी गई है।"
                        if lang == "hindi"
                        else "Live Excel file Microsoft Excel mein khol di gayi hai."
                    ),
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
                        query_answer=(
                            "There is no previous entry to undo."
                            if lang == "english"
                            else "अंडू करने के लिए कोई पिछली एंट्री नहीं मिली।"
                            if lang == "hindi"
                            else "Abhi undo karne ke liye koi pichli entry nahi hai."
                        ),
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
                amt_r = format_exact_number(paise_to_rupees(last_tx.amount_paise))
                c_label = last_tx.customer.name if last_tx.customer else "Walk-in"
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="executed",
                        title=f"Undone: {c_label} (₹{amt_r})",
                        detail=f"Reversed {last_tx.transaction_type} of ₹{amt_r} and restored customer balance.",
                        reference_id=rev_tx.id,
                        query_answer=(
                            f"Reversed {c_label}'s last entry of ₹{amt_r} and restored the balance."
                            if lang == "english"
                            else f"{c_label} की ₹{amt_r} वाली पिछली एंट्री अंडू कर दी गई है।"
                            if lang == "hindi"
                            else f"{c_label} ki {amt_r} rupaye wali pichli entry undo kar di gayi hai aur balance wapas pehle jaisa ho gaya hai."
                        ),
                    )
                )

        elif act.intent == "switch_store_mode":
            if not shop.is_demo:
                msg = (
                    "Demo store mode switching is only available inside the Demo Account. You can change your shop category safely in Settings without losing data."
                    if lang == "english"
                    else "डेमो स्टोर मोड केवल डेमो अकाउंट में उपलब्ध है। अपनी दुकान की कैटेगरी आप सेटिंग्स से बिना डेटा खोए बदल सकते हैं।"
                    if lang == "hindi"
                    else "Demo store mode sirf Demo Account mein chalta hai. Aap Settings mein apni shop category bina data khoye badal sakte hain."
                )
                results.append(
                    ExecutedActionResult(
                        action_id=act.action_id,
                        intent=act.intent,
                        status="skipped",
                        title="Demo Mode Restricted",
                        detail=msg,
                        query_answer=msg,
                    )
                )
                continue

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
        whatsapp_receipts=whatsapp_receipts,
    )


# ==============================================================================
# Multi-Turn Conversational State Helpers (Flow 1: Bulk Stock Rates,
# Flow 2: Customer Phone Capture, Flow 3: Missing Amount Follow-Up)
# ==============================================================================

def get_or_create_voice_session(db: Session, shop_id: str, user_id: str) -> VoiceSession:
    session = (
        db.query(VoiceSession)
        .filter(VoiceSession.shop_id == shop_id, VoiceSession.user_id == user_id)
        .first()
    )
    if not session:
        session = VoiceSession(
            shop_id=shop_id,
            user_id=user_id,
            pending_flow=None,
            pending_context_json=None,
            detected_language="hinglish",
        )
        db.add(session)
        db.flush()
    return session


def clear_voice_session(db: Session, shop_id: str, user_id: str) -> None:
    session = (
        db.query(VoiceSession)
        .filter(VoiceSession.shop_id == shop_id, VoiceSession.user_id == user_id)
        .first()
    )
    if session:
        session.pending_flow = None
        session.pending_context_json = None
        db.commit()


def _save_voice_session(
    db: Session,
    shop_id: str,
    user_id: str,
    pending_flow: Optional[str],
    pending_context: Optional[Dict[str, Any]],
    language: str,
) -> VoiceConversationState:
    session = get_or_create_voice_session(db, shop_id, user_id)
    session.pending_flow = pending_flow
    session.pending_context_json = json.dumps(pending_context) if pending_context is not None else None
    session.detected_language = language
    db.commit()

    listen_mode = (
        "phone_number"
        if pending_flow == "awaiting_customer_phone"
        else "bulk_rates"
        if pending_flow == "awaiting_stock_rates"
        else "normal"
    )
    return VoiceConversationState(
        is_expecting_reply=bool(pending_flow),
        pending_flow=pending_flow,  # type: ignore[arg-type]
        listen_mode=listen_mode,  # type: ignore[arg-type]
        detected_language=language,
        pending_context=pending_context or {},
    )


def _is_no_phone_or_skip_reply(raw_transcript: str, normalized_text: str) -> bool:
    combined = f"{raw_transcript.lower()} {normalized_text.lower()}"
    refusal_phrases = (
        "nahi hai", "nahi pata", "pata nahi", "yaad nahi", "mere paas nahi",
        "number nahi", "phone nahi", "mobile nahi", "baad mein", "baad me",
        "rehne do", "chhodo", "chhod do", "skip", "later", "cancel",
        "don't have", "dont have", "do not have", "don't know", "dont know",
        "do not know", "no number", "not available", "not saved", "none", "nope",
        "नहीं है", "पता नहीं", "याद नहीं", "मेरे पास नहीं", "नंबर नहीं", "बाद में", "छोड़ो",
    )
    if any(p in combined for p in refusal_phrases):
        return True
    stripped = re.sub(r"[^a-zA-Z\u0900-\u097f]+", " ", combined).strip()
    if stripped in ("no", "nahi", "nhi", "na", "नहीं"):
        return True
    return False


def _is_unrelated_fresh_command(normalized_text: str) -> bool:
    c = normalized_text.lower()
    return any(
        k in c
        for k in (
            "aaj kitni sale", "aaj ki sale", "today sale", "excel kholo", "open excel",
            "pichli entry undo", "undo karo", "kaunsa maal kam", "low stock items",
            "page kholo", "khaata banao", "create account",
        )
    )


def _match_rates_from_reply(
    normalized_text: str,
    pending_items: List[Dict[str, Any]],
) -> Dict[str, Tuple[Optional[float], Optional[float]]]:
    """
    Map vendor-spoken dual rates (purchase/cost price + selling price) OR single selling rates
    to pending stock items in ANY order, all together or partially, WITH OR WITHOUT commas!
    Returns {product_id: (purchase_price, selling_price)}.

    Examples:
      - 'aloo 20 mein kharida 30 mein bechna hai, bhindi 35 mein kharidi 50 mein bechni hai'
        -> {aloo_id: (20.0, 30.0), bhindi_id: (35.0, 50.0)}
      - 'aloo cost rate 20, selling rate 30, bhindi cost rate 35, selling rate 50'
        -> {aloo_id: (20.0, 30.0), bhindi_id: (35.0, 50.0)}
      - 'aloo 25 bhindi 60 gobi 35 dhaniya 20 tamatar 40'
        -> {aloo_id: (None, 25.0), bhindi_id: (None, 60.0), ...}
    """
    remaining = [it for it in pending_items if not it.get("rate_saved")]
    if not remaining:
        return {}

    c_lower = normalized_text.lower()
    mapped: Dict[str, Tuple[Optional[float], Optional[float]]] = {}

    # Build lookup terms for each remaining item
    item_terms: List[Tuple[Dict[str, Any], List[str]]] = []
    for it in remaining:
        terms: set[str] = set()
        name_l = str(it["name"]).strip().lower()
        terms.add(name_l)
        for tok in re.findall(r"[a-zA-Z]+", name_l):
            if len(tok) >= 2:
                terms.add(tok)
        for al in str(it.get("aliases", "")).split(","):
            al_c = al.strip().lower()
            if len(al_c) >= 2 and al_c.isascii():
                terms.add(al_c)
        for canonical, syns in COMMON_PRODUCT_SYNONYMS.items():
            if name_l == canonical or name_l in syns or any(t in syns for t in list(terms)):
                terms.add(canonical)
                for s in syns:
                    if s.isascii():
                        terms.add(s.lower())
        item_terms.append((it, sorted(terms, key=len, reverse=True)))

    # 1. Full-text positional item matching (keeps "aloo cost rate 20, selling rate 30" intact despite inner commas!)
    positions: List[Tuple[int, int, Dict[str, Any]]] = []
    seen_spans: List[Tuple[int, int]] = []
    matched_pids: set[str] = set()

    for it, terms in item_terms:
        pid = it["product_id"]
        if pid in matched_pids:
            continue
        for t in terms:
            m = re.search(rf"\b{re.escape(t)}\b", c_lower)
            if m:
                span = (m.start(), m.end())
                if any(not (span[1] <= s[0] or span[0] >= s[1]) for s in seen_spans):
                    continue
                seen_spans.append(span)
                positions.append((m.start(), m.end(), it))
                matched_pids.add(pid)
                break

    if positions:
        positions.sort(key=lambda x: x[0])
        for idx_p, (p_start, p_end, it) in enumerate(positions):
            next_item_start = positions[idx_p + 1][0] if idx_p + 1 < len(positions) else len(c_lower)
            seg_after = c_lower[p_start:next_item_start]
            cost_p, sell_p = _extract_dual_rates_from_segment(seg_after)
            if cost_p is None and sell_p is None:
                prev_item_end = positions[idx_p - 1][1] if idx_p > 0 else 0
                seg_before = c_lower[prev_item_end:p_end]
                cost_p, sell_p = _extract_dual_rates_from_segment(seg_before)
            if cost_p is not None or sell_p is not None:
                mapped[it["product_id"]] = (cost_p, sell_p)

    # 2. Fuzzy fallback for any unmapped items (handles slight ASR spelling variations)
    unmapped_items = [(it, terms) for it, terms in item_terms if it["product_id"] not in mapped]
    if unmapped_items and len(mapped) < len(remaining):
        chunks = [ch.strip() for ch in re.split(r"[,;।]+|\b(?:aur|and)\b", c_lower) if ch.strip()]
        for chunk in chunks:
            # Skip chunks already containing an exact-matched item
            if any(
                any(re.search(rf"\b{re.escape(t)}\b", chunk) for t in terms)
                for it, terms in item_terms
                if it["product_id"] in mapped
            ):
                continue
            cost_p, sell_p = _extract_dual_rates_from_segment(chunk)
            if cost_p is None and sell_p is None:
                continue
            chunk_words = [w for w in re.findall(r"[a-zA-Z]+", chunk) if w not in STOPWORDS_NOT_CUSTOMERS and len(w) >= 3]
            best_score = 0.0
            best_it: Optional[Dict[str, Any]] = None
            for it, terms in unmapped_items:
                if it["product_id"] in mapped:
                    continue
                for w in chunk_words:
                    for t in terms:
                        score = difflib.SequenceMatcher(None, t, w).ratio()
                        if score > best_score:
                            best_score = score
                            best_it = it
            if best_it is not None and best_score >= 0.72:
                mapped[best_it["product_id"]] = (cost_p, sell_p)

    # 3. Single-item & positional bare-number fallback (when item names weren't repeated)
    if not mapped:
        if len(remaining) == 1:
            cost_p, sell_p = _extract_dual_rates_from_segment(c_lower)
            if cost_p is not None or sell_p is not None:
                mapped[remaining[0]["product_id"]] = (cost_p, sell_p)
        else:
            # Check comma-separated dual-rate clauses matching item count
            dual_chunks = [ch.strip() for ch in re.split(r"[,;।]+", c_lower) if ch.strip()]
            if len(dual_chunks) == len(remaining) and _DUAL_RATE_UTTERANCE_CUE_RE.search(c_lower):
                chunk_pairs = [_extract_dual_rates_from_segment(ch) for ch in dual_chunks]
                if all(cp is not None or sp is not None for cp, sp in chunk_pairs):
                    for it, pair in zip(remaining, chunk_pairs):
                        mapped[it["product_id"]] = pair

            if not mapped:
                all_nums = [float(m.group(1)) for m in re.finditer(r"(\d+(?:\.\d{1,2})?)", c_lower) if float(m.group(1)) > 0]
                if all_nums and len(all_nums) == 2 * len(remaining) and _DUAL_RATE_UTTERANCE_CUE_RE.search(c_lower):
                    for idx_r, it in enumerate(remaining):
                        mapped[it["product_id"]] = (all_nums[2 * idx_r], all_nums[2 * idx_r + 1])
                elif all_nums and len(all_nums) <= len(remaining):
                    for it, val in zip(remaining, all_nums):
                        mapped[it["product_id"]] = (None, val)

    return mapped


def _build_bulk_rate_followup_prompt(items: List[Dict[str, Any]], language: str) -> str:
    added_list = ", ".join(
        f"{it['name']} ({format_exact_number(it['quantity'])} {it['unit']})"
        for it in items
    )
    names_only = ", ".join(it["name"] for it in items)
    if language == "hindi":
        return (
            f"{len(items)} आइटम स्टॉक में जुड़ गए हैं: {added_list}। "
            f"कृपया इन सभी का खरीद रेट (cost price) और बिक्री रेट (selling price) बताएं — {names_only}?"
        )
    if language == "english":
        return (
            f"Added {len(items)} items to inventory: {added_list}. "
            f"Please tell me the purchase (cost) price and selling price for each item — {names_only}?"
        )
    return (
        f"{len(items)} items stock mein add ho gaye: {added_list}. "
        f"Kripya in sabhi ka kharid (cost) rate aur bechne (selling) ka rate batayein — {names_only}?"
    )


def _build_phone_followup_prompt(
    customer_name: str,
    amount: Optional[float],
    item_desc: str,
    language: str,
) -> str:
    amt_s = format_exact_number(amount) if amount else ""
    item_part = f" ({item_desc})" if item_desc else ""
    if language == "hindi":
        entry_part = f"और ₹{amt_s}{item_part} जोड़ दिया गया है" if amt_s else ""
        return f"{customer_name} का खाता बन गया {entry_part}। कृपया {customer_name} का 10 अंकों का मोबाइल नंबर बताएं।".replace("  ", " ")
    if language == "english":
        entry_part = f"and added ₹{amt_s}{item_part} to their khata" if amt_s else ""
        return f"Created {customer_name}'s account {entry_part}. Please tell me {customer_name}'s 10-digit mobile number.".replace("  ", " ")
    entry_part = f"aur ₹{amt_s}{item_part} jod diya gaya hai" if amt_s else ""
    return f"{customer_name} ka khata ban gaya {entry_part}. Kripya {customer_name} ka 10-digit mobile number batayein.".replace("  ", " ")


def _build_polite_no_phone_reply(customer_name: str, amount: Optional[float], language: str) -> str:
    amt_s = format_exact_number(amount) if amount else ""
    if language == "hindi":
        saved_note = f"{customer_name} का खाता और ₹{amt_s} की एंट्री सुरक्षित सेव हो गई है।" if amt_s else f"{customer_name} का खाता सुरक्षित सेव हो गया है।"
        return f"कोई बात नहीं जी! {saved_note} कृपया अगली बार {customer_name} से उनका मोबाइल नंबर ज़रूर मांग लें, ताकि व्हाट्सएप पर रसीद भेजी जा सके।"
    if language == "english":
        saved_note = f"{customer_name}'s account and the ₹{amt_s} entry are safely saved." if amt_s else f"{customer_name}'s account is safely saved."
        return f"No problem at all! {saved_note} Please kindly ask {customer_name} for their mobile number next time so we can send WhatsApp receipts automatically."
    saved_note = f"{customer_name} ka khata aur ₹{amt_s} ki entry safely save ho gayi hai." if amt_s else f"{customer_name} ka khata safely save ho gaya hai."
    return f"Koi baat nahi ji! {saved_note} Kripya agli baar {customer_name} se unka mobile number zaroor maang lein, taaki WhatsApp par receipt bheji ja sake."


def handle_direct_voice_turn(
    db: Session,
    shop: Shop,
    user_id: str,
    raw_transcript: str,
) -> Dict[str, Any]:
    """
    End-to-end conversational voice handler for /voice/direct.
    Supports multi-turn flows (bulk stock + rates, new customer + entry + 10-digit phone capture,
    and missing amount follow-up) in the vendor's language (Hindi, Hinglish, or English).
    """
    session = get_or_create_voice_session(db, shop.id, user_id)
    turn_lang = detect_language(raw_transcript)
    normalized = normalize_transcript(raw_transcript)

    # Check if an active conversational follow-up is waiting for the vendor's reply
    if session.pending_flow and session.pending_context_json and not _is_unrelated_fresh_command(normalized):
        try:
            ctx = json.loads(session.pending_context_json)
        except Exception:
            ctx = {}
        # Prefer vendor's current reply language if clearly Hindi/Hinglish/English, else keep session language
        active_lang = turn_lang if any(ch.isalpha() or ("\u0900" <= ch <= "\u097f") for ch in raw_transcript) else (session.detected_language or "hinglish")
        # If reply is purely digits/numbers, preserve the session's language
        if not re.search(r"[a-zA-Z\u0900-\u097f]", raw_transcript):
            active_lang = session.detected_language or "hinglish"

        # ------------------------------------------------------------------
        # ACTIVE FLOW 1: Awaiting Stock Rates after Bulk Stock Addition
        # ------------------------------------------------------------------
        if session.pending_flow == "awaiting_stock_rates":
            pending_items: List[Dict[str, Any]] = ctx.get("items", [])

            if _is_no_phone_or_skip_reply(raw_transcript, normalized):
                conv_state = _save_voice_session(db, shop.id, user_id, None, None, active_lang)
                msg = (
                    "No problem! Your stock items are saved. You can add their rates anytime."
                    if active_lang == "english"
                    else "कोई बात नहीं! आपका स्टॉक सेव हो गया है। आप बाद में कभी भी रेट डाल सकते हैं।"
                    if active_lang == "hindi"
                    else "Koi baat nahi! Aapka stock save ho gaya hai. Aap baad mein kabhi bhi rate update kar sakte hain."
                )
                return {
                    "status": "executed",
                    "parsed": None,
                    "executed": None,
                    "tts_message": msg,
                    "conversation_state": conv_state.model_dump(),
                    "whatsapp_receipts": [],
                }

            rate_map = _match_rates_from_reply(normalized, pending_items)
            if not rate_map:
                remaining_names = ", ".join(it["name"] for it in pending_items if not it.get("rate_saved"))
                retry_msg = (
                    f"I couldn't catch the rates clearly. Please say item rates like: {remaining_names}."
                    if active_lang == "english"
                    else f"रेट स्पष्ट सुनाई नहीं दिए। कृपया ऐसे बताएं: {remaining_names} का भाव।"
                    if active_lang == "hindi"
                    else f"Rate clear samajh nahi aaye. Kripya item aur rate batayein: {remaining_names}."
                )
                conv_state = _save_voice_session(db, shop.id, user_id, "awaiting_stock_rates", ctx, active_lang)
                conv_state.prompt_text = retry_msg
                return {
                    "status": "needs_clarification",
                    "parsed": None,
                    "executed": None,
                    "tts_message": retry_msg,
                    "conversation_state": conv_state.model_dump(),
                    "whatsapp_receipts": [],
                }

            updated_results: List[ExecutedActionResult] = []
            saved_summaries: List[str] = []
            for it in pending_items:
                pid = it["product_id"]
                if pid in rate_map:
                    cost_val, sell_val = rate_map[pid]
                    prod = db.query(Product).filter(Product.id == pid, Product.shop_id == shop.id).first()
                    if prod:
                        if cost_val is not None and cost_val > 0:
                            prod.purchase_price_paise = rupees_to_paise(cost_val)
                            it["purchase_price"] = cost_val
                        if sell_val is not None and sell_val > 0:
                            prod.selling_price_paise = rupees_to_paise(sell_val)
                            it["selling_price"] = sell_val
                        it["rate_saved"] = True

                        rate_lbl = _format_dual_rate_label(cost_val, sell_val, prod.unit)
                        saved_summaries.append(f"{prod.name} ({rate_lbl})")
                        updated_results.append(
                            ExecutedActionResult(
                                action_id=f"rate-{pid[:6]}",
                                intent="update_stock_rates",
                                status="executed",
                                title=f"Rate Saved: {prod.name} ({rate_lbl})",
                                detail=f"Updated {prod.name} rates — {rate_lbl}.",
                                reference_id=prod.id,
                            )
                        )

            db.commit()
            try:
                from app.services.excel_service import sync_shop_to_excel_file
                sync_shop_to_excel_file(db, shop)
            except Exception:
                pass

            still_pending = [it for it in pending_items if not it.get("rate_saved")]
            if still_pending:
                rem_names = ", ".join(it["name"] for it in still_pending)
                saved_str = ", ".join(saved_summaries)
                follow_msg = (
                    f"Saved rates for {saved_str}. Please tell me the rates for the remaining items: {rem_names}."
                    if active_lang == "english"
                    else f"{saved_str} का रेट सेव हो गया। अब बाकी आइटम का रेट बताएं: {rem_names}।"
                    if active_lang == "hindi"
                    else f"{saved_str} ka rate save ho gaya. Ab baaki items ka rate batayein: {rem_names}."
                )
                conv_state = _save_voice_session(db, shop.id, user_id, "awaiting_stock_rates", {"items": pending_items}, active_lang)
                conv_state.prompt_text = follow_msg
            else:
                saved_str = ", ".join(saved_summaries)
                follow_msg = (
                    f"All item rates saved: {saved_str}."
                    if active_lang == "english"
                    else f"सभी आइटम के रेट सेव हो गए हैं: {saved_str}।"
                    if active_lang == "hindi"
                    else f"Sabhi items ke rate save ho gaye: {saved_str}."
                )
                conv_state = _save_voice_session(db, shop.id, user_id, None, None, active_lang)

            exec_resp = VoiceExecuteResponse(
                voice_command_id=None,
                idempotency_key=f"rates-{uuid.uuid4().hex[:10]}",
                executed_count=len(updated_results),
                results=updated_results,
                summary_message=follow_msg,
                whatsapp_receipts=[],
            )
            return {
                "status": "executed",
                "parsed": None,
                "executed": exec_resp.model_dump(),
                "tts_message": follow_msg,
                "conversation_state": conv_state.model_dump(),
                "whatsapp_receipts": [],
            }

        # ------------------------------------------------------------------
        # ACTIVE FLOW 2: Awaiting 10-Digit Customer Mobile Number
        # ------------------------------------------------------------------
        if session.pending_flow == "awaiting_customer_phone":
            c_id = ctx.get("customer_id")
            c_name = ctx.get("customer_name", "Customer")
            last_amount = ctx.get("amount")
            last_desc = ctx.get("description", "")
            last_tx_id = ctx.get("last_transaction_id")
            prev_digits = str(ctx.get("collected_digits", ""))

            # Branch B: Vendor does not have / does not know the number
            if _is_no_phone_or_skip_reply(raw_transcript, normalized):
                conv_state = _save_voice_session(db, shop.id, user_id, None, None, active_lang)
                polite_msg = _build_polite_no_phone_reply(c_name, last_amount, active_lang)

                wa_outcomes: List[Dict[str, Any]] = []
                cust_obj = db.query(Customer).filter(Customer.id == c_id, Customer.shop_id == shop.id).first() if c_id else None
                if cust_obj and last_amount:
                    wa_miss = trigger_khata_whatsapp_receipt(
                        db=db,
                        shop=shop,
                        customer=cust_obj,
                        entry_type=str(ctx.get("entry_type") or "credit_sale"),
                        amount=float(last_amount),
                        description=last_desc,
                        receipt_id=last_tx_id or cust_obj.id,
                        language=active_lang,
                        open_desktop_whatsapp=False,
                        commit=False,
                    )
                    wa_outcomes.append(wa_miss.model_dump())

                exec_resp = VoiceExecuteResponse(
                    voice_command_id=None,
                    idempotency_key=f"nophone-{uuid.uuid4().hex[:10]}",
                    executed_count=0,
                    results=[
                        ExecutedActionResult(
                            action_id=f"nophone-{uuid.uuid4().hex[:6]}",
                            intent="update_customer_phone",
                            status="info",
                            title=f"Phone Skipped for {c_name}",
                            detail=polite_msg,
                            reference_id=c_id,
                            query_answer=polite_msg,
                        )
                    ],
                    summary_message=polite_msg,
                    whatsapp_receipts=[],
                )
                return {
                    "status": "executed",
                    "parsed": None,
                    "executed": exec_resp.model_dump(),
                    "tts_message": polite_msg,
                    "conversation_state": conv_state.model_dump(),
                    "whatsapp_receipts": wa_outcomes,
                }

            # Branch A: Allow vendor to clear/restart if STT misheard partial digits
            if any(k in normalized.lower() for k in ("galat", "wrong", "dobara", "phir se", "clear digits", "reset digits", "restart")):
                ctx["collected_digits"] = ""
                conv_state = _save_voice_session(db, shop.id, user_id, "awaiting_customer_phone", ctx, active_lang)
                retry_phone_msg = (
                    f"No problem, cleared previous digits. Please tell me {c_name}'s 10-digit mobile number again."
                    if active_lang == "english"
                    else f"कोई बात नहीं, पुराने अंक हटा दिए गए हैं। कृपया {c_name} का 10 अंकों का मोबाइल नंबर फिर से बताएं।"
                    if active_lang == "hindi"
                    else f"Koi baat nahi, pichle digits clear kar diye hain. Kripya {c_name} ka 10-digit mobile number phir se batayein."
                )
                conv_state.prompt_text = retry_phone_msg
                return {
                    "status": "needs_clarification",
                    "parsed": None,
                    "executed": None,
                    "tts_message": retry_phone_msg,
                    "conversation_state": conv_state.model_dump(),
                    "whatsapp_receipts": [],
                }

            # Branch B: Vendor provided digits (all 10 at once or incrementally across pauses)
            new_digits = extract_phone_digits(raw_transcript)
            combined_raw = prev_digits + new_digits
            combined_digits = normalize_indian_mobile(combined_raw)

            if len(combined_digits) == 0:
                ask_again = (
                    f"Please say {c_name}'s 10-digit mobile number, or say 'no' if you don't have it."
                    if active_lang == "english"
                    else f"कृपया {c_name} का 10 अंकों का मोबाइल नंबर बताएं, या 'नहीं है' बोलें।"
                    if active_lang == "hindi"
                    else f"Kripya {c_name} ka 10-digit mobile number batayein, ya 'nahi hai' bolein."
                )
                conv_state = _save_voice_session(db, shop.id, user_id, "awaiting_customer_phone", ctx, active_lang)
                conv_state.prompt_text = ask_again
                return {
                    "status": "needs_clarification",
                    "parsed": None,
                    "executed": None,
                    "tts_message": ask_again,
                    "conversation_state": conv_state.model_dump(),
                    "whatsapp_receipts": [],
                }

            if len(combined_digits) < 10:
                remaining_cnt = 10 - len(combined_digits)
                ctx["collected_digits"] = combined_digits
                conv_state = _save_voice_session(db, shop.id, user_id, "awaiting_customer_phone", ctx, active_lang)
                partial_msg = (
                    f"Got {len(combined_digits)} digits so far ({combined_digits}). Please tell me the remaining {remaining_cnt} digits."
                    if active_lang == "english"
                    else f"अभी {len(combined_digits)} अंक मिले हैं ({combined_digits})। कृपया बाकी {remaining_cnt} अंक बताएं।"
                    if active_lang == "hindi"
                    else f"Abhi {len(combined_digits)} digits mile hain ({combined_digits}). Kripya baaki {remaining_cnt} digits batayein."
                )
                conv_state.prompt_text = partial_msg
                return {
                    "status": "needs_clarification",
                    "parsed": None,
                    "executed": None,
                    "tts_message": partial_msg,
                    "conversation_state": conv_state.model_dump(),
                    "whatsapp_receipts": [],
                }

            # Wrong-number protection: NEVER truncate >10 mangled digits or send WhatsApp to invalid numbers!
            final_phone = normalize_indian_mobile(combined_digits)
            if not is_valid_indian_mobile(final_phone):
                ctx["collected_digits"] = ""
                conv_state = _save_voice_session(db, shop.id, user_id, "awaiting_customer_phone", ctx, active_lang)
                wrong_num_msg = (
                    f"Captured '{final_phone}' ({len(final_phone)} digits), which is not a valid 10-digit Indian mobile number starting with 6-9. Please repeat the exact 10 digits or say 'no'."
                    if active_lang == "english"
                    else f"'{final_phone}' ({len(final_phone)} अंक) सही 10 अंकों का भारतीय मोबाइल नंबर (6, 7, 8 या 9 से शुरू) नहीं लग रहा। कृपया सही 10 अंक दोहराएं या 'नहीं है' बोलें।"
                    if active_lang == "hindi"
                    else f"'{final_phone}' ({len(final_phone)} digits) sahi 10-digit Indian mobile number (6/7/8/9 se shuru) nahi hai. Kripya sahi 10 digits dobara bolein ya 'nahi hai' bolein."
                )
                conv_state.prompt_text = wrong_num_msg
                return {
                    "status": "needs_clarification",
                    "parsed": None,
                    "executed": None,
                    "tts_message": wrong_num_msg,
                    "conversation_state": conv_state.model_dump(),
                    "whatsapp_receipts": [],
                }

            cust = db.query(Customer).filter(Customer.id == c_id, Customer.shop_id == shop.id).first()
            if not cust:
                conv_state = _save_voice_session(db, shop.id, user_id, None, None, active_lang)
                return {
                    "status": "executed",
                    "parsed": None,
                    "executed": None,
                    "tts_message": "Customer not found.",
                    "conversation_state": conv_state.model_dump(),
                    "whatsapp_receipts": [],
                }

            # Save the 10-digit phone number
            cust.phone = final_phone
            db.commit()
            db.refresh(cust)

            try:
                from app.services.excel_service import sync_shop_to_excel_file
                sync_shop_to_excel_file(db, shop)
            except Exception:
                pass

            # Automatically trigger WhatsApp receipt with PDF attachment now that phone is saved!
            wa_outcome = trigger_khata_whatsapp_receipt(
                db=db,
                shop=shop,
                customer=cust,
                entry_type=str(ctx.get("entry_type") or "credit_sale"),
                amount=float(last_amount or paise_to_rupees(cust.current_balance_paise)),
                description=last_desc or f"Khata entry for {cust.name}",
                receipt_id=last_tx_id or cust.id,
                language=active_lang,
                open_desktop_whatsapp=True,
                commit=True,
            )

            conv_state = _save_voice_session(db, shop.id, user_id, None, None, active_lang)
            saved_msg = (
                f"Saved {cust.name}'s mobile number {final_phone} and triggered their WhatsApp receipt."
                if active_lang == "english"
                else f"{cust.name} का मोबाइल नंबर {final_phone} सेव हो गया है और व्हाट्सएप रसीद तैयार कर दी गई है।"
                if active_lang == "hindi"
                else f"{cust.name} ka mobile number {final_phone} save ho gaya hai aur WhatsApp receipt bhej di gayi hai."
            )

            exec_resp = VoiceExecuteResponse(
                voice_command_id=None,
                idempotency_key=f"phone-{uuid.uuid4().hex[:10]}",
                executed_count=1,
                results=[
                    ExecutedActionResult(
                        action_id=f"phone-{cust.id[:6]}",
                        intent="update_customer_phone",
                        status="executed",
                        title=f"Phone Saved: {cust.name} ({final_phone})",
                        detail=f"Saved 10-digit mobile number {final_phone} & generated WhatsApp PDF receipt.",
                        reference_id=cust.id,
                        query_answer=saved_msg,
                        client_action={
                            "type": "customer_phone_updated",
                            "customer_id": cust.id,
                            "customer_name": cust.name,
                            "customer_phone": final_phone,
                            "has_phone": True,
                            "phone_status": "saved",
                            "amount": float(last_amount or paise_to_rupees(cust.current_balance_paise)),
                        },
                        whatsapp_receipt=wa_outcome,
                    )
                ],
                summary_message=saved_msg,
                whatsapp_receipts=[wa_outcome],
            )
            return {
                "status": "executed",
                "parsed": None,
                "executed": exec_resp.model_dump(),
                "tts_message": saved_msg,
                "conversation_state": conv_state.model_dump(),
                "whatsapp_receipts": [wa_outcome.model_dump()],
            }

        # ------------------------------------------------------------------
        # ACTIVE FLOW 3: Awaiting Missing Amount (e.g., after "Rahul ne chini li")
        # ------------------------------------------------------------------
        if session.pending_flow == "awaiting_missing_amount":
            if _is_no_phone_or_skip_reply(raw_transcript, normalized):
                conv_state = _save_voice_session(db, shop.id, user_id, None, None, active_lang)
                cancel_msg = (
                    "Okay, cancelled that entry."
                    if active_lang == "english"
                    else "ठीक है, एंट्री रद्द कर दी गई है।"
                    if active_lang == "hindi"
                    else "Theek hai, entry cancel kar di gayi hai."
                )
                return {
                    "status": "executed",
                    "parsed": None,
                    "executed": None,
                    "tts_message": cancel_msg,
                    "conversation_state": conv_state.model_dump(),
                    "whatsapp_receipts": [],
                }

            amt_val = _extract_amount(normalized) or parse_single_number(normalized)
            if amt_val is not None and amt_val > 0:
                saved_action = ParsedVoiceAction(**ctx["action"])
                saved_action.amount = amt_val
                saved_action.needs_clarification = False
                saved_action.validation_errors = []
                conv_state = _save_voice_session(db, shop.id, user_id, None, None, active_lang)

                try:
                    exec_res = execute_voice_actions(
                        db=db,
                        shop=shop,
                        user_id=user_id,
                        req=VoiceExecuteRequest(
                            voice_command_id=None,
                            idempotency_key=f"amt-{uuid.uuid4().hex[:10]}",
                            actions=[saved_action],
                            detected_language=active_lang,
                        ),
                    )
                except HTTPException as exc:
                    err_conv = VoiceConversationState(
                        is_expecting_reply=False,
                        pending_flow=None,
                        listen_mode="normal",
                        detected_language=active_lang,
                        prompt_text=str(exc.detail),
                    )
                    return {
                        "status": "needs_clarification",
                        "parsed": None,
                        "executed": None,
                        "tts_message": str(exc.detail),
                        "conversation_state": err_conv.model_dump(),
                        "whatsapp_receipts": [],
                    }
                # If a brand-new customer without a phone was created, enter phone follow-up!
                return _finalize_direct_execution_response(
                    db=db,
                    shop=shop,
                    user_id=user_id,
                    parsed=None,
                    exec_res=exec_res,
                    lang=active_lang,
                    was_bulk_stock=False,
                )

        # ------------------------------------------------------------------
        # ACTIVE FLOW 4: Awaiting Missing Customer Name (e.g., "Aur unke khate se 100 ghata do" -> "Arun.")
        # ------------------------------------------------------------------
        if session.pending_flow == "awaiting_missing_customer":
            if _is_no_phone_or_skip_reply(raw_transcript, normalized):
                conv_state = _save_voice_session(db, shop.id, user_id, None, None, active_lang)
                cancel_msg = (
                    "Okay, cancelled that entry."
                    if active_lang == "english"
                    else "ठीक है, एंट्री रद्द कर दी गई है।"
                    if active_lang == "hindi"
                    else "Theek hai, entry cancel kar di gayi hai."
                )
                return {
                    "status": "executed",
                    "parsed": None,
                    "executed": None,
                    "tts_message": cancel_msg,
                    "conversation_state": conv_state.model_dump(),
                    "whatsapp_receipts": [],
                }

            # If user instead spoke a brand-new complete command with its own amount & action verb, handle cleanly below
            has_full_replacement = (
                _extract_amount(normalized) is not None
                and (_is_deduction_or_repayment_phrase(normalized) or bool(_EXPLICIT_UDHAAR_ADD_RE.search(normalized.lower())))
            )
            if not has_full_replacement:
                saved_action = ParsedVoiceAction(**ctx["action"])
                c_name, c_id, candidates = _match_customers_in_clause(db, shop.id, normalized)

                if candidates and len(candidates) > 1 and not c_id:
                    cand_names = ", ".join(c.name for c in candidates[:5])
                    ask_pick = (
                        f"Multiple customers match: {cand_names}. Please say the full name."
                        if active_lang == "english"
                        else f"एक से अधिक ग्राहक मिले: {cand_names}। कृपया पूरा नाम बताएं।"
                        if active_lang == "hindi"
                        else f"Ek se zyada customers mile: {cand_names}. Kripya poora naam batayein."
                    )
                    conv_state = _save_voice_session(db, shop.id, user_id, "awaiting_missing_customer", ctx, active_lang)
                    conv_state.prompt_text = ask_pick
                    return {
                        "status": "needs_clarification",
                        "parsed": None,
                        "executed": None,
                        "tts_message": ask_pick,
                        "conversation_state": conv_state.model_dump(),
                        "whatsapp_receipts": [],
                    }

                if saved_action.intent == "repayment" and not c_id:
                    amt_lbl = format_exact_number(saved_action.amount) if saved_action.amount else ""
                    ask_exist = (
                        f"Could not find existing customer '{c_name or raw_transcript.strip()}' to deduct ₹{amt_lbl}. Please repeat the saved customer's name or say 'cancel'."
                        if active_lang == "english"
                        else f"₹{amt_lbl} कम करने के लिए '{c_name or raw_transcript.strip()}' नाम का मौजूदा ग्राहक नहीं मिला। कृपया सही नाम बताएं या 'रद्द करें' बोलें।"
                        if active_lang == "hindi"
                        else f"₹{amt_lbl} kam karne ke liye '{c_name or raw_transcript.strip()}' naam ka existing customer nahi mila. Kripya sahi naam batayein ya 'cancel' bolein."
                    )
                    conv_state = _save_voice_session(db, shop.id, user_id, "awaiting_missing_customer", ctx, active_lang)
                    conv_state.prompt_text = ask_exist
                    return {
                        "status": "needs_clarification",
                        "parsed": None,
                        "executed": None,
                        "tts_message": ask_exist,
                        "conversation_state": conv_state.model_dump(),
                        "whatsapp_receipts": [],
                    }

                if not c_name and not c_id:
                    ask_cname = (
                        "Please tell me the customer's name."
                        if active_lang == "english"
                        else "कृपया ग्राहक का नाम बताएं।"
                        if active_lang == "hindi"
                        else "Kripya customer ka naam batayein."
                    )
                    conv_state = _save_voice_session(db, shop.id, user_id, "awaiting_missing_customer", ctx, active_lang)
                    conv_state.prompt_text = ask_cname
                    return {
                        "status": "needs_clarification",
                        "parsed": None,
                        "executed": None,
                        "tts_message": ask_cname,
                        "conversation_state": conv_state.model_dump(),
                        "whatsapp_receipts": [],
                    }

                saved_action.customer_name = c_name
                saved_action.customer_id = c_id
                saved_action.customer_candidates = []
                saved_action.needs_clarification = False
                saved_action.validation_errors = []
                if saved_action.intent == "repayment" and saved_action.payment_mode == "khata":
                    saved_action.payment_mode = "cash"
                conv_state = _save_voice_session(db, shop.id, user_id, None, None, active_lang)

                try:
                    exec_res = execute_voice_actions(
                        db=db,
                        shop=shop,
                        user_id=user_id,
                        req=VoiceExecuteRequest(
                            voice_command_id=None,
                            idempotency_key=f"cust-{uuid.uuid4().hex[:10]}",
                            actions=[saved_action],
                            detected_language=active_lang,
                        ),
                    )
                except HTTPException as exc:
                    err_conv = VoiceConversationState(
                        is_expecting_reply=False,
                        pending_flow=None,
                        listen_mode="normal",
                        detected_language=active_lang,
                        prompt_text=str(exc.detail),
                    )
                    return {
                        "status": "needs_clarification",
                        "parsed": None,
                        "executed": None,
                        "tts_message": str(exc.detail),
                        "conversation_state": err_conv.model_dump(),
                        "whatsapp_receipts": [],
                    }
                return _finalize_direct_execution_response(
                    db=db,
                    shop=shop,
                    user_id=user_id,
                    parsed=None,
                    exec_res=exec_res,
                    lang=active_lang,
                    was_bulk_stock=False,
                    had_explicit_create_customer=(saved_action.intent == "create_customer"),
                )

    # ----------------------------------------------------------------------
    # FRESH VOICE COMMAND TURN
    # ----------------------------------------------------------------------
    # Clear stale session if user starts a fresh command
    if session.pending_flow:
        session.pending_flow = None
        session.pending_context_json = None
        db.commit()

    parsed = parse_voice_command(db, shop, user_id, raw_transcript)
    lang = parsed.detected_language

    executable_actions: List[ParsedVoiceAction] = []
    missing_prompts: List[str] = []
    missing_amount_action: Optional[ParsedVoiceAction] = None
    missing_customer_action: Optional[ParsedVoiceAction] = None

    for act in parsed.actions:
        if act.intent in ("credit_sale", "repayment", "cash_sale", "expense") and (act.amount is None or act.amount <= 0):
            missing_prompts.append(act.clarification_question or "Kripya rupaye (amount) batayein.")
            if not missing_amount_action and (act.customer_name or act.intent in ("cash_sale", "expense")):
                missing_amount_action = act
        elif act.intent in ("credit_sale", "repayment", "create_customer") and not act.customer_name and not act.customer_id:
            missing_prompts.append(act.clarification_question or "Kripya customer ka naam batayein.")
            if not missing_customer_action and (act.intent == "create_customer" or (act.amount is not None and act.amount > 0)):
                missing_customer_action = act
        elif act.intent == "repayment" and not act.customer_id:
            missing_prompts.append(
                act.clarification_question
                or f"'{act.customer_name or 'Customer'}' naam ka koi existing customer khata mein nahi mila."
            )
            if not missing_customer_action and act.amount is not None and act.amount > 0:
                missing_customer_action = act
        else:
            executable_actions.append(act)

    if not executable_actions and missing_prompts:
        tts_text = " ".join(missing_prompts)
        conv_state = VoiceConversationState(
            is_expecting_reply=False,
            pending_flow=None,
            listen_mode="normal",
            detected_language=lang,
        )
        if missing_amount_action is not None:
            conv_state = _save_voice_session(
                db=db,
                shop_id=shop.id,
                user_id=user_id,
                pending_flow="awaiting_missing_amount",
                pending_context={"action": missing_amount_action.model_dump()},
                language=lang,
            )
            conv_state.prompt_text = tts_text
        elif missing_customer_action is not None:
            conv_state = _save_voice_session(
                db=db,
                shop_id=shop.id,
                user_id=user_id,
                pending_flow="awaiting_missing_customer",
                pending_context={"action": missing_customer_action.model_dump()},
                language=lang,
            )
            conv_state.prompt_text = tts_text
        return {
            "status": "needs_clarification",
            "parsed": parsed.model_dump(),
            "executed": None,
            "tts_message": tts_text,
            "conversation_state": conv_state.model_dump(),
            "whatsapp_receipts": [],
        }

    was_bulk_stock = any(a.intent == "bulk_stock_add" for a in executable_actions)
    had_explicit_create_customer = any(a.intent == "create_customer" for a in executable_actions)

    try:
        exec_res = execute_voice_actions(
            db=db,
            shop=shop,
            user_id=user_id,
            req=VoiceExecuteRequest(
                voice_command_id=parsed.voice_command_id,
                idempotency_key=f"direct-{parsed.voice_command_id}-{uuid.uuid4().hex[:8]}",
                actions=executable_actions,
                detected_language=lang,
            ),
        )
    except HTTPException as exc:
        conv_state = VoiceConversationState(
            is_expecting_reply=False,
            pending_flow=None,
            listen_mode="normal",
            detected_language=lang,
            prompt_text=str(exc.detail),
        )
        return {
            "status": "needs_clarification",
            "parsed": parsed.model_dump(),
            "executed": None,
            "tts_message": str(exc.detail),
            "conversation_state": conv_state.model_dump(),
            "whatsapp_receipts": [],
        }

    return _finalize_direct_execution_response(
        db=db,
        shop=shop,
        user_id=user_id,
        parsed=parsed,
        exec_res=exec_res,
        lang=lang,
        was_bulk_stock=was_bulk_stock,
        had_explicit_create_customer=had_explicit_create_customer,
    )


def _finalize_direct_execution_response(
    db: Session,
    shop: Shop,
    user_id: str,
    parsed: Optional[VoiceParseResponse],
    exec_res: VoiceExecuteResponse,
    lang: str,
    was_bulk_stock: bool = False,
    had_explicit_create_customer: bool = False,
) -> Dict[str, Any]:
    """Assemble TTS confirmation, trigger automatic multi-turn follow-up state when applicable, and return WhatsApp receipt outcomes."""
    conv_state = VoiceConversationState(
        is_expecting_reply=False,
        pending_flow=None,
        listen_mode="normal",
        detected_language=lang,
    )

    # 1. Flow 1 Trigger: Bulk Stock Added -> automatically ask for rates of items without rates
    if was_bulk_stock:
        bulk_items: List[Dict[str, Any]] = []
        for r in exec_res.results:
            if r.client_action and r.client_action.get("type") == "bulk_stock_item":
                bulk_items = r.client_action.get("items", [])
        unpriced = [it for it in bulk_items if not it.get("rate_saved")]
        if unpriced:
            prompt_msg = _build_bulk_rate_followup_prompt(unpriced, lang)
            conv_state = _save_voice_session(
                db=db,
                shop_id=shop.id,
                user_id=user_id,
                pending_flow="awaiting_stock_rates",
                pending_context={"items": unpriced},
                language=lang,
            )
            conv_state.prompt_text = prompt_msg
            return {
                "status": "executed",
                "parsed": parsed.model_dump() if parsed else None,
                "executed": exec_res.model_dump(),
                "tts_message": prompt_msg,
                "conversation_state": conv_state.model_dump(),
                "whatsapp_receipts": [w.model_dump() for w in exec_res.whatsapp_receipts],
            }

    # 2. Flow 2 Trigger: Customer created (or newly auto-created on khata entry) without a saved phone -> ask for 10-digit mobile number!
    new_cust_ctx: Optional[Dict[str, Any]] = None
    for r in exec_res.results:
        ca = r.client_action or {}
        if ca.get("type") == "customer_created" and not ca.get("has_phone"):
            new_cust_ctx = {
                "customer_id": ca.get("customer_id"),
                "customer_name": ca.get("customer_name"),
                "amount": None,
                "description": "",
                "last_transaction_id": None,
                "collected_digits": "",
            }
        elif ca.get("type") == "khata_updated" and not ca.get("has_phone"):
            if ca.get("was_created") or had_explicit_create_customer or (
                new_cust_ctx and new_cust_ctx.get("customer_id") == ca.get("customer_id")
            ):
                new_cust_ctx = {
                    "customer_id": ca.get("customer_id"),
                    "customer_name": ca.get("customer_name"),
                    "amount": ca.get("amount"),
                    "entry_type": ca.get("entry_type") or "credit_sale",
                    "description": ca.get("description", ""),
                    "last_transaction_id": ca.get("transaction_id"),
                    "collected_digits": "",
                }

    if new_cust_ctx is not None:
        prompt_msg = _build_phone_followup_prompt(
            customer_name=str(new_cust_ctx["customer_name"]),
            amount=new_cust_ctx.get("amount"),
            item_desc=str(new_cust_ctx.get("description") or ""),
            language=lang,
        )
        conv_state = _save_voice_session(
            db=db,
            shop_id=shop.id,
            user_id=user_id,
            pending_flow="awaiting_customer_phone",
            pending_context=new_cust_ctx,
            language=lang,
        )
        conv_state.prompt_text = prompt_msg
        return {
            "status": "executed",
            "parsed": parsed.model_dump() if parsed else None,
            "executed": exec_res.model_dump(),
            "tts_message": prompt_msg,
            "conversation_state": conv_state.model_dump(),
            "whatsapp_receipts": [w.model_dump() for w in exec_res.whatsapp_receipts],
        }

    # 3. Standard spoken confirmation in the vendor's language
    spoken_parts: List[str] = []
    for r in exec_res.results:
        if r.query_answer:
            spoken_parts.append(r.query_answer)
        elif r.draft_message:
            spoken_parts.append(
                f"Reminder message is ready: {r.draft_message}"
                if lang == "english"
                else f"Reminder message taiyaar hai: {r.draft_message}"
            )
        elif r.intent == "credit_sale":
            label = r.title.replace("Udhaar Added:", "").strip()
            spoken_parts.append(
                f"Added udhaar entry for {label}."
                if lang == "english"
                else f"{label} के खाते में उधार लिख दिया गया।"
                if lang == "hindi"
                else f"{label} ke khaate mein udhaar likh diya gaya."
            )
        elif r.intent == "repayment":
            label = r.title.replace("Repayment Received:", "").strip()
            spoken_parts.append(
                f"Recorded repayment for {label}."
                if lang == "english"
                else f"{label} जमा हो गया।"
                if lang == "hindi"
                else f"{label} jama ho gaya."
            )
        elif r.intent == "low_stock_alert":
            label = r.title.replace("Low-Stock Flagged:", "").strip()
            spoken_parts.append(
                f"Marked {label} as low stock."
                if lang == "english"
                else f"{label} को लो स्टॉक मार्क कर दिया गया।"
                if lang == "hindi"
                else f"{label} ko low stock mark kar diya gaya."
            )
        elif r.intent == "stock_update":
            spoken_parts.append(r.detail)
        elif r.intent == "update_stock_rates":
            spoken_parts.append(r.title)
        else:
            spoken_parts.append(r.title)

    tts_message = (
        " ".join(spoken_parts)
        if spoken_parts
        else (
            "Records and Excel file updated."
            if lang == "english"
            else "हिसाब और एक्सेल फाइल अपडेट हो गई है।"
            if lang == "hindi"
            else "Hisaab aur Excel file update ho gaya hai."
        )
    )

    return {
        "status": "executed",
        "parsed": parsed.model_dump() if parsed else None,
        "executed": exec_res.model_dump(),
        "tts_message": tts_message,
        "conversation_state": conv_state.model_dump(),
        "whatsapp_receipts": [w.model_dump() for w in exec_res.whatsapp_receipts],
    }
