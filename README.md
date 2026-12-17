# 소그룹 매일성경 — 공용 웹페이지

자매님들이 **피클 앱 없이 사파리·카톡 링크로** 들어와서 오늘 읽은 분량을 함께 체크하고,
서로의 체크 현황을 실시간으로 보는 페이지입니다. (미니앱 `group-bible-reading`의 웹 공용 버전)

- 주소: Vercel(권장) 또는 Netlify 사이트 주소 (배포 후 정해집니다. 예: `https://yeonje-bible.vercel.app`)
- 체크·명단·사진은 호스팅에 맞는 저장소(**Vercel**은 Blob, **Netlify**는 Blobs, 둘 다 무료 플랜 포함)에 저장돼서, 자매님들 화면에 같이 보입니다.
- 서버가 없는 곳(파일을 그냥 열거나 미리보기)에서도 **이 기기에만 저장**되며 화면은 그대로 동작합니다.

## 폴더

| 파일 | 설명 |
|---|---|
| `index.html` | **배포되는 완성 페이지** (365일 분량이 안에 들어 있음) |
| `index.template.html` | 페이지 원본. 고칠 때는 이 파일을 고치고 `build.py`로 다시 만듭니다. |
| `bible-schedule.json` | 365일 분량 원본(연제교회 매일성경) |
| `build.py` | 템플릿 + 분량 → `index.html` (분량별 본문 주소도 여기서 채웁니다) |
| `bible-books.json` | 대한성서공회 66권 이름·코드·장수 (미니앱에서 전수 확인한 표와 같은 파일) |
| `netlify.toml` | 빌드·publish(`dist`) · functions · `/api/*` 리다이렉트 |
| `netlify/functions/state.mjs` | 체크·명단·사진을 읽고 쓰는 API (Netlify Blobs) |
| `vercel.json` | Vercel 정적 서빙(`dist`)·헤더·함수 설정 |
| `api/state.js` | 같은 API의 Vercel Serverless Function 판 (Vercel Blob) |
| `.vercelignore` | Vercel에 올리지 않을 파일(`test/`, `netlify/`, 템플릿 등) |
| `package.json` | `@vercel/blob`(Vercel) · `@netlify/blobs`(Netlify) 의존성 |
| `test/` | 구조 + 화면 + API 테스트 (`python3 test/run_tests.py`) |

## 배포 (Vercel — 지금 쓰는 곳)

무료(Hobby) 배포 한도가 하루 100회라, 매일 파일을 고쳐도 넉넉합니다.
(GitHub `main`에 올리면 Vercel이 자동으로 다시 배포합니다.)

1. GitHub `jiwon0976-cyber/yeonje-bible` 저장소를 Vercel에서 **Import** 합니다. (https://vercel.com/new)
   - 빌드 설정은 그대로 두고 **Deploy**를 누르면 됩니다. `vercel.json`이 `index.html`·`bible-schedule.json`만 `dist/`로 복사해 배포합니다
     (`package.json`의 `build`는 Netlify·로컬용 `python3 build.py`라서, Vercel에서는 `vercel.json`의 빌드 명령이 그 일을 대신합니다).
2. 프로젝트 → **Storage** 탭 → **Create → Blob** → 이름(예: `group-bible`) → **Private 권장** → **Create**.
   - 저장소를 연결하면 `BLOB_STORE_ID`(권장, OIDC) 또는 `BLOB_READ_WRITE_TOKEN` 환경변수가 자동으로 들어갑니다.
   - 사진 인증이 저장되니 **Private**이 안전합니다. Public으로 만들어도 코드가 알아서 맞춰 동작합니다(읽기 캐시 때문에 반영이 최대 1분 늦을 수 있음).
3. **Deployments → 최신 배포 → Redeploy** 를 한 번 누릅니다(환경변수를 배포에 반영).
4. 사이트를 열어 상단이 **실시간 공유 중**인지 확인하고, 휴대폰과 컴퓨터에서 각각 체크해 봅니다.

> Blob 저장소를 아직 연결하지 않았으면 함수가 `503 { ok:false, error:"storage_not_configured" }` 를 돌려주고,
> 화면은 **이 기기에만 저장 중**으로 내려갑니다(오류 화면이 아닙니다). 저장소를 만든 뒤 Redeploy 하면 공유가 켜집니다.

### Vercel Blob 무료 한도와 이 페이지

Vercel Blob 무료(Hobby) 한도는 **월 advanced 작업 2,000회(업로드·목록 조회) · simple 작업 10,000회 · 전송 10GB**입니다.
화면이 20초마다 서버에 물어보므로, 매번 목록을 훑는 방식이면 며칠 만에 한도가 차서 공유가 멈춥니다.
그래서 Vercel판(`api/state.js`)은 **읽기는 달별 요약본 1개만 읽고**(simple 작업), 쓰기가 있을 때만 요약본을 고칩니다.
(Netlify판은 목록 조회가 무료라 예전 방식을 그대로 둡니다.)

## 배포 (Netlify — 다음 달 무료 크레딧이 다시 채워지면)

Netlify 설정(`netlify.toml`, `netlify/functions/state.mjs`)은 지워지지 않고 그대로 남아 있습니다.

1. GitHub에서 **새 공개 저장소**를 만듭니다 (예: `group-bible-web`).
2. 이 폴더(`group-bible-web/`) **안의 파일 전체**를 저장소 최상위에 올립니다.
   - `index.html`, `bible-schedule.json`, `netlify.toml`, `package.json`, `build.py`, `index.template.html`,
     `netlify/functions/state.mjs`, `test/` …
3. Netlify → **Add new site → Import an existing project → GitHub** → 방금 만든 저장소를 고릅니다.
4. 설정은 그대로 두고 **Deploy site**를 누르면 됩니다.
   - 빌드 명령·publish 폴더·함수 폴더는 `netlify.toml`에 적혀 있습니다.
     (`index.html`·`bible-schedule.json`만 `dist/`로 복사해 배포합니다 — 함수 소스가 정적 파일로 올라가지 않게요.)
5. 주소가 나오면 끝. 그 주소를 단톡방에 보내면 자매님들이 바로 열 수 있어요.

`@netlify/blobs`는 Netlify가 배포할 때 자동으로 설치합니다. 저장소(Blob store)도 따로 만들 필요 없이
함수가 처음 실행될 때 `group-bible` 이름으로 자동 생성됩니다.

> 폴더를 통째로 올려 저장소 안에 `group-bible-web/` 이 생겼다면, Netlify의 **Base directory**를
> `group-bible-web`으로 지정해 주세요. (그러면 `netlify.toml`도 그 안에서 읽힙니다.)

### 배포 후 확인

- 사이트를 열면 상단에 **실시간 공유 중**이 초록 점으로 보입니다.
- 명단이 `지원 · 성희 · 은진 · 유미` 4명으로 나옵니다(처음 한 번 자동으로 들어갑니다).
- 휴대폰과 컴퓨터에서 각각 체크해 보고, 20초 안에 서로 화면에 반영되는지 확인합니다.

## 화면

- **오늘의 말씀**: 날짜를 넘기며 365일 분량(구약·신약·시편/잠언)을 봅니다.
  - 분량 글자(예: `아모스 3-5`)를 누르면 **대한성서공회 개역개정 본문**(그 권의 시작 장)이 새 탭으로 열립니다.
    `아모스 3-5` → 아모스 3장, `시편 119` → 시편 119장, `요한2서` → 요한2서 1장.
    12-29의 `요한계시록 1718`은 원본 안내문 오타라 17장으로 엽니다. 한 해 771개 분량 전부에 링크가 있습니다.
  - `📖 홀리바이블` → `https://www.biblenote.kr` (새 탭)
  - `⛪ 연제교회 오늘 말씀` → `http://yjiark.iptime.org/dbonp/MM-DD.htm` (그날 날짜로 새 탭, 누르면 바로 열림)
- **읽기 체크**: 이름 앞 동그라미를 누르면 그날 세 분량이 **한꺼번에** 완료/해제됩니다.
- **분량별 체크**: 이름 아래 알약(`구약·신약·시편·잠언`)을 하나씩 눌러 그 분량만 체크할 수 있습니다.
  셋이 다 차면 그 자매님이 그날 완료가 됩니다. 한 날 같은 태그가 둘일 때는(예: 욥기 + 시편) 알약에 책 이름이 나옵니다.
  여러 명이 동시에 눌러도 서로 덮어쓰지 않습니다.
- **사진 인증**: 그날 인증 사진 한 장. 올릴 때 긴 변 1000px → 800px → 640px 순서로 줄여 올립니다.
  서버에는 **최근 2주 것만** 남기고 오래된 사진은 자동으로 지웁니다.
- **카톡 리마인드 문구**: 아직 체크 안 된 자매님 이름만 모아 문구를 만들고 복사합니다.
- **월별 현황**: 전원 완독/일부 읽음/아직 + 사진 인증한 날(점).
- 상단 **실시간 공유 중 / 새로고침**: 20초마다, 그리고 앱으로 돌아올 때 자동으로 새로 받아 옵니다.
  (5분 넘게 그대로 두면 1분에 한 번으로 줄여 서버 호출을 아낍니다.)

## 저장 방식 (동시 수정 안전)

전체 상태를 통째로 덮어쓰지 않고, **날짜 + 사람마다 키를 따로** 씁니다.

```
m/{memberId}                   {"id","name","createdAt"}     팀원 한 명
c/{YYYY-MM-DD}/{memberId}      "1"                           그날 그 팀원 완료 (분량을 다 읽음)
q/{YYYY-MM-DD}/{memberId}/{i}  "1"                           그날 i번째 분량만 읽음
p/{YYYY-MM-DD}                 {"date","data","updatedAt"}    사진 인증 1장
meta/init                      "1"                           기본 명단을 한 번만 넣기 위한 표시
s/{YYYY-MM}.json               달별 요약본(Vercel판만)          읽기용 사본 — 원본 키에서 언제든 다시 만듭니다
```

- 체크/해제는 `c/...`(한꺼번에)나 `q/...`(분량별) 키 하나를 쓰거나 지우는 것이라, 두 사람이 같은 순간에 눌러도 잃어버리는 값이 없습니다.
- 분량별 키는 **키 안에 번호가 들어 있어** 그 달 상태를 목록(`list`)만으로 만들 수 있습니다(값을 하나씩 읽지 않음).
- 셋 다 차면 서버가 `q/...` 키를 지우고 `c/...`만 남깁니다. 예전 버전이 남긴 `c/... = "1"`도 그대로 '다 읽음'으로 읽힙니다.
- 해가 바뀌면 `c/2027-...`부터 새로 시작합니다(작년 체크는 그대로 보관).
- 사진은 `p/` 키에 넣고, 새 사진을 올릴 때 2주가 지난 사진을 지웁니다.
- **Vercel판**은 여기에 더해 달별 요약본 `s/{YYYY-MM}.json` 을 둡니다. 화면의 20초 새로고침이 서버에 부담(무료 한도)이 되지 않도록,
  읽기는 요약본 하나만 읽고(get 1회), 쓰기가 있을 때만 요약본을 고칩니다. 요약본이 없거나 12시간이 지나면 위의 원본 키에서 다시 만듭니다.
  두 사람이 같은 순간에 저장해도 `ifMatch`(ETag) 조건부 쓰기로 최신 요약본을 덮어쓰지 않고, 다시 읽어 같은 변경을 다시 적용합니다.

## API

`GET /api/state?year=2026&month=12&date=2026-12-14`

```json
{ "ok": true, "stateId": "1a2b3c4d", "members": [...],
  "days": { "2026-12-14": ["m1","m2"] }, "parts": { "2026-12-14": { "m3": "101" } },
  "photoDays": {"2026-12-14": true},
  "photo": { "date": "2026-12-14", "data": "data:image/jpeg;base64,..." } }
```

`days`는 그날 분량을 다 읽은 사람, `parts`는 분량별 체크(`1`=읽음, 앞에서부터 그날 분량 수만큼)입니다.

`POST /api/state` (JSON)

```json
{ "op": "check", "date": "2026-12-14", "member": "m1", "checked": true }
{ "op": "parts", "date": "2026-12-14", "member": "m1", "parts": [true,false,false] }
{ "op": "member.add", "name": "혜진" }
{ "op": "member.rename", "id": "m...", "name": "혜진2" }
{ "op": "member.remove", "id": "m..." }
{ "op": "photo.set", "date": "2026-12-14", "data": "data:image/jpeg;base64,..." }
{ "op": "photo.remove", "date": "2026-12-14" }
```

POST는 처리 후 최신 명단·체크를 함께 돌려줍니다. 오류는 `{ "ok": false, "code": "...", "error": "..." }`.

## 로컬 미리보기

서버 없이 화면만 볼 때:

```bash
cd group-bible-web
python3 -m http.server 8080
# http://localhost:8080/index.html
```

이때는 API가 없으므로 상단에 **이 기기에만 저장 중**이라고 나오고, 체크는 브라우저 localStorage에 남습니다.
(그 기기 안에서만 보입니다. 실제 공유는 Netlify에 올린 뒤에 됩니다.)

## 고치기 · 테스트

```bash
python3 build.py              # index.template.html → index.html
python3 test/run_tests.py     # RESULT: PASS 여야 합니다
```

`test/run_tests.py`는 ① 페이지 구조(66권 표·본문 주소 771개·연제교회 직링크), ② quickjs + DOM 스텁으로 실제 화면 스크립트 실행
(체크·분량 알약·본문 링크·문구·달력·사진·이름 안전 표시·연결 끊김 재전송·로컬 폴백), ③ `netlify/functions/state.mjs`를 Blob 스텁으로 실행해
Netlify API 동작, ④ `api/state.js`를 Vercel Blob 스텁으로 실행해 Vercel API 동작(요약본 읽기·원본 키 재생성·ETag 충돌 재시도·
503 저장소 미연결·읽기 한 번에 목록 조회 0회)을 확인합니다.

## 알아 둘 점

- **링크를 아는 사람은 누구나 체크할 수 있습니다.** 단톡방에만 보내 주세요. 화면은 검색에 잡히지 않게 `noindex`입니다.
- 미니앱(`group-bible-reading`)의 저장값과는 별개입니다. 미니앱은 그 기기, 이 페이지는 공용 저장소를 씁니다.
- 연제교회 말씀 페이지는 `http://` 주소라, 새 탭으로 열립니다(복사 버튼이 아니라 누르면 바로 열리는 링크입니다).
- 본문 링크는 일반 웹페이지라 미니앱의 '서로 다른 주소 100개' 한도가 없습니다. 분량을 고칠 때는 `bible-schedule.json`을 고치고 다시 빌드하세요.
- 사진은 무료 저장소를 아끼려고 2주만 보관합니다.
