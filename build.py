#!/usr/bin/env python3
"""index.template.html + bible-schedule.json → index.html (배포용 완성 페이지)

365일 분량을 페이지 안에 넣어 두기 때문에, 인터넷이 잠깐 끊기거나
파일을 그냥 열어 봐도 분량 표가 비지 않습니다.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, "index.template.html")
SCHEDULE = os.path.join(HERE, "bible-schedule.json")
OUT = os.path.join(HERE, "index.html")


def main():
    template = open(TPL, encoding="utf-8").read()
    raw = open(SCHEDULE, encoding="utf-8").read().strip()
    data = json.loads(raw)
    assert isinstance(data, list) and len(data) == 365, "분량은 365일이어야 합니다"
    assert "__SCHEDULE__" in template, "템플릿에 __SCHEDULE__ 자리가 없습니다"

    compact = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    page = template.replace("__SCHEDULE__", compact)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page)
    print("built", os.path.relpath(OUT, HERE), len(page.encode("utf-8")), "bytes")


if __name__ == "__main__":
    main()
