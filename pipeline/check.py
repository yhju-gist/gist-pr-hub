#!/usr/bin/env python3
"""올리기 전 점검: 하나라도 어긋나면 실패(올리지 않음)."""
import json, sys, os, re
from pathlib import Path
site = Path(sys.argv[1])
d = json.loads((site / "data-core.json").read_text(encoding="utf-8"))
n = len(d["items"]); prev = int(os.environ.get("PREV_COUNT", "0") or 0)
ok = True
def bad(m):
    global ok; ok = False; print("점검 실패:", m)
if n < 8000: bad(f"항목 수가 너무 적음 {n}")
if prev and n < prev * 0.98: bad(f"항목이 줄어듦 {prev} → {n}")
m = d["meta"]
if sum(m["counts"].values()) != n: bad("meta.counts 합계 불일치")
idx = (site / "index.html").read_text(encoding="utf-8")
for k in ["id=\"intro\"", "data-core.json", m["basis"]]:
    if k not in idx: bad("index.html 에 없음: " + k)
for f in ["fonts/pretendard-400.woff2", "js/echarts.min.js", "data-more.json"]:
    if not (site / f).exists(): bad("파일 없음: " + f)
missing = [x["im"] for x in d["items"] if x.get("im") and not (site / "img" / "sm" / f"{x['im']}.webp").exists()]
if len(missing) > 50: bad(f"썸네일 없음 {len(missing)}건")
print(f"점검: 항목 {n}(이전 {prev}) · 기준일 {m['basis']} · 썸네일 없음 {len(missing)} · {'통과' if ok else '실패'}")
sys.exit(0 if ok else 1)
