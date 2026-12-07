"""GIST 홍보 허브 — 홈페이지(정적 사이트) 빌드: app/index.html + data.json → site/
사용: python3 make_site.py [이미지폴더(sm·md 있는 곳)]"""
import re, sys, os, json, shutil, subprocess, pathlib, collections, html as _H
R = pathlib.Path(os.environ.get("PRHUB_ROOT", pathlib.Path(__file__).parent))
APP, OUT = R / "app", pathlib.Path(os.environ.get("PRHUB_OUT", R / "site"))
FONTS = R / "fonts_src"
OUT.mkdir(exist_ok=True); (OUT / "fonts").mkdir(exist_ok=True)
(OUT / "js").mkdir(exist_ok=True)
(OUT / "fonts" / "serif-700.woff2").unlink(missing_ok=True)  # 명조 잔재 삭제
src = (APP / "index.html").read_text(encoding="utf-8")
data = (APP / "data.json").read_text(encoding="utf-8")
# P43 감사 관문(빌드 단계): meta 와 실제 항목 수가 어긋나면 멈춤
_D = json.loads(data); _c = collections.Counter(x['c'] for x in _D['items'])
assert dict(_c) == _D['meta']['counts'] and sum(1 for x in _D['items'] if x['c'] in 'REP' and x.get('np') is not None) == _D['meta']['perfN'], 'meta.counts/perfN 불일치'
# 1) 글꼴: 실제 쓰는 글자만 잘라 woff2 (Pretendard, SIL OFL)
chars = set(src) | set(data) | set("0123456789,.%()·~-–— ")
txt = "".join(sorted(c for c in chars if ord(c) > 31))
(pathlib.Path(os.environ.get("RUNNER_TEMP", R)) / "_chars.txt").write_text(txt, encoding="utf-8")
for w, n in [(400, "Regular"), (600, "SemiBold"), (800, "ExtraBold")]:
    subprocess.run(["pyftsubset", str(FONTS / f"Pretendard-{n}.woff2"), f"--text-file={pathlib.Path(os.environ.get('RUNNER_TEMP', R))/'_chars.txt'}", "--flavor=woff2",
                    "--layout-features=kern,liga,tnum,lnum", f"--output-file={OUT/'fonts'/f'pretendard-{w}.woff2'}"], check=True)
face = "".join(f"@font-face{{font-family:'Pretendard';font-weight:{w};font-display:swap;src:url(fonts/pretendard-{w}.woff2) format('woff2')}}" for w in (400, 600, 800))
face += "@font-face{font-family:'Pretendard';font-weight:500;font-display:swap;src:url(fonts/pretendard-400.woff2) format('woff2')}@font-face{font-family:'Pretendard';font-weight:700;font-display:swap;src:url(fonts/pretendard-600.woff2) format('woff2')}@font-face{font-family:'Pretendard';font-weight:900;font-display:swap;src:url(fonts/pretendard-800.woff2) format('woff2')}"
# 1-2) 숫자·영문: Inter Tight 600/800 (SIL OFL). 700→600, 900→800
for w in (600, 800):
    shutil.copy(R / "fonts_extra" / f"inter-tight-latin-{w}-normal.woff2", OUT / "fonts" / f"inter-tight-{w}.woff2")
face += "".join(f"@font-face{{font-family:'Inter Tight';font-weight:{w};font-display:swap;src:url(fonts/inter-tight-{f}.woff2) format('woff2')}}" for w, f in ((600, 600), (700, 600), (800, 800), (900, 800)))
# 2) 머리: 완전한 문서로
body = src
body = re.sub(r'<link rel="preconnect"[^>]*>\s*', "", body)
body = re.sub(r'<link rel="stylesheet" href="https://fonts.googleapis.com[^>]*>\s*', "", body)
body = re.sub(r'<link rel="artifact-thumbnail"[^>]*>\s*', "", body)
body = re.sub(r'<meta name="claude:[^>]*>\s*', "", body)
body = body.replace('<script src="https://cdnjs.cloudflare.com/ajax/libs/echarts/5.5.1/echarts.min.js"></script>', '<script src="js/echarts.min.js"></script>')
title = re.search(r"<title>(.*?)</title>", body).group(1)
body = body.replace(f"<title>{title}</title>", "", 1)
body = body.replace('--sans:"Pretendard GIST","Pretendard",', '--sans:"Pretendard GIST","Pretendard",', 1)
head = f'''<!doctype html><html lang="ko" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title} · 광주과학기술원 홍보 연감</title><meta name="description" content="광주과학기술원(GIST) 홈페이지 보도자료·언론보도, 유튜브, 네이버 블로그와 네이버 뉴스 보도를 한곳에 모은 홍보 연감. 보도성과·학과·연구자·보고서·배포 전 점검.">
<meta property="og:title" content="GIST 홍보 연감"><meta property="og:description" content="보도자료 한 건이 몇 곳에 실렸는지, 어느 학과·연구자의 이야기였는지까지."><meta property="og:image" content="https://yhju-gist.github.io/gist-pr-hub/og.jpg"><meta property="og:url" content="https://yhju-gist.github.io/gist-pr-hub/"><meta name="theme-color" content="#DC2715">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='4' fill='%23DC2715'/%3E%3Crect x='17' y='6' width='9' height='9' fill='%23fff'/%3E%3C/svg%3E">
<link rel="preload" href="fonts/pretendard-800.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="fonts/pretendard-400.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="fonts/pretendard-600.woff2" as="font" type="font/woff2" crossorigin>
<style>{face}body{{margin:0}}[hidden]{{display:none!important}}</style><script>window.__SITE=1</script></head><body>'''
# ── 5라운드 후처리(사이트판 전용, app/index.html 은 그대로). _rep: 대상 문자열이 정확히 1번 있어야 함 ──
def _rep(s, a, b):
    assert s.count(a) == 1, ("후처리 기준 문자열을 못 찾음", a[:70], s.count(a))
    return s.replace(a, b)
D = json.loads(data)
_TIT = re.compile(r'(명예|연구|석좌|초빙|겸임|특임)?교수')
for x in D["items"]:
    x.pop("hd", None)  # P09: 사이트판 hdUrl()은 __SITE 에서 hd 를 안 씀
    if x.get("pf"): x["pf"] = [p for p in x["pf"] if not _TIT.fullmatch(p)]  # G1 기능9: 이름 자리에 든 직함 빼기
    if "pf" in x and not x["pf"]: x.pop("pf")
assert not any(re.search('교수$', p) for x in D["items"] for p in x.get("pf", [])), "pf 에 직함이 남음"
# P03 표지 사진·설명을 HTML 에 바로(데이터 기다리지 않음). COVER 는 index.html 에서 읽어 따라감
cm = re.search(r'const COVER=\{im:"([^"]+)",pos:"([^"]+)"\}', body); cim, cpos = cm.group(1), cm.group(2)
def capT(t):  # index.html capT 와 같은 규칙: 앞 인용구 떼고 첫 말줄임 앞까지, 8자 미만이면 원래 제목
    o = t or ""; c = re.sub(r'^\s*[“"][^”“"]*[”“"]\s*', "", o); c = re.split(r'…|\.\.\.', c)[0].strip(); return c if len(c) >= 8 else o
cit = next((x for x in D["items"] if x.get("im") == cim), None)
try:  # G1 성능: 휴대폰용 가로 800 표지
    from PIL import Image as _I
    _c = _I.open(APP / "img" / "md" / f"{cim}.webp"); _c = _c.convert("RGB"); _c.thumbnail((800, 800)); _c.save(APP / "img" / "md" / f"{cim}-800.webp", "WEBP", quality=72); CSET = True
    # G2 성능: DPR 2~3 휴대폰용 가로 1080 표지(1280 원본 대신)
    _c2 = _I.open(APP / "img" / "md" / f"{cim}.webp").convert("RGB"); _c2.thumbnail((1080, 1080)); _c2.save(APP / "img" / "md" / f"{cim}-1080.webp", "WEBP", quality=55, method=6)
except Exception as e:
    print("작은 표지 생략:", e); CSET = False
CSRC = f"img/md/{cim}-800.webp 800w, img/md/{cim}-1080.webp 1080w, img/md/{cim}.webp 1280w"
if (APP / "img" / "md" / f"{cim}-2400.webp").exists(): CSRC += f", img/md/{cim}-2400.webp 2400w"  # 15회차: PC 큰 화면 고화질
CSIZ = "(max-width:640px) 92vw, 100vw"  # G2 성능: DPR3 휴대폰(390×3≈1076)이 1280 대신 1080 을 고르게
cimg_attr = (f'srcset="{CSRC}" sizes="{CSIZ}" ' if CSET else "")
cpre_attr = (f' imagesrcset="{CSRC}" imagesizes="{CSIZ}"' if CSET else "")
# G2 모션: 탭 오프너 사진도 가로 800 변형을 만들어 srcset 으로(휴대폰·느린 회선)
S800 = []
try:
    from PIL import Image as _I2
    for _im in sorted(set(re.findall(r'\{im:"(g_\d+)",pos:"[^"]+",no:', src))):
        _f = APP / "img" / "md" / f"{_im}.webp"
        if _f.exists():
            _o = _I2.open(_f).convert("RGB"); _o.thumbnail((800, 800)); _o.save(APP / "img" / "md" / f"{_im}-800.webp", "WEBP", quality=70, method=6); S800.append(_im)
except Exception as e:
    print("오프너 작은 사진 생략:", e)
_YS = sorted({x["d"][:4] for x in D["items"] if x.get("d")})
HERO_Y = f"{_YS[0]}–{_YS[-1]}" if _YS else "–"
BASIS = "기준일 " + D["meta"]["basis"] + " · " + (D["meta"].get("refresh") or "주간 갱신")
ccap = f"<b>{_H.escape(capT(cit['t']))}</b><span>{_H.escape((cit.get('d') or '').replace('-', '.'))} · GIST 홈페이지</span>" if cit else ""
# P33 사진 가로세로 비율표(빌드 때 계산, 화면에 숫자로 나오지 않음)
try:
    from PIL import Image
    IMAR = {f.stem: (lambda z: round(z[0] / z[1], 2))(Image.open(f).size) for f in sorted((APP / "img" / "md").glob("*.webp")) if not f.stem.endswith(("-800", "-1080"))}
except Exception as e:
    print("사진 비율표 생략:", e); IMAR = {}
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
# P08 데이터·표지 조기 요청, echarts defer
head = _rep(head, '<script>window.__SITE=1</script>',
  f'<link rel="preload" as="image" href="img/md/{cim}.webp"{cpre_attr} fetchpriority="high">'
  '<script>window.__SITE=1;window.__IMAR=' + J(IMAR) + ';window.__S800=' + J(S800) + ';window.__dataP=new Promise(ok=>{let d=0;const go=()=>{if(d)return;d=1;ok(fetch("data-core.json",{cache:"no-cache",priority:"low"}).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}).then(j=>{/* G2 성능: 그래프 엔진은 데이터가 온 뒤에 받는다(표지 사진과 대역폭 다툼 방지) */if(!window.echarts&&!document.querySelector(\'script[src$="echarts.min.js"]\')){const s=document.createElement("script");s.src="js/echarts.min.js";s.onload=s.onerror=()=>{s.dataset.done=1};document.head.append(s)}return j}))};const i=new Image();i.onload=i.onerror=go;i.sizes="' + CSIZ + '";' + (f'i.srcset="{CSRC}";' if CSET else '') + 'i.src="img/md/' + cim + '.webp";setTimeout(go,2500)});window.__dataP.catch(()=>{})</script>'
  # G1 성능3: 데이터 전 첫 화면 뼈대(오늘 챙길 일 자리). G2: renderTodo 가 끝나 html.td 가 붙을 때까지 유지
  '<style>html:not(.td) body[data-view="overview"] .todo-q[hidden]{visibility:visible!important;background:linear-gradient(90deg,var(--soft,#F4F3F0) 0 23%,transparent 23% 25.6%,var(--soft,#F4F3F0) 25.6% 48.6%,transparent 48.6% 51.2%,var(--soft,#F4F3F0) 51.2% 74.2%,transparent 74.2% 76.8%,var(--soft,#F4F3F0) 76.8% 100%) center/100% 44px no-repeat}'
  '@media (max-width:980px){html:not(.td) body[data-view="overview"] .todo-q[hidden]{background:repeating-linear-gradient(180deg,var(--soft,#F4F3F0) 0 28px,transparent 28px 38px) 0 8px/100% calc(100% - 8px) no-repeat}}</style>')
if "document.body.dataset.view=(function" not in body:  # P06: app 에 이미 있으면 건너뜀(자리 예약 CSS 는 app R5 블록에 있음)
    head = head.replace('</head><body>', '</head><body><script>document.body.dataset.view=(function(v){return /^(perf|dept|report|archive|plan)$/.test(v)?v:"overview"})((location.hash||"").slice(1).split("?")[0])</script>')
body = _rep(body, '<script src="js/echarts.min.js"></script>', '')  # G2 성능: echarts 는 __dataP 에서 데이터 도착 뒤 주입
body = _rep(body, '      <a href="#ask">AI에게 묻기</a>\n', '')  # G2 성능: 사이트판 탭 목록을 데이터 전후로 같게
body = _rep(body, '<span class="yr" id="heroYears">–</span>', f'<span class="yr" id="heroYears">{HERO_Y}</span>')
body = _rep(body, '/* ECharts 테마: 축은 먹색 한 줄, 눈금선은 점선 괘선, 숫자는 Inter Tight */\nif(window.echarts){',
  '/* ECharts 테마: 축은 먹색 한 줄, 눈금선은 점선 괘선, 숫자는 Inter Tight */\nwindow.__ecTheme=()=>{if(!window.echarts||window.__ecT)return;window.__ecT=1;')
body = _rep(body, '}catch(e){}\n}\nconst adTheme=', '}catch(e){}\n};window.__ecTheme();\nconst adTheme=')
body = _rep(body, 'const r=await fetch("data.json",{cache:"no-cache"});\n    if(!r.ok)throw new Error(r.status);\n    DATA=await r.json();',
  'DATA=await(window.__dataP||fetch("data-core.json",{cache:"no-cache"}).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}));')
body = _rep(body, '  renderHero();document.documentElement.classList.add("dl");\n  route();',
  '  renderHero();document.documentElement.classList.add("dl");\n'
  '  await new Promise(r=>{if(window.echarts)return r();const s=document.querySelector(\'script[src$="echarts.min.js"]\');if(!s||s.dataset.done)return r();s.addEventListener("load",r,{once:true});s.addEventListener("error",r,{once:true})});window.__ecTheme&&window.__ecTheme();\n'
  '  await new Promise(r=>requestAnimationFrame(()=>setTimeout(r,0)));try{await document.fonts.ready}catch(e){}\n'
  '  if(document.documentElement.classList.contains("intro-on")&&!window.__introPast)await new Promise(r=>{window.__introGate=r;setTimeout(()=>{if(window.__introGate===r){window.__introGate=null;r()}},20000)});\n  route();')
# P09 나머지 데이터(data-more) 합치기. hay 식은 load() 원식과 같아야 함 — 원식 바뀌면 같이 바꿀 것
body = _rep(body, '  heroIntro();armReveal();renderCartBar();\n}',
  '  heroIntro();armReveal();renderCartBar();\n'
  '  fetch("data-more.json",{cache:"no-cache"}).then(r=>r.ok?r.json():null).catch(()=>null).then(M=>{if(!M){window.__moreFail=1;alertBox("본문 일부를 불러오지 못해 제목 위주로 검색합니다.");const c=$("#arCount");if(c&&!$("#moreNote"))c.insertAdjacentHTML("beforebegin",\'<p class="note" id="moreNote">본문 일부를 불러오지 못해 제목 위주로 검색합니다.</p>\');return}M.forEach((m,i)=>{if(m&&ITEMS[i])Object.assign(ITEMS[i],m)});ITEMS.forEach(it=>{it.hay=(it.t+" "+(it.s||"")+" "+(it.dp||"")+" "+(it.pf||[]).join(" ")+" "+(it.o||"")).toLowerCase()});const keep=current==="overview"&&!state.q;for(const k in RENDERED)if(!(keep&&k===current))delete RENDERED[k];if(!keep)rerender()}).catch(e=>console.error(e));\n}')
body = _rep(body, '<div class="chip-basis" id="basisChip">데이터 불러오는 중</div>\n    </header>',
  f'<div class="chip-basis" id="basisChip">{_H.escape(BASIS)}</div>\n    </header>\n    <figure class="cover" id="cover" aria-hidden="true"><img src="img/md/{cim}.webp" {cimg_attr}alt="" fetchpriority="high" style="object-position:{cpos}" onerror="this.closest(\'figure\').classList.add(\'noimg\')"><figcaption>{ccap}</figcaption></figure>')
(OUT / "index.html").write_text(head + body + "</body></html>", encoding="utf-8")
# P09 데이터 둘로 — core(첫 화면) / more(요약 s·다시 소개 rl; 최근 200건 요약은 core 에 남김). data.json 은 호환용 전체본(hd 제외)
(OUT / "data.json").write_text(J(D), encoding="utf-8")
recent = {id(x) for x in sorted([x for x in D["items"] if x.get("d") and x.get("c") != "M"], key=lambda x: x["d"], reverse=True)[:200]}
more = []
for x in D["items"]:
    m = {}
    if "rl" in x: m["rl"] = x.pop("rl")
    if "s" in x and id(x) not in recent: m["s"] = x.pop("s")
    more.append(m or 0)
(OUT / "data-core.json").write_text(J(D), encoding="utf-8")
(OUT / "data-more.json").write_text(J(more), encoding="utf-8")
# P10 echarts 맞춤 묶음(bar·line·heatmap·treemap·markPoint, SVG) — 없으면 전체판
shutil.copy(APP / ("ec.custom.js" if (APP / "ec.custom.js").exists() else "ec.js"), OUT / "js" / "echarts.min.js")
if (R / "app" / "img" / "ci").resolve() != (OUT / "img" / "ci").resolve():
    shutil.copytree(R / "app" / "img" / "ci", OUT / "img" / "ci", dirs_exist_ok=True)
if len(sys.argv) > 1:
    img = pathlib.Path(sys.argv[1])
    for sub in ("sm", "md"):
        if (img / sub).exists():
            shutil.copytree(img / sub, OUT / "img" / sub, dirs_exist_ok=True)
# 2-2) 유튜브 썸네일(y_*.webp)이 sm 에 다 있는지 세고, 빠진 것은 빌드 때 ytimg에서 받아 넣는다(사이트는 외부 요청 없음)
try:
    import io, urllib.request
    from PIL import Image
    sm = OUT / "img" / "sm"
    if sm.is_symlink():
        sm = sm.resolve()
    sm.mkdir(parents=True, exist_ok=True)
    yid = sorted({x["im"] for x in json.loads(data)["items"] if str(x.get("im", "")).startswith("y_")}) if any("im" in x for x in json.loads(data)["items"][:50]) else []
    if not yid:  # data.json 에 im 이 없으면 유튜브 주소에서 영상 id 를 뽑는다
        for x in json.loads(data)["items"]:
            if x.get("c") == "Y":
                m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", x.get("u", ""))
                if m: yid.append("y_" + m.group(1))
        yid = sorted(set(yid))
    miss = [i for i in yid if not (sm / f"{i}.webp").exists()]
    got = 0
    for i in miss:
        try:
            raw = urllib.request.urlopen(f"https://i.ytimg.com/vi/{i[2:]}/hqdefault.jpg", timeout=10).read()
            im = Image.open(io.BytesIO(raw)).convert("RGB"); im.thumbnail((480, 270)); im.save(sm / f"{i}.webp", "WEBP", quality=78); got += 1
        except Exception:
            if got == 0 and miss.index(i) >= 4:  # 처음 5건이 모두 실패하면 접속 불가로 보고 멈춤
                print("ytimg 접속 불가 — 썸네일 받기 중단"); break
    print(f"유튜브 썸네일: 전체 {len(yid)} · 있던 것 {len(yid)-len(miss)} · 새로 받음 {got} · 여전히 없음 {len(miss)-got}")
except Exception as e:
    print("유튜브 썸네일 점검 생략:", e)
if (APP / "thumb.jpg").exists():
    shutil.copy(APP / "thumb.jpg", OUT / "og.jpg")
print("site ok", sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) // 1024, "KB")
