#!/usr/bin/env python3
"""GIST 홍보 허브 — 매일 자동 수집(깃허브 액션에서 실행).

공개 자료만 읽는다: GIST 홈페이지 미디어센터 게시판, 유튜브 GIST 채널(RSS·영상 페이지),
네이버 블로그 bestgista(공개 목록), 네이버 뉴스 검색(공개 검색 결과).
src/*.json 을 '덧붙이고 갱신'만 한다(지난 기록은 지우지 않음). 한 곳이 실패해도 나머지는 계속한다.
결과 요약은 src/_last_run.json 에 남긴다.
"""
import json, re, sys, time, html, datetime, io, os, traceback
from pathlib import Path
from urllib.parse import quote
import urllib.request

ROOT = Path(__file__).resolve().parent            # pipeline/
SRC = ROOT / "src"
IMG = ROOT.parent / "img"                          # 저장소의 img (sm·md)
KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).date()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
BASE = "https://www.gist.ac.kr/kr/html/sub07/{code}.html"
BOARDS = ["070102", "070103", "070104", "070105", "070305", "070304"]
YT_CHANNEL = "UCofabptftrET0tfdSQgnr_A"           # GIST 공식 채널(@GIST_YOUTUBE)
LOG = {"started": datetime.datetime.now(KST).isoformat(timespec="minutes"), "steps": {}, "errors": []}


def get(url, headers=None, binary=False, tries=3):
    h = {"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"}
    h.update(headers or {})
    for t in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r:
                b = r.read()
                return b if binary else b.decode("utf-8", errors="replace")
        except Exception as e:
            if t == tries - 1:
                raise
            time.sleep(2 + 3 * t)


def jl(name, default):
    p = SRC / name
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else default


def jw(name, obj):
    (SRC / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def txt(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def save_webp(raw, path, width, q=76):
    from PIL import Image, ImageOps, ImageFile
    ImageFile.LOAD_TRUNCATED_IMAGES = True   # 홈페이지 원본 중 끝이 잘린 사진도 읽음
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, "WEBP", quality=q, method=6)
    return im.size


def step(name):
    def deco(fn):
        def run(*a, **k):
            t0 = time.time()
            try:
                r = fn(*a, **k)
                LOG["steps"][name] = {"ok": True, "sec": round(time.time() - t0), **(r or {})}
            except Exception as e:
                LOG["steps"][name] = {"ok": False, "sec": round(time.time() - t0), "error": str(e)[:300]}
                LOG["errors"].append(name + ": " + traceback.format_exc()[-600:])
        return run
    return deco


# ── 1) 홈페이지 게시판 ────────────────────────────────────────────
CARD = re.compile(r"<a href='\?mode=V&amp;no=(\d+)'>.*?<h2><span>(.*?)</span></h2>\s*(?:<p>(.*?)</p>)?\s*<em class='bd_info'>([\d-]+)<em>(.*?)</em>", re.S)
ROW = re.compile(r"<tr id='BBSList(\d+)'.*?<td class=ntt_no>\s*(\d*)\s*</td>.*?<a href='([^']*)'[^>]*>(.*?)</a>.*?<td class=wrt>(.*?)</td>\s*<td class=reg_date>\s*([\d-]+)", re.S)


def parse_list(code, page):
    s = get(BASE.format(code=code) + (f"?GotoPage={page}" if page > 1 else ""))
    out = []
    if code == "070105":
        for i, no, link, title, wrt, d in ROW.findall(s):
            out.append({"id": i, "no": no, "title": txt(title), "link": html.unescape(link), "date": d, "writer": txt(wrt)})
    else:
        for i, title, summ, d, wrt in CARD.findall(s):
            out.append({"id": i, "title": txt(title), "summary": txt(summ), "date": d, "writer": txt(wrt)})
    return out


NEW_IDS = {}


@step("게시판")
def boards():
    added = {}
    for code in BOARDS:
        b = jl(f"board_{code}.json", {"code": code, "kind": "", "rows": []})
        have = {r["id"]: r for r in b["rows"]}
        new = []
        for page in range(1, 6):
            rows = parse_list(code, page)
            if not rows:
                break
            fresh = 0
            for r in rows:
                if r["id"] in have:
                    have[r["id"]].update({k: v for k, v in r.items() if v})   # 제목·요약 고침 반영
                else:
                    new.append(r); have[r["id"]] = r; fresh += 1
            time.sleep(0.6)
            if fresh == 0:
                break
        if new:
            b["rows"] = sorted(new, key=lambda r: int(r["id"]), reverse=True) + b["rows"]
        jw(f"board_{code}.json", b)
        NEW_IDS[code] = [r["id"] for r in new]
        added[code] = len(new)
    return {"새 글": added}


# ── 2) 게시글 상세: 조회수·첨부(사진 수)·대표 사진 ─────────────────
@step("게시글 상세")
def details():
    views = jl("views.json", {})
    md = set(jl("md_list.json", []))
    sprites = jl("sprites.json", {})
    cut = (TODAY - datetime.timedelta(days=60)).isoformat()
    todo = []
    for code in ["070102", "070103", "070104", "070305", "070304"]:
        for r in jl(f"board_{code}.json", {"rows": []})["rows"]:
            if r["id"] in NEW_IDS.get(code, []) or (r.get("date") or "") >= cut or r["id"] not in views \
               or ("g_" + r["id"] in sprites and not (IMG / "sm" / f"g_{r['id']}.webp").exists()):   # 썸네일 빠진 옛 글도 채움
                todo.append((code, r))
    upd = img_n = 0
    for code, r in todo[:400]:
        try:
            s = get(BASE.format(code=code) + f"?mode=V&no={r['id']}")
        except Exception:
            continue
        m = re.search(r'class="inq_cnt">\s*조회수\s*:\s*([\d,]+)', s)
        files = [html.unescape(t) for t in re.findall(r"<a href='\?mode=D&amp;no=\d+&amp;file_id=\d+' title='([^']*)'", s)]
        if m:
            views[r["id"]] = {"v": int(m.group(1).replace(",", "")), "f": files}
            upd += 1
        gid = "g_" + r["id"]
        sm = IMG / "sm" / f"{gid}.webp"
        if not sm.exists():
            og = re.search(r'<meta property="og:image" content="([^"]+d_type=3[^"]+)"', s)
            src = html.unescape(og.group(1)) if og else BASE.format(code=code) + f"?mode=IMG&no={r['id']}&file_id="
            try:
                raw = get(src, binary=True)
                w, h = save_webp(raw, IMG / "md" / f"{gid}.webp", 1280, 80)
                save_webp(raw, sm, 640, 74)
                if w >= 1000 and code != "070304":
                    md.add(gid)
                else:
                    (IMG / "md" / f"{gid}.webp").unlink(missing_ok=True)
                sprites[gid] = [0, 0]
                img_n += 1
            except Exception:
                pass
        time.sleep(0.4)
    jw("views.json", views); jw("md_list.json", sorted(md)); jw("sprites.json", sprites)
    return {"상세 갱신": upd, "새 사진": img_n}


# ── 3) 유튜브: RSS(최근 15개) + 최근 60일 영상 조회수 다시 읽기 ───────
@step("유튜브")
def youtube():
    yt = jl("youtube.json", [])
    by = {v["id"]: v for v in yt}
    feed = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={YT_CHANNEL}")
    ids = []
    for e in re.findall(r"<entry>(.*?)</entry>", feed, re.S):
        vid = re.search(r"<yt:videoId>([\w-]{11})</yt:videoId>", e).group(1)
        link = re.search(r'<link rel="alternate" href="([^"]+)"', e)
        ids.append((vid, "shorts" if link and "/shorts/" in link.group(1) else "videos"))
    cut = (TODAY - datetime.timedelta(days=60)).isoformat()
    recent = [(v["id"], v.get("kind", "videos")) for v in yt if (v.get("publish") or "")[:10] >= cut]
    new_n = upd = 0
    for vid, kind in list(dict.fromkeys(ids + recent)):
        try:
            s = get(f"https://www.youtube.com/watch?v={vid}&hl=ko")
        except Exception:
            continue
        def f(pat):
            m = re.search(pat, s)
            return m.group(1) if m else None
        title = f(r'"videoDetails":\{"videoId":"[\w-]{11}","title":"((?:[^"\\]|\\.)*)"')
        if not title:
            continue
        rec = by.get(vid) or {"id": vid, "meta": "", "kind": kind}
        rec["title"] = json.loads('"' + title + '"')
        rec["publish"] = f(r'"publishDate":"([^"]+)"') or rec.get("publish")
        vc = f(r'"viewCount":"(\d+)"')
        if vc: rec["views"] = int(vc)
        lk = f(r'"likeCount":"(\d+)"')
        if lk: rec["likes"] = int(lk)
        ds = f(r'"shortDescription":"((?:[^"\\]|\\.)*)"')
        if ds is not None:
            rec["desc"] = json.loads('"' + ds + '"')
        if vid not in by:
            by[vid] = rec; yt.insert(0, rec); new_n += 1
        else:
            upd += 1
        time.sleep(0.5)
    yt.sort(key=lambda v: v.get("publish") or "", reverse=True)
    jw("youtube.json", yt)
    jw("youtube_list.json", [{k: v.get(k) for k in ("id", "title", "meta", "kind")} for v in yt])
    return {"새 영상": new_n, "조회수 갱신": upd}


# ── 4) 네이버 블로그(공개 목록 API) ──────────────────────────────
@step("블로그")
def blog():
    bl = jl("blog.json", [])
    by = {str(p["id"]): p for p in bl}
    new_n = upd = 0
    for page in range(1, 4):
        j = json.loads(get(f"https://m.blog.naver.com/api/blogs/bestgista/post-list?categoryNo=0&itemCount=30&page={page}",
                           headers={"Referer": "https://m.blog.naver.com/bestgista"}))
        items = (j.get("result") or {}).get("items") or []
        if not items:
            break
        fresh = 0
        for it in items:
            pid = str(it["logNo"])
            rec = {"id": it["logNo"], "title": html.unescape(it.get("titleWithInspectMessage") or ""), "date": it.get("addDate"),
                   "cat": it.get("categoryName"), "comment": it.get("commentCnt"), "like": it.get("sympathyCnt"),
                   "share": it.get("shareCnt"), "brief": html.unescape(it.get("briefContents") or ""), "thumb": it.get("thumbnailUrl")}
            if pid in by:
                by[pid].update({k: v for k, v in rec.items() if v is not None}); upd += 1
            else:
                bl.insert(0, rec); by[pid] = rec; fresh += 1; new_n += 1
                if rec["thumb"]:
                    try:
                        raw = get(rec["thumb"].split("?")[0] + "?type=w420", binary=True)
                        save_webp(raw, IMG / "sm" / f"b_{pid}.webp", 420, 74)
                        sp = jl("sprites.json", {}); sp[f"b_{pid}"] = [0, 0]; jw("sprites.json", sp)
                    except Exception:
                        pass
        time.sleep(0.6)
        if fresh == 0 and page >= 2:
            break
    bl.sort(key=lambda p: p.get("date") or 0, reverse=True)
    jw("blog.json", bl)
    return {"새 글": new_n, "공감·댓글 갱신": upd}


# ── 5) 네이버 뉴스: 배포 30일 안 보도자료의 실린 기사 다시 세기 ─────
STOP = {"gist", "지스트", "광주과학기술원", "광주과기원", "개최", "개발", "연구팀", "연구진", "교수", "교수팀", "연구", "성공", "규명", "선정",
        "수상", "참가", "통해", "위한", "대한", "관련", "기술", "공동", "미국", "국내", "세계", "최초", "인사", "부고", "발표"}
JOSA = re.compile(r"(으로|에서|까지|부터|에게|처럼|보다|과|와|은|는|이|가|을|를|에|의|도|만|로)$")


def keywords(title):
    t = re.sub(r"[\[\]“”\"'‘’()…·,:!?\-/~|]", " ", title or "")
    t = re.sub(r"[^\w\s가-힣]", " ", t)
    toks = []
    for w in t.split():
        w = w.strip(".-")
        if len(w) > 2: w = JOSA.sub("", w)
        if len(w) >= 2 and "gist" not in w.lower() and w.lower() not in STOP and not re.fullmatch(r"[\d.,]+", w) and w not in toks:
            toks.append(w)
    return sorted(toks, key=len, reverse=True)[:3]


TIT = re.compile(r'<a[^>]+href="(https?://[^"]+)"[^>]*data-heatmap-target="\.tit"[^>]*>(.*?)</a>', re.S)


@step("네이버 뉴스")
def naver():
    nv = jl("naver2.json", {})
    cut = TODAY - datetime.timedelta(days=31)
    done = 0
    for code in ["070102", "070103", "070104"]:
        for r in jl(f"board_{code}.json", {"rows": []})["rows"]:
            try:
                d = datetime.date.fromisoformat(r["date"][:10])
            except Exception:
                continue
            if d < cut:
                continue
            if re.match(r"^\s*\[(인사|부고|채용|공지)\]", r.get("title") or ""):
                nv[r["id"]] = {"q": [], "n": 0, "a": []}; continue
            q = keywords(r["title"])
            if len(q) < 2:
                continue
            frm, to = (d - datetime.timedelta(days=1)).strftime("%Y%m%d"), min(d + datetime.timedelta(days=30), TODAY).strftime("%Y%m%d")
            arts = []
            for start in (1, 11, 21):
                url = ("https://search.naver.com/search.naver?where=news&sort=0&query=" + quote("GIST " + " ".join(q)) +
                       f"&nso=so%3Ar%2Cp%3Afrom{frm}to{to}&start={start}")
                try:
                    s = get(url)
                except Exception:
                    break
                page = [(html.unescape(u), txt(t).replace("새 창 열림", "").strip()) for u, t in TIT.findall(s)]
                fresh = [a for a in page if a[0] not in {x[0] for x in arts}]
                arts += fresh
                time.sleep(1.2)
                if len(page) < 8:
                    break
            m = re.search(r"([가-힣]{2,4})\s*(?:교수|연구교수)", r.get("summary") or "")
            nv[r["id"]] = {"q": q, "pf": m.group(1) if m else "", "n": len(arts), "a": [list(a) for a in arts]}
            done += 1
    jw("naver2.json", nv)
    return {"다시 센 보도자료": done}


if __name__ == "__main__":
    boards(); details(); youtube(); blog(); naver()
    LOG["finished"] = datetime.datetime.now(KST).isoformat(timespec="minutes")
    LOG["basis"] = TODAY.isoformat()
    (SRC / "_last_run.json").write_text(json.dumps(LOG, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(LOG["steps"], ensure_ascii=False, indent=1))
    if all(not v.get("ok") for v in LOG["steps"].values()):
        sys.exit(1)
