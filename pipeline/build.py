#!/usr/bin/env python3
"""GIST 홍보 허브 — 수집 원본(JSON)을 화면용 data.json 하나로 합친다.

입력(src 폴더): board_0701xx.json, views.json, naver.json, youtube.json, blog.json, (sprites.json)
출력: data.json
규칙: 자료에 없는 값은 만들지 않는다(없으면 null).
"""
import json, re, sys, collections, datetime, html
from pathlib import Path
from urllib.parse import urlparse

SRC = Path(sys.argv[1]); OUT = Path(sys.argv[2]); BASIS = sys.argv[3] if len(sys.argv) > 3 else datetime.date.today().isoformat()

def jl(name, default=None):
    p = SRC / name
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8-sig"))

BOARD_URL = "https://www.gist.ac.kr/kr/html/sub07/{code}.html?mode=V&no={id}"
CODE_CH = {"070102": "R", "070103": "E", "070104": "P", "070305": "G", "070304": "G"}

# ── 학과 정규화(옛 이름 → 지금 학과) · 단과대학 ─────────────────────
DEPT_NORM = [
    (r"^(신소재공학(부|과)|신소재공학)$", "신소재공학과"),
    (r"^(기계공학(부|과)|기계로봇공학(부|과)|기전공학(부|과)|기계·로봇공학과)$", "기계로봇공학과"),
    (r"^(환경공학(부|과)|지구·?환경공학(부|과)|환경·?에너지공학(부|과)|지구환경공학(부|과))$", "환경·에너지공학과"),
    (r"^(전기전자컴퓨터공학(부|과)|전기컴퓨터공학(부|과)|정보통신공학(부|과)|전기·전자·컴퓨터공학(부|과))$", "전기전자컴퓨터공학과"),
    (r"^(생명과학(부|과)|생명과학부)$", "생명과학과"),
    (r"^(의생명공학(과|부))$", "의생명공학과"),
    (r"^(화학과|화학전공)$", "화학과"),
    (r"^(물리·?광과학과|물리광과학과|광과학과|물리학과|물리·광과학부)$", "물리·광과학과"),
    (r"^(수리과학과)$", "수리과학과"),
    (r"^(반도체공학과)$", "반도체공학과"),
    (r"^(AI융합학과|인공지능융합학과|AI학과)$", "AI융합학과"),
    (r"^(융합신경생리학과|융합뇌과학과)$", "융합신경생리학과"),
    (r"^(에너지융합대학원|에너지융합학과)$", "에너지융합대학원"),
    (r"^(문화기술대학원|문화기술학제학부)$", "문화기술대학원"),
    (r"^(AI대학원|인공지능대학원|AI정책전략대학원)$", "AI대학원"),
    (r"^(기초교육학부|인문사회과학부)$", "기초교육학부"),
    (r"^(융합기술학제학부|융합학과|융합기술원)$", "융합기술원"),
]
COLLEGE = {
    "기계로봇공학과": "공과대학", "신소재공학과": "공과대학", "환경·에너지공학과": "공과대학",
    "전기전자컴퓨터공학과": "AI대학", "AI융합학과": "AI대학", "반도체공학과": "AI대학", "AI대학원": "AI대학",
    "물리·광과학과": "자연과학대학", "화학과": "자연과학대학", "수리과학과": "자연과학대학",
    "생명과학과": "생명·의과학융합대학", "의생명공학과": "생명·의과학융합대학", "융합신경생리학과": "생명·의과학융합대학",
    "에너지융합대학원": "융합·기타", "문화기술대학원": "융합·기타", "기초교육학부": "융합·기타", "융합기술원": "융합·기타",
    "고등광기술연구원": "연구소·센터", "한국문화기술연구소": "연구소·센터", "차세대에너지연구소": "연구소·센터", "중앙기기연구소": "연구소·센터",
    "국제환경연구소": "연구소·센터", "과학기술응용연구소": "연구소·센터", "생명의과학융합연구소": "연구소·센터",
}
UNIT_PAT = re.compile(r"([가-힣·A-Za-z]{1,}(?:학과|학부|대학원|학제학부|연구소|연구원|연구센터))")
INST_NORM = [
    (r"^(고등광기술연구(소|원))$", "고등광기술연구원"), (r"^(한국문화기술연구소|문화콘텐츠기술연구소|CT연구원)$", "한국문화기술연구소"),
    (r"^(차세대에너지연구소|솔라에너지연구소)$", "차세대에너지연구소"), (r"^(중앙기기연구소)$", "중앙기기연구소"),
    (r"^(국제환경연구소)$", "국제환경연구소"), (r"^(과학기술응용연구소)$", "과학기술응용연구소"), (r"^(생명의과학융합연구소)$", "생명의과학융합연구소"),
]
EXTERNAL_BEFORE = re.compile(r"(대학교|(?<!자연과학)(?<!AI)(?<!융합)(?<!공과)[^과]대학|KAIST|POSTECH|UNIST|DGIST|연구원|병원|기업|㈜)\s*$")
NAME_AFTER = re.compile(r"^[\s·]*(?:[가-힣]{2,6}장\s*)?([가-힣]{2,4})\s*(?:명예|석좌|특훈|특임|초빙)?\s*(?:교수|연구교수|부교수|조교수|초빙석학|책임연구원|수석연구원|선임연구원|박사)")
NAME_BEFORE = re.compile(r"([가-힣]{2,4})\s*(?:[가-힣]{1,6}장|교수|단장|소장|센터장|원장)?\s*\(\s*$")

def norm_dept(name):
    name = name.replace(" ", "")
    for pat, to in DEPT_NORM:
        if re.match(pat, name):
            return to
    return None

def norm_unit(name):
    d = norm_dept(name)
    if d:
        return d
    for pat, to in INST_NORM:
        if re.match(pat, name):
            return to
    return None

NOT_NAME = set("연구팀 공동 교수 박사 연구 기술 총장 단장 소장 학생 석사 박사과정 통합과정 명예 석좌 특훈 특임 초빙 이자 겸 소속 지스트 연구진 지도 담당 책임 신임 정년 전임 겸임 객원 방문 초청 원로 해당 여러 대학 의대 외국인 젊은 우수 신진 국내외 세계적 개발 교수팀 연구원 학부생 대학원생".split())
def dept_prof(text):
    """요약 첫머리의 GIST 학과(없으면 연구소)·연구자. 다른 기관 이름 바로 뒤의 학과는 버린다."""
    text = re.sub(r"[・‧∙•․]", "·", text or "")
    dp, profs = None, []
    for m in UNIT_PAT.finditer(text):
        u = norm_unit(m.group(1))
        if not u or EXTERNAL_BEFORE.search(text[max(0, m.start() - 14):m.start()]):
            continue
        if dp is None:
            dp = u
        if u != dp:
            continue
        multi = re.match(r"^[\s·]*((?:[가-힣]{2,4}\s*,\s*)+[가-힣]{2,4})\s*(?:교수|연구교수)", text[m.end():m.end() + 40])
        if multi:
            for nm in re.split(r"\s*,\s*", multi.group(1)):
                if nm not in NOT_NAME and nm not in profs and len(profs) < 3:
                    profs.append(nm)
        a = NAME_AFTER.match(text[m.end():m.end() + 24])
        b = NAME_BEFORE.search(text[max(0, m.start() - 16):m.start()])
        for nm in ([a.group(1)] if a else []) + ([b.group(1)] if b else []):
            if nm not in NOT_NAME and nm not in profs and len(profs) < 3:
                profs.append(nm)
    return dp, profs

# ── 언론사 이름(도메인 → 이름) ─────────────────────────────────────
OUTLET = {
    "yna.co.kr": "연합뉴스", "newsis.com": "뉴시스", "news1.kr": "뉴스1", "etnews.com": "전자신문", "dongascience.com": "동아사이언스",
    "heraldcorp.com": "헤럴드경제", "hankyung.com": "한국경제", "mk.co.kr": "매일경제", "sedaily.com": "서울경제", "edaily.co.kr": "이데일리",
    "asiae.co.kr": "아시아경제", "fnnews.com": "파이낸셜뉴스", "mt.co.kr": "머니투데이", "zdnet.co.kr": "지디넷코리아", "ddaily.co.kr": "디지털데일리",
    "chosun.com": "조선일보", "joongang.co.kr": "중앙일보", "donga.com": "동아일보", "hani.co.kr": "한겨레", "khan.co.kr": "경향신문",
    "hankookilbo.com": "한국일보", "kmib.co.kr": "국민일보", "seoul.co.kr": "서울신문", "segye.com": "세계일보", "munhwa.com": "문화일보",
    "kwangju.co.kr": "광주일보", "kjdaily.com": "광주매일신문", "namdonews.com": "남도일보", "jnilbo.com": "전남일보", "mdilbo.com": "무등일보",
    "honam.co.kr": "호남매일", "gjdream.com": "광주드림", "kbc.co.kr": "kbc광주방송", "ikbc.co.kr": "kbc광주방송", "kjmbc.co.kr": "광주MBC",
    "kbs.co.kr": "KBS", "imbc.com": "MBC", "sbs.co.kr": "SBS", "ytn.co.kr": "YTN", "dt.co.kr": "디지털타임스", "inews24.com": "아이뉴스24",
    "newspim.com": "뉴스핌", "nocutnews.co.kr": "노컷뉴스", "ajunews.com": "아주경제", "bizwatch.co.kr": "비즈니스워치", "hellodd.com": "헬로디디",
    "sciencetimes.co.kr": "사이언스타임즈", "kistep.re.kr": "KISTEP", "veritas-a.com": "베리타스알파", "unn.net": "한국대학신문", "edujin.co.kr": "에듀진",
    "naeil.com": "내일신문", "newdaily.co.kr": "뉴데일리", "dailian.co.kr": "데일리안", "mediapen.com": "미디어펜", "e2news.com": "이투뉴스",
    "energy-news.co.kr": "에너지신문", "electimes.com": "전기신문", "thelec.kr": "디일렉", "koit.co.kr": "정보통신신문", "hellot.net": "헬로티",
    "kyosu.net": "교수신문", "newsworks.co.kr": "뉴스웍스", "newsworker.co.kr": "뉴스워커", "snmnews.com": "철강금속신문", "itbiznews.com": "IT비즈뉴스",
    "joongboo.com": "중부일보", "kookje.co.kr": "국제신문", "busan.com": "부산일보", "imaeil.com": "매일신문", "yeongnam.com": "영남일보",
    "aitimes.com": "AI타임스", "aitimes.kr": "인공지능신문", "medicaltimes.com": "메디칼타임즈", "doctorsnews.co.kr": "의협신문", "bosa.co.kr": "보건신문",
    "biospectator.com": "바이오스펙테이터", "hit.co.kr": "?", "pinpointnews.co.kr": "핀포인트뉴스", "ekn.kr": "에너지경제", "econovill.com": "이코노믹리뷰",
    "nongmin.com": "농민신문", "greenpostkorea.co.kr": "그린포스트코리아", "ecomedia.co.kr": "에코미디어", "gasnews.com": "가스신문", "sisajournal.com": "시사저널",
}
NAVER_OFFICE = {"001": "연합뉴스", "003": "뉴시스", "421": "뉴스1", "030": "전자신문", "584": "동아사이언스", "016": "헤럴드경제", "015": "한국경제",
    "009": "매일경제", "011": "서울경제", "018": "이데일리", "277": "아시아경제", "014": "파이낸셜뉴스", "008": "머니투데이", "092": "지디넷코리아",
    "138": "디지털데일리", "023": "조선일보", "025": "중앙일보", "020": "동아일보", "028": "한겨레", "032": "경향신문", "469": "한국일보", "005": "국민일보",
    "081": "서울신문", "022": "세계일보", "021": "문화일보", "029": "디지털타임스", "031": "아이뉴스24", "079": "노컷뉴스", "052": "YTN", "056": "KBS",
    "214": "MBC", "055": "SBS", "437": "JTBC", "449": "채널A", "057": "MBN", "374": "SBS Biz", "119": "데일리안", "366": "조선비즈", "123": "조세일보",
    "417": "머니S", "629": "더팩트", "002": "프레시안", "047": "오마이뉴스", "087": "강원일보", "082": "부산일보", "088": "매일신문", "656": "대전일보", "648": "비즈워치", "243": "이코노미스트"}

OUTLET.update({"jndn.com": "전남매일", "enewstoday.co.kr": "이뉴스투데이", "webeconomy.co.kr": "웹이코노미", "dhnews.co.kr": "대한뉴스", "mtn.co.kr": "머니투데이방송",
    "newstree.kr": "뉴스트리", "itdaily.kr": "아이티데일리", "koreahealthlog.com": "코리아헬스로그", "betanews.net": "베타뉴스", "polinews.co.kr": "폴리뉴스",
    "industrynews.co.kr": "인더스트리뉴스", "widedaily.com": "와이드경제", "brainmedia.co.kr": "브레인미디어", "bbsi.co.kr": "BBS불교방송", "irobotnews.com": "로봇신문",
    "pressian.com": "프레시안", "dealsitetv.com": "딜사이트TV", "ohmynews.com": "오마이뉴스", "breaknews.com": "브레이크뉴스", "siminsori.com": "시민의소리",
    "hansbiz.co.kr": "한스경제", "digitaltoday.co.kr": "디지털투데이", "boannews.com": "보안뉴스", "etoday.co.kr": "이투데이", "newstomato.com": "뉴스토마토",
    "businesspost.co.kr": "비즈니스포스트", "metroseoul.co.kr": "메트로신문", "todayenergy.kr": "투데이에너지", "e-science.co.kr": "이사이언스", "robotzine.co.kr": "로봇기술",
    "ksilbo.co.kr": "경상일보", "ebn.co.kr": "EBN", "newsprime.co.kr": "프라임경제", "jeollailbo.com": "전라일보", "chungnamilbo.co.kr": "충남일보", "seoulwire.com": "서울와이어", "dizzo.com": "디지털조선일보", "ajunews.com": "아주경제", "dt.co.kr": "디지털타임스"})

def outlet_of(url):
    try:
        u = urlparse(url)
    except Exception:
        return None
    host = (u.hostname or "").lower()
    if host.endswith("news.naver.com"):
        m = re.search(r"/article/(\d{3})/", u.path)
        return NAVER_OFFICE.get(m.group(1), "네이버뉴스·" + m.group(1)) if m else "네이버뉴스"
    host = re.sub(r"^(www|m|news|biz|n|v|daily|view|economy|it|science|sports|en)\.", "", host)
    for d, n in OUTLET.items():
        if host == d or host.endswith("." + d):
            return n if n != "?" else d
    return host

# ── 낱말(재가공 판정용) ──────────────────────────────────────────
STOP = set("GIST 지스트 광주과학기술원 개발 연구팀 교수 기술 성공 세계 최초 규명 제시 수상 개최 선정 위한 통해 있는 새로운 국내 국제 공동 연구 성과 방법 실현 구현 향상 위해 에서 으로 뉴스 TODAY 소식 오늘 지식 소개 영상 이야기".split())
def toks(t):
    t = re.sub(r"\[[^\]]*\]", " ", t or "")
    out = set()
    for w in re.findall(r"[가-힣]{2,}|[A-Za-z][A-Za-z0-9\-]{2,}", t):
        w = re.sub(r"(으로|에서|에게|하는|하고|까지|부터|을|를|이|가|은|는|의|와|과|로|도|만|에)$", "", w)
        if len(w) >= 2 and w not in STOP and w.upper() not in STOP:
            out.add(w.lower())
    return out

_ENT = [k.rstrip(";") for k in __import__("html.entities", fromlist=["html5"]).html5]
def _cut_ent(s):  # 홈페이지 요약이 '&middo...'처럼 글자 이름 중간에서 잘린 것 정리('AI&IoT…' 같은 본문은 그대로)
    m = re.search(r"\s*&(#\d{0,6}\.?|[a-z]{0,8})\s*(\.\.\.|…)$", s)
    if m and (m.group(1) == "" or m.group(1).startswith("#") or any(e.startswith(m.group(1)) for e in _ENT if e[:1].islower())):
        return s[:m.start()].rstrip() + "…"
    return s

def clip(s, n):
    s = _cut_ent(re.sub(r"\s+", " ", html.unescape(s or "")).strip())
    return s if len(s) <= n else _cut_ent(s[:n].rstrip() + "…")

ART_CLAIMS = []
items = []
views = jl("views.json", {}) or {}
naver = jl("naver2.json", None) or jl("naver.json", {}) or {}
sprites = jl("sprites.json", {}) or {}
MD = set(jl("md_list.json", []) or [])

# ── 홈페이지 게시판 ──────────────────────────────────────────────
seen = set(); seen_dup = set()
for code, ch in CODE_CH.items():
    b = jl(f"board_{code}.json")
    if not b:
        continue
    for r in b["rows"]:
        if not r.get("id") or (code, r["id"]) in seen:
            continue
        seen.add((code, r["id"]))
        dk = (code, (r.get("title") or "").strip(), (r.get("date") or "")[:10], (r.get("summary") or "")[:80])
        if dk in seen_dup:
            continue
        seen_dup.add(dk)
        v = views.get(r["id"]) or {}
        files = v.get("f") or []
        photos = sum(1 for f in files if re.search(r"\.(jpe?g|png|gif)$", f, re.I))
        it = {"c": ch, "d": (r.get("date") or "")[:10], "t": clip(r.get("title"), 200), "s": clip(r.get("summary"), 170),
              "u": BOARD_URL.format(code=code, id=r["id"]), "v": v.get("v"), "f": photos if v else None, "_id": "g_" + r["id"]}
        if ch in "REP":
            dp, pf = dept_prof(r.get("summary", ""))
            if dp:
                it["dp"], it["co"] = dp, COLLEGE.get(dp, "융합·기타")
            if pf:
                it["pf"] = pf
            n = naver.get(r["id"])
            if n is not None and re.match(r"^\s*\[(인사|부고|채용|공지)\]", r.get("title") or ""):
                n = None  # 인사·부고·공지는 보도 성과 집계에서 뺌(검색이 무관 기사를 잡음)
            if n is not None:
                rt = toks(r.get("title")) | {w.lower() for w in (pf or [])}
                keep = []
                for url, at in n.get("a", []):
                    at2 = at or ""; tk = toks(at2); ov = len(rt & tk)
                    profhit = any(p_ and p_ in at2 for p_ in (pf or []))
                    gisthit = re.search(r"GIST|지스트|광주과학기술원|광주과기원", at2) is not None
                    if profhit or ov >= 2 or (gisthit and ov >= 1 and any(len(w) >= 3 for w in rt & tk)):
                        keep.append([url, at, ov + (2 if profhit else 0)])
                n = dict(n); n["a"] = keep
                ART_CLAIMS.extend([(url, r["id"], sc) for url, _a, sc in keep])
                it["np"] = n["n"]
                outs = []
                for url, _t, *_r in n.get("a", []):
                    o = outlet_of(url)
                    if o and o not in outs:
                        outs.append(o)
                it["no"] = outs
                it["np"] = len(outs)  # 같은 매체 중복 기사 1곳으로
                na, seen_o = [], set()
                for url, _t, *_r in n.get("a", []):
                    o = outlet_of(url)
                    if not o or o in seen_o or not str(url).startswith("http"):
                        continue
                    seen_o.add(o); na.append([url, clip(_t, 90), o])
                if na:
                    it["na"] = na[:30]
        items.append(it)

# ── 언론보도(In the Media) ──────────────────────────────────────
b = jl("board_070105.json")
for r in (b or {}).get("rows", []):
    t = r.get("title") or ""
    m = re.match(r"\s*\[([^\]]+)\]\s*(.*)$", t)
    outlet, title = (m.group(1).strip(), m.group(2).strip()) if m else (None, t)
    note = None
    m2 = re.search(r"\(([^()]{2,60})\)\s*$", title)
    if m2:
        note = m2.group(1)
    it = {"c": "M", "d": (r.get("date") or "")[:10], "t": clip(title, 200), "u": r.get("link") or "", "o": outlet}
    if note:
        it["s"] = note
        dp, pf = dept_prof(note.replace("교수팀", "교수"))
        if dp:
            it["dp"], it["co"] = dp, COLLEGE.get(dp)
    items.append(it)

# ── 유튜브 ──────────────────────────────────────────────────────
for v in jl("youtube.json", []) or []:
    if not v.get("id"):
        continue
    d = (v.get("publish") or "")[:10]
    desc = (v.get("desc") or "").encode().decode("unicode_escape", errors="ignore") if "\\u" in (v.get("desc") or "") else (v.get("desc") or "")
    desc = desc.replace("\\n", " ")
    it = {"c": "Y", "d": d or None, "t": clip(v.get("title"), 200), "s": clip(desc, 150) or None,
          "u": ("https://www.youtube.com/shorts/" if v.get("kind") == "shorts" else "https://www.youtube.com/watch?v=") + v["id"],
          "v": v.get("views") or None, "k": v.get("likes"), "_id": "y_" + v["id"]}
    if v.get("kind") == "shorts":
        it["sh"] = 1
    items.append(it)

# ── 블로그 ──────────────────────────────────────────────────────
for p in jl("blog.json", []) or []:
    ts = p.get("date")
    d = datetime.datetime.fromtimestamp(ts / 1000, datetime.timezone(datetime.timedelta(hours=9))).date().isoformat() if ts else None
    items.append({"c": "B", "d": d, "t": clip(p.get("title"), 200), "s": clip(p.get("brief"), 160) or None,
                  "u": f"https://blog.naver.com/bestgista/{p['id']}", "k": p.get("like"), "m": p.get("comment"),
                  "cat": p.get("cat"), "_id": "b_" + str(p["id"]), "_hd": ((p.get("thumb") or "").split("?")[0] + "?type=w800") if p.get("thumb") else None})

# ── 같은 기사가 여러 보도자료에 잡히면 낱말이 더 많이 겹치는 보도자료에만 남김 ──
best = {}
for url, rid, sc in ART_CLAIMS:
    if url not in best or sc > best[url][0]:
        best[url] = (sc, {rid})
    elif sc == best[url][0]:
        best[url][1].add(rid)
moved = 0
for x in items:
    if "np" not in x or not x.get("_id", "").startswith("g_"):
        continue
    rid = x["_id"][2:]
    na = [a for a in x.get("na", []) if rid in best.get(a[0], (0, {rid}))[1]]
    moved += len(x.get("na", [])) - len(na)
    x["na"] = na
    x["no"] = [a[2] for a in na]
    x["np"] = len(na)
print("articles reassigned", moved)

# ── 학과 보완: 학과 없이 '○○○ 교수(팀)'만 나온 보도자료 → 같은 이름이 다른 보도에서 늘 붙던 학과로 ──
PROF_ONLY = re.compile(r"(?<![가-힣])([가-힣]{2,4})\s*(?:교수|연구교수)(?:팀|\s*연구팀|\s*연구진|\s*공동연구팀|와|과|는|가|\(|,|\s)")
pmap = collections.defaultdict(collections.Counter); pyr = collections.defaultdict(list)
for x in items:
    if x["c"] in "REP" and x.get("dp") and x.get("pf"):
        for nm in x["pf"]:
            pmap[nm][x["dp"]] += 1; pyr[nm].append(int(x["d"][:4]))
filled = 0
for x in items:
    if x["c"] not in "REP" or x.get("dp") or not x.get("d"):
        continue
    txt = re.sub(r"[・‧∙•․]", "·", (x["t"] or "") + " " + (x.get("s") or ""))
    yr = int(x["d"][:4]); cands = []
    for m in PROF_ONLY.finditer(txt):
        nm = m.group(1)
        if nm in NOT_NAME or nm in cands:
            continue
        before = txt[max(0, m.start() - 14):m.start()]
        if EXTERNAL_BEFORE.search(before.rstrip()) or re.search(r"(대학교|대학|KAIST|POSTECH|UNIST|DGIST|연구원|병원)\s*$", before.strip()):
            continue
        cands.append(nm)
    for nm in cands:
        c = pmap.get(nm)
        if not c:
            continue
        dp, k = c.most_common(1)[0]; tot = sum(c.values())
        ys = pyr[nm]
        if k >= 2 and k / tot >= 0.7 and min(ys) - 3 <= yr <= max(ys) + 3:
            x["dp"], x["co"] = dp, COLLEGE.get(dp, "융합·기타")
            x["pf"] = [n for n in cands if n in pmap][:3]
            x["dpi"] = 1  # 추정으로 붙인 학과
            filled += 1
            break
print("dept filled by professor name", filled)

# ── 재가공(연구성과 → 블로그·유튜브, 60일 안, 낱말 2개 이상 겹침) ───────
sns = [(datetime.date.fromisoformat(x["d"]), toks(x["t"] + " " + (x.get("s") or "")[:60]), x) for x in items if x["c"] in "BY" and x.get("d")]
sns.sort(key=lambda z: z[0])
for x in items:
    if x["c"] != "R" or not x.get("d"):
        continue
    d0 = datetime.date.fromisoformat(x["d"]); tk = toks(x["t"])
    if len(tk) < 2:
        continue
    for d1, t1, y in sns:
        if d1 < d0:
            continue
        if (d1 - d0).days > 60:
            break
        if len(tk & t1) >= 2:
            x["rb"] = 1
            x.setdefault("rl", []).append({"c": y["c"], "d": y["d"], "t": y["t"], "u": y["u"]})
            if len(x["rl"]) >= 3:
                break

# ── 썸네일 위치(sprites.json: {_id: [sheet, idx]}) ─────────────────
for x in items:
    sp = sprites.get(x.get("_id", ""))
    if sp:
        x["ts"] = sp
        x["im"] = x["_id"]
        if x.get("_hd"):
            x["hd"] = x["_hd"]
        if x["_id"] in MD:
            x["md"] = 1
    x.pop("_hd", None)
    x.pop("_id", None)

# 날짜 검증(예: 2018-09-31 같은 잘못된 날짜는 비움)
for x in items:
    if x.get("d"):
        try: datetime.date.fromisoformat(x["d"])
        except Exception: x["d"] = ""
# 빈 값 정리
for x in items:
    for k in [k for k, v in x.items() if v is None or v == "" or v == []]:
        if k not in ("np",):
            x.pop(k)

items.sort(key=lambda x: x.get("d") or "", reverse=True)
cnt = collections.Counter(x["c"] for x in items)
press_n = [x for x in items if x["c"] in "REP" and "np" in x]
depts = [{"n": n, "co": c} for n, c in COLLEGE.items()]
order = ["공과대학", "AI대학", "자연과학대학", "생명·의과학융합대학", "융합·기타", "연구소·센터"]
depts.sort(key=lambda d: (order.index(d["co"]), d["n"]))
meta = {
    "basis": BASIS, "built": datetime.datetime.now().isoformat(timespec="minutes"), "refresh": "하루 여러 번 자동 갱신",
    "counts": dict(cnt), "dpInferred": sum(1 for x in items if x.get("dpi")), "perfFrom": min((x["d"] for x in press_n), default="")[:4] + "년" if press_n else "", "perfN": len(press_n),
    "sourceNote": "홈페이지 미디어센터(GIST Excellence·Events·People·In the Media·갤러리·영상), 유튜브 GIST 채널, 네이버 블로그(bestgista)의 공개 정보와 네이버 뉴스 검색 결과를 모아 정리했습니다.",
    "perfRules": [
        "보도 매체 수: 네이버 뉴스 검색에서 배포 하루 전~30일 뒤 기사를 보도자료 제목 핵심어 3개 + 'GIST'로 찾아, 제목·요약에 핵심어가 2개 이상(또는 GIST와 1개 이상) 들어간 기사만 셌습니다. 같은 매체의 여러 기사는 1곳으로 셉니다.",
        "검색 결과 3쪽(약 30건)까지만 보므로 아주 많이 실린 보도는 실제보다 적게 잡힐 수 있습니다(상한값 30곳 근처). 신문 지면에만 실린 기사와 네이버 뉴스에 기사를 올리지 않는 언론사는 빠집니다.",
        "배포 30일이 안 된 보도자료는 '집계 중'이며, 보통 값·평균 계산에서 뺍니다.",
        "학과·교수는 홈페이지 목록 요약 첫 문단의 '○○학과 ○○○ 교수'를 읽어 붙였습니다. 옛 학과 이름은 지금 학과로 묶었고, 다른 기관 학과는 버렸습니다.",
        "학과 없이 '○○○ 교수(팀)'만 나온 보도자료는, 같은 이름이 다른 보도에서 2번 이상·70% 이상 같은 학과로 나왔고 연도가 가까울 때만 그 학과로 붙였습니다(상세 화면에 '추정' 표시).",
        "사진 수는 홈페이지 게시글에 붙은 그림·사진 파일(jpg·png) 수입니다.",
        "조회수는 기준일 누적값입니다. 블로그는 조회수가 비공개라 공감·댓글 수를 씁니다.",
        "언론보도는 GIST가 홈페이지 「In the Media」에 직접 올린 기사로, 자동 집계와 별개입니다.",
    ],
}
data = {"meta": meta, "depts": depts, "items": items}
OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("items", len(items), dict(cnt), "press_with_np", len(press_n), "bytes", OUT.stat().st_size)
dc = collections.Counter(x.get("dp") for x in items if x["c"] in "REP")
print("dept coverage", sum(v for k, v in dc.items() if k), "/", sum(dc.values()), dc.most_common(20))
print("rb", sum(1 for x in items if x.get("rb")), "/", cnt.get("R"))
