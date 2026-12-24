#!/usr/bin/env python3
"""Society guideline/news watch for the GI & Hepatology Weekly Digest.

Sources: reverse-engineered public society APIs (lesterppo/
gi-societies-data-endpoints). Stdlib only, fail-soft per society:
a blocked/flaky society never breaks the digest. Items are metadata
+ links only; full guidelines must be read before clinical use.
"""
import html, json, os, re, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36",
      "Accept": "application/json"}
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state", "society_seen.json")
WINDOW_DAYS = int(os.environ.get("SOCIETY_WINDOW_DAYS", "21"))

# (label, url template) — GREEN routes only, verified 2026-12-25
WP = [
    ("AGA", "https://gastro.org/wp-json/wp/v2/clinical-guidance?per_page=10&orderby=date&order=desc&_fields=date,title,link"),
    ("EASL", "https://easl.eu/wp-json/wp/v2/search?search=guideline&per_page=10"),
    ("DGVS", "https://www.dgvs.de/wp-json/wp/v2/guideline?per_page=10&orderby=date&order=desc&_fields=date,title,link"),
    ("INASL", "https://inasl.org.in/wp-json/wp/v2/clinical_guidelines?per_page=10&orderby=date&order=desc&_fields=date,title,link"),
    ("HKIBDS", "https://hkibds.org/wp-json/wp/v2/posts?per_page=5&orderby=date&order=desc&_fields=date,title,link"),
    ("HKSGE", "https://hksge.org/wp-json/wp/v2/news_letter_contents?per_page=5&orderby=date&order=desc&_fields=date,title,link"),
    ("NASPGHAN", "https://naspghan.org/wp-json/wp/v2/search?search=guideline&per_page=10"),
    ("SRGH", "https://srgh.ro/wp-json/wp/v2/search?search=ghid&per_page=10"),
    ("JSGE", "https://www.jsge.or.jp/wp-json/wp/v2/conference_post?per_page=5&orderby=date&order=desc&_fields=date,title,link"),
    ("THASL", "https://thasl.org/wp-json/wp/v2/posts?per_page=5&orderby=date&order=desc&_fields=date,title,link"),
    ("APSDE", "https://www.apsde.org/wp-json/wp/v2/posts?per_page=5&orderby=date&order=desc&_fields=date,title,link"),
    ("SAGE", "https://sage.org.ar/wp-json/wp/v2/posts?per_page=5&orderby=date&order=desc&_fields=date,title,link"),
    ("PTG-E", "https://ptg-e.org.pl/wp-json/wp/v2/search?search=wytyczne&per_page=10"),
    ("TGD", "https://tgd.org.tr/wp-json/wp/v2/posts?per_page=5&orderby=date&order=desc&_fields=date,title,link"),
    ("SPG", "https://www.spg.pt/wp-json/wp/v2/posts?per_page=5&orderby=date&order=desc&_fields=date,title,link"),
    ("HSG", "https://www.hsg.gr/wp-json/wp/v2/posts?per_page=5&orderby=date&order=desc&_fields=date,title,link"),
    ("VVGE", "https://www.vvge.be/wp-json/wp/v2/posts?per_page=5&orderby=date&order=desc&_fields=date,title,link"),
]

def _get(url):
    url = urllib.parse.quote(url, safe=":/?&=[]@!$'()*+,;~%")
    last = None
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:
            last = e
    raise last

def _clean(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()

def fetch_society_items(window_days=WINDOW_DAYS):
    cutoff = datetime.now(timezone.utc) - timedelta(days=window_days)
    items, errors = [], []
    for label, url in WP:
        try:
            for row in _get(url) or []:
                title = _clean((row.get("title") or {}).get("rendered") if isinstance(row.get("title"), dict) else row.get("title"))
                link = row.get("link") or row.get("url") or ""
                date = (row.get("date") or "")[:10]
                if not title or not link:
                    continue
                if not date and not re.search(r"clinical practice guideline|guideline.*20\d\d", title, re.I):
                    continue  # undated search noise
                if date:
                    try:
                        if datetime.fromisoformat(date).replace(tzinfo=timezone.utc) < cutoff:
                            continue
                    except ValueError:
                        pass
                items.append({"society": label, "title": title, "url": link, "date": date})
        except Exception as e:  # fail-soft per society
            errors.append(f"{label}: {type(e).__name__}")
    # CSGE Laravel API (HAR-mapped, replay-verified)
    try:
        d = _get("https://www.csge.org.cn/api/guide/list?page=1&per_page=10")
        for row in (d.get("data") or {}).get("data") or []:
            date = (row.get("created_at") or "")[:10]
            if date and datetime.fromisoformat(date).replace(tzinfo=timezone.utc) < cutoff:
                continue
            items.append({"society": "CSGE", "title": _clean(row.get("title")),
                          "url": f"https://www.csge.org.cn/guide/detail/{row.get('id')}", "date": date})
    except Exception as e:
        errors.append(f"CSGE: {type(e).__name__}")
    # AASLD Drupal JSON:API
    try:
        d = _get("https://www.aasld.org/jsonapi/node/practice_guidelines_child?"
                 "sort=-created&page[limit]=10&fields[node--practice_guidelines_child]=title,created,path")
        for row in d.get("data") or []:
            a = row.get("attributes") or {}
            date = (a.get("created") or "")[:10]
            if date and datetime.fromisoformat(date).replace(tzinfo=timezone.utc) < cutoff:
                continue
            alias = ((a.get("path") or {}).get("alias") or "")
            items.append({"society": "AASLD", "title": _clean(a.get("title")),
                          "url": "https://www.aasld.org" + alias if alias else "https://www.aasld.org",
                          "date": date})
    except Exception as e:
        errors.append(f"AASLD: {type(e).__name__}")
    # ASGE Sitefinity OData ($select mandatory)
    try:
        d = _get("https://www.asge.org/api/default/practiceguidelines?"
                 "$select=Title,PublicationDate,UrlName&$orderby=PublicationDate desc&$top=10")
        for row in d.get("value") or []:
            date = (row.get("PublicationDate") or "")[:10]
            if date and datetime.fromisoformat(date).replace(tzinfo=timezone.utc) < cutoff:
                continue
            items.append({"society": "ASGE", "title": _clean(row.get("Title")),
                          "url": "https://www.asge.org" + ("/" + row["UrlName"].lstrip("/") if row.get("UrlName") else ""),
                          "date": date})
    except Exception as e:
        errors.append(f"ASGE: {type(e).__name__}")
    # ESGE page JSON: guideline titles embedded in page content
    try:
        d = _get("https://www.esge.com/api/live/pages/guidelines")
        text = json.dumps(d, ensure_ascii=False)
        for title in sorted(set(re.findall(r"ESGE [^\"]{10,110}Guideline[^\"]{0,40}", text)))[:5]:
            items.append({"society": "ESGE", "title": _clean(title),
                          "url": "https://www.esge.com/guidelines", "date": ""})
    except Exception as e:
        errors.append(f"ESGE: {type(e).__name__}")
    seen_urls, uniq = set(), []
    for it in sorted(items, key=lambda x: x["date"], reverse=True):
        if it["url"] not in seen_urls:
            seen_urls.add(it["url"]); uniq.append(it)
    return uniq, errors

def _load_seen():
    try:
        return set(json.load(open(STATE)))
    except Exception:
        return set()

def society_section(mark_seen=True):
    """Markdown section of NEW society items, or '' if none. Never raises."""
    try:
        items, errors = fetch_society_items()
        seen = _load_seen()
        fresh = [i for i in items if i["url"] not in seen]
        if mark_seen and fresh:
            os.makedirs(os.path.dirname(STATE), exist_ok=True)
            json.dump(sorted(seen | {i["url"] for i in fresh}), open(STATE, "w"))
        if not fresh:
            return ""
        lines = ["", "## Society guideline watch",
                 "_New society guideline/news items (metadata + links; read the full guideline before clinical use)._", ""]
        for i in fresh[:15]:
            lines.append(f"- **{i['society']}** {i['date']} [{i['title']}]({i['url']})")
        if errors:
            lines.append(f"\n_Sources unavailable this run: {', '.join(errors)}._")
        return "\n".join(lines)
    except Exception:
        return ""

if __name__ == "__main__":
    items, errors = fetch_society_items()
    print(f"{len(items)} item(s), errors={errors}")
    for i in items:
        print(i["society"], i["date"], i["title"][:80])
