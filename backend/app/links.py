"""Link checks done in code: allow-list, lookalikes, shorteners, .apk, Safe Browsing.

Rules that keep this honest:
- A lookup that fails or is skipped is "unknown", never "safe".
- A link that is not on the allow-list is "unknown", not "unsafe".
- Shortened links are resolved only to public hosts (no private or internal addresses).
"""
import ipaddress
import json
import os
import re
import socket
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit

from . import config
from .entities import host_of

_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "allowlist.json")
_data = None

MULTI_SUFFIXES = {
    "co.in", "gov.in", "nic.in", "org.in", "ac.in", "net.in", "res.in", "edu.in", "bank.in",
    "firm.in", "gen.in", "ind.in", "com.au", "co.uk",
}


def data() -> dict:
    global _data
    if _data is None:
        with open(_DATA_PATH, encoding="utf-8") as f:
            _data = json.load(f)
    return _data


def registrable(host: str) -> str:
    labels = host.split(".")
    if len(labels) <= 2:
        return host
    if ".".join(labels[-2:]) in MULTI_SUFFIXES and len(labels) >= 3:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


MAX_LINKS = 5  # each shortened link can cost several seconds to expand; cap the work per message


def _split(url: str):
    """urlsplit that never raises (e.g. 'http://[::1' is a ValueError)."""
    try:
        return urlsplit(url)
    except ValueError:
        return urlsplit("")


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


_LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "5": "s", "@": "a"})


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a or not b:
        return max(len(a), len(b))
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _brand_labels() -> set:
    return {d.split(".")[0] for d in data()["domains"]}


def lookalike_brand(host: str, reg: str):
    """Return the brand a non-allow-listed host seems to imitate, or None."""
    d = data()
    aliases = set(d["brand_aliases"]) | _brand_labels()
    tokens = re.split(r"[-.]", host)
    for tok in tokens:
        if tok in aliases:
            return tok
    label = reg.split(".")[0]
    plain = label.translate(_LEET)
    for brand in _brand_labels():
        if len(brand) < 5:
            continue
        if plain == brand and label != brand:
            return brand
        limit = 1 if len(brand) < 8 else 2
        dist = levenshtein(label, brand)
        if 0 < dist <= limit:
            return brand
    return None


def check_url(url: str) -> dict:
    d = data()
    host = host_of(url)
    reg = registrable(host)
    path = (_split(url).path or "").lower()
    result = {
        "url": url,
        "host": host,
        "registrable": reg,
        "status": "unknown",
        "reasons": [],
        "punycode": "xn--" in host,
        "ip_host": _is_ip(host),
        "apk": path.endswith(".apk"),
        "expanded_to": None,
        "safe_browsing": "unknown",
    }
    if result["ip_host"]:
        result["reasons"].append("ip_address")
    elif host in d["shorteners"] or reg in d["shorteners"]:
        result["status"] = "shortener"
    elif reg in d["domains"] or any(host.endswith("." + s) for s in d["trusted_suffixes"]):
        result["status"] = "allowlisted"
    else:
        brand = lookalike_brand(host, reg)
        if brand:
            result["status"] = "lookalike"
            result["reasons"].append("imitates:" + brand)
    if result["punycode"]:
        result["reasons"].append("punycode")
    if result["apk"]:
        result["reasons"].append("apk_download")
    return result


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: D401 - urllib hook
        return None


def _public_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return bool(infos)


def expand(url: str):
    """Follow up to a few redirects of a shortened link. Returns the final URL or None."""
    if not config.ENABLE_LINK_EXPANSION:
        return None
    opener = urllib.request.build_opener(_NoRedirect)
    current = url
    for _ in range(config.LINK_MAX_HOPS):
        if _split(current).scheme not in ("http", "https") or not _public_host(host_of(current)):
            return None
        req = urllib.request.Request(current, method="HEAD", headers={"User-Agent": "AsliYaNakli/0.1"})
        try:
            opener.open(req, timeout=config.LINK_TIMEOUT_SECONDS)
            return current
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308):
                loc = e.headers.get("Location")
                if not loc:
                    return None
                current = urljoin(current, loc)
                continue
            return current
        except Exception:
            return None
    return current


def safe_browsing_lookup(urls: list, key: str):
    """Return (flagged_urls, ok). ok=False means the lookup did not run or failed."""
    if not key or not urls:
        return set(), False
    body = json.dumps({
        "client": {"clientId": "asli-ya-nakli", "clientVersion": "0.1"},
        "threatInfo": {
            "threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE", "POTENTIALLY_HARMFUL_APPLICATION"],
            "platformTypes": ["ANY_PLATFORM"],
            "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": u} for u in urls],
        },
    }).encode()
    req = urllib.request.Request(
        "https://safebrowsing.googleapis.com/v4/threatMatches:find?key=" + key,
        data=body, headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=config.LINK_TIMEOUT_SECONDS) as resp:
            payload = json.loads(resp.read().decode())
    except Exception:
        return set(), False
    return {m["threat"]["url"] for m in payload.get("matches", [])}, True


def check_links(urls: list, safe_browsing_key: str = "") -> list:
    results = []
    for url in urls[:MAX_LINKS]:
        r = check_url(url)
        if r["status"] == "shortener":
            final = expand(url)
            if final and final != url:
                inner = check_url(final)
                r["expanded_to"] = final
                r["apk"] = r["apk"] or inner["apk"]
                r["reasons"] += ["shortened"] + inner["reasons"]
                r["punycode"] = r["punycode"] or inner["punycode"]
                if inner["status"] != "shortener":
                    r["status"] = inner["status"]
        results.append(r)
    to_check = [r["expanded_to"] or r["url"] for r in results]
    flagged, ok = safe_browsing_lookup(to_check, safe_browsing_key)
    for r, target in zip(results, to_check):
        if ok:
            r["safe_browsing"] = "flagged" if target in flagged else "not_listed"
    return results
