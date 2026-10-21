"""앨범 커버(Cover Art Archive) 유무를 미리 확인해 data/cache/covers.json 에 남긴다 (선택).

웹 화면은 이미지를 못 불러오면 브라우저에서 바로 생성 슬리브로 바꾸지만, Streamlit 의 st.image 는 깨진 이미지를
그대로 보여주므로 이 결과를 보고 커버 / 레코드 그림 중 하나를 고른다. 이미지 자체는 내려받지 않는다(HEAD 요청만).

실행: python -m crate.data_prep.collect_covers   (300장 기준 약 2~3분)
"""
import json
import sys
import time

import requests

from crate.core.http import user_agent
from crate.data_prep import domain


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    path = domain.covers_path()
    known = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    session = requests.Session()
    session.headers["User-Agent"] = user_agent()
    items = domain.load_items()
    for i, it in enumerate(items, 1):
        url = domain.cover_url(it, 250)
        if it["id"] in known or not url:
            known.setdefault(it["id"], False)
            continue
        try:
            r = session.head(url, allow_redirects=False, timeout=15)
            known[it["id"]] = r.status_code in (200, 302, 307)
        except requests.RequestException:
            continue  # 다음 실행 때 다시 확인
        time.sleep(0.3)
        if i % 25 == 0:
            print(f"[{i}/{len(items)}] 커버 있음 {sum(known.values())}", flush=True)
            path.write_text(json.dumps(known), encoding="utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(known), encoding="utf-8")
    print(f"\n커버 있음 {sum(known.values())}/{len(items)}장")


if __name__ == "__main__":
    main()
