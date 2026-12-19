#!/usr/bin/env python3
"""Weekly Google Scholar alert pipeline: fetch -> parse -> classify -> enrich -> render docs.

Usage:
    python weekly.py --date 2026-12-05 [--since 2026-11-29] [--mail-days 8]

Writes D:/Academics/学术动态/<date>/00..04-*.md and papers_final.json under _data/<date>/.
Intros/keywords are added afterwards by an agent pass (see _tools/4b, 5, 6).
"""
import argparse, datetime as dt, difflib, glob, html as htmllib, json, os, re, subprocess
import sys, tempfile, time, unicodedata, urllib.parse, urllib.request
from collections import Counter, OrderedDict

H = os.path.expanduser("~/AppData/Local/hermes/bin/himalaya.exe")
ROOT = r"D:\Academics\学术动态"
TOOLS = os.path.join(ROOT, "_tools")
DATA_ROOT = os.path.join(ROOT, "_data")


def sh(*args, **kw):
    # himalaya must reach Gmail through the local proxy; ambient env is not always set
    env = dict(os.environ)
    env.setdefault("HTTPS_PROXY", "socks5h://127.0.0.1:19828")
    env.setdefault("ALL_PROXY", "socks5h://127.0.0.1:19828")
    kw.setdefault("env", env)
    return subprocess.run(args, capture_output=True, **kw)


# Windows' WinINET proxy (HKCU ...Internet Settings\ProxyServer) is read by urllib, so when the
# local proxy is down every request dies as "SSL: UNEXPECTED_EOF_WHILE_READING". Our HTTP calls
# talk to arXiv/OpenAlex directly, so keep a proxy-free opener for all of them.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
urllib.request.install_opener(OPENER)


def _open(url, headers, timeout, retries=3):
    last = RuntimeError(f"failed to fetch {url}")
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            return OPENER.open(req, timeout=timeout)
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


def get_json(url, timeout=40):
    with _open(url, {"User-Agent": "lit-digest/1.0 (mailto:xl.diao.xidian@gmail.com)"}, timeout) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def get_text(url, timeout=60, retries=3):
    with _open(url, {"User-Agent": "lit-digest/1.0"}, timeout, retries=retries) as r:
        return r.read().decode("utf-8", "ignore")


def norm(t):
    t = unicodedata.normalize("NFKD", (t or "")).lower()
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", t)


def normsp(t):
    return re.sub(r"\s+", " ", (t or "").replace("\xa0", " ")).strip()


# ---------------------------------------------------------------- 1. fetch
def fetch(day_dir, since, until=None, page_size=500):
    os.makedirs(day_dir, exist_ok=True)
    q = f"from:scholaralerts-noreply@google.com date:{since}.."
    r = sh(H, "envelope", "search", q, "--page-size", str(page_size), "--json")
    cached_search = os.path.join(day_dir, "scholar_search.json")
    if r.returncode != 0 or not r.stdout.strip():
        if os.path.exists(cached_search):
            print("  search failed, reusing cached scholar_search.json:", r.stderr.decode("utf-8", "ignore")[:120])
            raw = json.load(open(cached_search, encoding="utf-8"))["envelopes"]
            env = raw
            return _fetch_bodies(day_dir, env, raw)
        raise RuntimeError("himalaya search failed: " + r.stderr.decode("utf-8", "ignore")[:300])
    raw = json.loads(r.stdout)["envelopes"]
    if len(raw) >= page_size:
        raise RuntimeError(f"search hit the {page_size}-email cap; widen page_size before trusting the window")
    # Gmail's date: filter works on UTC days, so re-filter by the *local* date of each message
    lo = dt.date.fromisoformat(since)
    hi = dt.date.fromisoformat(until) if until else None
    env = []
    for e in raw:
        try:
            local = dt.datetime.fromisoformat(e["date"]).astimezone().date()
        except Exception:
            local = dt.date.fromisoformat(e["date"][:10])
        if local < lo or (hi and local > hi):
            continue
        env.append(e)
    json.dump({"envelopes": env}, open(os.path.join(day_dir, "scholar_search.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return _fetch_bodies(day_dir, env, raw)


def _fetch_bodies(day_dir, env, raw, retry_failed=True):
    """Download message bodies (cached; a second pass retries the ones that failed)."""
    jdir = os.path.join(day_dir, "scholar_json")
    os.makedirs(jdir, exist_ok=True)
    ok = fail = 0
    for e in env:
        mid = e["id"]
        path = os.path.join(jdir, f"{mid}.json")
        if os.path.exists(path) and os.path.getsize(path) > 2000:
            ok += 1
            continue
        rr = sh(H, "message", "read", mid, "--json", timeout=120)
        if rr.returncode == 0 and rr.stdout:
            open(path, "wb").write(rr.stdout)
            ok += 1
        else:
            fail += 1
            print("  fetch fail", mid, rr.stderr.decode("utf-8", "ignore")[:120])
    if fail and retry_failed:
        print("  retrying", fail, "failed messages")
        return _fetch_bodies(day_dir, env, raw, retry_failed=False)
    print(f"  emails: {len(env)} kept from {len(raw)} fetched (ok {ok}, fail {fail})")
    return len(env)


# ---------------------------------------------------------------- 2. parse
def unwrap(u):
    u = htmllib.unescape(u)
    m = re.search(r"[?&]url=([^&]+)", u)
    return urllib.parse.unquote(m.group(1)) if m else u


def parse(day_dir):
    entries = []
    for f in sorted(glob.glob(os.path.join(day_dir, "scholar_json", "*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        h = d.get("html") or ""
        date = d["date"][:10]
        alert_on = re.sub(r"\s*-\s*(新的相关研究工作|new related research|new articles|新文章)\s*$", "", d["subject"])
        pat = r"<h3[^>]*>(.*?)</h3>\s*<div[^>]*>(.*?)</div>(?:\s*<div[^>]*class=\"gse_alrt_sni\"[^>]*>(.*?)</div>)?"
        for m in re.finditer(pat, h, re.S):
            head, meta, snip = m.group(1), m.group(2), m.group(3) or ""
            am = re.search(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', head, re.S)
            if not am:
                continue
            title = htmllib.unescape(re.sub(r"<[^>]+>", "", am.group(2))).strip()
            link = unwrap(am.group(1))
            if not title or "scholar_alerts" in link:
                continue
            meta = normsp(htmllib.unescape(re.sub(r"<[^>]+>", " ", meta)))
            snip = normsp(htmllib.unescape(re.sub(r"<[^>]+>", " ", snip)))
            entries.append(dict(title=title, meta=meta, snip=snip, link=link, date=date, alert_on=alert_on))
    papers = {}
    for e in entries:
        k = norm(e["title"])
        p = papers.setdefault(k, dict(title=e["title"], meta=e["meta"], snip=e["snip"], link=e["link"],
                                      dates=set(), alerts=set()))
        p["dates"].add(e["date"]); p["alerts"].add(e["alert_on"])
        if len(e["meta"]) > len(p["meta"]):
            p["meta"] = e["meta"]
        if len(e["snip"]) > len(p["snip"]):
            p["snip"] = e["snip"]
    ps = list(papers.values())
    for p in ps:
        p["dates"] = sorted(p["dates"]); p["alerts"] = sorted(p["alerts"])
        p["authors"] = p["meta"].split(" - ")[0] if " - " in p["meta"] else ""

    # merge near-duplicates inside the week: titles >= 0.70 similar (truncated / lightly edited)
    ps.sort(key=lambda p: -len(p["title"]))
    merged = []
    for p in ps:
        k = norm(p["title"])
        for q in merged:
            kq = norm(q["title"])
            if min(len(k), len(kq)) / max(len(k), len(kq)) < 0.7:
                continue
            if difflib.SequenceMatcher(None, k, kq).ratio() >= 0.70:
                q["dates"] = sorted(set(q["dates"]) | set(p["dates"]))
                q["alerts"] = sorted(set(q["alerts"]) | set(p["alerts"]))
                if len(p["snip"]) > len(q["snip"]):
                    q["snip"] = p["snip"]
                break
        else:
            merged.append(p)
    ps = merged
    print(f"  entries: {len(entries)} -> unique: {len(ps)}")
    return ps


# ---------------------------------------------------------------- 3. classify
CONF = re.compile(r"proceedings|conference|symposium|workshop|congress|summit|sosp|osdi|nsdi|sigcomm|conext|hotnets|apnet|usenix atc|eurosys|asplos|isca|micro\d|hpca|sc2\d|sigmod|vldb|icde|kdd|sigmetrics|mobicom|mobisys|infocom|icnp|icdcs|ipdps|iwqos|globecom|\bicc\b|ccs2\d|ndss|s&p|oakland|hotcloud|hotos|hotstorage|hotinterconnects|neurips|nips\d|icml|iclr|aaai|ijcai|\bacl\b|emnlp|naacl|cvpr|iccv|eccv|sigir|recsys|middleware|socc|cloud computing symposium|edge computing symposium|internet measurement", re.I)
JOURNAL = re.compile(r"transactions|journal|magazine|letters|surveys|tutorials|review|computer networks|computer communications|communications letters|ieee network|network magazine|computing surveys|sustainable computing|informatics|frontiers in|applied sciences|sensors|electronics|advances in|acm computing|proceedings of the ieee|access|internet computing|future generation|information fusion|expert systems|multimedia tools", re.I)
NOISE_VENUE = re.compile(r"environmental challenges|energy economics|economic systems research|ecological economics|sustainability|atmosphere|nature plants|environment, development|environmental science|cities|\bland\b|climatic change|science bulletin|the innovation|sustainable cities|rae:|iem journal|huan ?jing|frontiers in environmental|environmental research|cleaner production|water resources|energy policy|applied energy", re.I)
NOISE_TITLE = re.compile(r"pm2\.?5|air[- ]quality|air pollution|particulate|carbon (price|intensity|emission)|climate change|land[- ]use|urban shrink|heat island|water scarcity|input[–-]output|coal-fired|speciation|exergy|exiobase", re.I)
PREPRINT = re.compile(r"cryptology eprint|alphaxiv|researchsquare|preprint \(submitted", re.I)


def cat_of(p):
    meta, link = p["meta"], p["link"].lower()
    v = meta.split(" - ", 1)[1] if " - " in meta else ""
    vl = v.lower()
    if "arxiv" in meta.lower() or "arxiv.org" in link:
        return "arxiv", v
    if PREPRINT.search(v) or "eprint.iacr.org" in link:
        return "other", v
    if "patent" in vl or "patents.google" in link:
        return "other", v
    if CONF.search(vl) or any(d in link for d in ("usenix.org", "openreview.net", "computer.org/csdl/proceedings", "dl.acm.org/doi/10.1145")):
        return "conf", v
    if JOURNAL.search(vl) or any(d in link for d in ("ieeexplore.ieee.org", "sciencedirect.com", "link.springer.com", "nature.com", "mdpi.com", "tandfonline.com", "wiley.com", "acs.org", "rsc.org", "dl.acm.org/doi/full")):
        return "journal", v
    if "dl.acm.org" in link:
        return "conf", v
    return "other", v


def classify(ps):
    for p in ps:
        p["cat"], v = cat_of(p)
        p["venue"] = re.sub(r",\s*(19|20)\d\d.*$", "", v).strip(" ,")
        m = re.search(r"\b(20\d\d)\b", p["meta"])
        p["year"] = m.group(1) if m else ""
        p["noise"] = bool(NOISE_VENUE.search(p["venue"]) or NOISE_TITLE.search(p["title"]))
    print("  classes:", dict(Counter(p["cat"] for p in ps)))


# ---------------------------------------------------------------- 4. enrich
def invert(inv):
    if not inv:
        return ""
    pos = {}
    for w, idxs in inv.items():
        for i in idxs:
            pos[i] = w
    return " ".join(pos[i] for i in sorted(pos))


def openalex_doi(doi):
    try:
        w = get_json("https://api.openalex.org/works/https://doi.org/" + urllib.parse.quote(doi))
    except Exception:
        return None
    pl = w.get("primary_location") or {}
    raw = pl.get("raw_source_name")
    return {"src": "doi", "doi": w.get("doi"), "venue": (pl.get("source") or {}).get("display_name") or raw,
            "raw": raw, "date": w.get("publication_date"), "type": w.get("type"),
            "abstract": invert(w.get("abstract_inverted_index"))}


def openalex_title(title):
    try:
        d = get_json("https://api.openalex.org/works?search=" + urllib.parse.quote(title) + "&per-page=5")
    except Exception:
        return None
    best, sc = None, 0
    for w in d.get("results", []):
        s = difflib.SequenceMatcher(None, normsp(title).lower(), normsp(w.get("title")).lower()).ratio()
        if s > sc:
            best, sc = w, s
    if not best or sc < 0.85:
        return None
    pl = best.get("primary_location") or {}
    raw = pl.get("raw_source_name")
    return {"src": "title", "doi": best.get("doi"), "venue": (pl.get("source") or {}).get("display_name") or raw,
            "raw": raw, "date": best.get("publication_date"), "type": best.get("type"),
            "abstract": invert(best.get("abstract_inverted_index")), "score": round(sc, 3)}


def crossref_title(title):
    try:
        d = get_json("https://api.crossref.org/works?rows=4&select=DOI,title,container-title,type,published,issued,event&query.bibliographic=" + urllib.parse.quote(title))
    except Exception:
        return None
    best, sc = None, 0
    for it in d["message"]["items"]:
        t = (it.get("title") or [""])[0]
        s = difflib.SequenceMatcher(None, normsp(title).lower(), normsp(t).lower()).ratio()
        if s > sc:
            best, sc = it, s
    if not best or sc < 0.95:
        return None
    date = None
    for k in ("published", "issued", "published-print", "published-online"):
        v = best.get(k) or {}
        if v.get("date-parts"):
            date = "-".join(str(x).zfill(2) for x in v["date-parts"][0])
            break
    return {"src": "crossref", "doi": best.get("DOI"), "venue": (best.get("container-title") or [""])[0],
            "event": (best.get("event") or {}).get("name"), "date": date, "type": best.get("type")}


def crossref_volume(doi):
    try:
        m = get_json("https://api.crossref.org/works/" + urllib.parse.quote(doi.replace("https://doi.org/", "")))["message"]
    except Exception:
        return {}
    return {"volume": m.get("volume"), "issue": m.get("issue"), "page": m.get("page"),
            "container": (m.get("container-title") or [""])[0], "event_name": (m.get("event") or {}).get("name")}


def arxiv_batch(ids):
    """id_list in chunks of 40; anything still missing is re-requested one id at a time."""
    out = {}

    def grab(part):
        xml = get_text("https://export.arxiv.org/api/query?id_list=" + ",".join(part) + "&max_results=100", timeout=90)
        for m in re.finditer(r"<entry>(.*?)</entry>", xml, re.S):
            e = m.group(1)
            aid = re.search(r"<id>https?://arxiv.org/abs/([^<]+)</id>", e)
            pub = re.search(r"<published>([^<]+)</published>", e)
            ti = re.search(r"<title>(.*?)</title>", e, re.S)
            sm = re.search(r"<summary>(.*?)</summary>", e, re.S)
            if not aid:
                continue
            base = re.sub(r"v\d+$", "", aid.group(1))
            out[base] = {"src": "arxiv", "arxiv": base, "published": pub.group(1)[:10] if pub else None,
                         "title": normsp(htmllib.unescape(ti.group(1))) if ti else "",
                         "abstract": normsp(htmllib.unescape(sm.group(1))) if sm else ""}

    for i in range(0, len(ids), 40):
        chunk = ids[i:i + 40]
        try:
            grab(chunk)
        except Exception as e:
            print("  arxiv batch fail", len(chunk), type(e).__name__, e)
        time.sleep(1)
    for aid in ids:
        if aid in out:
            continue
        try:
            grab([aid])
        except Exception as e:
            print("  arxiv single fail", aid, type(e).__name__, e)
        time.sleep(0.5)
    return out


def enrich(ps, day_dir, fast=False):
    """Populate per-paper provenance.

    fast=True (default for the weekly job): only the arXiv API is called — one or two batched
    requests — so arXiv ids/dates and abstracts stay accurate while everything else uses what
    the alert email already carried. No per-paper OpenAlex/Crossref lookups.
    """
    enr = {}
    arx_ids = []
    for p in ps:
        link = p["link"]
        doi = re.search(r"(10\.\d{4,9}/[^\s?#&]+)", link)
        aid = re.search(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", link)
        if aid:
            arx_ids.append(aid.group(1))
        elif doi and not fast:
            r = openalex_doi(doi.group(1))
            if r:
                enr[norm(p["title"])] = r
            time.sleep(0.2)
    arx = arxiv_batch(sorted(set(arx_ids)))
    for p in ps:
        k = norm(p["title"])
        if k in enr:
            continue
        aid = re.search(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", p["link"])
        if aid and aid.group(1) in arx:
            enr[k] = arx[aid.group(1)]
            continue
        if fast:
            enr[k] = {"src": "none"}
            continue
        r = crossref_title(p["title"]) or openalex_title(p["title"])
        enr[k] = r or {"src": "none"}
        time.sleep(0.2)
    # volume/issue for DOI-backed entries
    for p in ps:
        e = enr.get(norm(p["title"])) or {}
        if e.get("doi") and e.get("volume") is None and e.get("src") != "arxiv":
            e.update(crossref_volume(e["doi"]))
            time.sleep(0.2)
    print("  enrich:", dict(Counter(v.get("src") for v in enr.values())))
    json.dump(enr, open(os.path.join(day_dir, "enrich.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return enr


# ---------------------------------------------------------------- 5. render

# ------------------------------------------------------------ 4b. sources (abstract + intro)
def arxiv_search_title(title):
    """Find a preprint for this exact title; returns (id, abstract) or (None, "")."""
    q = urllib.parse.quote(f'ti:"{title}"')
    try:
        xml = get_text(f"https://export.arxiv.org/api/query?search_query={q}&max_results=3", timeout=20, retries=1)
    except Exception:
        return None, ""
    best, score = None, 0.0
    for m in re.finditer(r"<entry>(.*?)</entry>", xml, re.S):
        e = m.group(1)
        aid = re.search(r"<id>https?://arxiv.org/abs/([^<]+)</id>", e)
        ti = re.search(r"<title>(.*?)</title>", e, re.S)
        sm = re.search(r"<summary>(.*?)</summary>", e, re.S)
        if not (aid and ti and sm):
            continue
        got = normsp(htmllib.unescape(ti.group(1))).lower()
        want = normsp(title).lower()
        r = difflib.SequenceMatcher(None, got, want).ratio()
        if r > score:
            best, score = (re.sub(r"v\d+$", "", aid.group(1)), normsp(htmllib.unescape(sm.group(1)))), r
    return best if best and score > 0.9 else (None, "")


def pdf_intro(arxiv_id, chars=1200):
    """Download one arXiv PDF, extract the Introduction opening, delete the file."""
    tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    tmp.close()
    try:
        # curl instead of urllib: --max-time is a hard wall-clock bound, so a stalling
        # connection can't wedge a worker thread forever (urllib's timeout is per-read).
        r = subprocess.run(["curl", "-sSL", "--max-time", "40", "--retry", "1",
                            "-A", "Mozilla/5.0 (lit-digest)", "-H", "Accept: application/pdf,*/*",
                            "-o", tmp.name, f"https://arxiv.org/pdf/{arxiv_id}"],
                           capture_output=True)
        if r.returncode != 0:
            return ""
        txt = subprocess.run(["pdftotext", "-f", "1", "-l", "4", "-layout", tmp.name, "-"],
                             capture_output=True).stdout.decode("utf-8", "ignore")
        m = re.search(r"(?im)^\s*(?:\d+\.?|[IVX]+\.?)\s*introduction\s*$", txt)
        seg = txt[m.end():] if m else txt
        return normsp(seg)[:chars]
    except Exception:
        return ""
    finally:
        try:
            os.remove(tmp.name)
        except OSError:
            pass


def build_sources(ps, day_dir, enr, with_intro=True):
    """Collect abstract (+ introduction opening for conf/arXiv) per paper."""
    cache_path = os.path.join(day_dir, "sources.json")
    cache = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}
    out = {}
    jobs = {}
    seen = 0
    for p in ps:
        if p["cat"] not in ("conf", "arxiv"):
            continue
        k = norm(p["title"])
        seen += 1
        if seen % 10 == 0:
            print(f"  abstracts {seen} ...", flush=True)
        if k in cache and cache[k].get("abstract"):
            out[k] = cache[k]
            continue
        e = enr.get(k) or {}
        abstract = e.get("abstract") or ""
        aid = e.get("arxiv") or None
        m = re.search(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", p["link"])
        if m:
            aid = m.group(1)
        if p["cat"] == "conf" and not abstract:
            aid2, abs2 = arxiv_search_title(p["title"])
            time.sleep(0.4)
            if abs2:
                aid, abstract = aid or aid2, abs2
        out[k] = {"abstract": abstract, "intro": "", "arxiv": aid, "src": "arxiv" if abstract else ""}
        if with_intro and aid:
            jobs[k] = aid

    if jobs:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        done = 0
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = {ex.submit(pdf_intro, aid): (k, aid) for k, aid in jobs.items()}
            for f in as_completed(futs):
                k, aid = futs[f]
                try:
                    out[k]["intro"] = f.result()
                except Exception:
                    out[k]["intro"] = ""
                done += 1
                if done % 20 == 0:
                    print(f"  pdf intros {done}/{len(jobs)}", flush=True)
        for k, aid in jobs.items():
            out[k]["arxid"] = aid

    json.dump(out, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    got_abs = sum(1 for v in out.values() if v.get("abstract"))
    got_intro = sum(1 for v in out.values() if v.get("intro"))
    print(f"  sources: {len(out)} papers, abstract {got_abs}, intro {got_intro}")
    return out


def build_meta(ps, enr):
    ovr_path = os.path.join(DATA_ROOT, "overrides.json")
    ovr = json.load(open(ovr_path, encoding="utf-8")) if os.path.exists(ovr_path) else {}
    for p in ps:
        e = enr.get(norm(p["title"])) or {}
        p["e"] = e
        o = ovr.get(p["title"])
        if o:
            p["vfinal"] = f"{o['venue']}，{o['year']}"
        elif e.get("src") == "arxiv":
            p["vfinal"] = f"arXiv:{e.get('arxiv')}，提交 {e.get('published')}"
        else:
            name = (e.get("venue") or e.get("raw") or "").strip()
            low = name.lower()
            if low.startswith(("lecture notes", "communications in computer")):
                series = "Springer LNCS" if "lecture notes" in low else "Springer CCIS"
                name = (p.get("venue") or "").replace("…", "").strip(" ,") + f"（{series}）"
            year = (e.get("date") or "")[:4] or p.get("year") or ""
            vol = ""
            if e.get("volume"):
                vol = f"{e['volume']}" + (f"({e['issue']})" if e.get("issue") else "")
                if e.get("page"):
                    vol += f":{e['page']}"
            bits = [b for b in [name or p.get("venue"), vol, year] if b]
            p["vfinal"] = "，".join(bits) if bits else (p.get("venue") or "未标注")
        link_doi = re.search(r"(10\.\d{4,9}/[^\s?#&]+)", p["link"])
        p["doi"] = e.get("doi") or (link_doi.group(1) if link_doi and e.get("src") != "arxiv" else None)
        if p.get("doi") and isinstance(p["doi"], str) and p["doi"].startswith("https://doi.org/"):
            p["doi"] = p["doi"].replace("https://doi.org/", "")


TOPICS = OrderedDict([
    ("LLM 推理与服务", r"llm|inference|kv[- ]cache|decode|prefill|speculative|serving|agent"),
    ("训练与集合通信", r"training|collective|all-reduce|pipeline parallel|tensor parallel|gradient|zero-|moe|expert parallel"),
    ("数据中心网络", r"datacenter|data center|congestion|rdma|switch|packet|\btcp\b|\bbgp\b|routing|flow|network"),
    ("云原生与 Serverless", r"serverless|faas|cold start|kubernetes|container|microservice|cloud"),
    ("存储与内存", r"cxl|memory|storage|file system|cache"),
    ("安全与隐私", r"security|privacy|attack|ddos|malware|differential privacy|federated"),
    ("边缘与无线", r"edge|vehicular|uav|6g|o-ran|satellite|wifi|wi-fi|l4s"),
])


def fmt(p):
    out = [f"### {p['title']}", f"- 作者：{p['authors'] or '（未标注）'}", f"- 来源：{p['vfinal']}"]
    if p.get("doi"):
        out.append(f"- DOI：{p['doi']}")
    host = re.sub(r"^https?://(www\.)?", "", p["link"]).split("/")[0]
    out.append(f"- 链接：[{host}]({p['link']})")
    meta = f"- 推送：首现 {p['dates'][0]}"
    names = [a for a in p["alerts"] if a]
    if len(names) > 1:
        who = "、".join(names[:3]) + ("等" if len(names) > 3 else "")
        meta += f"（{len(names)} 位学者快讯提到：{who}）"
    out.append(meta)
    topics = [t for t, rx in TOPICS.items() if re.search(rx, (p["title"] + " " + p["venue"]).lower())]
    if p["cat"] == "arxiv" and topics:
        out.append("- 主题：" + " / ".join(topics))
    return "\n".join(out)


def family(p):
    v = (p["vfinal"] or "").lower()
    for key, name in [("sc26-w|sc26 workshops", "SC26 Workshops"), ("sc26", "SC26"), ("hotnets", "HotNets"),
                      ("sigsac|computer and communications security", "CCS"), ("sigops", "SIGOPS ATC"),
                      ("symposium on cloud", "SoCC"), ("asplos|architectural support", "ASPLOS"),
                      ("neurips|neural information", "NeurIPS"), ("micro", "MICRO"), ("hpca", "HPCA"),
                      ("eurosys", "EuroSys"), ("conext", "CoNEXT"), ("network protocols", "ICNP"),
                      ("multimedia", "ACM MM"), ("knowledge management", "CIKM"),
                      ("internet engineering", "AINTEC")]:
        if re.search(key, v):
            return name
    return "其他会议"


def render(ps, day_dir, out_dir, window):
    os.makedirs(out_dir, exist_ok=True)
    conf = [p for p in ps if p["cat"] == "conf" and not p["noise"]]
    arx = [p for p in ps if p["cat"] == "arxiv"]
    jour = [p for p in ps if p["cat"] == "journal" and not p["noise"]]
    other_real = [p for p in ps if p["cat"] == "other" and not p["noise"]]
    noise = [p for p in ps if p["noise"]]

    groups = OrderedDict()
    for p in sorted(conf, key=lambda x: x["title"].lower()):
        groups.setdefault(family(p), []).append(p)
    groups = dict(sorted(groups.items(), key=lambda kv: -len(kv[1])))
    lines = ["# 会议论文（本周谷歌学术推送去重后）", "",
             f"共 {len(conf)} 篇。会议名已按 DOI / OpenAlex / Crossref 补全；查不到 DOI 的新会议论文依据链接与 PDF 文件名判定。", ""]
    for g, items in groups.items():
        lines += [f"## {g}（{len(items)} 篇）", ""]
        for p in items:
            lines += [fmt(p), ""]
    open(os.path.join(out_dir, "01-会议论文.md"), "w", encoding="utf-8").write("\n".join(lines))

    lines = ["# arXiv 论文（本周谷歌学术推送去重后）", "",
             f"共 {len(arx)} 篇。已按 arXiv API 补全编号与 v1 提交日期，按提交日期倒序。", ""]
    for p in sorted(arx, key=lambda x: ((p["e"].get("published") or "0000"), x["title"].lower()), reverse=True):
        lines += [fmt(p), ""]
    open(os.path.join(out_dir, "02-arXiv论文.md"), "w", encoding="utf-8").write("\n".join(lines))

    topics = Counter()
    for p in [x for x in ps if not x["noise"]]:
        for t, rx in TOPICS.items():
            if re.search(rx, (p["title"] + " " + p["venue"]).lower()):
                topics[t] += 1
    hot = sorted([p for p in ps if not p["noise"]], key=lambda x: (-len(x["alerts"]), x["title"]))[:8]
    lines = [f"# 学术动态周报 {window}", "",
             f"- 条目：{len(ps)} 篇（已按标题去重），来自 {len({a for p in ps for a in p['alerts']})} 个关注学者/快讯源。"
             + (f"另有 {len(SKIPPED_PREV)} 篇此前周报已整理，已自动跳过。" if SKIPPED_PREV else ""),
             f"- 分类：会议 {len(conf)} · arXiv {len(arx)} · 其他 {len(other_real)} · 疑似误报 {len(noise)}；期刊 {len(jour)} 篇已按你的要求过滤。", "",
             "## 文件索引", "",
             "- `01-会议论文.md` — 按会议分组", "- `02-arXiv论文.md` — 按提交日期倒序",
             "- `03-非常相关论文.md` / `04-一般相关论文.md` — review 01/02 之后由 `12/14/13` 生成", "",
             "## 主题分布（已剔除误报）", ""]
    for t, n in topics.most_common():
        lines.append(f"- {t}：{n} 篇")
    lines += ["", "## 被多位学者同时推送", ""]
    for p in hot:
        lines.append(f"- {p['title']}（{p['vfinal']}，{len(p['alerts'])} 位学者快讯提到）")
    open(os.path.join(out_dir, "00-本周总览.md"), "w", encoding="utf-8").write("\n".join(lines))

    json.dump(ps, open(os.path.join(day_dir, "papers_final.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"  wrote {len(conf)+len(arx)+len(jour)+len(other_real)} blocks + {len(noise)} noise -> {out_dir}")


def last_completed_run():
    """Newest dated folder that actually finished (has papers_final.json)."""
    best = None
    for name in os.listdir(ROOT):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", name):
            continue
        if not os.path.exists(os.path.join(DATA_ROOT, name, "papers_final.json")):
            continue
        if best is None or name > best:
            best = name
    return best


def default_since(date, mail_days):
    """Resume the day after the previous successful run, else a fixed lookback.

    Safe because Scholar alerts land ~06:25 Beijing time, before the 09:00 run: everything
    dated <= prev run day was already in that window. Switch to `prev - 1 day` if the
    delivery schedule ever moves later in the day.
    """
    if not date:
        return None
    prev = last_completed_run()
    if prev:
        return (dt.date.fromisoformat(prev) + dt.timedelta(days=1)).isoformat()
    return (date - dt.timedelta(days=mail_days)).isoformat()


def seen_before(date):
    """norm title -> week, for every earlier week that finished (papers_final.json)."""
    seen = {}
    for name in os.listdir(DATA_ROOT):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", name) or name >= date:
            continue
        pf = os.path.join(DATA_ROOT, name, "papers_final.json")
        if not os.path.exists(pf):
            continue
        try:
            for p in json.load(open(pf, encoding="utf-8")):
                seen[norm(p["title"])] = name
        except Exception:
            continue
    return seen


SKIPPED_PREV = []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True, help="folder name, e.g. 2026-12-05 (Saturday)")
    ap.add_argument("--since", default=None, help="YYYY-MM-DD lower bound for the mail search")
    ap.add_argument("--mail-days", type=int, default=7)
    ap.add_argument("--out", default=None, help="override output folder name under the library root")
    ap.add_argument("--full", action="store_true", help="full DOI/OpenAlex/Crossref provenance lookup (slow); default is fast")
    ap.add_argument("--no-intro", action="store_true", help="skip PDF download/intro extraction (abstracts only)")
    args = ap.parse_args()
    try:
        date = dt.date.fromisoformat(args.date)
    except ValueError:
        date = None
    since = args.since or default_since(date, args.mail_days)
    if not since:
        sys.exit("--since is required when --date is not an ISO date")
    day_dir = os.path.join(DATA_ROOT, args.date)
    out_dir = os.path.join(ROOT, args.out or args.date)
    print(f"[1/5] fetch  since={since}")
    fetch(day_dir, since, args.date if date else None)
    print("[2/5] parse")
    ps = parse(day_dir)
    global SKIPPED_PREV
    seen = seen_before(args.date)

    def _find(title):
        """exact or >=0.70 similarity against titles of earlier weeks (truncated/edited titles)."""
        k = norm(title)
        if k in seen:
            return seen[k], 1.0
        if not k:
            return None, 0.0
        best = (None, 0.0)
        for kk, wk in seen.items():
            a, b = len(k), len(kk)
            if min(a, b) == 0 or min(a, b) / max(a, b) < 0.7:
                continue
            r = difflib.SequenceMatcher(None, k, kk).ratio()
            if r > best[1]:
                best = (wk, r)
        return best if best[1] >= 0.70 else (None, 0.0)

    kept_ps, SKIPPED_PREV = [], []
    for p in ps:
        wk, r = _find(p["title"])
        if wk:
            SKIPPED_PREV.append(dict(title=p["title"], seen_in=wk, ratio=round(r, 2)))
        else:
            kept_ps.append(p)
    ps = kept_ps
    if SKIPPED_PREV:
        print(f"  skipped {len(SKIPPED_PREV)} papers seen in earlier weeks (title similarity >= 0.70)")
        json.dump({"skipped": SKIPPED_PREV}, open(os.path.join(day_dir, "skipped_prev.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[3/5] classify")
    classify(ps)
    print("[4/5] enrich")
    enr = enrich(ps, day_dir, fast=not args.full)
    print("[4b/5] sources (abstract + intro)")
    build_sources(ps, day_dir, enr, with_intro=not args.no_intro)
    print("[5/5] render")
    build_meta(ps, enr)
    window = f"{since} ~ {args.date}"
    render(ps, day_dir, out_dir, window)


if __name__ == "__main__":
    main()
