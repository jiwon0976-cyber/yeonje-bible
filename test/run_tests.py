#!/usr/bin/env python3
"""소그룹 매일성경 공용 웹페이지 — 구조 검사 + 화면(quickjs) + API 핸들러(quickjs) 테스트.

화면: iPhone 사파리에서 쓰는 정적 페이지(index.html).
API : Netlify Function(netlify/functions/state.mjs) — Blob 저장소는 스텁으로 바꿔 실행합니다.
"""
import hashlib
import json
import os
import re
import sys

import quickjs
from lxml import html as lxml_html

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAGE_PATH = os.path.join(ROOT, "index.html")
FUNC_PATH = os.path.join(ROOT, "netlify", "functions", "state.mjs")

fails = []


def check(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + ("" if cond or not extra else "  << " + str(extra)))
    if not cond:
        fails.append(name)


page = open(PAGE_PATH, encoding="utf-8").read()
doc = lxml_html.fromstring(page)
ids = [e.get("id") for e in doc.iter() if e.get("id")]

print("== 1. 페이지 구조 ==")
check("title = 매일성경 함께 읽기", "매일성경" in (doc.findtext(".//title") or ""), doc.findtext(".//title"))
check("placeholder 치환 완료", "__SCHEDULE__" not in page)
check("viewport-fit=cover (아이폰 노치)", "viewport-fit=cover" in page)
check("safe-area-inset 사용", "env(safe-area-inset" in page)
check("라이트/다크 모드", page.count("prefers-color-scheme: dark") >= 1)
check("Hahmlet + Pretendard", "Hahmlet" in page and "Pretendard" in page)

scripts = [s for s in doc.iter("script") if s.text and "var SCHEDULE" in s.text]
check("페이지 스크립트 1개", len(scripts) == 1, len(scripts))
page_script = scripts[0].text

used = set(re.findall(r"el\('([A-Za-z0-9_]+)'\)", page_script))
missing = sorted(used - set(ids))
check("스크립트가 참조하는 id가 HTML에 모두 있음", not missing, missing)

m = re.search(r"var SCHEDULE = (\[.*?\]);\n", page, re.S)
check("SCHEDULE JSON 추출", bool(m))
data = json.loads(m.group(1))
bykey = {e["d"]: e["p"] for e in data}
check("365일 분량", len(data) == 365, len(data))
check("12-14 = 아모스 3-5 / 요한1서 1 / 잠언 17", bykey.get("12-14") == ["아모스 3-5", "요한1서 1", "잠언 17"], bykey.get("12-14"))
check("bible-schedule.json 도 같은 분량", json.load(open(os.path.join(ROOT, "bible-schedule.json"), encoding="utf-8")) == data)

# 말씀 분량 → 대한성서공회 개역개정 본문
BSK = "https://www.bskorea.or.kr/bible/korbibReadpage.php?version=GAE&book="
books_path = os.path.join(ROOT, "bible-books.json")
books = json.load(open(books_path, encoding="utf-8")) if os.path.exists(books_path) else []
check("66권 표 파일", len(books) == 66, len(books))
# 미니앱(bible-reading-build)에서 66권 전수 확인한 표와 같은 파일이어야 합니다.
BOOKS_SHA = "8e87609fed82e988e863ad610fdf7f13a45f3fb56e5db4bf35f8a49aaebfa20d"
sha = hashlib.sha256(open(books_path, "rb").read()).hexdigest() if os.path.exists(books_path) else ""
check("66권 표가 미니앱 전수 검증본과 같음", sha == BOOKS_SHA, sha[:12])
m_url = re.search(r"var READ_URLS = (\{.*?\});\n", page, re.S)
check("READ_URLS 주입", bool(m_url))
urls = json.loads(m_url.group(1)) if m_url else {}
check("모든 분량(365일·771개)에 본문 주소", len(urls) == 771 and all(urls.get(p) for day in data for p in day["p"]), len(urls))
check("본문 주소는 https 개역개정(GAE)", bool(urls) and all(u.startswith(BSK) and "chap=" in u for u in urls.values()))
for passage, want in [
    ("아모스 3-5", "amo&chap=3"), ("요한1서 1", "1jn&chap=1"), ("잠언 17", "pro&chap=17"),
    ("시편 119", "psa&chap=119"), ("요한2서", "2jn&chap=1"), ("유다서", "jud&chap=1"),
    ("요나 1-4", "jnh&chap=1"), ("오바댜 1", "oba&chap=1"), ("요한계시록 1718", "rev&chap=17"),
]:
    check("본문 주소 " + passage + " → " + want, urls.get(passage) == BSK + want, urls.get(passage))
codes = {b["code"] for b in books}
used_codes = {u[len(BSK):].split("&")[0] for u in urls.values()}
check("주소의 책 코드는 66권 표 안", bool(used_codes) and used_codes <= codes, sorted(used_codes - codes))
check("본문 링크는 새 탭 + noopener", '<a class="plink"' in page_script and 'target="_blank" rel="noopener"' in page_script)
check("분량 글자 그대로 + '본문 →' 힌트", "'<span class=\"pgo\"" in page_script and "본문 →" in page_script)

# 홀리바이블
a_open = doc.xpath('//a[@id="linkOpen"]')
check("#linkOpen 앵커 1개", len(a_open) == 1, len(a_open))
if a_open:
    a = a_open[0]
    check("홀리바이블 href", a.get("href") == "https://www.biblenote.kr", a.get("href"))
    check("홀리바이블 target=_blank", a.get("target") == "_blank", a.get("target"))
    check("홀리바이블 rel noopener", "noopener" in (a.get("rel") or ""), a.get("rel"))

# 연제교회 오늘 말씀
a_y = doc.xpath('//a[@id="linkYonje"]')
check("#linkYonje 앵커 1개", len(a_y) == 1, len(a_y))
if a_y:
    y = a_y[0]
    check("연제교회 target=_blank", y.get("target") == "_blank", y.get("target"))
    check("연제교회 rel noopener", "noopener" in (y.get("rel") or ""), y.get("rel"))
check("연제교회 주소로 날짜별 .htm 조립", "'http://yjiark.iptime.org/dbonp/' + mm + '.htm'" in page_script)
check("연제교회 링크에 target=_blank 유지", "linkYonje" in page_script and "target" not in page_script.split("linkYonje")[1][:120])
if a_y:
    check("연제교회는 누르면 바로 열리는 링크(복사·가로채기 없음)",
          not (a_y[0].get("onclick") or a_y[0].get("data-act") or a_y[0].get("href", "").startswith("#")),
          a_y[0].attrib)
    check("연제교회 href 는 http 주소", (a_y[0].get("href") or "").startswith("http://yjiark.iptime.org/dbonp/"), a_y[0].get("href"))

# 실시간 공유 표시
for wanted in ["livebar", "liveDot", "liveText", "syncText", "refreshBtn", "liveNote"]:
    check("상단 공유 표시 요소 #" + wanted, wanted in ids)
check('"실시간 공유 중" 문구', "실시간 공유 중" in page_script)
check("새로고침 버튼", 'id="refreshBtn"' in page and "새로고침" in page)
check("자동 새로고침(폴링)", "POLL_MS" in page_script and "setInterval(tick" in page_script)
check("화면 복귀 시 새로고침", "visibilitychange" in page_script)

# 체크 UI
check("이름 앞 체크 동그라미", "box.className = 'box'" in page_script and "data-act', 'toggle'" in page_script)
check("카드 누르면 완료/미완료 (aria-pressed)", "aria-pressed" in page_script and "function toggleMember" in page_script)
check("✎ 수정 · ✕ 빼기", "('이름 수정', 'edit'" in page_script and "('빼기', 'del'" in page_script)

# 분량별 체크 (구약 · 신약 · 시편/잠언)
check("분량 알약 버튼 CSS", ".mpills" in page and ".pill{" in page and ".pill.on" in page)
check("분량별 체크 함수", "function togglePart" in page_script and "data-act', 'part'" in page_script)
check("이름 동그라미는 한꺼번에", "function toggleMember" in page_script and "dropPartMask(S.view, id)" in page_script)
check("세 분량이 차면 그날 완료", "mask === onesMask(partCount(iso))" in page_script)
check("알약 라벨은 구약·신약·시편/잠언", "'시편·잠언'" in page_script and "function partLabels" in page_script)
check("이 기기 저장에 분량별 키", "gbw_part_" in page_script)
check("리마인드 문구는 미완료자만", "아직 체크 안 되신 '" in page_script)
check("전원 완독 문구", "전원 완독했어요" in page_script)
check("월별 달력", "function renderCalendar" in page_script and 'id="cal"' in page)

# 안전한 이름 렌더
check("이름은 textContent로", "nm.textContent = m.name" in page_script)
check("innerHTML로 이름을 넣지 않음", not re.search(r"innerHTML\s*=\s*[^;]*m\.name", page_script))

# 사진
file_inputs = doc.xpath('//input[@type="file"]')
check("사진 입력 1개 · accept=image/* · capture 없음",
      len(file_inputs) == 1 and file_inputs[0].get("accept") == "image/*" and not file_inputs[0].get("capture"),
      file_inputs[0].attrib if file_inputs else "missing")
check("사진은 최근 2주만 보관 안내", "최근 2주" in page)

# 로컬 폴백
check("localStorage 폴백 키", "gbw_members" in page_script and "gbw_chk_" in page_script and "gbw_photo_" in page_script)
check("API 실패 시 로컬 안내", "이 기기에만 저장 중" in page_script and "공유 서버에 연결되지 않았어요" in page_script)
check("동시 수정용 델타 전송 (check op)", "op: 'check', date: S.view" in page_script)

print("\n== 2. 배포 파일 ==")
toml = open(os.path.join(ROOT, "netlify.toml"), encoding="utf-8").read()
check("netlify.toml [build]", "[build]" in toml)
check("publish = dist (함수 소스가 정적으로 안 나감)", 'publish = "dist"' in toml, toml.split("\n")[1:5])
check("빌드가 index.html을 dist로 복사", "cp index.html bible-schedule.json dist/" in toml)
check("functions 디렉터리 지정", 'functions = "netlify/functions"' in toml)
check("/api/* → 함수 리다이렉트", 'from = "/api/*"' in toml and "/.netlify/functions/:splat" in toml)

pkg = json.load(open(os.path.join(ROOT, "package.json"), encoding="utf-8"))
check("package.json @netlify/blobs 의존성", "@netlify/blobs" in pkg.get("dependencies", {}), pkg.get("dependencies"))
check("package.json type=module", pkg.get("type") == "module", pkg.get("type"))

func_src = open(FUNC_PATH, encoding="utf-8").read()
check("함수: @netlify/blobs import", "from '@netlify/blobs'" in func_src and "getStore" in func_src)
check("함수: export default handler", "export default async function handler" in func_src)
check("함수: GET/POST 분기", "req.method === 'GET'" in func_src and "req.method === 'POST'" in func_src)
check("함수: 날짜+사람 단위 키 (c/날짜/사람)",
      "'c/' + parsed.iso + '/' + memberId" in func_src, "check key")
check("함수: 분량별 키 (q/날짜/사람/번호)",
      "'q/' + parsed.iso + '/' + memberId + '/'" in func_src, "parts key")
check("함수: 분량별 체크 op", "op === 'parts'" in func_src and "bad_parts" in func_src)
check("함수: 분량 키는 목록만으로 읽음", "readMonthParts" in func_src and "listAll(store, prefix)" in func_src)
check("함수: 다 켜지면 c/로 합침", "const allOn = flags.every" in func_src and "cKey" in func_src)
check("함수: 예전 '1' 체크와 호환", "c/" in func_src and "parts: parts" in func_src)
check("함수: 통째 덮어쓰기 없음 (한 키 set/delete)",
      "await store.set(key, '1')" in func_src and "await store.delete(key)" in func_src)
check("함수: 사진 보관 기간 정리", "prunePhotos" in func_src and "PHOTO_KEEP_DAYS" in func_src)
check("함수: 기본 명단 4명", all(n in func_src for n in ["'지원'", "'성희'", "'은진'", "'유미'"]))
check("함수: 멱등 시드(meta/init)", "meta/init" in func_src)

readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
check("README: Netlify Import", "Import an existing project" in readme or "Add new site" in readme)
check("README: GitHub 저장소 안내", "GitHub" in readme)
check("README: 로컬 미리보기 안내", "미리보기" in readme or "http.server" in readme)

print("\n== 3. 화면 동작 (quickjs + DOM 스텁 + 가짜 API) ==")

SHIM = open(os.path.join(HERE, "shim.js"), encoding="utf-8").read()
IDS_JS = ("var __ELEMENT_IDS = " + json.dumps(ids) + ";\n"
         + "var __BIBLENOTE_OK = " + ("true" if 'href="https://www.biblenote.kr"' in page else "false") + ";")
DB0 = {"members": [], "checks": {}, "photos": {}, "rev": 1}


def js_run(script, preload=None, db=None, mode="remote", img=(1200, 900), label=""):
    ctx = quickjs.Context()
    ctx.eval("var __PRELOAD = " + json.dumps(preload or {}, ensure_ascii=False) + ";")
    ctx.eval("var __PRELOAD_DB = " + json.dumps(db or DB0, ensure_ascii=False) + ";")
    ctx.eval("var __API_MODE = " + json.dumps(mode) + ";")
    ctx.eval("var __PRELOAD_IMG_W = %d, __PRELOAD_IMG_H = %d;" % img)
    ctx.eval(IDS_JS)
    ctx.eval(SHIM)
    ctx.eval(page_script)
    ctx.eval(script)
    results = json.loads(ctx.eval("JSON.stringify(__R)"))
    if label:
        passed = sum(1 for r in results if r["ok"])
        print("  -- %s: %d/%d" % (label, passed, len(results)))
    for r in results:
        check(r["name"], r["ok"], r["extra"])
    return results


TODAY = None  # 페이지와 같은 계산(브라우저 로컬 날짜)을 쓰도록 JS에서 todayISO() 로 확인


def db_with_four(extra_checks=None):
    members = [
        {"id": "m1", "name": "지원", "createdAt": 1},
        {"id": "m2", "name": "성희", "createdAt": 2},
        {"id": "m3", "name": "은진", "createdAt": 3},
        {"id": "m4", "name": "유미", "createdAt": 4},
    ]
    checks = dict(extra_checks or {})
    return {"members": members, "checks": checks, "photos": {}, "rev": 1}


import datetime
_today = datetime.date.today().isoformat()
DB_FIRST = db_with_four({_today + "/m1": "1"})

# ── A. 처음 열기 · 체크 ──────────────────────────────
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
var TD = todayISO();
T('A1 4명 명단으로 시작', S.members.length === 4 && S.members[0].name === '지원' && S.members[3].name === '유미', JSON.stringify(S.members));
T('A2 "실시간 공유 중" 배지', el('liveText').textContent === '실시간 공유 중', el('liveText').textContent);
T('A3 마지막 확인 시각 표시', /^\d\d:\d\d 확인$/.test(el('syncText').textContent), el('syncText').textContent);
T('A4 처음 1 / 4명 완료', el('doneCount').textContent === '1 / 4명 완료', el('doneCount').textContent);
T('A5 로컬 안내는 숨김', el('liveNote').hidden === true);
T('A6 오늘 날짜 카드', el('dateText').textContent === (partsOf(TD).m + '월 ' + partsOf(TD).d + '일'), el('dateText').textContent);
T('A7 오늘 분량 3줄', (el('readings').innerHTML.split('class="rrow').length - 1) === 3, el('readings').innerHTML.slice(0, 90));
T('A8 분량 태그(구약/신약/시편·잠언)', el('readings').innerHTML.indexOf('구약') > 0 && el('readings').innerHTML.indexOf('신약') > 0 && el('readings').innerHTML.indexOf('시편·잠언') > 0);
T('A9 연제교회 오늘 말씀 링크', el('linkYonje').href === 'http://yjiark.iptime.org/dbonp/' + mmdd(TD) + '.htm', el('linkYonje').href);
T('A10 홀리바이블 링크는 페이지에 그대로', __BIBLENOTE_OK === true);
T('A11 문구는 미완료 세 분만', el('remindText').textContent.indexOf('아직 체크 안 되신 성희님, 은진님, 유미님!') > 0, el('remindText').textContent);
T('A12 GET 한 번 · 연/월/날짜', __gets().length === 1 && __lastGet().url.indexOf('date=' + TD) > 0, __lastGet() ? __lastGet().url : 'none');
T('A13 달력에 오늘 칸', el('cal').innerHTML.indexOf('data-k="' + TD + '"') > 0);
T('A14 12월 칩 활성', el('mChips').innerHTML.indexOf('class="chip on" data-m="' + partsOf(TD).m + '"') > 0, el('mChips').innerHTML.slice(0, 90));

var n0 = __posts().length;
el('teamList').fire('click', TT('toggle', 'm2'));
var p = __lastPost();
T('A15 체크하면 POST check', __posts().length === n0 + 1 && p.op === 'check' && p.member === 'm2' && p.checked === true && p.date === TD, JSON.stringify(p));
T('A16 서버에 저장', __DB.checks[TD + '/m2'] === '1');
T('A17 2 / 4명 완료', el('doneCount').textContent === '2 / 4명 완료', el('doneCount').textContent);
T('A18 진행 막대 50%', el('bar').style.width === '50%', el('bar').style.width);
T('A19 문구에서 성희님 빠짐', el('remindText').textContent.indexOf('성희님') < 0, el('remindText').textContent);

el('teamList').fire('click', TT('toggle', 'm2'));
T('A20 다시 누르면 해제', !__DB.checks[TD + '/m2'] && el('doneCount').textContent === '1 / 4명 완료', el('doneCount').textContent);

el('teamList').fire('click', TT('toggle', 'm2'));
el('teamList').fire('click', TT('toggle', 'm3'));
el('teamList').fire('click', TT('toggle', 'm4'));
T('A21 전원 완독 배지', el('allDone').hidden === false && el('remindText').textContent.indexOf('전원 완독했어요') > 0, el('remindText').textContent);
T('A22 축하 문구 버튼', el('copyBtn').textContent === '축하 문구 복사', el('copyBtn').textContent);
T('A23 달력 12-14 전원 완독', el('cal').innerHTML.indexOf('data-k="' + TD + '"') > 0 && /cell full/.test(el('cal').innerHTML.split('data-k="' + TD + '"')[0].split('<button').pop()), el('monthSum').textContent);
""", db=DB_FIRST, label="A 처음 열기·체크")

# ── B. 날짜 · 월 이동 ────────────────────────────────
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
selectDate('2026-01-02');
T('B1 날짜 이동', el('dateText').textContent === '1월 2일' && el('weekText').textContent.indexOf('금요일') === 0, el('dateText').textContent + ' ' + el('weekText').textContent);
T('B2 연제교회 링크 갱신', el('linkYonje').href === 'http://yjiark.iptime.org/dbonp/01-02.htm', el('linkYonje').href);
T('B3 그날 분량', el('readings').innerHTML.indexOf('창세기 3-4') > 0, el('readings').innerHTML.slice(0, 80));
T('B4 1월 칩 활성', el('mChips').innerHTML.indexOf('class="chip on" data-m="1"') > 0, el('mChips').innerHTML.slice(0, 100));
T('B5 1월 달력 GET', __lastGet().url.indexOf('month=1') > 0, __lastGet().url);
T('B6 오늘로 돌아오기', (goToday() === true) && el('dateText').textContent === (partsOf(todayISO()).m + '월 ' + partsOf(todayISO()).d + '일'), el('dateText').textContent);
T('B7 이전 날 버튼', (function(){ el('prevDay').fire('click', {}); return S.view === shiftDate(todayISO(), -1); })(), S.view);
T('B8 04-29는 분량 1줄', (function(){ selectDate('2026-04-29'); return (el('readings').innerHTML.split('class="rrow').length - 1) === 1; })(), el('readings').innerHTML.slice(0, 60));
T('B9 달력 클릭으로 이동', (function(){ el('cal').fire('click', { target: { closest: function(s){ return s === '[data-k]' ? { getAttribute: function(){ return '2026-01-05'; }, dataset: {} } : null; } } }); return S.view === '2026-01-05'; })(), S.view);
""", db=DB_FIRST, label="B 날짜·월 이동")

# ── B2. 달만 바꿔 볼 때 오늘 체크가 지워지지 않음 ──────
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
var TD = todayISO();
selectMonth(11);
T('K1 달을 바꾸면 그 달을 GET', __lastGet().url.indexOf('month=11') > 0, __lastGet().url);
T('K2 11월 달력이 그려짐', el('cal').innerHTML.indexOf('data-k="2026-11-01"') > 0, el('cal').innerHTML.slice(0, 80));
T('K3 보고 있던 날짜는 그대로', S.view === TD, S.view);
T('K4 12-14 체크가 지워지지 않음', el('doneCount').textContent === '1 / 4명 완료', el('doneCount').textContent);
T('K5 달력으로 11월 날짜 고르면 이동', (function(){ el('cal').fire('click', { target: { closest: function(s){ return s === '[data-k]' ? { getAttribute: function(){ return '2026-11-03'; }, dataset: {} } : null; } } }); return S.view === '2026-11-03'; })(), S.view);
""", db=DB_FIRST, label="B2 달력만 넘기기")

# ── C. 다른 자매님 체크 반영 ─────────────────────────
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
var TD = todayISO();
__DB.checks[TD + '/m4'] = '1';
__bumpRev();
var g0 = __gets().length;
tick();
T('C0 바로 이어서 부르면 건너뜀 (20초 간격)', __gets().length === g0, __gets().length);
S.lastSync = Date.now() - 30000;
tick();
T('C1 폴링으로 다른 자매님 체크 반영', el('doneCount').textContent === '2 / 4명 완료', el('doneCount').textContent);
T('C2 안내 토스트', el('toast').textContent.indexOf('새로 반영') > 0, el('toast').textContent);
T('C3 배지는 그대로 공유 중', el('liveText').textContent === '실시간 공유 중', el('liveText').textContent);
var before = __gets().length;
el('refreshBtn').fire('click', {});
T('C4 새로고침 버튼이 GET', __gets().length === before + 1, __gets().length);
__DB.checks[TD + '/m3'] = '1';
__bumpRev();
S.lastSync = Date.now() - 30000;
tick();
T('C5 새로고침 후 3/4', el('doneCount').textContent === '3 / 4명 완료', el('doneCount').textContent);
T('C6 문구도 갱신', el('remindText').textContent.indexOf('은진님') < 0 && el('remindText').textContent.indexOf('성희님') > 0, el('remindText').textContent);
var g1 = __gets().length;
S.lastAct = Date.now() - 10 * 60 * 1000;
S.lastSync = Date.now() - 25000;
tick();
T('C7 오래 안 건드리면 1분 간격', __gets().length === g1, __gets().length);
S.lastAct = Date.now();
tick();
T('C8 다시 건드리면 바로 확인', __gets().length === g1 + 1, __gets().length);
""", db=DB_FIRST, label="C 다른 자매님 체크")

# ── D. 공유 서버가 없을 때 (로컬 폴백) ───────────────
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
T('D1 "이 기기에만 저장 중" 배지', el('liveText').textContent === '이 기기에만 저장 중', el('liveText').textContent);
T('D2 안내문 보임', el('liveNote').hidden === false && el('liveNote').innerHTML.indexOf('공유 서버') >= 0, el('liveNote').innerHTML);
T('D3 4명 명단은 그대로', S.members.length === 4 && S.members[1].name === '성희', S.members.length);
T('D4 화면도 그려짐', el('cal').innerHTML.indexOf('data-k=') > 0);
var n0 = __posts().length;
el('teamList').fire('click', TT('toggle', 'm3'));
T('D5 로컬에 저장', localStorage.getItem('gbw_chk_' + todayISO()) === '["m3"]', localStorage.getItem('gbw_chk_' + todayISO()));
T('D6 서버로는 안 보냄', __posts().length === n0, __posts().length);
T('D7 화면 1 / 4명', el('doneCount').textContent === '1 / 4명 완료', el('doneCount').textContent);
T('D8 다시 누르면 지움', (function(){ el('teamList').fire('click', TT('toggle', 'm3')); return localStorage.getItem('gbw_chk_' + todayISO()) === null; })(), localStorage.getItem('gbw_chk_' + todayISO()));
""", mode="missing", label="D 로컬 폴백")

# ── L. 처음부터 연결이 안 될 때 (오프라인 첫 방문) ────
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
T('L1 로컬 모드로 시작', el('liveText').textContent === '이 기기에만 저장 중', el('liveText').textContent);
T('L2 안내문', el('liveNote').hidden === false, el('liveNote').innerHTML);
T('L3 명단은 보임', S.members.length === 4);
el('teamList').fire('click', TT('toggle', 'm4'));
T('L4 이 기기에 저장', localStorage.getItem('gbw_chk_' + todayISO()) === '["m4"]', localStorage.getItem('gbw_chk_' + todayISO()));
T('L5 화면 반영', el('doneCount').textContent === '1 / 4명 완료', el('doneCount').textContent);
T('L6 다시 보낼 것도 없음', S.pending.length === 0, S.pending.length);
""", mode="down", label="L 오프라인 첫 방문")

# ── E. 한 기기 저장값 이어받기 ───────────────────────
preload = {
    "gbw_members": json.dumps([{"id": "m1", "name": "지원"}, {"id": "m2", "name": "성희"},
                               {"id": "m3", "name": "은진"}, {"id": "m4", "name": "유미"}], ensure_ascii=False),
    "gbw_chk_" + _today: '["m2","m4"]',
}
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
T('E1 저장된 명단', S.members.length === 4 && S.members[2].name === '은진', S.members.length);
T('E2 저장된 체크 이어짐', el('doneCount').textContent === '2 / 4명 완료', el('doneCount').textContent);
T('E3 로컬 모드 안내', el('liveText').textContent === '이 기기에만 저장 중');
""", preload=preload, mode="missing", label="E 저장값 이어받기")

# ── F. 팀원 추가 · 이름 수정 · 빼기 ───────────────────
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
T('F0 처음 4명', S.members.length === 4);
var bad = addMember('   ');
T('F1 빈 이름 거절', bad.ok === false && bad.msg === '이름을 적어 주세요', JSON.stringify(bad));
var dup = addMember('지원');
T('F2 중복 이름 거절', dup.ok === false && dup.msg === '이미 있는 이름이에요', JSON.stringify(dup));
el('addName').value = '혜진';
el('addForm').fire('submit', { preventDefault: function () { } });
var p = __lastPost();
T('F3 추가하면 POST member.add', p && p.op === 'member.add' && p.name === '혜진', JSON.stringify(p));
T('F4 5명이 됨', S.members.length === 5 && S.members[4].name === '혜진', JSON.stringify(S.members));
T('F5 새 사람 행', __rowOf('혜진') !== null && __rowOf('혜진').className === 'mrow', __rowOf('혜진') ? __rowOf('혜진').className : 'null');
T('F6 입력칸 비움', el('addName').value === '');
var id = S.members[4].id;
startEdit(id);
T('F7 수정 입력 열림', __rowOf('혜진').className === 'mrow editing' && __rowOf('혜진').children[0].value === '혜진', __rowOf('혜진').className);
commitRename(id, '혜진2');
T('F8 이름 수정 POST', __lastPost().op === 'member.rename' && __lastPost().name === '혜진2', JSON.stringify(__lastPost()));
T('F9 이름 바뀜', S.members[4].name === '혜진2', S.members[4].name);
askDelete(id);
T('F10 빼기 전 한 번 확인', __rowOf('혜진2').className === 'mrow confirm');
cancelRow();
T('F11 취소하면 그대로', S.members.length === 5);
askDelete(id);
delMember(id);
T('F12 빼기 POST', __lastPost().op === 'member.remove' && __lastPost().id === id, JSON.stringify(__lastPost()));
T('F13 다시 4명', S.members.length === 4, S.members.length);
""", db=DB_FIRST, label="F 팀원 관리")

# ── G. 사진 인증 ─────────────────────────────────────
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
var TD = todayISO();
T('G0 처음엔 올리기 버튼', el('photoView').innerHTML.indexOf('사진 찍기 / 올리기') >= 0, el('photoView').innerHTML.slice(0, 60));
el('photoInput').files = [{ type: 'image/png', dataUrl: 'data:image/png;base64,' + new Array(2001).join('A') }];
el('photoInput').fire('change', {});
var c0 = __toDataURLCalls[0] || {};
T('G1 긴 변 1000px · JPEG 0.72', c0.w === 1000 && c0.h === 750 && c0.type === 'image/jpeg' && c0.q === 0.72, JSON.stringify(c0));
var c1 = __toDataURLCalls[__toDataURLCalls.length - 1] || {};
T('G2 380KB 넘으면 한 단계 더 줄임', c1.w === 800 && c1.h === 600, JSON.stringify(c1));
T('G3 사진 올리기 POST', __lastPost().op === 'photo.set' && __lastPost().date === TD, __lastPost() ? __lastPost().op : 'none');
T('G4 서버에 저장', typeof __DB.photos[TD] === 'string' && __DB.photos[TD].indexOf('data:image/jpeg') === 0);
T('G5 썸네일 표시', el('photoView').innerHTML.indexOf('photothumb') > 0);
T('G6 용량 표시', el('photoInfo').textContent.indexOf('KB') > 0, el('photoInfo').textContent);
T('G7 저장 안내', el('photoNote').textContent.indexOf('사진을 올렸어요') === 0, el('photoNote').textContent);
T('G8 달력에 사진 표시', el('photoDays') === null || el('cal').innerHTML.indexOf('pdot') > 0, el('cal').innerHTML.indexOf('pdot'));
el('photoView').fire('click', TAP('#photoThumb'));
T('G9 탭하면 크게 보기', el('photoLight').classList.contains('on') && el('photoLightImg').src === __DB.photos[TD]);
el('photoLight').fire('click', {});
T('G10 닫힘', !el('photoLight').classList.contains('on'));
el('photoView').fire('click', TAP('#photoDel'));
T('G11 ✕는 한 번 더 확인', el('photoView').innerHTML.indexOf('지울까요') > 0 && typeof __DB.photos[TD] === 'string');
el('photoView').fire('click', TAP('#photoDelOk'));
T('G12 확인하면 삭제', !__DB.photos[TD] && el('photoView').innerHTML.indexOf('사진 찍기') >= 0);
__toDataURLCalls = [];
el('photoInput').files = [{ type: 'application/pdf', dataUrl: 'data:application/pdf;base64,AA' }];
el('photoInput').fire('change', {});
T('G13 사진이 아니면 안내', el('photoNote').textContent.indexOf('사진 파일을 골라') === 0, el('photoNote').textContent);
T('G14 다른 날은 사진 없음', (function () { selectDate(shiftDate(todayISO(), -1)); return el('photoView').innerHTML.indexOf('사진 찍기') >= 0; })(), el('photoTitle').textContent);
""", db=DB_FIRST, label="G 사진 인증")

# ── H. 이름에 태그가 들어와도 글자로만 ────────────────
db_xss = {"members": [{"id": "m1", "name": "<b>x</b>", "createdAt": 1}], "checks": {}, "photos": {}, "rev": 1}
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
var row = memberRow(S.members[0]);
T('H1 이름은 글자 그대로', row.children[0].children[0].children[1].textContent === '<b>x</b>', row.children[0].children[0].children[1].textContent);
T('H2 명단 HTML에 태그가 안 들어감', el('teamList').innerHTML.indexOf('<b>') < 0, el('teamList').innerHTML);
""", db=db_xss, label="H 이름 안전 표시")

# ── I. 연결이 끊겼다가 다시 보내기 ───────────────────
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
T('I0 처음 공유 중', el('liveText').textContent === '실시간 공유 중');
__mode = 'down';
el('teamList').fire('click', TT('toggle', 'm3'));
T('I1 누른 것은 화면에 바로', el('doneCount').textContent === '2 / 4명 완료', el('doneCount').textContent);
T('I2 배지에 끊김 표시', el('liveText').textContent.indexOf('연결이 끊겼어요') === 0, el('liveText').textContent);
T('I3 다시 보낼 목록에 쌓임', S.pending.length === 1, S.pending.length);
T('I4 안내 문구', el('toast').textContent.indexOf('다시 보낼게요') > 0, el('toast').textContent);
__mode = 'remote';
flushPending();
T('I5 다시 보내면 비워짐', S.pending.length === 0, S.pending.length);
T('I6 서버에 반영', __DB.checks[todayISO() + '/m3'] === '1');
T('I7 배지 복구', el('liveText').textContent === '실시간 공유 중', el('liveText').textContent);
""", db=DB_FIRST, label="I 끊김·재전송")

# ── N. 본문 링크 · 분량 알약 ──────────────────────────
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
selectDate('2026-12-14');
var h = el('readings').innerHTML;
T('N1 세 분량 모두 본문 링크', (h.split('class="plink"').length - 1) === 3, h.slice(0, 160));
T('N2 아모스 3-5 → amo 3장', h.indexOf('book=amo&amp;chap=3') > 0, h.slice(0, 220));
T('N3 요한1서 1 → 1jn 1장', h.indexOf('book=1jn&amp;chap=1') > 0);
T('N4 잠언 17 → pro 17장', h.indexOf('book=pro&amp;chap=17') > 0);
T('N5 새 탭 + noopener', h.indexOf('target="_blank" rel="noopener"') > 0);
T('N6 분량 글자·본문 힌트 그대로', h.indexOf('아모스 3-5') > 0 && h.indexOf('본문 →') > 0);
T('N7 연제교회 오늘 말씀 링크 유지', el('linkYonje').href === 'http://yjiark.iptime.org/dbonp/12-14.htm', el('linkYonje').href);
T('N8 다른 달 분량도 링크', (function () { selectDate('2026-01-02'); return el('readings').innerHTML.indexOf('book=gen&amp;chap=3') > 0; })(), el('readings').innerHTML.slice(0, 120));
selectDate('2026-12-14');

var pills = memberRow(S.members[0]).children[1];
T('N9 분량 알약 3개', !!pills && pills.className === 'mpills' && pills.children.length === 3, pills ? pills.children.length : 'none');
T('N10 알약 글자 구약·신약·시편/잠언',
  pills.children[0].textContent === '구약' && pills.children[1].textContent === '신약' && pills.children[2].textContent === '시편·잠언',
  pills.children.map(function (b) { return b.textContent; }).join('/'));
T('N11 처음엔 다 꺼짐', pills.children.every(function (b) { return b.getAttribute('aria-pressed') === 'false'; }));

var n0 = __posts().length;
el('teamList').fire('click', TT('part', 'm2', 0));
var p = __lastPost();
T('N12 알약 하나 누르면 POST parts', __posts().length === n0 + 1 && p.op === 'parts' && p.member === 'm2' && p.date === '2026-12-14' && JSON.stringify(p.parts) === '[true,false,false]', JSON.stringify(p));
T('N13 서버에 부분 체크 저장', __DB.parts['2026-12-14/m2'] === '100', JSON.stringify(__DB.parts));
T('N14 아직 완료 아님', el('doneCount').textContent === '0 / 4명 완료', el('doneCount').textContent);
var r2 = __rowOf('성희');
T('N15 누른 알약만 켜짐', r2.children[1].children[0].className === 'pill on' && r2.children[1].children[1].className === 'pill', r2.children[1].children[0].className);

el('teamList').fire('click', TT('part', 'm2', 1));
el('teamList').fire('click', TT('part', 'm2', 2));
T('N16 세 분량이 차면 그날 완료', __DB.checks['2026-12-14/m2'] === '1' && el('doneCount').textContent === '1 / 4명 완료', el('doneCount').textContent);
T('N17 완료면 분량 키 정리', !__DB.parts['2026-12-14/m2'], JSON.stringify(__DB.parts));
T('N18 완료 줄 표시', __rowOf('성희').className === 'mrow done', __rowOf('성희').className);

el('teamList').fire('click', TT('toggle', 'm2'));
T('N19 동그라미면 한꺼번에 해제', el('doneCount').textContent === '0 / 4명 완료' && !__DB.checks['2026-12-14/m2'], el('doneCount').textContent);
T('N20 해제하면 알약도 다 꺼짐', (function () { var r = __rowOf('성희'); return r.children[1].children.every(function (b) { return b.getAttribute('aria-pressed') === 'false'; }); })());
el('teamList').fire('click', TT('toggle', 'm2'));
T('N21 동그라미면 한꺼번에 체크', el('doneCount').textContent === '1 / 4명 완료' && (function () { var r = __rowOf('성희'); return r.children[1].children.every(function (b) { return b.getAttribute('aria-pressed') === 'true'; }); })());

selectDate('2026-04-29');
T('N22 1분량인 날은 알약 1개', memberRow(S.members[0]).children[1].children.length === 1, memberRow(S.members[0]).children[1].children.length);
selectDate('2026-08-25');
var pl = memberRow(S.members[0]).children[1];
T('N23 같은 태그가 둘이면 책 이름으로', pl.children[0].textContent === '욥기' && pl.children[1].textContent === '신약' && pl.children[2].textContent === '시편',
  pl.children.map(function (b) { return b.textContent; }).join('/'));
selectDate('2026-12-14');
T('N24 달력: 일부 분량만 읽어도 표시', (function () { el('teamList').fire('click', TT('part', 'm3', 0)); return /cell some/.test(el('cal').innerHTML); })(), el('monthSum').textContent);
""", db=db_with_four(), label="N 본문 링크·분량 알약")

# ── M. 예전 체크 데이터와 호환 ──────────────────────
db_legacy = db_with_four({'2026-12-14/m1': '1'})
db_legacy['parts'] = {'2026-12-14/m3': '101'}
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
selectDate('2026-12-14');
var r1 = __rowOf('지원');
T('M1 예전 boolean 체크는 세 알약 모두 켜짐', r1.children[1].children.every(function (b) { return b.getAttribute('aria-pressed') === 'true'; }), r1.children[1].children.map(function (b) { return b.getAttribute('aria-pressed'); }).join(','));
T('M2 예전 체크도 완료로 셈', el('doneCount').textContent === '1 / 4명 완료', el('doneCount').textContent);
var r3 = __rowOf('은진');
T('M3 서버의 부분 체크(101)를 알약에', r3.children[1].children[0].className === 'pill on' && r3.children[1].children[1].className === 'pill' && r3.children[1].children[2].className === 'pill on', r3.children[1].children[0].className);
T('M4 부분 체크는 완료로 안 침', el('doneCount').textContent === '1 / 4명 완료', el('doneCount').textContent);
el('teamList').fire('click', TT('part', 'm3', 1));
T('M5 남은 하나 채우면 완료', __DB.checks['2026-12-14/m3'] === '1' && el('doneCount').textContent === '2 / 4명 완료', el('doneCount').textContent);
el('teamList').fire('click', TT('part', 'm1', 2));
T('M6 예전 체크에서 하나 끄면 부분으로', !__DB.checks['2026-12-14/m1'] && __DB.parts['2026-12-14/m1'] === '110' && el('doneCount').textContent === '1 / 4명 완료', JSON.stringify(__DB.parts));
""", db=db_legacy, label="M 예전 체크 호환")

# ── P. 이 기기 저장에서도 분량 알약 ─────────────────
preload_p = {
    "gbw_members": json.dumps([{"id": "m1", "name": "지원"}, {"id": "m2", "name": "성희"},
                               {"id": "m3", "name": "은진"}, {"id": "m4", "name": "유미"}], ensure_ascii=False),
    "gbw_part_2026-12-14": '{"m3":"100"}',
}
js_run(r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
T('P1 이 기기 모드', el('liveText').textContent === '이 기기에만 저장 중', el('liveText').textContent);
selectDate('2026-12-14');
var r = __rowOf('은진');
T('P2 저장된 부분 체크 이어짐', r.children[1].children[0].className === 'pill on' && r.children[1].children[1].className === 'pill', r.children[1].children[0].className);
el('teamList').fire('click', TT('part', 'm3', 1));
T('P3 알약 체크가 이 기기에 저장', localStorage.getItem('gbw_part_2026-12-14') === '{"m3":"110"}', localStorage.getItem('gbw_part_2026-12-14'));
el('teamList').fire('click', TT('part', 'm3', 2));
T('P4 셋 다 차면 완료로 저장', localStorage.getItem('gbw_chk_2026-12-14') === '["m3"]' && localStorage.getItem('gbw_part_2026-12-14') === null, localStorage.getItem('gbw_chk_2026-12-14') + ' / ' + localStorage.getItem('gbw_part_2026-12-14'));
T('P5 화면도 완료', el('doneCount').textContent === '1 / 4명 완료', el('doneCount').textContent);
T('P6 서버로는 안 보냄', __posts().length === 0, __posts().length);
""", preload=preload_p, mode="missing", label="P 이 기기 저장·분량 알약")

print("\n== 4. API 핸들러 (state.mjs) — Blob 스텁으로 실행 ==")

STORE_STUB = r"""
var console = { log: function () { }, error: function () { }, warn: function () { } };
var crypto = { randomUUID: function () { return 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'; } };
function __Store() { this.map = {}; }
__Store.prototype.get = function (key, opts) {
  if (!Object.prototype.hasOwnProperty.call(this.map, key)) return null;
  var v = this.map[key];
  if (opts && opts.type === 'json') { try { return JSON.parse(v); } catch (e) { return null; } }
  return v;
};
__Store.prototype.set = function (key, value) { this.map[key] = String(value); };
__Store.prototype.delete = function (key) { delete this.map[key]; };
__Store.prototype.list = function (opts) {
  var prefix = (opts && opts.prefix) || '';
  var self = this;
  var keys = Object.keys(this.map).filter(function (k) { return k.indexOf(prefix) === 0; }).sort();
  var start = opts && opts.cursor ? parseInt(opts.cursor, 10) : 0;
  var page = keys.slice(start, start + 1000);
  var next = start + 1000 < keys.length ? String(start + 1000) : undefined;
  return { blobs: page.map(function (k) { return { key: k }; }), directories: [], nextCursor: next };
};
__Store.prototype.keys = function () { return Object.keys(this.map).sort(); };
"""


def load_handler():
    src = open(FUNC_PATH, encoding="utf-8").read()
    src = re.sub(r"^import .*?;\s*$", "", src, flags=re.M)
    src = src.replace("export default async function handler", "async function handler")
    src = re.sub(r"^export \{.*?\};?\s*$", "", src, flags=re.M | re.S)
    src = re.sub(r"^export (async function|function|const|let|var)", r"\1", src, flags=re.M)
    assert "export " not in src, "export 키워드가 남았습니다"
    return src


HANDLER_SRC = load_handler()

HANDLER_TESTS = r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
var __done = false, __boom = null;
(function () {
  var st = new __Store();
  (async function () {
    var g = await handleGet({ year: 2026, month: 12 }, st);
    T('J1 GET ok', g.status === 200 && g.body.ok === true, g.status);
    T('J2 처음 열면 기본 명단 4명', g.body.members.length === 4 && g.body.members[0].name === '지원' && g.body.members[3].name === '유미', JSON.stringify(g.body.members));
    T('J3 체크는 아직 비어 있음', Object.keys(g.body.days).length === 0);
    T('J4 stateId 8자', /^[0-9a-f]{8}$/.test(g.body.stateId), g.body.stateId);
    T('J5 두 번째 GET은 명단이 늘지 않음', (await handleGet({ year: 2026, month: 12 }, st)).body.members.length === 4);

    var m1 = g.body.members[0].id;
    var m2 = g.body.members[1].id;

    var r = await handlePost({ op: 'check', date: '2026-12-14', member: m1, checked: true }, st);
    T('J6 체크 저장', r.status === 200 && r.body.days['2026-12-14'] && r.body.days['2026-12-14'].indexOf(m1) === 0, JSON.stringify(r.body.days));
    T('J7 날짜+사람 키 하나로 저장', st.map['c/2026-12-14/' + m1] === '1', st.keys().join(','));
    T('J8 다른 사람 체크도 따로 저장', (await handlePost({ op: 'check', date: '2026-12-14', member: m2, checked: true }, st)).body.days['2026-12-14'].length === 2);
    T('J9 서로 덮어쓰지 않음', st.map['c/2026-12-14/' + m1] === '1' && st.map['c/2026-12-14/' + m2] === '1');
    T('J10 해제하면 키 삭제', (await handlePost({ op: 'check', date: '2026-12-14', member: m2, checked: false }, st)).body.days['2026-12-14'].length === 1 && !st.map['c/2026-12-14/' + m2]);

    var bad = await handlePost({ op: 'check', date: '2026-12-14', member: 'nope', checked: true }, st);
    T('J11 모르는 팀원은 409', bad.status === 409 && bad.body.code === 'unknown_member', bad.status + ' ' + bad.body.code);
    var bad2 = await handlePost({ op: 'check', date: '2026-02-31', member: m1, checked: true }, st);
    T('J12 없는 날짜는 400', bad2.status === 400 && bad2.body.code === 'bad_date', bad2.body.code);

    var add = await handlePost({ op: 'member.add', name: '  혜진  ' }, st);
    T('J13 팀원 추가 (공백 정리)', add.body.members.length === 5 && add.body.members[4].name === '혜진', JSON.stringify(add.body.members.map(function (m) { return m.name; })));
    T('J14 새 팀원 id는 m으로 시작', /^m/.test(add.body.members[4].id), add.body.members[4].id);
    var dup = await handlePost({ op: 'member.add', name: '혜진' }, st);
    T('J15 같은 이름은 409', dup.status === 409 && dup.body.code === 'duplicate_name', dup.body.code);
    var empty = await handlePost({ op: 'member.add', name: '   ' }, st);
    T('J16 빈 이름은 400', empty.status === 400 && empty.body.code === 'bad_name', empty.body.code);

    var newId = add.body.members[4].id;
    var ren = await handlePost({ op: 'member.rename', id: newId, name: '혜진2' }, st);
    T('J17 이름 수정해도 id 유지', ren.body.members[4].id === newId && ren.body.members[4].name === '혜진2', JSON.stringify(ren.body.members[4]));
    T('J18 이름 수정해도 체크 유지', ren.body.days['2026-12-14'].indexOf(m1) >= 0);

    var rm = await handlePost({ op: 'member.remove', id: newId }, st);
    T('J19 팀원 빼기', rm.body.members.length === 4 && rm.body.members.every(function (m) { return m.id !== newId; }), rm.body.members.length);

    // 달 분리
    await handlePost({ op: 'check', date: '2026-11-30', member: m1, checked: true }, st);
    var nov = await handleGet({ year: 2026, month: 11 }, st);
    var dec = await handleGet({ year: 2026, month: 12 }, st);
    T('J20 11월 조회에 11월 체크만', nov.body.days['2026-11-30'] && !nov.body.days['2026-12-14'], JSON.stringify(nov.body.days));    T('J21 12월 조회에 12월 체크만', dec.body.days['2026-12-14'] && !dec.body.days['2026-11-30'], JSON.stringify(dec.body.days));
    T('J22 해가 바뀌면 새로 시작', (await handleGet({ year: 2027, month: 12 }, st)).body.days['2026-12-14'] === undefined);
    var cross = await handleGet({ year: 2026, month: 11, date: '2026-12-14' }, st);
    T('J22-1 달과 날짜를 따로 주면 달은 달력, 날짜는 사진용', cross.body.month === 11 && cross.body.days['2026-11-30'] !== undefined && cross.body.days['2026-12-14'] === undefined, JSON.stringify(cross.body.days));

    // 사진
    var small = 'data:image/jpeg;base64,' + new Array(1000).join('A');
    var ph = await handlePost({ op: 'photo.set', date: '2026-12-14', data: small }, st);
    T('J23 사진 저장', ph.status === 200 && ph.body.photoDays['2026-12-14'] === true, ph.status);
    var got = await handleGet({ year: 2026, month: 12, date: '2026-12-14' }, st);
    T('J24 사진 다시 읽기', got.body.photo && got.body.photo.data === small, got.body.photo ? got.body.photo.date : 'null');
    var badPh = await handlePost({ op: 'photo.set', date: '2026-12-14', data: 'data:text/plain;base64,AAAA' }, st);
    T('J25 사진이 아니면 400', badPh.status === 400 && badPh.body.code === 'bad_photo', badPh.body.code);
    var bigPh = await handlePost({ op: 'photo.set', date: '2026-12-14', data: 'data:image/jpeg;base64,' + new Array(430001).join('A') }, st);
    T('J26 너무 큰 사진은 413', bigPh.status === 413 && bigPh.body.code === 'photo_too_large', bigPh.status);

    // 오래된 사진 정리
    await handlePost({ op: 'photo.set', date: '2026-11-20', data: small }, st);
    await handlePost({ op: 'photo.set', date: '2026-12-14', data: small }, st);
    T('J27 2주 지난 사진은 지움', !st.map['p/2026-11-20'], st.keys().filter(function (k) { return k.indexOf('p/') === 0; }).join(','));
    T('J28 최근 사진은 남김', !!st.map['p/2026-12-14']);

    var noPh = await handlePost({ op: 'photo.remove', date: '2026-12-14' }, st);
    T('J29 사진 지우기', noPh.status === 200 && !st.map['p/2026-12-14']);

    var badOp = await handlePost({ op: 'dance' }, st);
    T('J30 모르는 동작은 400', badOp.status === 400 && badOp.body.code === 'bad_op', badOp.body.code);
    var badMonth = await handleGet({ year: 2026, month: 13 }, st);
    T('J31 잘못된 월은 400', badMonth.status === 400 && badMonth.body.code === 'bad_month', badMonth.body.code);
    var noBody = await handlePost(null, st);
    T('J32 빈 요청은 400', noBody.status === 400 && noBody.body.code === 'bad_request', noBody.body.code);

    var after = await handleGet({ year: 2026, month: 12 }, st);
    T('J33 stateId는 바뀜', after.body.stateId !== g.body.stateId, after.body.stateId);
    T('J34 손님 목록엔 없는 팀원 체크가 안 섞임', after.body.days['2026-12-14'].indexOf(newId) < 0);

    // 분량별 체크 (parts) — 기존 체크 데이터와 같은 스토어에서
    var st2 = new __Store();
    await handleGet({ year: 2026, month: 12 }, st2);
    var q1 = await handlePost({ op: 'parts', date: '2026-12-14', member: 'm1', parts: [true, false, false] }, st2);
    T('J35 분량 하나만 체크하면 q/ 키', q1.status === 200 && st2.map['q/2026-12-14/m1/0'] === '1' && !st2.map['q/2026-12-14/m1/1'] && !st2.map['c/2026-12-14/m1'], st2.keys().join(','));
    T('J36 부분 체크는 완료(days)에 안 들어감', !q1.body.days['2026-12-14'], JSON.stringify(q1.body.days));
    T('J37 부분 체크가 parts 로 돌아옴 (앞에서부터 1)', q1.body.parts['2026-12-14'] && q1.body.parts['2026-12-14'].m1 === '1', JSON.stringify(q1.body.parts));
    var q2 = await handlePost({ op: 'parts', date: '2026-12-14', member: 'm1', parts: [true, true, true] }, st2);
    T('J38 세 분량이 차면 완료(c/) + 분량 키 정리', st2.map['c/2026-12-14/m1'] === '1' && !st2.map['q/2026-12-14/m1/0'] && q2.body.days['2026-12-14'].indexOf('m1') >= 0, st2.keys().join(','));
    T('J39 완료면 parts 는 비움', !q2.body.parts['2026-12-14'], JSON.stringify(q2.body.parts));
    var q3 = await handlePost({ op: 'parts', date: '2026-12-14', member: 'm1', parts: [true, true, false] }, st2);
    T('J40 하나 끄면 다시 부분 체크', !st2.map['c/2026-12-14/m1'] && q3.body.parts['2026-12-14'].m1 === '11' && !q3.body.days['2026-12-14'], JSON.stringify(q3.body.parts));
    var q4 = await handlePost({ op: 'check', date: '2026-12-14', member: 'm2', checked: true }, st2);
    T('J41 예전 check true 는 다 읽음', st2.map['c/2026-12-14/m2'] === '1' && q4.body.days['2026-12-14'].indexOf('m2') >= 0, st2.keys().join(','));
    await handlePost({ op: 'check', date: '2026-12-14', member: 'm1', checked: true }, st2);
    T('J42 동그라미로 켜면 남은 분량 키도 정리', !st2.map['q/2026-12-14/m1/0'] && !st2.map['q/2026-12-14/m1/1'] && st2.map['c/2026-12-14/m1'] === '1', st2.keys().join(','));
    var badParts = await handlePost({ op: 'parts', date: '2026-12-14', member: 'm1', parts: [] }, st2);
    T('J43 빈 분량 배열은 400', badParts.status === 400 && badParts.body.code === 'bad_parts', badParts.body.code);
    var badParts2 = await handlePost({ op: 'parts', date: '2026-12-14', member: 'm1', parts: [1, 0, 0] }, st2);
    T('J44 분량 값이 boolean 이 아니면 400', badParts2.status === 400 && badParts2.body.code === 'bad_parts', badParts2.body.code);
    var badParts3 = await handlePost({ op: 'parts', date: '2026-12-14', member: 'nope', parts: [true, false, false] }, st2);
    T('J45 모르는 팀원의 분량 체크는 409', badParts3.status === 409 && badParts3.body.code === 'unknown_member', badParts3.status + ' ' + badParts3.body.code);
    T('J46 여러 번째 분량만 읽은 것도 표시', (await handlePost({ op: 'parts', date: '2026-12-13', member: 'm3', parts: [false, true, false] }, st2)).body.parts['2026-12-13'].m3 === '01');
    var sep = await handleGet({ year: 2026, month: 11 }, st2);
    T('J47 11월 조회엔 12월 분량 키가 안 섞임', !sep.body.parts || Object.keys(sep.body.parts).length === 0, JSON.stringify(sep.body.parts));
    __done = true;
  })().catch(function (e) { __boom = String(e && e.stack ? e.stack : e); __done = true; });
})();
"""

ctx = quickjs.Context()
ctx.eval(STORE_STUB)
ctx.eval(HANDLER_SRC)
ctx.eval(HANDLER_TESTS)
for _ in range(20000):
    if ctx.eval("__done"):
        break
    ctx.execute_pending_job()
check("핸들러 테스트가 끝까지 실행", bool(ctx.eval("__done")), ctx.eval("__boom") or "시간 초과")
boom = ctx.eval("__boom")
if boom:
    print("  !! 예외:", boom)
res = json.loads(ctx.eval("JSON.stringify(__R)"))
passed = sum(1 for r in res if r["ok"])
print("  -- J API: %d/%d" % (passed, len(res)))
for r in res:
    check(r["name"], r["ok"], r["extra"])

# ══════════════════════════════════════════════════════════════════════════
# Vercel 배포판 — api/state.js (Vercel Serverless Function, @vercel/blob)
# ══════════════════════════════════════════════════════════════════════════
print("\n== 5. Vercel 배포 파일 (vercel.json · api/state.js) ==")

API_PATH = os.path.join(ROOT, "api", "state.js")
VERCEL_PATH = os.path.join(ROOT, "vercel.json")
check("api/state.js 있음", os.path.exists(API_PATH), API_PATH)
api_src = open(API_PATH, encoding="utf-8").read() if os.path.exists(API_PATH) else ""
check("api: @vercel/blob 사용", "from '@vercel/blob'" in api_src and "blobPut" in api_src and "blobList" in api_src)
check("api: put · list · get · del 모두 사용",
      all(t in api_src for t in ["blobPut(", "blobList(", "blobGet(", "blobDel("]))
check("api: 저장소 미연결 503 storage_not_configured",
      "storage_not_configured" in api_src and "503" in api_src)
check("api: BLOB_READ_WRITE_TOKEN · BLOB_STORE_ID 인식",
      "BLOB_READ_WRITE_TOKEN" in api_src and "BLOB_STORE_ID" in api_src)
check("api: 기본 명단 4명", all(n in api_src for n in ["'지원'", "'성희'", "'은진'", "'유미'"]))
check("api: 멱동 시드(meta/init)", "meta/init" in api_src)
check("api: 날짜+사람 키 (c/날짜/사람)", "'c/' + iso + '/' + id" in api_src or "'c/' + iso + '/' + memberId" in api_src)
check("api: 분량별 키 (q/날짜/사람/번호)", "'q/' + iso + '/' + id + '/' + i" in api_src or "'q/' + iso + '/' + memberId + '/'" in api_src)
check("api: 사진 키 (p/날짜)", "'p/' + iso" in api_src)
for op_name, label in [("'check'", "check"), ("'parts'", "parts"), ("'member.add'", "member.add"),
                       ("'member.rename'", "member.rename"), ("'member.remove'", "member.remove"),
                       ("'photo.set'", "photo.set"), ("'photo.remove'", "photo.remove")]:
    check("api: op " + label, ("op === " + op_name) in api_src)
check("api: 분량 키는 목록만으로 읽음", "readMonthParts" in api_src)
check("api: 요약본(s/월.json)으로 읽기 줄임", "'s/' + monthKey" in api_src and "ifMatch" in api_src)
check("api: export default handler", "export default async function handler" in api_src)
check("api: Vercel req/res 형식", "res.statusCode" in api_src and "res.end(" in api_src)

check("vercel.json 있음", os.path.exists(VERCEL_PATH), VERCEL_PATH)
try:
    vj = json.load(open(VERCEL_PATH, encoding="utf-8")) if os.path.exists(VERCEL_PATH) else {}
except ValueError as exc:
    vj = {}
    print("  !! vercel.json JSON 오류:", exc)
check("vercel.json 은 올바른 JSON", bool(vj))
check("vercel.json $schema", str(vj.get("$schema") or "").startswith("https://") and "vercel" in str(vj.get("$schema")), vj.get("$schema"))
check("vercel.json 프레임워크 고정 없음(null)", "framework" in vj and vj["framework"] is None, vj.get("framework"))
check("vercel.json 빌드: python3 build.py 를 부르지 않음",
      "buildCommand" in vj and "python" not in str(vj.get("buildCommand")), vj.get("buildCommand"))
check("vercel.json 빌드: index.html·bible-schedule.json 만 dist 로",
      "cp index.html bible-schedule.json dist/" in str(vj.get("buildCommand")) and vj.get("outputDirectory") == "dist",
      str(vj.get("buildCommand")) + " / " + str(vj.get("outputDirectory")))
check("vercel.json 알 수 없는 키 없음",
      set(vj.keys()) <= {"$schema", "framework", "buildCommand", "outputDirectory", "headers", "functions", "regions", "cleanUrls", "trailingSlash"},
      sorted(set(vj.keys())))
check("vercel.json: /api/* 는 no-store",
      any(h.get("source") == "/api/(.*)" and any(x.get("key") == "Cache-Control" and "no-store" in x.get("value", "") for x in h.get("headers", []))
          for h in vj.get("headers", [])), vj.get("headers"))
check("vercel.json: 전체 noindex",
      any(any(x.get("key") == "X-Robots-Tag" and "noindex" in x.get("value", "") for x in h.get("headers", []))
          for h in vj.get("headers", [])))
check("vercel.json: /api/state 를 가로채는 rewrite 없음", not vj.get("rewrites"), vj.get("rewrites"))
check("vercel.json: api/state.js 함수 설정", "api/state.js" in (vj.get("functions") or {}), vj.get("functions"))

check("package.json @vercel/blob 의존성", "@vercel/blob" in pkg.get("dependencies", {}), pkg.get("dependencies"))
check("package.json @netlify/blobs 유지(다음 달 호환)", "@netlify/blobs" in pkg.get("dependencies", {}), pkg.get("dependencies"))
check("package.json node >= 20", "20" in str(pkg.get("engines", {}).get("node", "")), pkg.get("engines"))
check("netlify.toml · netlify/functions/state.mjs 그대로 유지",
      os.path.exists(os.path.join(ROOT, "netlify.toml")) and os.path.exists(FUNC_PATH))
check(".vercelignore 로 test/ 배포 제외",
      os.path.exists(os.path.join(ROOT, ".vercelignore")) and "test/" in open(os.path.join(ROOT, ".vercelignore"), encoding="utf-8").read())
check("README: Vercel 배포 안내", "Vercel" in readme and "Blob" in readme)

print("\n== 6. Vercel 함수 동작 (api/state.js, @vercel/blob 스텁) ==")

VERCEL_STUB = r"""
var console = { log: function () { }, error: function () { }, warn: function () { } };
var process = { env: {} };
var crypto = { randomUUID: function () { return 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'; } };
function __VStore() { this.map = {}; this.seq = 0; this.calls = { put: 0, get: 0, list: 0, del: 0 }; }
var __VSTORE = new __VStore();
function __nextEtag() { __VSTORE.seq += 1; return 'e' + __VSTORE.seq; }
function __blobUrl(pathname) { return 'https://store_test.private.blob.vercel-storage.com/' + pathname; }
async function blobPut(pathname, body, options) {
  var o = options || {};
  __VSTORE.calls.put += 1;
  var cur = __VSTORE.map[pathname];
  if (cur && o.ifMatch && String(o.ifMatch) !== cur.etag) {
    var e1 = new Error('Precondition failed'); e1.name = 'BlobPreconditionFailedError'; throw e1;
  }
  if (cur && o.allowOverwrite !== true) { throw new Error('blob already exists'); }
  var etag = __nextEtag();
  __VSTORE.map[pathname] = { body: String(body), etag: etag };
  return { pathname: pathname, url: __blobUrl(pathname), etag: etag };
}
async function blobGet(pathname, options) {
  __VSTORE.calls.get += 1;
  var cur = __VSTORE.map[pathname];
  if (!cur) return null;
  return {
    statusCode: 200,
    blob: { pathname: pathname, url: __blobUrl(pathname), etag: cur.etag, contentType: 'application/json' },
    stream: { text: async function () { return cur.body; } }
  };
}
async function blobList(options) {
  __VSTORE.calls.list += 1;
  var prefix = (options && options.prefix) || '';
  var keys = Object.keys(__VSTORE.map).filter(function (k) { return k.indexOf(prefix) === 0; }).sort();
  return {
    blobs: keys.map(function (k) { return { pathname: k, url: __blobUrl(k), etag: __VSTORE.map[k].etag }; }),
    hasMore: false
  };
}
async function blobDel(target) {
  __VSTORE.calls.del += 1;
  var path = String(target).indexOf('http') === 0 ? String(target).replace(/^https:\/\/[^\/]+\//, '') : String(target);
  if (!__VSTORE.map[path]) { var e2 = new Error('Blob not found'); e2.name = 'BlobNotFoundError'; throw e2; }
  delete __VSTORE.map[path];
  return undefined;
}
function __setEnv(obj) { process.env = obj || {}; }
function __fakeRes() {
  return {
    statusCode: 0, headers: {}, text: '',
    setHeader: function (k, v) { this.headers[String(k).toLowerCase()] = v; },
    end: function (t) { this.text = t; }
  };
}
function __keysOf(prefix) {
  return Object.keys(__VSTORE.map).filter(function (k) { return k.indexOf(prefix) === 0; }).sort().join(',');
}
"""


def load_source(path):
    src = open(path, encoding="utf-8").read()
    src = re.sub(r"^import .*?;\s*$", "", src, flags=re.M)
    src = src.replace("export default async function handler", "async function handler")
    src = re.sub(r"^export \{.*?\};?\s*$", "", src, flags=re.M | re.S)
    src = re.sub(r"^export (async function|function|const|let|var)", r"\1", src, flags=re.M)
    assert "export " not in src, "export 키워드가 남았습니다"
    return src


VERCEL_SRC = load_source(API_PATH) if os.path.exists(API_PATH) else ""

VERCEL_TESTS = r"""
var __R = [];
function T(n, c, e) { __R.push({name: n, ok: !!c, extra: (e === undefined ? '' : String(e))}); }
var __done = false, __boom = null;
(async function () {
  var SMALL = 'data:image/jpeg;base64,' + new Array(901).join('A');
  __setEnv({ BLOB_STORE_ID: 'store_test', BLOB_ACCESS: 'private' });
  __VSTORE = new __VStore();

  var g = await handleGet({ year: 2026, month: 12 }, blobStore);
  T('Y1 GET ok', g.status === 200 && g.body.ok === true, g.status);
  T('Y2 처음 열면 기본 명단 4명', g.body.members.length === 4 && g.body.members[0].name === '지원' && g.body.members[3].name === '유미', JSON.stringify(g.body.members));
  T('Y3 체크는 아직 비어 있음', Object.keys(g.body.days).length === 0);
  T('Y4 stateId 8자', /^[0-9a-f]{8}$/.test(g.body.stateId), g.body.stateId);
  var lists0 = __VSTORE.calls.list;
  T('Y5 처음 요약본 만드는 데 목록 4번(m·c·q·p)', lists0 === 4, lists0);
  T('Y6 요약본 저장됨', !!__VSTORE.map['s/2026-12.json']);

  var g2 = await handleGet({ year: 2026, month: 12 }, blobStore);
  T('Y7 두 번째 GET 은 목록을 안 훑음', __VSTORE.calls.list === lists0, __VSTORE.calls.list);
  T('Y8 두 번째 GET 도 명단 그대로', g2.body.members.length === 4);

  var c1 = await handlePost({ op: 'check', date: '2026-12-14', member: 'm1', checked: true }, blobStore);
  T('Y9 체크 저장', c1.status === 200 && c1.body.days['2026-12-14'] && c1.body.days['2026-12-14'].indexOf('m1') >= 0, JSON.stringify(c1.body.days));
  T('Y10 날짜+사람 키 하나로 저장', __VSTORE.map['c/2026-12-14/m1'] && __VSTORE.map['c/2026-12-14/m1'].body === '1', __keysOf('c/'));
  T('Y11 쓰기는 목록을 안 훑음', __VSTORE.calls.list === lists0, __VSTORE.calls.list);

  var g3 = await handleGet({ year: 2026, month: 12, date: '2026-12-14' }, blobStore);
  T('Y12 다음 GET 에 바로 반영', g3.body.days['2026-12-14'].length === 1, JSON.stringify(g3.body.days));
  T('Y13 GET 한 번에 목록 0번', __VSTORE.calls.list === lists0, __VSTORE.calls.list);

  var c0 = await handlePost({ op: 'check', date: '2026-12-14', member: 'm1', checked: false }, blobStore);
  T('Y14 해제하면 키 삭제', !__VSTORE.map['c/2026-12-14/m1'] && !c0.body.days['2026-12-14'], __keysOf('c/'));

  var p1 = await handlePost({ op: 'parts', date: '2026-12-14', member: 'm2', parts: [true, false, false] }, blobStore);
  T('Y15 분량 하나만 체크하면 q/ 키', !!__VSTORE.map['q/2026-12-14/m2/0'] && !__VSTORE.map['c/2026-12-14/m2'], __keysOf('q/'));
  T('Y16 부분 체크는 완료에 안 들어감', !p1.body.days['2026-12-14'], JSON.stringify(p1.body.days));
  T('Y17 parts 로 돌아옴', p1.body.parts['2026-12-14'] && p1.body.parts['2026-12-14'].m2 === '1', JSON.stringify(p1.body.parts));

  var p2 = await handlePost({ op: 'parts', date: '2026-12-14', member: 'm2', parts: [false, true, false] }, blobStore);
  T('Y18 앞 분량을 끄면 q/0 삭제', !__VSTORE.map['q/2026-12-14/m2/0'] && !!__VSTORE.map['q/2026-12-14/m2/1'], __keysOf('q/'));
  T('Y19 두 번째 분량만 읽음은 "01"', p2.body.parts['2026-12-14'].m2 === '01', JSON.stringify(p2.body.parts));

  var p3 = await handlePost({ op: 'parts', date: '2026-12-14', member: 'm2', parts: [true, true, true] }, blobStore);
  T('Y20 셋 다 차면 완료(c/) + 분량 키 정리', !!__VSTORE.map['c/2026-12-14/m2'] && !__VSTORE.map['q/2026-12-14/m2/1'] && p3.body.days['2026-12-14'].indexOf('m2') >= 0, __keysOf('q/'));
  T('Y21 완료면 parts 는 비움', !p3.body.parts['2026-12-14'], JSON.stringify(p3.body.parts));

  var p4 = await handlePost({ op: 'parts', date: '2026-12-14', member: 'm2', parts: [false, false, true] }, blobStore);
  T('Y22 완료에서 하나 끄면 다시 부분 체크', !__VSTORE.map['c/2026-12-14/m2'] && p4.body.parts['2026-12-14'].m2 === '001' && !p4.body.days['2026-12-14'], JSON.stringify(p4.body.parts));

  var add = await handlePost({ op: 'member.add', name: '  혜진  ' }, blobStore);
  T('Y23 팀원 추가 (공백 정리)', add.body.members.length === 5 && add.body.members[4].name === '혜진', JSON.stringify(add.body.members.map(function (m) { return m.name; })));
  var newId = add.body.members[4].id;
  T('Y24 새 팀원 m/ 키', /^m/.test(newId) && !!__VSTORE.map['m/' + newId], newId);
  var dup = await handlePost({ op: 'member.add', name: '혜진' }, blobStore);
  T('Y25 같은 이름은 409', dup.status === 409 && dup.body.code === 'duplicate_name', dup.body.code);
  var empty = await handlePost({ op: 'member.add', name: '   ' }, blobStore);
  T('Y26 빈 이름은 400', empty.status === 400 && empty.body.code === 'bad_name', empty.body.code);
  var ren = await handlePost({ op: 'member.rename', id: newId, name: '혜진2' }, blobStore);
  T('Y27 이름 수정해도 id 유지', ren.body.members[4].id === newId && ren.body.members[4].name === '혜진2', JSON.stringify(ren.body.members[4]));
  T('Y28 이름 수정해도 체크 유지', ren.body.parts['2026-12-14'] && ren.body.parts['2026-12-14'].m2 === '001', JSON.stringify(ren.body.parts));
  var rm = await handlePost({ op: 'member.remove', id: newId }, blobStore);
  T('Y29 팀원 빼기', rm.body.members.length === 4 && !__VSTORE.map['m/' + newId], rm.body.members.length);

  var ph = await handlePost({ op: 'photo.set', date: '2026-12-14', data: SMALL }, blobStore);
  T('Y30 사진 저장', ph.status === 200 && ph.body.photoDays['2026-12-14'] === true && !!__VSTORE.map['p/2026-12-14'], ph.status);
  var g4 = await handleGet({ year: 2026, month: 12, date: '2026-12-14' }, blobStore);
  T('Y31 사진 다시 읽기', g4.body.photo && g4.body.photo.data === SMALL, g4.body.photo ? g4.body.photo.date : 'null');
  var bigPh = await handlePost({ op: 'photo.set', date: '2026-12-14', data: 'data:image/jpeg;base64,' + new Array(430001).join('A') }, blobStore);
  T('Y32 너무 큰 사진은 413', bigPh.status === 413 && bigPh.body.code === 'photo_too_large', bigPh.status);
  var badPh = await handlePost({ op: 'photo.set', date: '2026-12-14', data: 'data:text/plain;base64,AAAA' }, blobStore);
  T('Y33 사진이 아니면 400', badPh.status === 400 && badPh.body.code === 'bad_photo', badPh.body.code);
  var noPh = await handlePost({ op: 'photo.remove', date: '2026-12-14' }, blobStore);
  T('Y34 사진 지우기', noPh.status === 200 && !__VSTORE.map['p/2026-12-14'] && !noPh.body.photoDays['2026-12-14']);

  T('Y35 모르는 팀원은 409', (await handlePost({ op: 'check', date: '2026-12-14', member: 'nope', checked: true }, blobStore)).status === 409);
  T('Y36 없는 날짜는 400', (await handlePost({ op: 'check', date: '2026-02-31', member: 'm1', checked: true }, blobStore)).status === 400);
  T('Y37 모르는 동작은 400', (await handlePost({ op: 'dance' }, blobStore)).status === 400);
  T('Y38 잘못된 월은 400', (await handleGet({ year: 2026, month: 13 }, blobStore)).status === 400);
  T('Y39 빈 요청은 400', (await handlePost(null, blobStore)).status === 400);
  T('Y40 빈 분량 배열은 400', (await handlePost({ op: 'parts', date: '2026-12-14', member: 'm1', parts: [] }, blobStore)).status === 400);

  // 달 분리
  await handlePost({ op: 'check', date: '2026-11-30', member: 'm1', checked: true }, blobStore);
  await handlePost({ op: 'check', date: '2026-12-13', member: 'm1', checked: true }, blobStore);
  var nov = await handleGet({ year: 2026, month: 11 }, blobStore);
  var dec = await handleGet({ year: 2026, month: 12 }, blobStore);
  T('Y41 11월 조회에 11월 체크만', nov.body.days['2026-11-30'] && !nov.body.days['2026-12-13'], JSON.stringify(nov.body.days));
  T('Y42 12월 조회에 12월 체크만', dec.body.days['2026-12-13'] && !dec.body.days['2026-11-30'], JSON.stringify(dec.body.days));

  // 요약본을 지우면 원본 키에서 다시 만듭니다
  delete __VSTORE.map['s/2026-12.json'];
  var before = __VSTORE.calls.list;
  var g5 = await handleGet({ year: 2026, month: 12 }, blobStore);
  T('Y43 요약본이 없으면 원본 키에서 재생성(목록 4번)', __VSTORE.calls.list === before + 4, __VSTORE.calls.list - before);
  T('Y44 재생성해도 체크 그대로', g5.body.days['2026-12-13'] && g5.body.days['2026-12-13'].indexOf('m1') >= 0, JSON.stringify(g5.body.days));
  T('Y45 재생성해도 분량 체크 그대로', g5.body.parts['2026-12-14'] && g5.body.parts['2026-12-14'].m2 === '001', JSON.stringify(g5.body.parts));
  T('Y46 재생성한 요약본을 다시 저장', !!__VSTORE.map['s/2026-12.json']);

  // 동시 저장(ETag 충돌)이 나면 다시 읽어 다시 저장
  __VSTORE = new __VStore();
  await handleGet({ year: 2026, month: 12 }, blobStore);
  var lists1 = __VSTORE.calls.list;
  var realPut = blobPut;
  var armed = true;
  blobPut = async function (pathname, body, options) {
    if (armed && pathname.indexOf('s/') === 0 && options && options.ifMatch) {
      armed = false;
      __VSTORE.map[pathname] = { body: __VSTORE.map[pathname].body, etag: __nextEtag() };
      var err = new Error('Precondition failed'); err.name = 'BlobPreconditionFailedError'; throw err;
    }
    return realPut(pathname, body, options);
  };
  var cc = await handlePost({ op: 'check', date: '2026-12-14', member: 'm1', checked: true }, blobStore);
  blobPut = realPut;
  T('Y47 저장이 충돌하면 다시 읽어 다시 저장', cc.status === 200 && cc.body.days['2026-12-14'].indexOf('m1') >= 0, cc.status + ' ' + JSON.stringify(cc.body.days));
  var stored = JSON.parse(__VSTORE.map['s/2026-12.json'].body);
  T('Y48 충돌 뒤에도 요약본에 반영', stored.days['2026-12-14'] && stored.days['2026-12-14'].indexOf('m1') >= 0, JSON.stringify(stored.days));
  T('Y49 충돌 처리에 목록 조회를 안 씀', __VSTORE.calls.list === lists1, __VSTORE.calls.list - lists1);

  // 쓰기 한 번에 드는 업로드(advanced) 횟수
  __VSTORE = new __VStore();
  await handleGet({ year: 2026, month: 12 }, blobStore);
  var puts0 = __VSTORE.calls.put;
  await handlePost({ op: 'check', date: '2026-12-14', member: 'm3', checked: true }, blobStore);
  T('Y50 체크 한 번에 업로드 2회(키 + 요약본)', __VSTORE.calls.put - puts0 <= 3, __VSTORE.calls.put - puts0);
  var lists2 = __VSTORE.calls.list;
  for (var i = 0; i < 5; i++) await handleGet({ year: 2026, month: 12, date: '2026-12-14' }, blobStore);
  T('Y51 새로고침 5번에 목록 0번', __VSTORE.calls.list === lists2, __VSTORE.calls.list - lists2);

  // Vercel 진입점(req/res)
  __VSTORE = new __VStore();
  __setEnv({});
  var r1 = __fakeRes();
  await handler({ method: 'GET', url: '/api/state?year=2026&month=12' }, r1);
  var b1 = JSON.parse(r1.text);
  T('Y52 저장소 미연결이면 503 storage_not_configured',
    r1.statusCode === 503 && b1.ok === false && b1.error === 'storage_not_configured', r1.statusCode + ' ' + r1.text.slice(0, 80));
  T('Y53 503 에도 안내 문구', typeof b1.message === 'string' && b1.message.length > 0);

  __setEnv({ BLOB_STORE_ID: 'store_test', BLOB_ACCESS: 'private' });
  var r2 = __fakeRes();
  await handler({ method: 'GET', url: '/api/state?year=2026&month=12&date=2026-12-14' }, r2);
  var b2 = JSON.parse(r2.text);
  T('Y54 진입점 GET 200', r2.statusCode === 200 && b2.ok === true && b2.members.length === 4, r2.statusCode);
  T('Y55 응답 헤더(json · no-store)', String(r2.headers['content-type']).indexOf('application/json') === 0 && r2.headers['cache-control'] === 'no-store', JSON.stringify(r2.headers));
  T('Y56 진입점이 날짜 쿼리를 읽음', b2.date === '2026-12-14', b2.date);

  var r3 = __fakeRes();
  await handler({ method: 'POST', url: '/api/state', body: { op: 'check', date: '2026-12-14', member: 'm1', checked: true } }, r3);
  var b3 = JSON.parse(r3.text);
  T('Y57 진입점 POST(JSON 본문)', r3.statusCode === 200 && b3.days['2026-12-14'].indexOf('m1') >= 0, r3.statusCode);

  var r4 = __fakeRes();
  await handler({ method: 'POST', url: '/api/state', body: '{"op":"check","date":"2026-12-14","member":"m2","checked":true}' }, r4);
  T('Y58 문자열 본문도 읽음', r4.statusCode === 200 && JSON.parse(r4.text).days['2026-12-14'].indexOf('m2') >= 0, r4.statusCode);

  var r5 = __fakeRes();
  await handler({ method: 'POST', url: '/api/state', body: '{oops' }, r5);
  T('Y59 깨진 JSON 은 400 bad_json', r5.statusCode === 400 && JSON.parse(r5.text).code === 'bad_json', r5.statusCode);

  var r6 = __fakeRes();
  await handler({ method: 'PUT', url: '/api/state' }, r6);
  T('Y60 PUT 은 405', r6.statusCode === 405, r6.statusCode);

  __done = true;
})().catch(function (e) { __boom = String(e && e.stack ? e.stack : e); __done = true; });
"""

ctx2 = quickjs.Context()
ctx2.eval(VERCEL_STUB)
ctx2.eval(VERCEL_SRC)
ctx2.eval(VERCEL_TESTS)
for _ in range(30000):
    if ctx2.eval("__done"):
        break
    ctx2.execute_pending_job()
check("Vercel 함수 테스트가 끝까지 실행", bool(ctx2.eval("__done")), ctx2.eval("__boom") or "시간 초과")
boom2 = ctx2.eval("__boom")
if boom2:
    print("  !! 예외:", boom2)
res2 = json.loads(ctx2.eval("JSON.stringify(__R)"))
passed2 = sum(1 for r in res2 if r["ok"])
print("  -- Y Vercel API: %d/%d" % (passed2, len(res2)))
for r in res2:
    check(r["name"], r["ok"], r["extra"])

ok = not fails
print("\nRESULT:", "PASS" if ok else "FAIL")
if fails:
    print("실패:", len(fails))
    for f in fails[:20]:
        print("  -", f)
sys.exit(0 if ok else 1)
