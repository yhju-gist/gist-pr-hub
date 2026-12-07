#!/usr/bin/env bash
# 매일 자동 갱신: 수집 → data.json → 사이트 다시 만들기(저장소 맨 위에 씀)
set -euo pipefail
cd "$(dirname "$0")"
ln -sfn ../../img app/img            # 사진은 저장소 img 를 그대로 씀
BASIS=$(TZ=Asia/Seoul date +%F)
export PREV_COUNT=$(python3 -c "import json;print(len(json.load(open('../data-core.json',encoding='utf-8'))['items']))" 2>/dev/null || echo 0)
python3 collect.py
python3 build.py src app/data.json "$BASIS"
PRHUB_OUT=.. python3 make_site.py
python3 check.py ..
