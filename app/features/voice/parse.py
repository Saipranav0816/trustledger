"""Turns one spoken sentence into need-form fields. Plain rules, no AI: keywords in English,
Hindi and Kannada, digits for numbers, and an item word list. The coordinator always reviews
the filled form before it is posted, so a missed word is simply typed in by hand.

Example: "Beneficiary name Lakshmi, phone 9876543210, village Hosahalli, 25 kg rice, 5 kg dal
and 2 litre oil"  ->  name Lakshmi, phone 9876543210, village Hosahalli, 3 items."""
import re

L = r"A-Za-zऀ-ॿಀ-೿"  # Latin, Devanagari (Hindi), Kannada letters

# canonical item name -> words people say for it (en / hi / kn, romanised and in script)
ITEMS = {
    "Rice (kg)": ["rice", "chawal", "chaval", "akki", "चावल", "ಅಕ್ಕಿ"],
    "Wheat flour / atta (kg)": ["atta", "wheat flour", "flour", "gehun", "godhi hittu", "आटा", "गेहूं", "ಗೋಧಿ"],
    "Toor dal (kg)": ["dal", "daal", "toor", "tur", "bele", "दाल", "ಬೇಳೆ", "ತೊಗರಿ"],
    "Cooking oil (litre)": ["oil", "tel", "enne", "तेल", "ಎಣ್ಣೆ"],
    "Sugar (kg)": ["sugar", "cheeni", "chini", "sakkare", "चीनी", "ಸಕ್ಕರೆ"],
    "Salt (kg)": ["salt", "namak", "uppu", "नमक", "ಉಪ್ಪು"],
    "Ragi (kg)": ["ragi", "finger millet", "nachni", "रागी", "ರಾಗಿ"],
    "Milk powder (kg)": ["milk powder", "milk", "doodh", "haalu", "दूध", "ಹಾಲು"],
    "Notebook": ["notebook", "notebooks", "copy", "pustaka", "कॉपी", "किताब", "ಪುಸ್ತಕ"],
    "School bag": ["school bag", "bag", "bags", "basta", "बस्ता", "बैग", "ಬ್ಯಾಗ್", "ಚೀಲ"],
    "School uniform": ["uniform", "uniforms", "वर्दी", "यूनिफॉर्म", "ಸಮವಸ್ತ್ರ"],
    "Blanket": ["blanket", "blankets", "kambal", "kambali", "कंबल", "ಕಂಬಳಿ"],
    "Medicine kit": ["medicine", "medicines", "dawa", "dawai", "aushadhi", "दवा", "दवाई", "ಔಷಧಿ"],
    "Sanitary pads (pack)": ["sanitary pad", "sanitary pads", "pads", "पैड", "ಪ್ಯಾಡ್"],
    "Soap": ["soap", "sabun", "sopu", "साबुन", "ಸೋಪು"],
    "Slippers (pair)": ["slippers", "chappal", "chappali", "चप्पल", "ಚಪ್ಪಲಿ"],
}

NUM_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "twenty five": 25, "thirty": 30,
    "forty": 40, "fifty": 50, "hundred": 100,
    "ek": 1, "teen": 3, "char": 4, "paanch": 5, "das": 10, "bees": 20, "pachchis": 25,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "दस": 10, "बीस": 20, "पच्चीस": 25,
    "ondu": 1, "eradu": 2, "mooru": 3, "naalku": 4, "aidu": 5, "hattu": 10, "ippattu": 20, "ippattaidu": 25,
    "ಒಂದು": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಐದು": 5, "ಹತ್ತು": 10, "ಇಪ್ಪತ್ತು": 20, "ಇಪ್ಪತ್ತೈದು": 25,
}
RUPEE = r"(?:rupees?|rs\.?|₹|rupaye|rupaiya|रुपये|रुपए|ರೂಪಾಯಿ|ರೂ)"
UNIT = r"(?:kg|kgs|kilo|kilos|kilogram|kilograms|किलो|ಕೆಜಿ|ಕಿಲೋ|litre|litres|liter|liters|ltr|लीटर|ಲೀಟರ್|packs?|packets?|pairs?|pieces?|pcs)"
SPLIT = r"\s*(?:,|;|\.(?!\d)|\band\b|\baur\b|\bmattu\b|और|ಮತ್ತು|\bthen\b|\balso\b)\s*"

NAME_KEYS = r"(?:beneficiary(?:'s)?\s+name|name\s+is|name|beneficiary|naam|नाम|ಹೆಸರು|hesaru)"
VILLAGE_KEYS = r"(?:village\s+is|village|gaon|gaanv|गांव|गाँव|ग्राम|ಗ್ರಾಮ|ಊರು|ooru|from)"
STOP = {"is", "hai", "है", "ide", "ಇದೆ", "phone", "mobile", "number", "village", "from", "and", "the", "of"}


def _numbers(text: str) -> str:
    """Replace number words with digits so one regex handles every language."""
    out = text
    for w in sorted(NUM_WORDS, key=len, reverse=True):
        out = re.sub(rf"(?<![{L}]){re.escape(w)}(?![{L}])", str(NUM_WORDS[w]), out, flags=re.I)
    return out


def _word_after(keys: str, text: str, words: int = 2) -> str:
    m = re.search(rf"{keys}\s*(?:is|hai|है|:|-)?\s*((?:[{L}]+\s*){{1,{words}}})", text, re.I)
    if not m:
        return ""
    parts = [p for p in m.group(1).split() if p.lower() not in STOP]
    # keep a second word only if it looks like part of a name (capitalised or non-Latin script)
    keep = parts[:1] + [p for p in parts[1:2] if not p.isascii() or p[:1].isupper()]
    return " ".join(keep).strip().title() if keep and keep[0].isascii() else " ".join(keep).strip()


def _item_vocab(catalog: list[dict]) -> list[tuple[str, str, int | None]]:
    """(spoken word, canonical name, reference price) longest word first."""
    vocab = []
    for c in catalog or []:
        for w in [c.get("name", "")] + list(c.get("aliases") or []):
            if w and len(w) >= 2:
                vocab.append((w.lower(), c["name"], c.get("ref_price")))
    for name, words in ITEMS.items():
        for w in words:
            vocab.append((w.lower(), name, None))
    return sorted(vocab, key=lambda v: len(v[0]), reverse=True)


def _items(text: str, catalog: list[dict]) -> list[dict]:
    vocab = _item_vocab(catalog)
    found: dict[str, dict] = {}
    for seg in re.split(SPLIT, text, flags=re.I):
        low = seg.lower()
        hit = next((v for v in vocab if re.search(rf"(?<![{L}]){re.escape(v[0])}(?![{L}])", low)), None)
        if not hit:
            continue
        cost = None
        m = re.search(rf"(?:{RUPEE}\s*(\d+)|(\d+)\s*{RUPEE})", low, re.I)
        if m:
            cost = int(m.group(1) or m.group(2))
            low = low[:m.start()] + " " + low[m.end():]
        qm = re.search(r"(\d+)", re.sub(r"\d{10}", " ", low))
        qty = int(qm.group(1)) if qm else 1
        item = found.setdefault(hit[1], {"name": hit[1], "qty": 0, "unit_cost": None})
        item["qty"] += max(1, min(qty, 100000))
        item["unit_cost"] = cost if cost is not None else (item["unit_cost"] or hit[2])
    return list(found.values())


def parse(text: str, catalog: list[dict] | None = None) -> dict:
    raw = (text or "").strip()
    t = _numbers(raw)
    phone = ""
    digits = re.sub(r"(?<=\d)[\s-](?=\d)", "", t)  # "98765 43210" -> one number
    pm = re.search(r"(?:\+?91)?([6-9]\d{9})(?!\d)", digits)
    if pm:
        phone = pm.group(1)
    name = _word_after(NAME_KEYS, t)
    village = _word_after(VILLAGE_KEYS, t, words=1)
    if not village:  # "Hosahalli village" / "ಹೊಸಹಳ್ಳಿ ಗ್ರಾಮ" (word before the keyword)
        m = re.search(rf"([{L}]+)\s+(?:village|gaon|गांव|गाँव|ಗ್ರಾಮ|ಊರು)", t, re.I)
        village = m.group(1) if m else ""
        village = village.title() if village.isascii() else village
    items = _items(t, catalog or [])
    title = ""
    if items:
        title = " + ".join(i["name"].split(" (")[0] for i in items[:3])
        title = (title + (" for " + name if name else ""))[:120]
    missing = [label for label, v in (("name", name), ("phone", phone), ("village", village), ("items", items)) if not v]
    return {"text": raw, "title": title, "ben_name": name, "ben_phone": phone, "ben_village": village,
            "items": items, "missing": missing}
