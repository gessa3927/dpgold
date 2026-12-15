"""시험용: 한국금거래소 메인 시세를 GitHub 서버에서 직접 읽을 수 있는지 확인 (읽기만, 저장 안 함).

브라우저 없이 HTML을 받아 build_prices.py와 같은 형식({ts, out})으로 만들고,
변환 결과를 화면에만 출력한다. prices.json은 건드리지 않는다.
"""
import json
import os
import re
import sys
import urllib.request
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_prices  # noqa: E402

URL = "https://www.koreagoldx.co.kr/"
KEYS = {"순금시세": "gold24", "18K 금시세": "gold18", "14K 금시세": "gold14", "백금시세": "platinum", "은시세": "silver"}


class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.row, self.cell, self.in_td = [], None, None, False
        self.attrs_log = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr":
            self.row = {"text": [], "cells": []}
        elif tag in ("td", "th") and self.row is not None:
            self.in_td = tag == "td"
            self.cell = []
        for k, v in attrs:
            if k.startswith("data-") and v and re.search(r"\d", v):
                self.attrs_log.append((tag, k, v[:80]))

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.row is not None and self.cell is not None:
            t = re.sub(r"\s+", " ", "".join(self.cell)).strip()
            if tag == "td":
                self.row["cells"].append(t)
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.row is not None:
            self.row["text"].append(data)
        if self.cell is not None:
            self.cell.append(data)


def main():
    req = urllib.request.Request(URL, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
        "Accept-Language": "ko-KR,ko;q=0.9",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status = r.status
            html = r.read().decode("utf-8", errors="replace")
    except Exception as e:  # 차단·시간초과 등
        print(f"접속 실패: {type(e).__name__}: {e}")
        sys.exit(1)
    print(f"HTTP {status}, {len(html):,} bytes")
    ts = (re.search(r"고시시간\s*:\s*([\d\- :]+)", re.sub(r"<[^>]+>", " ", html)) or [None, None])[1]
    print("고시시간:", ts)

    p = Rows()
    p.feed(html)
    out, seen = {}, set()
    for row in p.rows:
        t = re.sub(r"\s+", " ", "".join(row["text"])).strip()
        for k, key in KEYS.items():
            if t.startswith(k) and key not in seen:
                seen.add(key)
                out[key] = {"cells": row["cells"]}
                print(f"{key}: {row['cells']}")
    print("숫자 있는 data- 속성 예시:", p.attrs_log[:15])
    print("스크립트에 보이는 데이터 주소 후보:", sorted(set(re.findall(r"""['"]([^'"]*(?:ajax|api|json|price|sise)[^'"]*)['"]""", html, re.I)))[:20])

    if len(out) < 5:
        print(f"표에서 {len(out)}/5 품목만 찾음 → 이 방식으로는 못 읽음")
        sys.exit(2)
    try:
        data = build_prices.build({"ts": ts or "", "out": out})
    except Exception as e:
        print(f"변환 실패: {type(e).__name__}: {e}")
        sys.exit(3)
    print("변환 결과(저장 안 함):")
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
