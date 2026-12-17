#!/usr/bin/env python3
"""index.template.html + bible-schedule.json → index.html (배포용 완성 페이지)

365일 분량을 페이지 안에 넣어 두기 때문에, 인터넷이 잠깐 끊기거나
파일을 그냥 열어 봐도 분량 표가 비지 않습니다.

치환 자리
  __SCHEDULE__   365일 분량 (bible-schedule.json, 한 줄 JSON)
  __READ_URLS__  말씀 분량 글자 → 대한성서공회 개역개정 본문 주소 (JSON)

본문 주소는 `bible-reading-build/`(미니앱)에서 66권 전수 검증한 규칙을 그대로 씁니다.
책 이름은 첫 토큰, 그 뒤 첫 숫자가 시작 장입니다.
  아모스 3-5      → book=amo&chap=3
  시편 119        → book=psa&chap=119
  요한2서         → book=2jn&chap=1   (장이 없으면 1장)
  요한계시록 1718 → book=rev&chap=17  (원본 안내문 오타 · 장 수를 넘으면 앞자리부터 줄임)
66권 이름·코드·장수는 `bible-books.json`(미니앱 검증본과 같은 파일)에서 읽습니다.

일반 웹페이지(Netlify)라서 미니앱의 '서로 다른 주소 100개' 제한은 없습니다.
한 해 771개 분량 전부에 링크를 답니다.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, "index.template.html")
SCHEDULE = os.path.join(HERE, "bible-schedule.json")
BOOKS = os.path.join(HERE, "bible-books.json")
OUT = os.path.join(HERE, "index.html")

READ_URL = "https://www.bskorea.or.kr/bible/korbibReadpage.php?version=GAE&book=%s&chap=%d"


def load_books():
    books = json.load(open(BOOKS, encoding="utf-8"))
    assert len(books) == 66, len(books)
    for b in books:
        assert b["name"] and re.match(r"^[1-3a-z]+$", b["code"]) and b["chaps"] >= 1, b
    return {b["name"]: b for b in books}


def start_chap(part, book):
    """'아모스 8-9' → 8 · '요한2서' → 1 · '요한계시록 1718'(원본 오타) → 17"""
    _name, _, rest = part.partition(" ")
    m = re.search(r"\d+", rest)
    if not m:
        return 1
    digits = m.group(0)
    n = int(digits)
    if n > book["chaps"] and len(digits) > len(str(book["chaps"])):
        for L in range(len(digits) - 1, 0, -1):
            t = int(digits[:L])
            if 1 <= t <= book["chaps"]:
                n = t
                break
    return n if 1 <= n <= book["chaps"] else None


def url_of(part, books):
    name, _, _rest = part.partition(" ")
    book = books.get(name)
    if not book:
        return ""
    chap = start_chap(part, book)
    if chap is None:
        return ""
    return READ_URL % (book["code"], chap)


def read_urls(data, books):
    """말씀 분량 글자 → 본문 주소. 같은 글자는 같은 주소라 한 번만 담습니다."""
    urls = {}
    missing = []
    for day in data:
        for part in day["p"]:
            if part in urls:
                continue
            url = url_of(part, books)
            if not url:
                missing.append(part)
                continue
            urls[part] = url
    assert not missing, "no bible url for: %s" % missing[:5]
    for url in urls.values():
        assert url.startswith(READ_URL.split("%s")[0]), url
    return urls


def main():
    template = open(TPL, encoding="utf-8").read()
    data = json.loads(open(SCHEDULE, encoding="utf-8").read().strip())
    assert isinstance(data, list) and len(data) == 365, "분량은 365일이어야 합니다"
    for token in ("__SCHEDULE__", "__READ_URLS__"):
        assert token in template, "템플릿에 %s 자리가 없습니다" % token

    books = load_books()
    urls = read_urls(data, books)

    compact = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    urls_json = json.dumps(urls, ensure_ascii=False, separators=(",", ":"))
    page = template.replace("__SCHEDULE__", compact).replace("__READ_URLS__", urls_json)
    assert "__SCHEDULE__" not in page and "__READ_URLS__" not in page
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page)
    print("built", os.path.relpath(OUT, HERE), len(page.encode("utf-8")), "bytes ·",
          len(urls), "본문 링크(" + str(len({d["d"] for d in data})) + "일 분량)")


if __name__ == "__main__":
    main()
