"""Kural katmanı: metin normalleştirme, torasik/cerrahi ölçütleri, kapsam ve branş.

Eskiden prep, prep2, merge_cls, build_issue, scope_tags, merge_external ve
verify_numbers içinde yedi kez tekrarlanan yardımcılar burada toplandı.
"""
from __future__ import annotations

import html
import re

INTEREST_ORDER = {"dogrudan": 0, "video_olgu": 1, "dolayli": 2, "konu_disi": 3, "kardiyak": 4}
INTEREST_TR = {"dogrudan": "Doğrudan", "dolayli": "Dolaylı", "konu_disi": "Konu dışı",
               "video_olgu": "Video/olgu", "kardiyak": "Kardiyak içerik"}
DESIGN_ORDER = ["rct", "meta", "cohort", "casecontrol", "caseseries", "nonclinical", "other"]

ISO_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")

THORACIC = re.compile(
    r"(lung|pulmonar|pneumon|thorac|pleur|mediastin|thym|esophag|oesophag|chest wall|"
    r"\brib\b|diaphragm|trachea|tracheal|bronch|airway|hilar|hilum|segmentectom|lobectom|"
    r"VATS|mesotheliom|aspergillom|bronchiectas|hydatid|pectus|sternum|empyema|"
    r"lung transplant|air leak|hemothorax|pneumothorax)", re.I)

SURGICAL = re.compile(
    r"(lobectom|segmentectom|pneumonectom|esophagectom|oesophagectom|thymectom|thoracoscop|"
    r"thoracotom|uniportal|VATS|RATS|decorticat|lung transplant|transplantation|"
    r"chest wall resection|rib fixation|mediastinoscop|tracheal resection|sleeve resection|"
    r"bullectomy|sympathectomy|Nuss|fundoplication|hiatal hernia|diaphragmatic hernia|"
    r"carinal resection|bronchoplastic|surgical resection|operative|perioperative|"
    r"postoperative|reoperation|anastomotic)", re.I)

SURGICAL_KEYWORD = re.compile(
    r"(lobectom|segmentectom|pneumonectom|esophagectom|oesophagectom|thymectom|thoracoscop|"
    r"thoracotom|uniportal|decorticat|lung transplant|chest wall resection|rib fixation|"
    r"tracheal resection|sleeve resection)", re.I)

PROTOCOL = re.compile(r"\bprotocol\b|protokol", re.I)

# Klinik araştırma süzgeci: başlıkta torasik cerrahi işareti olmalı, diğer branşlar elenir.
TRIAL_INCLUDE = re.compile(
    r"(lung surgery|lung resection|lobectom|segmentectom|pneumonectom|thoracoscop|VATS|RATS|"
    r"uniportal|esophag|oesophag|thymectom|thymoma|mediastin|pleur|empyema|decorticat|"
    r"chest wall|rib fracture|sternotom|diaphragm|trachea|airway|intercostal|lung transplant|"
    r"thoracic surgery|bronchoscop|hemoptysis|hiatal hernia|fundoplication|pneumothorax)", re.I)
TRIAL_EXCLUDE = re.compile(
    r"(breast|rectal|endometrios|thyroid|bariatric|gastrectomy|sleeve|ankylosing|transcoronary|"
    r"coronary|valve|carotid|orthop|knee|hip|dental|ocular|prostate|hepatic|renal)", re.I)

BRANCHES = [
    ("Göğüs cerrahisi", r"thoracic surgery|thoracic and cardiovascular surgery|cardiothoracic surgery|g[öo][ğg]üs cerrahisi"),
    ("Kalp ve damar cerrahisi", r"cardiac surgery|cardiovascular surgery|cardio-?thoracic surgery"),
    ("Genel cerrahi", r"^surgery$|general surgery"),
    ("Medikal onkoloji", r"medical oncology|^oncology$|clinical oncology"),
    ("Cerrahi onkoloji", r"surgical oncology"),
    ("Radyasyon onkolojisi", r"radiation oncology|radiotherapy|radiation therapy"),
    ("Göğüs hastalıkları", r"pulmonology|pulmonary medicine|respiratory medicine|chest medicine|g[öo][ğg]üs hastal[ıi]klar[ıi]"),
    ("Radyoloji", r"radiology|diagnostic imaging|medical imaging"),
    ("Nükleer tıp", r"nuclear medicine"),
    ("Patoloji", r"pathology"),
    ("Anesteziyoloji ve yoğun bakım", r"anesthesiology|anaesthesiology|anaesthesia|anesthesia|critical care|intensive care"),
    ("İç hastalıkları", r"internal medicine"),
    ("Gastroenteroloji", r"gastroenterology|endoscopy"),
    ("Kardiyoloji", r"cardiology"),
    ("Hemşirelik", r"nursing"),
    ("Biyoistatistik ve halk sağlığı", r"biostatistics|statistics|epidemiology|public health"),
    ("Moleküler ve translasyonel bilimler", r"molecular|immunology|cell biology|genetics|genomics|biochemistry"),
    ("Fizyoterapi ve rehabilitasyon", r"rehabilitation|physiotherapy|physical therapy"),
    ("Palyatif bakım", r"palliative"),
    ("Pediatri", r"pediatrics|paediatrics"),
    ("Enfeksiyon hastalıkları", r"infectious disease|microbiology"),
]
BRANCH_RE = [(name, re.compile(pat, re.I)) for name, pat in BRANCHES]

DEPARTMENT_RE = re.compile(
    r"^(?:Department|Division|Section|Unit|Service|Clinic|Institute|Faculty|School|Chair|Center|Centre)"
    r"\s+of\s+([^,;]+)", re.I)

COUNTRIES = [
    "Turkey", "Türkiye", "Turkiye", "USA", "United States", "UK", "United Kingdom", "England",
    "Scotland", "Wales", "Ireland", "Germany", "France", "Italy", "Spain", "Portugal", "Netherlands",
    "Belgium", "Switzerland", "Austria", "Sweden", "Norway", "Denmark", "Finland", "Poland", "Czech",
    "Hungary", "Romania", "Bulgaria", "Greece", "Russia", "Ukraine", "Israel", "Egypt", "Saudi",
    "Emirates", "Qatar", "Kuwait", "Jordan", "Lebanon", "Iran", "Iraq", "Pakistan", "India",
    "Bangladesh", "Sri Lanka", "Nepal", "China", "Taiwan", "Japan", "Korea", "Singapore", "Malaysia",
    "Thailand", "Vietnam", "Indonesia", "Philippines", "Australia", "New Zealand", "Canada", "Mexico",
    "Brazil", "Argentina", "Chile", "Colombia", "Peru", "South Africa", "Nigeria", "Kenya", "Ethiopia",
    "Morocco", "Tunisia", "Serbia", "Croatia", "Slovenia", "Slovakia", "Lithuania", "Latvia", "Estonia",
    "Georgia", "Armenia", "Azerbaijan", "Kazakhstan", "Uzbekistan", "Mongolia", "Cuba", "Ecuador",
    "Uruguay", "Venezuela", "Oman", "Bahrain", "Libya", "Algeria", "Sudan", "Ghana", "Uganda",
]
COUNTRY_RE = re.compile(
    r"(?:^|[,\s])(" + "|".join(sorted({re.escape(c) for c in COUNTRIES}, key=len, reverse=True))
    + r")(?:[,\s.]|$)", re.I)

MULTI_TEXT = re.compile(
    r"çok merkezli|iki merkezli|üç merkezli|multicent|multi-cent|ulusal|national|"
    r"çok uluslu|multinational|kayıt çalışması|registry|veri tabanı|database|consortium|collaborat", re.I)
SINGLE_TEXT = re.compile(r"tek merkezli|tek merkez|single[- ]cent|single institut|tek kurum", re.I)
SCOPE_TR = {"tek_merkezli": "Tek merkezli", "cok_merkezli": "Çok merkezli"}

NUM = re.compile(r"(?:\d+(?:[.,]\d+)?|[.,]\d+)")
# "%95 GA", "95% CI", "95 GA" gibi güven aralığı kalıpları kart şablonundan gelir.
CI_MARK = re.compile(r"%?\s*95\s*%?\s*(?:GA|CI|Güven\s*aralığı|güven\s*aralığı)\b\.?", re.IGNORECASE)

_ONES = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
         "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _word(n: int) -> str:
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("-" + _ONES[n % 10] if n % 10 else "")
    if n < 1000:
        head = _ONES[n // 100] + " hundred"
        rest = _word(n % 100) if n % 100 else ""
        return f"{head} {rest}".strip()
    return ""


# Özetlerde sayı bazen yazıyla geçiyor ("Thirteen studies"); bu biçim de kabul edilir.
NUM_WORDS = {str(n): _word(n) for n in range(1, 1000) if _word(n)}


def clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def iso_or_empty(value: str) -> str:
    value = (value or "").strip()
    if ISO_DATE.match(value):
        return value
    m = re.match(r"^(\d{4}-\d{2}-\d{2})T", value)
    return m.group(1) if m else ""


# Olgu bildirimlerinde hayvan hastası insan göğüs cerrahisi akışına girmemeli.
# Evcil türlerin yanı sıra egzotik ve çiftlik türleri de kapsanır. Kuş türleri
# bilinçli olarak dışarıda: "bird fancier's lung" insan hastalığıdır.
ANIMAL = re.compile(
    r"\b(cat|dog|feline|canine|puppy|kitten|equine|horse|bovine|cattle|rabbit|ferret|"
    r"macaque|monkey|chimpanzee|civet|viverricula|mink|badger|hamster|guinea pig|"
    r"mouse|mice|rat|swine|porcine|piglet|sheep|goat|camel|llama|alpaca|deer|fox|"
    r"reptile|tortoise|turtle|lizard|snake)\b",
    re.IGNORECASE)

# Veteriner dergideki olgular tür adı geçmese de insan akışına girmez.
VET_JOURNAL = re.compile(
    r"(veterinar|veteriner|animal science|journal of zoo|zoo and wildlife|"
    r"journal of wildlife|avian pathology|poultry science)", re.IGNORECASE)


def is_animal_case(text: str) -> bool:
    return bool(ANIMAL.search(text or ""))


def is_veterinary(journal: str) -> bool:
    return bool(VET_JOURNAL.search(journal or ""))


def is_thoracic(text: str) -> bool:
    return bool(THORACIC.search(text or ""))


def is_surgical(text: str) -> bool:
    return bool(SURGICAL.search(text or ""))


def is_protocol(title: str) -> bool:
    return bool(PROTOCOL.search(title or ""))


def branches_of(affiliations) -> list[str]:
    found = []
    for aff in affiliations:
        hay = aff
        match = DEPARTMENT_RE.match(aff.strip())
        if match:
            hay = match.group(1)
        else:
            parts = [p.strip() for p in aff.split(",")]
            deps = [p for p in parts if DEPARTMENT_RE.match(p)]
            if deps:
                hay = " ".join(deps)
        for name, rx in BRANCH_RE:
            if rx.search(hay) and name not in found:
                found.append(name)
    return found


COUNTRY_CANON = {"usa": "USA", "u.s.a": "USA", "u.s.": "USA", "us": "USA", "uk": "UK",
                 "türkiye": "Turkey", "turkiye": "Turkey"}


def countries_of(affiliations) -> list[str]:
    seen = []
    for aff in affiliations:
        for match in COUNTRY_RE.finditer(aff):
            name = match.group(1).strip()
            # title() kısaltmaları bozuyor (USA -> Usa); kanonik adlar korunur.
            name = COUNTRY_CANON.get(name.lower(), name.title())
            if name not in seen:
                seen.append(name)
    return seen


def scope_of(card: dict) -> str:
    text = " ".join(str(card.get(k) or "") for k in
                    ("designLabel", "summary", "titleTr", "titleOrig", "sample", "comparison"))
    if MULTI_TEXT.search(text):
        return "cok_merkezli"
    if SINGLE_TEXT.search(text):
        return "tek_merkezli"
    return ""


def _canon(token: str) -> str:
    """Sayıyı karşılaştırılabilir tek biçime çevirir: ondalık nokta, baştaki sıfır atılır."""
    t = token.strip().replace(",", ".")
    if t.startswith("."):
        t = "0" + t
    if "." in t:
        whole, frac = t.split(".", 1)
        return f"{whole.lstrip('0') or '0'}.{frac}"
    return t.lstrip("0") or "0"


def _number_forms(token: str) -> set[str]:
    """Bir sayının kabul edilen yazımları: ham, kanonik ve binlik ayırıcısız."""
    raw = token.replace(" ", "")
    forms = {raw, _canon(raw)}
    # "1,500" ve "1.500" binlik ayırıcıdır; kartta "1500" yazılmış olabilir.
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", raw):
        forms.add(raw.replace(",", "").replace(".", ""))
    return forms


def numbers_missing(card: dict, abstract: str) -> list[str]:
    """Karttaki sayılardan özette bulunmayanları döndürür (Türkçe ondalık dahil).

    Özet bir sayı kümesine çevrilir ve karşılaştırma küme üzerinden yapılır.
    Metinde arama yapılmaz: virgülü ondalık ayırıcıya çevirmek "cohort, 57 patients"
    gibi ifadelerde 57'yi ondalık sanıp yanlış uyarı üretiyordu.
    """
    text = abstract or ""
    present: set[str] = set()
    for token in NUM.findall(text):
        present |= _number_forms(token)
    words = " " + re.sub(r"[^a-z]+", " ", text.lower()) + " "
    missing = []
    for field in ("sample", "comparison", "outcomes", "mainResult", "followUp", "dataPeriod"):
        value = str(card.get(field) or "")
        if value.strip().lower().startswith("belirtilmemi"):
            continue
        # "%95 GA" şablonun kendi parçası, kaynaktan gelen bir sayı değil.
        value = CI_MARK.sub(" ", value)
        for token in NUM.findall(value):
            if len(token.replace(".", "")) <= 1 and token not in "012345":
                continue
            # Tam sayı eşleşmesi: özetteki "1500" kartta yazan "15" veya "50" için kanıt sayılmaz.
            if not (_number_forms(token) & present):
                word = NUM_WORDS.get(token.lstrip("0"))
                if word:
                    # "fifty-three", "fifty three" ve "one hundred and five" biçimleri kabul.
                    base = word.replace("-", " ")
                    forms = {word, base, base.replace(" hundred ", " hundred and ")}
                    if any(f" {form} " in words for form in forms):
                        continue
                missing.append(f"{field}:{token}")
    return missing
