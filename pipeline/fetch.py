"""Kaynak toplama: PubMed, ClinicalTrials.gov, Crossref/RSS, PMC ve yazar/kurum.

Üç eski betik (fetch_pubmed, fetch_trials, fetch_external) ile enrich_meta ve
scope_tags içindeki efetch çağrıları burada birleşti; hepsi önbellekli ve paralel.
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from datetime import date
from email.utils import parsedate_to_datetime

import affil
import journals
import net
import rolling
import rules
from config import WORK

MONTHS = {name: i for i, name in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

TOPIC_QUERY = """(("Thoracic Surgery"[MeSH] OR "Thoracic Surgical Procedures"[MeSH] OR "Pneumonectomy"[MeSH]
  OR "Thoracoscopy"[MeSH] OR "Lung Transplantation"[MeSH] OR "Esophagectomy"[MeSH]
  OR "Mediastinal Neoplasms/surgery"[MeSH] OR "Thoracic Injuries"[MeSH]
  OR "Thoracic Wall/surgery"[MeSH] OR "Lung Neoplasms/surgery"[MeSH]
  OR "Robotic Surgical Procedures"[MeSH] OR "Tracheal Diseases/surgery"[MeSH])
 OR (lobectomy[tiab] OR segmentectomy[tiab] OR pneumonectomy[tiab] OR "sleeve resection"[tiab]
  OR uniportal[tiab] OR "video-assisted thoracoscopic"[tiab] OR VATS[tiab] OR RATS[tiab]
  OR thymectomy[tiab] OR thymoma[tiab] OR esophagectomy[tiab] OR "chest wall resection"[tiab]
  OR empyema[tiab] OR decortication[tiab] OR "lung transplant"[tiab] OR "tracheal resection"[tiab]
  OR "diaphragmatic hernia"[tiab] OR "rib fracture"[tiab] OR "surgical stabilization"[tiab]
  OR "air leak"[tiab] OR "enhanced recovery"[tiab]))"""

TRIAL_TERMS = ('thoracoscopic OR lobectomy OR segmentectomy OR pneumonectomy OR esophagectomy '
               'OR thymectomy OR "lung transplant" OR empyema OR decortication OR "chest wall" '
               'OR "rib fracture" OR "thoracic surgery" OR "tracheal resection" OR "diaphragmatic hernia"')
TRIAL_FIELDS = ("NCTId,BriefTitle,OfficialTitle,Phase,OverallStatus,StudyFirstPostDate,"
                "ResultsFirstPostDate,LastUpdatePostDate,EnrollmentCount,PrimaryOutcomeMeasure,"
                "LeadSponsorName,LocationCountry,StudyType")


# ---------------------------------------------------------------- PubMed
def iso_date(year, month="", day="") -> str:
    year = (year or "").strip()
    if not re.fullmatch(r"\d{4}", year):
        return ""
    month = (month or "").strip()
    if not month:
        return year
    idx = int(month) if month.isdigit() else MONTHS.get(month[:3].lower(), 0)
    if not 1 <= idx <= 12:
        return year
    out = f"{year}-{idx:02d}"
    if (day or "").strip().isdigit():
        try:
            out += f"-{date(int(year), idx, int(day)).day:02d}"
        except ValueError:
            pass  # 2024-02-31 gibi takvimde olmayan gün yazılmaz
    return out


def _text(el, path) -> str:
    node = el.find(path) if el is not None else None
    return "".join(node.itertext()).strip() if node is not None else ""


def _parse_articles(root: ET.Element) -> list[dict]:
    records = []
    for art in root.iter("PubmedArticle"):
        medline = art.find("MedlineCitation")
        article = medline.find("Article") if medline is not None else None
        journal = article.find("Journal") if article is not None else None
        pmid = _text(medline, "PMID")
        title = _text(article, "ArticleTitle")
        abstract_parts = []
        for block in (article.iter("AbstractText") if article is not None else []):
            label = block.get("Label") or ""
            body = "".join(block.itertext()).strip()
            if body:
                abstract_parts.append(f"{label}: {body}" if label else body)
        doi = ""
        issns = []
        for aid in (art.iter("ArticleId")):
            if aid.get("IdType") == "doi" and aid.text:
                doi = aid.text.strip()
        for issn in (art.iter("ISSN")):
            if issn.text and issn.text.strip() not in issns:
                issns.append(issn.text.strip())
        pubdate = ""
        if journal is not None:
            pd = journal.find("JournalIssue/PubDate")
            if pd is not None:
                pubdate = iso_date(_text(pd, "Year"), _text(pd, "Month"), _text(pd, "Day"))
        article_date = ""
        ad = article.find("ArticleDate") if article is not None else None
        if ad is not None:
            article_date = iso_date(_text(ad, "Year"), _text(ad, "Month"), _text(ad, "Day"))
        entry = ""
        for stamp in art.iter("PubMedPubDate"):
            if stamp.get("PubStatus") == "entrez":
                entry = iso_date(_text(stamp, "Year"), _text(stamp, "Month"), _text(stamp, "Day"))
        authors = []
        for a in (article.iter("Author") if article is not None else []):
            last = _text(a, "LastName")
            if last:
                authors.append(f"{last} {_text(a, 'Initials')}".strip())
        records.append({
            "pmid": pmid,
            "title": title,
            "journal": _text(journal, "Title"),
            "abbrev": _text(journal, "ISOAbbreviation"),
            "issns": issns,
            "abstract": "\n".join(abstract_parts),
            "doi": doi,
            "pubdate": pubdate,
            "article_date": article_date,
            "entry_date": entry,
            "pubtypes": [p.text for p in art.iter("PublicationType") if p.text],
            "language": _text(article, "Language"),
            "authors": authors,
            "volume": _text(journal, "JournalIssue/Volume"),
            "issue": _text(journal, "JournalIssue/Issue"),
            "pages": _text(article, "Pagination/MedlinePgn"),
        })
    return records


def pubmed(start: str, end: str, keep_start: str = "", *, merge_previous: bool = True) -> dict:
    """Dergi ISSN taraması + liste dışı konu sorgusu; kayıtlar tekilleştirilir.

    Günlük kadansta `start` son 24 saati gösterir, `keep_start` ise sayının
    kapsadığı 7 günlük pencerenin başıdır. Önceki koşunun kayıtları bu
    pencerede tutulur, yeni kayıtlar üzerine eklenir; böylece her gün bir
    hafta yeniden taranmaz.
    """
    window = f'("{start}"[edat] : "{end}"[edat])'

    def scan(row):
        # ISSN koşulu bir kez kurulur; sorgu ve boş denetimi aynı metni kullanır.
        clause = journals.issn_clause(row)
        term = f"({clause}) AND {window}" if clause else ""
        return row["journal"], (net.esearch(term) if term else [])

    per_journal = dict(net.pmap(scan, journals.rows()))

    topic_ids = net.esearch(f"{TOPIC_QUERY} AND {window}", retmax=1000)
    # Sıra korunur (küme değil sözlük): aynı girdi her koşuda aynı sayıyı üretir.
    listed_order = list(dict.fromkeys(pid for ids in per_journal.values() for pid in ids))
    listed_ids = set(listed_order)
    extra = [pid for pid in topic_ids if pid not in listed_ids]
    all_ids = listed_order + extra
    owner = {}
    for name, ids in per_journal.items():
        for pid in ids:
            owner.setdefault(pid, name)

    def fetch_chunk(chunk):
        root = net.efetch(chunk)
        parsed = _parse_articles(root) if root is not None else []
        missing = set(chunk) - {record["pmid"] for record in parsed}
        if missing:
            raise RuntimeError(f"PubMed {len(missing)} kayıt için ayrıntı döndürmedi "
                               f"(ör. {', '.join(sorted(missing)[:5])})")
        return parsed

    records = []
    for part in net.pmap(fetch_chunk, list(net.chunks(all_ids, 150))):
        records.extend(part)
    for rec in records:
        rec["from_journal_list"] = rec["pmid"] in listed_ids
        rec["list_journal"] = owner.get(rec["pmid"], "")

    previous = []
    if keep_start and merge_previous and (WORK / "pubmed.json").exists():
        previous = json.loads((WORK / "pubmed.json").read_text(encoding="utf-8"))["records"]
        if not isinstance(previous, list):
            raise ValueError("PubMed önceki kayıtları geçersiz")
    records = rolling.merge(previous, records, "pmid",
                            lambda r: r.get("entry_date") or r.get("pubdate") or "",
                            keep_start, buffer_days=1)
    payload = {"window": [keep_start or start, end], "scanWindow": [start, end],
               "per_journal": per_journal, "records": records}
    (WORK / "pubmed.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return payload


# ---------------------------------------------------------------- ClinicalTrials.gov
def trials(start: str, end: str, keep_start: str = "") -> list[dict]:
    def query(advanced: str, trigger: str):
        params = {"query.term": TRIAL_TERMS, "filter.advanced": advanced,
                  "pageSize": "200", "fields": TRIAL_FIELDS}
        studies = []
        seen_tokens = set()
        while True:
            data = json.loads(net.get("https://clinicaltrials.gov/api/v2/studies", params))
            studies.extend(data.get("studies", []))
            token = data.get("nextPageToken")
            if not token:
                break
            if token in seen_tokens:
                raise RuntimeError("ClinicalTrials.gov aynı sayfa işaretini tekrar döndürdü")
            seen_tokens.add(token)
            params["pageToken"] = token
        out = []
        for study in studies:
            p = study.get("protocolSection", {})
            ident = p.get("identificationModule", {})
            status = p.get("statusModule", {})
            design = p.get("designModule", {})
            outcomes = p.get("outcomesModule", {}).get("primaryOutcomes", [])
            countries = []
            for loc in p.get("contactsLocationsModule", {}).get("locations", []):
                country = loc.get("country")
                if country and country not in countries:
                    countries.append(country)
            out.append({
                "nct": ident.get("nctId"),
                "title": ident.get("briefTitle") or ident.get("officialTitle") or "",
                "phase": ", ".join(design.get("phases") or []) or "belirtilmemiş",
                "status": status.get("overallStatus", ""),
                "firstPost": (status.get("studyFirstPostDateStruct") or {}).get("date", ""),
                "resultsPost": (status.get("resultsFirstPostDateStruct") or {}).get("date", ""),
                "lastUpdatePost": (status.get("lastUpdatePostDateStruct") or {}).get("date", ""),
                "enrollment": str((design.get("enrollmentInfo") or {}).get("count", "") or ""),
                "primary": outcomes[0].get("measure", "") if outcomes else "",
                "sponsor": (p.get("sponsorCollaboratorsModule", {}).get("leadSponsor") or {}).get("name", ""),
                "countries": countries[:3],
                "type": design.get("studyType", ""),
                "trigger": trigger,
            })
        return out

    merged = {}
    for batch in net.pmap(lambda args: query(*args), [
        (f"AREA[StudyFirstPostDate]RANGE[{start},{end}]", "new"),
        (f"AREA[ResultsFirstPostDate]RANGE[{start},{end}]", "results"),
        (f"AREA[LastUpdatePostDate]RANGE[{start},{end}]", "updated"),
    ]):
        for item in batch:
            merged.setdefault(item["nct"], item)
    previous = []
    if keep_start and (WORK / "trials_raw.json").exists():
        previous = json.loads((WORK / "trials_raw.json").read_text(encoding="utf-8"))
        if not isinstance(previous, list):
            raise ValueError("ClinicalTrials önceki kayıtları geçersiz")
    result = rolling.merge(previous, list(merged.values()), "nct",
                           lambda t: max(t.get("firstPost") or "", t.get("resultsPost") or "",
                                         t.get("lastUpdatePost") or ""),
                           keep_start, buffer_days=1)
    (WORK / "trials_raw.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def trial_relevant(trial: dict) -> bool:
    """Başlık torasik cerrahi işareti taşımalı; diğer branşlar elenir. Sabit NCT listesi yok."""
    title = trial.get("title", "") or ""
    return bool(rules.TRIAL_INCLUDE.search(title)) and not rules.TRIAL_EXCLUDE.search(title)


# ---------------------------------------------------------------- Crossref / RSS
def _crossref(row: dict, start: str, end: str) -> list[dict]:
    issn = (row.get("issn") or "").strip()
    if not issn:
        return []
    out, seen = [], set()
    for basis, date_field, filt in (
        ("online yayın", "published-online", f"from-online-pub-date:{start},until-online-pub-date:{end}"),
        ("basılı yayın", "published-print", f"from-print-pub-date:{start},until-print-pub-date:{end}"),
    ):
        fields = "DOI,title,author,container-title,created,published,published-online,published-print,type,URL"
        if row.get("metadata_only") != "true":
            fields += ",abstract"
        params = {"filter": filt, "rows": 100, "select": fields, "offset": 0}
        items = []
        total = None
        while total is None or len(items) < total:
            data = json.loads(net.get(f"https://api.crossref.org/journals/{issn}/works", params, ttl=24 * 3600))
            message = data["message"]
            if total is None:
                total = message["total-results"]
            elif total != message["total-results"]:
                raise RuntimeError("Crossref sonuç sayısı sayfalar arasında değişti")
            page = message["items"]
            if (not page and len(items) < total) or len(items) + len(page) > total:
                raise RuntimeError(f"Crossref sonuçları eksik veya tutarsız: {total} kayıttan "
                                   f"{len(items)} kayıt alındı")
            items.extend(page)
            params["offset"] = len(items)
        for item in items:
            doi = (item.get("DOI") or "").lower()
            title = rules.clean((item.get("title") or [""])[0])
            if not doi or doi in seen or not title:
                continue
            seen.add(doi)
            names, affs = [], []
            for author in item.get("author") or []:
                name = " ".join(x for x in [author.get("family"), author.get("given")] if x)
                if name:
                    names.append(name)
                for aff in author.get("affiliation") or []:
                    if aff.get("name"):
                        affs.append(affil.clean(aff["name"]))
            uniq = list(dict.fromkeys(a for a in affs if a))
            turkey, evidence = affil.is_turkey(uniq)
            parts = ((item.get(date_field) or item.get("published") or {}).get("date-parts") or [[None]])[0]
            out.append({
                "id": "doi:" + doi, "source": "crossref", "dateBasis": basis,
                "journal": row["journal"], "title": title,
                "abstract": "" if row.get("metadata_only") == "true"
                else rules.clean(item.get("abstract") or "")[:2600],
                "doi": item.get("DOI"), "url": f"https://doi.org/{item.get('DOI')}",
                "date": "-".join(f"{p:02d}" if i else str(p) for i, p in enumerate(parts) if p),
                "authors": affil.display_authors(names),
                "institutions": affil.display_institutions(uniq),
                "turkey": turkey, "turkeyEvidence": evidence,
                "pubtypes": [item.get("type") or ""],
            })
    return out


def _rss(row: dict, start: str, end: str) -> list[dict]:
    root = ET.fromstring(net.get(row["feed_url"], ttl=6 * 3600))
    out = []
    for item in root.iter("item"):
        title = rules.clean(item.findtext("title") or "")
        if not title:
            continue
        link = (item.findtext("link") or "").strip()
        desc = rules.clean(item.findtext("description") or "")
        doi_match = re.search(r"10\.\d{4,9}/[^\s\"<]+", link + " " + desc)
        doi = doi_match.group(0).rstrip(".,;)") if doi_match else ""
        raw_date = rules.clean(item.findtext("pubDate") or "")
        try:
            entry_date = parsedate_to_datetime(raw_date).date()
            if not (date.fromisoformat(start) <= entry_date
                    <= date.fromisoformat(end)):
                continue
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"RSS kaydının tarihi okunamadı: {row['journal']}") from exc
        out.append({
            "id": "rss:" + (doi or link or title)[:120], "source": "rss", "dateBasis": "RSS",
            "journal": row["journal"], "title": title, "abstract": desc[:1200], "doi": doi,
            "url": link, "date": entry_date.isoformat(),
            "authors": rules.clean(item.findtext("{http://purl.org/dc/elements/1.1/}creator") or "")
            or "belirtilmemiş",
            "institutions": [], "turkey": False, "turkeyEvidence": "",
            "pubtypes": ["Journal Article"],
        })
    return out


def external(start: str, end: str, keep_start: str = "", *, merge_previous: bool = True) -> dict:
    rows = [r for r in journals.source_map().values() if r.get("source") in ("crossref", "rss")]

    def one(row):
        try:
            got = _crossref(row, start, end) if row["source"] == "crossref" else _rss(row, start, end)
            return got, {"journal": row["journal"], "source": row["source"], "records": len(got)}
        except Exception as exc:
            return [], {"journal": row["journal"], "source": row["source"],
                        "error": f"{type(exc).__name__}: {exc}"}

    records, report = [], []
    for got, line in net.pmap(one, rows):
        records.extend(got)
        report.append(line)
    unique, seen = [], set()
    for rec in records:
        key = (rec.get("doi") or "").lower() or rec["title"].lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(rec)
    previous = []
    if keep_start and merge_previous and (WORK / "external.json").exists():
        previous = json.loads((WORK / "external.json").read_text(encoding="utf-8"))["records"]
        if not isinstance(previous, list):
            raise ValueError("PubMed dışı önceki kayıtlar geçersiz")
    unique = rolling.merge(previous, unique, "id", lambda r: r.get("date") or "",
                           keep_start, buffer_days=1)
    payload = {"window": [keep_start or start, end], "scanWindow": [start, end],
               "records": unique, "report": report}
    (WORK / "external.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return payload


# ---------------------------------------------------------------- PMC ve yazar/kurum
def pmc_ids(pmids) -> dict[str, str]:
    def chunk(part):
        root = net.efetch(part)
        found = {}
        if root is None:
            return found
        for art in root.iter("PubmedArticle"):
            pmid = art.findtext("MedlineCitation/PMID") or ""
            for aid in art.iter("ArticleId"):
                if aid.get("IdType") == "pmc" and aid.text:
                    found[pmid] = aid.text.strip()
        return found

    out = {}
    for part in net.pmap(chunk, list(net.chunks(sorted(set(pmids)), 120))):
        out.update(part)
    return out


def author_meta(pmids) -> dict[str, dict]:
    def chunk(part):
        root = net.efetch(part)
        found = {}
        if root is None:
            return found
        for art in root.iter("PubmedArticle"):
            pmid = art.findtext("MedlineCitation/PMID") or ""
            article = art.find("MedlineCitation/Article")
            if article is None:
                continue
            names, affs = [], []
            for author in article.iter("Author"):
                last = author.findtext("LastName") or ""
                collective = author.findtext("CollectiveName") or ""
                if last:
                    names.append(f"{last} {author.findtext('Initials') or ''}".strip())
                elif collective:
                    names.append(collective)
                for info in author.iter("AffiliationInfo"):
                    text = "".join(info.itertext())
                    if text.strip():
                        affs.append(affil.clean(text))
            uniq = list(dict.fromkeys(a for a in affs if a))
            turkey, evidence = affil.is_turkey(uniq)
            found[pmid] = {
                "authors": affil.display_authors(names),
                "authorCount": len(names),
                "institutions": affil.display_institutions(uniq),
                "affiliations": uniq,
                "turkey": turkey,
                "turkeyEvidence": evidence,
            }
        return found

    path = WORK / "meta.json"
    meta = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    # Yalnızca bellekte olmayan kayıtlar için ağa çıkılır; eski kayıtlar korunur.
    missing = [p for p in sorted(set(pmids)) if p not in meta]
    if missing:
        for part in net.pmap(chunk, list(net.chunks(missing, 150))):
            meta.update(part)
        path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  yazar/kurum: {len(meta)} kayıt ({len(missing)} yeni)")
    return meta
