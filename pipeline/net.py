"""Önbellekli, paralel HTTP katmanı.

Eski hatta her istek sıralı ve beklemesizdi: PubMed'in ~8 sn yanıt süresiyle
58 dergi + kapsama sorguları tek başına 30 dakikayı aşıyordu. Burada aynı istek
disk önbelleğinden döner, bağımsız istekler eşzamanlı gider.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from config import CACHE, CACHE_TTL, HTTP_WORKERS

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
UA = "ToraksLit/2.0 (literatur takibi; mailto:literatur@example.org)"

class HostLimit:
    def __init__(self, interval: float, concurrent: int):
        self.interval = interval
        self.next_request = 0.0
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(concurrent)

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            delay = max(0.0, self.next_request - now)
            if delay:
                time.sleep(delay)
            self.next_request = time.monotonic() + self.interval


HOST_LIMITS = {
    "eutils.ncbi.nlm.nih.gov": HostLimit(0.5, 3),
    "api.crossref.org": HostLimit(1.1, 1),
}


def _cache_path(key: str) -> Path:
    return CACHE / (hashlib.sha1(key.encode()).hexdigest() + ".txt")


def get(url: str, params: dict | None = None, *, ttl: int = CACHE_TTL, tries: int = 4,
        headers: dict | None = None, force: bool = False) -> str:
    """GET isteği; sonuç diske yazılır. ttl=0 önbelleği atlar."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    path = _cache_path(url)
    if not force and ttl and path.exists() and time.time() - path.stat().st_mtime < ttl:
        return path.read_text(encoding="utf-8")
    parsed = urllib.parse.urlsplit(url)
    key = os.environ.get("NCBI_API_KEY", "").strip()
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    request_url = url
    if key and parsed.scheme == "https" and parsed.hostname == "eutils.ncbi.nlm.nih.gov":
        request_query = [(name, value) for name, value in query if name.lower() != "api_key"]
        request_query.append(("api_key", key))
        request_url = urllib.parse.urlunsplit((
            parsed.scheme, parsed.netloc, parsed.path, urllib.parse.urlencode(request_query), parsed.fragment
        ))
    safe_query = urllib.parse.urlencode([
        (name, "[gizli]" if name.lower() == "api_key" else value)
        for name, value in query
    ])
    safe_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, safe_query, ""))
    hdrs = {"User-Agent": UA, "Accept": "application/json, application/xml, text/xml, */*"}
    hdrs.update(headers or {})
    last = None
    limit = HOST_LIMITS.get(urllib.parse.urlsplit(url).hostname or "")
    for i in range(tries):
        try:
            req = urllib.request.Request(request_url, headers=hdrs)
            if limit:
                with limit.slots:
                    limit.wait()
                    with urllib.request.urlopen(req, timeout=120) as r:
                        body = r.read().decode("utf-8", "replace")
            else:
                with urllib.request.urlopen(req, timeout=120) as r:
                    body = r.read().decode("utf-8", "replace")
            if ttl:
                path.write_text(body, encoding="utf-8")
            return body
        except Exception as exc:  # ağ hatası: artan bekleme
            if isinstance(exc, urllib.error.HTTPError):
                exc.close()
            last = exc
            if i < tries - 1:
                time.sleep(1.5 * (i + 1))
    if request_url != url or any(name.lower() == "api_key" for name, _ in query):
        detail = type(last).__name__
        if isinstance(last, urllib.error.HTTPError):
            detail += f" HTTP {last.code}"
    else:
        detail = str(last)
    raise RuntimeError(f"istek başarısız: {safe_url} ({detail})") from None


def pmap(fn, items, workers: int | None = None):
    """Sırayı koruyan paralel map."""
    items = list(items)
    if not items:
        return []
    with ThreadPoolExecutor(max_workers=workers or HTTP_WORKERS) as pool:
        return list(pool.map(fn, items))


MAX_PMIDS = 5000
EFETCH_CHUNK = 200


def esearch(term: str, retmax: int = 400, *, complete: bool = True, **extra) -> list[str]:
    """PMID listesi. Sonuç retmax'tan çoksa retstart ile sayfalanır (üst sınır MAX_PMIDS)."""
    ids: list[str] = []
    total = 0
    while True:
        params = {"db": "pubmed", "term": term, "retmax": retmax, "retstart": len(ids), "retmode": "json"}
        params.update(extra)
        result = json.loads(get(f"{EUTILS}/esearch.fcgi", params))["esearchresult"]
        page = result.get("idlist", [])
        total = int(result.get("count", 0))
        if len(set(page)) != len(page) or set(ids).intersection(page):
            raise RuntimeError("PubMed sorgusu yinelenen PMID döndürdü; sonuçlar eksik olabilir")
        ids.extend(page)
        if not complete or not page or len(ids) >= total or len(ids) >= MAX_PMIDS:
            break
    if complete and total > len(ids):
        raise RuntimeError(f"PubMed sorgusu eksik: {total} sonuçtan {len(ids)} PMID alındı "
                           f"(üst sınır {MAX_PMIDS})")
    return ids


def esearch_count(term: str, **extra) -> int:
    params = {"db": "pubmed", "term": term, "retmax": 0, "retmode": "json"}
    params.update(extra)
    data = json.loads(get(f"{EUTILS}/esearch.fcgi", params))
    return int(data["esearchresult"].get("count", 0))


def efetch(pmids) -> ET.Element | None:
    """PMID listesini parçalara bölerek getirir; tek istekte yüzlerce kimlik 414 hatası verir."""
    pmids = [p for p in pmids if p]
    if not pmids:
        return None
    root = None
    for group in chunks(pmids, EFETCH_CHUNK):
        xml = get(f"{EUTILS}/efetch.fcgi", {"db": "pubmed", "id": ",".join(group), "retmode": "xml"})
        try:
            part = ET.fromstring(xml)
        except ET.ParseError as exc:
            raise RuntimeError("PubMed geçersiz XML döndürdü; kayıtlar eksik olabilir") from exc
        if root is None:
            root = part
        else:
            root.extend(list(part))
    return root


def chunks(items, size):
    for i in range(0, len(items), size):
        yield items[i:i + size]
