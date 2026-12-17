/* 연제교회 소그룹 매일성경 — 공용 체크 저장소 API (Vercel Serverless Function)
 *
 * 배포: 이 파일은 Vercel에서 `/api/state` 로 열립니다. (Node.js 런타임, package.json "type": "module")
 * 화면(index.html)은 Netlify판과 똑같이 `/api/state` 를 부르므로 프런트는 그대로 씁니다.
 *
 * 저장 키 (Netlify판 netlify/functions/state.mjs와 같은 구조)
 *   m/{memberId}                   {"id","name","createdAt"}   팀원 한 명
 *   c/{YYYY-MM-DD}/{memberId}      "1"                         그날 그 팀원 완료 (분량을 다 읽음)
 *   q/{YYYY-MM-DD}/{memberId}/{i}  "1"                         그날 i번째 분량만 읽음 (구약·신약·시편/잠언)
 *   p/{YYYY-MM-DD}                 {"date","data","updatedAt"} 사진 인증 1장(작게 줄인 JPEG Data URL)
 *   meta/init                      "1"                         기본 명단을 한 번만 넣기 위한 표시
 *   s/{YYYY-MM}.json               달별 요약본 (아래 설명)       읽기용 사본
 *
 * 체크는 '날짜 + 사람'마다 키가 따로 있어서, 여러 자매님이 동시에 눌러도 서로의 체크를 덮어쓰지 않습니다.
 * 분량별 체크(q/)는 키에 몇 번째 분량인지가 들어 있어, 값을 하나씩 읽지 않고 목록만으로 그 달 상태를 만듭니다.
 *
 * ── 왜 s/{YYYY-MM}.json 요약본이 있나 (Vercel Blob 무료 한도) ──────────────
 * Vercel Blob 무료(Hobby) 플랜은 한 달에 advanced 작업(업로드·목록 조회) 2,000회, simple 작업 10,000회,
 * 전송 10GB까지입니다. 화면은 20초마다 GET을 부르는데, 그때마다 m/·c/·q/·p/ 목록을 네 번 훑으면
 * (Netlify판과 같은 방식) 며칠 만에 2,000회가 차서 공유가 멈춥니다. 그래서 읽기는 달별 요약본 하나만
 * 읽고(get 1회 = simple 작업), 쓰기가 있을 때만 요약본을 고칩니다. 원본은 언제나 위의 개별 키이고,
 * 요약본은 그 키들로 다시 만들 수 있는 사본입니다.
 *   - 요약본이 없거나 12시간 넘게 지났으면 m/·c/·q/·p/ 목록에서 다시 만듭니다(하루 두 번 정도).
 *   - 요약본 저장은 ifMatch(ETag) 조건부 쓰기라, 두 사람이 같은 순간에 눌러도 최신 것을 덮어쓰지 않습니다.
 *   - 요약본 저장이 끝내 실패하면 요약본을 지워(s/ 삭제는 무료) 다음 읽기에서 원본 키로 다시 만들게 합니다.
 *
 * ── 저장소 (Vercel Blob) ─────────────────────────────────────────────────
 * Vercel 프로젝트에 Blob 저장소를 연결하면 BLOB_STORE_ID(권장, OIDC) 또는 BLOB_READ_WRITE_TOKEN 이
 * 자동으로 들어옵니다. 아직 없으면 503 { ok:false, error:"storage_not_configured" } 를 돌려주고,
 * 화면은 '이 기기에만 저장 중'(localStorage)으로 부드럽게 내려갑니다.
 * 저장소의 공개/비공개 설정은 만들 때 정해지므로(비공개 저장소 권장), 코드는 BLOB_ACCESS(public|private)를
 * 읽고 없으면 private → public 순서로 한 번씩 시도해 맞는 쪽을 기억합니다.
 */

import { put as blobPut, get as blobGet, del as blobDel, list as blobList } from '@vercel/blob';

const API_VERSION = 1;
const STORE_NAME = 'vercel-blob';

const MAX_MEMBERS = 30;
const NAME_MAX = 12;
const PHOTO_MAX_CHARS = 420000; // data URL 길이 기준(대략 300KB 원본)
const PHOTO_PREFIX_RE = /^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/=\s]+$/;
const PHOTO_KEEP_DAYS = 14;

const SNAPSHOT_V = 1;
const SNAPSHOT_MAX_AGE_MS = 12 * 60 * 60 * 1000; // 이보다 오래된 요약본은 원본 키에서 다시 만듭니다
const SNAPSHOT_RETRY_AGE_MS = 60 * 1000; // 쓰기 충돌 뒤 다시 읽을 때
const CACHE_MAX_AGE = 60; // Vercel Blob 최소값(초). 비공개 저장소 읽기는 useCache:false 로 항상 최신

const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const ID_RE = /^[A-Za-z0-9_-]{1,40}$/;

const DEFAULT_MEMBERS = [
  { id: 'm1', name: '지원', createdAt: 1 },
  { id: 'm2', name: '성희', createdAt: 2 },
  { id: 'm3', name: '은진', createdAt: 3 },
  { id: 'm4', name: '유미', createdAt: 4 },
];

/* ── 응답 도우미 ─────────────────────────────── */
function base() {
  return { ok: true, version: API_VERSION, serverTime: new Date().toISOString() };
}
function ok(body, status = 200) {
  return { status: status, body: Object.assign(base(), { ok: true }, body || {}) };
}
function fail(code, message, status = 400) {
  return { status: status, body: Object.assign(base(), { ok: false, code: code, error: message }) };
}

/* ── 환경값 ──────────────────────────────────── */
function envValue(name) {
  try {
    if (typeof process !== 'undefined' && process && process.env) return process.env[name];
  } catch (e) {
    /* 아래로 */
  }
  return undefined;
}
function storageReady() {
  return !!(envValue('BLOB_READ_WRITE_TOKEN') || envValue('BLOB_STORE_ID'));
}
function storeIdValue() {
  const raw = envValue('BLOB_STORE_ID');
  if (raw) return String(raw).replace(/^store_/, '').trim();
  const token = envValue('BLOB_READ_WRITE_TOKEN');
  if (token) {
    const parts = String(token).split('_');
    if (parts.length >= 4 && parts[3]) return parts[3];
  }
  return '';
}

/* ── 값 다듬기 ───────────────────────────────── */
function pad2(n) {
  return (n < 10 ? '0' : '') + n;
}
function cleanName(value) {
  let s = value === null || value === undefined ? '' : String(value);
  s = s.replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim();
  return s.slice(0, NAME_MAX);
}
function newId() {
  try {
    if (typeof crypto !== 'undefined' && crypto && typeof crypto.randomUUID === 'function') {
      return 'm' + String(crypto.randomUUID()).replace(/-/g, '').slice(0, 12);
    }
  } catch (e) {
    /* 아래로 */
  }
  return 'm' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
}
function nowParts() {
  const d = new Date(Date.now() + 9 * 60 * 60 * 1000); // Asia/Seoul
  return { year: d.getUTCFullYear(), month: d.getUTCMonth() + 1, day: d.getUTCDate() };
}
function parseDate(text) {
  const m = DATE_RE.exec(String(text || ''));
  if (!m) return null;
  const y = parseInt(m[1], 10), mo = parseInt(m[2], 10), d = parseInt(m[3], 10);
  const probe = new Date(Date.UTC(y, mo - 1, d));
  if (probe.getUTCFullYear() !== y || probe.getUTCMonth() !== mo - 1 || probe.getUTCDate() !== d) return null;
  return { year: y, month: mo, day: d, iso: y + '-' + pad2(mo) + '-' + pad2(d) };
}
function dayGap(aIso, bIso) {
  const a = parseDate(aIso), b = parseDate(bIso);
  if (!a || !b) return 0;
  const ta = Date.UTC(a.year, a.month - 1, a.day);
  const tb = Date.UTC(b.year, b.month - 1, b.day);
  return Math.round(Math.abs(ta - tb) / 86400000);
}
function countChars(s) {
  return String(s || '').length;
}
/* [true,false,false] → "1", [false,true,false] → "01" (Netlify판과 같은 모양: 뒤쪽 0은 자릅니다) */
function maskOf(flags) {
  return flags.map((v) => (v ? '1' : '0')).join('').replace(/0+$/, '') || '0';
}
function monthOf(body) {
  const fallback = nowParts();
  let year = fallback.year;
  let month = fallback.month;
  if (body && body.year !== undefined && String(body.year) !== '') {
    const y = parseInt(String(body.year), 10);
    if (isFinite(y) && y >= 2000 && y <= 2100) year = y;
  }
  if (body && body.month !== undefined && String(body.month) !== '') {
    const m = parseInt(String(body.month), 10);
    if (isFinite(m) && m >= 1 && m <= 12) month = m;
  }
  return { year: year, month: month, monthKey: year + '-' + pad2(month) };
}

/* ── 저장 키 ─────────────────────────────────── */
const K = {
  member: (id) => 'm/' + id,
  memberList: 'm/',
  check: (iso, id) => 'c/' + iso + '/' + id,
  checkMonth: (monthKey) => 'c/' + monthKey + '-',
  part: (iso, id, i) => 'q/' + iso + '/' + id + '/' + i,
  partMonth: (monthKey) => 'q/' + monthKey + '-',
  photo: (iso) => 'p/' + iso,
  photoMonth: (monthKey) => 'p/' + monthKey + '-',
  photoAll: 'p/',
  meta: 'meta/init',
  snapshot: (monthKey) => 's/' + monthKey + '.json',
};

/* ── 저장소 어댑터 (Vercel Blob) ───────────────
 * 화면·테스트가 쓰는 인터페이스:
 *   getFull(key)  → { text, etag } | null
 *   getText(key)  → string | null
 *   putText(key, text, opts) → { etag }
 *   delete(key)   → true
 *   list(prefix)  → [{ key, url }]
 * (Netlify Blobs 어댑터와 같은 모양이라 테스트에서 같은 방식으로 스텁을 끼웁니다)
 */

let detectedAccess = null; // 'private' | 'public' — 한 번 맞는 쪽을 찾으면 기억합니다(함수 인스턴스 수명)

function accessOrder() {
  const out = [];
  const forced = envValue('BLOB_ACCESS');
  if (detectedAccess) out.push(detectedAccess);
  if (forced === 'private' || forced === 'public') {
    if (out.indexOf(forced) < 0) out.push(forced);
  }
  if (out.indexOf('private') < 0) out.push('private');
  if (out.indexOf('public') < 0) out.push('public');
  return out;
}

function errorText(e) {
  return String((e && (e.name || '')) + ' ' + (e && (e.message || e)));
}

function looksLikeAccessError(e) {
  const text = errorText(e);
  if (/precondition|412|etag|if-match/i.test(text)) return false; // 조건부 쓰기 충돌은 다른 문제
  return /access|403|404|not\s*found|mismatch|store|private|public|fetch failed|ENOTFOUND/i.test(text);
}

async function withAccess(run) {
  const order = accessOrder();
  let first = null;
  for (let i = 0; i < order.length; i++) {
    try {
      const value = await run(order[i]);
      detectedAccess = order[i];
      return value;
    } catch (e) {
      if (!first) first = e;
      /* 저장소의 공개/비공개 설정이 코드와 다르면 다른 쪽으로 한 번 더 시도합니다. */
      if (i === order.length - 1 || !looksLikeAccessError(e)) throw e;
    }
  }
  throw first;
}

async function readStreamText(stream) {
  if (!stream) return '';
  if (typeof stream.text === 'function') return await stream.text();
  if (typeof Response === 'function') return await new Response(stream).text();
  return '';
}

function blobUrlFor(key, access) {
  const id = storeIdValue();
  if (!id) return '';
  return 'https://' + id + '.' + access + '.blob.vercel-storage.com/' + key;
}

const blobStore = {
  name: STORE_NAME,

  async getFull(key) {
    return withAccess(async (access) => {
      const res = await blobGet(key, { access: access, useCache: false });
      if (!res || res.statusCode === 304 || !res.stream) return null;
      const text = await readStreamText(res.stream);
      const etag = res.blob && res.blob.etag ? res.blob.etag : null;
      return { text: text, etag: etag };
    });
  },

  async getText(key) {
    const got = await blobStore.getFull(key);
    return got ? got.text : null;
  },

  async putText(key, text, opts) {
    const o = opts || {};
    return withAccess(async (access) => {
      const payload = {
        access: access,
        addRandomSuffix: false,
        allowOverwrite: true,
        contentType: o.contentType || 'application/json; charset=utf-8',
        cacheControlMaxAge: CACHE_MAX_AGE,
      };
      if (o.ifMatch) payload.ifMatch = o.ifMatch;
      const res = await blobPut(key, String(text), payload);
      return { etag: res && res.etag ? res.etag : null };
    });
  },

  async delete(key) {
    const id = storeIdValue();
    return withAccess(async (access) => {
      const url = id ? 'https://' + id + '.' + access + '.blob.vercel-storage.com/' + key : key;
      try {
        await blobDel(url);
        return true;
      } catch (e) {
        if (!/not\s*found|BlobNotFound/i.test(errorText(e))) throw e;
        if (!id) {
          /* 주소를 만들 수 없어 pathname 으로 넘겼을 때만, 목록에서 정확한 주소를 찾아 한 번 더 지웁니다. */
          const found = await blobStore.list(key);
          const hit = found.filter((b) => b.key === key)[0];
          if (hit && hit.url) await blobDel(hit.url);
        }
        return true; /* 이미 없는 키 — 지운 것과 같습니다. */
      }
    });
  },

  async list(prefix) {
    const out = [];
    let cursor = null;
    for (let page = 0; page < 20; page++) {
      const res = await blobList({ prefix: prefix, limit: 1000, cursor: cursor || undefined });
      const blobs = (res && res.blobs) || [];
      for (let i = 0; i < blobs.length; i++) {
        const path = blobs[i] && (blobs[i].pathname || '');
        if (path) out.push({ key: path, url: blobs[i].url || '' });
      }
      cursor = res && res.hasMore ? res.cursor : null;
      if (!cursor) break;
    }
    return out;
  },
};

/* ── 원본 키 읽기 ────────────────────────────── */
async function readJson(store, key) {
  const text = await store.getText(key);
  if (text === null || text === undefined || text === '') return null;
  try {
    return JSON.parse(text);
  } catch (e) {
    return null;
  }
}

async function writeDefaults(store) {
  for (let i = 0; i < DEFAULT_MEMBERS.length; i++) {
    const m = DEFAULT_MEMBERS[i];
    await store.putText(K.member(m.id), JSON.stringify({ id: m.id, name: m.name, createdAt: m.createdAt }));
  }
  await store.putText(K.meta, '1');
}

async function readMembers(store) {
  const blobs = await store.list(K.memberList);
  const out = [];
  for (let i = 0; i < blobs.length; i++) {
    const rec = await readJson(store, blobs[i].key);
    if (!rec || typeof rec !== 'object') continue;
    const id = typeof rec.id === 'string' ? rec.id : blobs[i].key.slice(2);
    const name = cleanName(rec.name);
    if (!ID_RE.test(id) || !name) continue;
    if (out.some((m) => m.id === id)) continue;
    const createdAt = typeof rec.createdAt === 'number' && isFinite(rec.createdAt) ? rec.createdAt : 0;
    out.push({ id: id, name: name, createdAt: createdAt });
  }
  out.sort((a, b) => (a.createdAt - b.createdAt) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  if (!out.length) {
    /* 빈 저장소(처음 연결)면 기본 명단 4명을 한 번만 넣습니다. */
    const marker = await store.getText(K.meta);
    if (marker !== '1') {
      await writeDefaults(store);
      return DEFAULT_MEMBERS.map((m) => ({ id: m.id, name: m.name, createdAt: m.createdAt }));
    }
  }
  return out;
}

async function readMonthDays(store, monthKey, members) {
  const prefix = K.checkMonth(monthKey);
  const blobs = await store.list(prefix);
  const known = {};
  for (let i = 0; i < members.length; i++) known[members[i].id] = true;
  const days = {};
  for (let i = 0; i < blobs.length; i++) {
    const rest = blobs[i].key.slice(prefix.length); // "14/m1"
    const cut = rest.indexOf('/');
    if (cut < 0) continue;
    const dd = rest.slice(0, cut);
    const id = rest.slice(cut + 1);
    if (!/^\d{2}$/.test(dd) || !ID_RE.test(id) || !known[id]) continue;
    const iso = monthKey + '-' + dd;
    (days[iso] = days[iso] || []).push(id);
  }
  const keys = Object.keys(days);
  for (let i = 0; i < keys.length; i++) days[keys[i]].sort();
  return days;
}

/* 분량별 체크는 키(`q/날짜/사람/번호`)만 보면 알 수 있어 값을 읽지 않습니다.
 * 결과는 { 'YYYY-MM-DD': { memberId: "101" } } (1 = 그 분량 읽음). */
async function readMonthParts(store, monthKey, members) {
  const prefix = K.partMonth(monthKey);
  const blobs = await store.list(prefix);
  const known = {};
  for (let i = 0; i < members.length; i++) known[members[i].id] = true;
  const parts = {};
  for (let i = 0; i < blobs.length; i++) {
    const rest = blobs[i].key.slice(prefix.length); // "14/m1/2"
    const seg = rest.split('/');
    if (seg.length !== 3) continue;
    const dd = seg[0], id = seg[1], idx = seg[2];
    if (!/^\d{2}$/.test(dd) || !ID_RE.test(id) || !/^[0-7]$/.test(idx) || !known[id]) continue;
    const iso = monthKey + '-' + dd;
    const row = parts[iso] || (parts[iso] = {});
    const n = parseInt(idx, 10);
    let mask = typeof row[id] === 'string' ? row[id] : '';
    while (mask.length < n + 1) mask += '0';
    row[id] = mask.slice(0, n) + '1' + mask.slice(n + 1);
  }
  return parts;
}

async function readMonthPhotoDays(store, monthKey) {
  const prefix = K.photoMonth(monthKey);
  const blobs = await store.list(prefix);
  const out = {};
  for (let i = 0; i < blobs.length; i++) out[blobs[i].key.slice(2)] = true;
  return out;
}

async function readPhoto(store, iso) {
  const rec = await readJson(store, K.photo(iso));
  if (!rec || typeof rec !== 'object' || typeof rec.data !== 'string') return null;
  if (!PHOTO_PREFIX_RE.test(rec.data)) return null;
  return { date: iso, data: rec.data, updatedAt: rec.updatedAt || null };
}

/* 화면이 '달라졌는지'만 알아채면 되므로 값 자체로 지문을 만듭니다. */
function fingerprint(members, days, parts, photoDays) {
  let text = '';
  for (let i = 0; i < members.length; i++) text += members[i].id + ':' + members[i].name + '|';
  const dayKeys = Object.keys(days).sort();
  for (let i = 0; i < dayKeys.length; i++) text += dayKeys[i] + '=' + days[dayKeys[i]].join(',') + '|';
  const partKeys = Object.keys(parts || {}).sort();
  for (let i = 0; i < partKeys.length; i++) {
    const ids = Object.keys(parts[partKeys[i]]).sort();
    text += 'q' + partKeys[i] + '=';
    for (let j = 0; j < ids.length; j++) text += ids[j] + ':' + parts[partKeys[i]][ids[j]] + ',';
    text += '|';
  }
  const photoKeys = Object.keys(photoDays).sort();
  for (let i = 0; i < photoKeys.length; i++) text += 'p' + photoKeys[i] + '|';
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = (h + ((h << 1) + (h << 4) + (h << 7) + (h << 8) + (h << 24))) >>> 0;
  }
  return ('0000000' + h.toString(16)).slice(-8);
}

/* ── 달별 요약본 ──────────────────────────────
 * { v, month, builtAt, members:[], days:{}, parts:{}, photoDays:{} }
 */
function emptySnapshot(monthKey) {
  return { v: SNAPSHOT_V, month: monthKey, builtAt: Date.now(), members: [], days: {}, parts: {}, photoDays: {} };
}

function usableSnapshot(rec, monthKey) {
  if (!rec || typeof rec !== 'object') return false;
  if (rec.v !== SNAPSHOT_V || rec.month !== monthKey) return false;
  if (!Array.isArray(rec.members)) return false;
  if (!rec.days || typeof rec.days !== 'object') return false;
  if (!rec.parts || typeof rec.parts !== 'object') return false;
  if (!rec.photoDays || typeof rec.photoDays !== 'object') return false;
  return true;
}

async function loadSnapshot(store, monthKey) {
  const got = await store.getFull(K.snapshot(monthKey));
  if (!got || got.text === null || got.text === undefined || got.text === '') return null;
  let rec = null;
  try {
    rec = JSON.parse(got.text);
  } catch (e) {
    return null;
  }
  if (!usableSnapshot(rec, monthKey)) return null;
  return { data: rec, etag: got.etag || null };
}

async function buildMonth(store, monthKey) {
  const members = await readMembers(store);
  const days = await readMonthDays(store, monthKey, members);
  const parts = await readMonthParts(store, monthKey, members);
  const photoDays = await readMonthPhotoDays(store, monthKey);
  return { members: members, days: days, parts: parts, photoDays: photoDays };
}

async function saveSnapshot(store, monthKey, data, etag) {
  const opts = { contentType: 'application/json; charset=utf-8' };
  if (etag) opts.ifMatch = etag;
  try {
    const res = await store.putText(K.snapshot(monthKey), JSON.stringify(data), opts);
    return { ok: true, etag: res && res.etag ? res.etag : null };
  } catch (e) {
    return { ok: false, conflict: /precondition|412|etag|if-match/i.test(errorText(e)), error: e };
  }
}

/* 요약본을 읽고, 없거나 오래됐으면 원본 키에서 다시 만듭니다. */
async function loadMonth(store, monthKey, opts) {
  const o = opts || {};
  const maxAge = o.maxAgeMs === undefined ? SNAPSHOT_MAX_AGE_MS : o.maxAgeMs;
  const snap = await loadSnapshot(store, monthKey);
  if (snap) {
    const age = Date.now() - (typeof snap.data.builtAt === 'number' ? snap.data.builtAt : 0);
    if (age <= maxAge) return { data: snap.data, etag: snap.etag, rebuilt: false };
  }
  const built = await buildMonth(store, monthKey);
  const data = Object.assign(emptySnapshot(monthKey), built);
  const saved = await saveSnapshot(store, monthKey, data, null);
  return { data: data, etag: saved.ok ? saved.etag : null, rebuilt: true };
}

async function dropSnapshot(store, monthKey) {
  try {
    await store.delete(K.snapshot(monthKey));
  } catch (e) {
    /* 지우기 실패도 치명적이지 않습니다(12시간 뒤 자동 재생성). */
  }
}

function stateOf(monthKey, data, date, photo) {
  return {
    year: parseInt(monthKey.slice(0, 4), 10),
    month: parseInt(monthKey.slice(5, 7), 10),
    date: date || null,
    stateId: fingerprint(data.members, data.days, data.parts, data.photoDays),
    members: data.members,
    days: data.days,
    parts: data.parts,
    photoDays: data.photoDays,
    photo: photo || null,
  };
}

/* ── GET ─────────────────────────────────────── */
async function handleGet(params, store) {
  const p = params || {};
  const fallback = nowParts();
  let year = fallback.year;
  let month = fallback.month;
  let date = null;
  const givenYear = p.year !== undefined && p.year !== null && String(p.year) !== '';
  const givenMonth = p.month !== undefined && p.month !== null && String(p.month) !== '';

  if (givenYear) {
    const y = parseInt(String(p.year), 10);
    if (!isFinite(y) || y < 2000 || y > 2100) return fail('bad_year', '연도를 확인해 주세요.');
    year = y;
  }
  if (givenMonth) {
    const m = parseInt(String(p.month), 10);
    if (!isFinite(m) || m < 1 || m > 12) return fail('bad_month', '월을 확인해 주세요.');
    month = m;
  }
  if (p.date !== undefined && p.date !== null && String(p.date) !== '') {
    const parsed = parseDate(p.date);
    if (!parsed) return fail('bad_date', '날짜를 확인해 주세요.');
    date = parsed.iso;
    /* 월을 따로 주지 않았을 때만 그 날짜의 달을 봅니다 (사진만 다른 달일 수 있음). */
    if (!givenYear) year = parsed.year;
    if (!givenMonth) month = parsed.month;
  }
  const monthKey = year + '-' + pad2(month);

  const got = await loadMonth(store, monthKey, {});
  let photo = null;
  if (date) photo = await readPhoto(store, date);
  const state = stateOf(monthKey, got.data, date, photo);
  state.year = year;
  state.month = month;
  return ok(state);
}

/* ── 쓰기 도우미 ─────────────────────────────── */
async function runKeyOps(store, ops) {
  for (let i = 0; i < ops.length; i++) {
    const op = ops[i];
    if (op.type === 'put') await store.putText(op.key, op.value === undefined ? '1' : String(op.value));
    else if (op.type === 'del') await store.delete(op.key);
  }
}

function setPartMask(data, iso, memberId, mask) {
  if (mask === '0') {
    if (data.parts[iso]) delete data.parts[iso][memberId];
    if (data.parts[iso] && Object.keys(data.parts[iso]).length === 0) delete data.parts[iso];
    return;
  }
  if (!data.parts[iso]) data.parts[iso] = {};
  data.parts[iso][memberId] = mask;
}

function setDay(data, iso, memberId, on) {
  const list = (data.days[iso] || []).slice();
  const at = list.indexOf(memberId);
  if (on) {
    if (at < 0) list.push(memberId);
  } else if (at >= 0) {
    list.splice(at, 1);
  }
  if (list.length) {
    list.sort();
    data.days[iso] = list;
  } else {
    delete data.days[iso];
  }
}

/* 분량 키(q/…)를 지우는 작업: 요약본이 아는 mask 로 필요한 키만 지웁니다(목록 조회 없이). */
function partKeyOps(data, iso, memberId) {
  const row = data.parts[iso] || {};
  const mask = typeof row[memberId] === 'string' ? row[memberId] : '';
  const ops = [];
  for (let i = 0; i < mask.length && i < 8; i++) {
    if (mask.charAt(i) === '1') ops.push({ type: 'del', key: K.part(iso, memberId, i) });
  }
  return ops;
}

/* 사진은 최근 2주 것만 남기고 지웁니다(무료 저장소 절약). 지운 날짜를 돌려줍니다. */
async function prunePhotos(store, keepIso) {
  const blobs = await store.list(K.photoAll);
  const removed = [];
  for (let i = 0; i < blobs.length; i++) {
    const iso = blobs[i].key.slice(2);
    if (iso === keepIso) continue;
    if (!parseDate(iso)) continue;
    if (dayGap(iso, keepIso) > PHOTO_KEEP_DAYS) {
      await store.delete(blobs[i].key);
      removed.push(iso);
    }
  }
  return removed;
}

/* ── POST ──────────────────────────────────────
 * apply(요약본) 이 ① 검증 ② 요약본 수정 ③ 원본 키에 쓸 작업 목록 을 한 번에 돌려줍니다.
 * 원본 키 쓰기는 여러 번 해도 같은 결과(멱등)라, 요약본 저장이 충돌하면 그대로 다시 적용합니다.
 */
function buildApply(body, ctx) {
  const op = ctx.op;

  if (op === 'check') {
    const parsed = parseDate(body.date);
    const memberId = typeof body.member === 'string' ? body.member : '';
    return function apply(data) {
      if (!parsed) return { error: fail('bad_date', '날짜를 확인해 주세요.') };
      if (!ID_RE.test(memberId)) return { error: fail('bad_member', '팀원을 확인해 주세요.') };
      if (typeof body.checked !== 'boolean') return { error: fail('bad_checked', '체크 상태를 확인해 주세요.') };
      if (!data.members.some((m) => m.id === memberId)) {
        return { error: fail('unknown_member', '명단에 없는 이름이에요. 새로고침한 뒤 다시 해 주세요.', 409) };
      }
      const iso = parsed.iso;
      const ops = partKeyOps(data, iso, memberId);
      if (body.checked) ops.push({ type: 'put', key: K.check(iso, memberId), value: '1' });
      else ops.push({ type: 'del', key: K.check(iso, memberId) });
      setPartMask(data, iso, memberId, '0');
      setDay(data, iso, memberId, body.checked);
      return {
        ops: ops,
        date: iso,
        applied: { op: op, date: iso, member: memberId, checked: body.checked },
      };
    };
  }

  if (op === 'parts') {
    const parsed = parseDate(body.date);
    const memberId = typeof body.member === 'string' ? body.member : '';
    const flags = Array.isArray(body.parts) ? body.parts : null;
    return function apply(data) {
      if (!parsed) return { error: fail('bad_date', '날짜를 확인해 주세요.') };
      if (!ID_RE.test(memberId)) return { error: fail('bad_member', '팀원을 확인해 주세요.') };
      if (!flags || flags.length < 1 || flags.length > 8) return { error: fail('bad_parts', '분량 체크 상태를 확인해 주세요.') };
      for (let i = 0; i < flags.length; i++) {
        if (typeof flags[i] !== 'boolean') return { error: fail('bad_parts', '분량 체크 상태를 확인해 주세요.') };
      }
      if (!data.members.some((m) => m.id === memberId)) {
        return { error: fail('unknown_member', '명단에 없는 이름이에요. 새로고침한 뒤 다시 해 주세요.', 409) };
      }
      const iso = parsed.iso;
      const allOn = flags.every((v) => v === true);
      const ops = partKeyOps(data, iso, memberId);
      if (allOn) {
        ops.push({ type: 'put', key: K.check(iso, memberId), value: '1' });
        setPartMask(data, iso, memberId, '0');
        setDay(data, iso, memberId, true);
      } else {
        ops.push({ type: 'del', key: K.check(iso, memberId) });
        for (let i = 0; i < flags.length; i++) {
          if (flags[i]) ops.push({ type: 'put', key: K.part(iso, memberId, i), value: '1' });
        }
        setPartMask(data, iso, memberId, maskOf(flags));
        setDay(data, iso, memberId, false);
      }
      return {
        ops: ops,
        date: iso,
        applied: { op: op, date: iso, member: memberId, parts: flags, checked: allOn },
      };
    };
  }

  if (op === 'member.add') {
    const raw = String(body.name === null || body.name === undefined ? '' : body.name);
    const name = cleanName(raw);
    return function apply(data) {
      if (!name) return { error: fail('bad_name', '이름을 적어 주세요.') };
      if (raw.replace(/\s+/g, ' ').trim().length > NAME_MAX) {
        return { error: fail('name_too_long', '이름은 ' + NAME_MAX + '자까지 넣을 수 있어요.') };
      }
      if (data.members.length >= MAX_MEMBERS) {
        return { error: fail('too_many_members', '팀원은 ' + MAX_MEMBERS + '명까지 넣을 수 있어요.', 409) };
      }
      if (data.members.some((m) => m.name === name)) return { error: fail('duplicate_name', '이미 있는 이름이에요.', 409) };
      const rec = { id: ctx.newMemberId, name: name, createdAt: Date.now() };
      const ops = [{ type: 'put', key: K.member(rec.id), value: JSON.stringify(rec) }];
      const members = data.members.slice();
      members.push({ id: rec.id, name: rec.name, createdAt: rec.createdAt });
      data.members = members;
      return { ops: ops, date: null, applied: { op: op, member: { id: rec.id, name: rec.name } } };
    };
  }

  if (op === 'member.rename') {
    const memberId = typeof body.id === 'string' ? body.id : typeof body.member === 'string' ? body.member : '';
    const name = cleanName(body.name);
    return function apply(data) {
      if (!ID_RE.test(memberId)) return { error: fail('bad_member', '팀원을 확인해 주세요.') };
      if (!name) return { error: fail('bad_name', '이름을 적어 주세요.') };
      const target = data.members.filter((m) => m.id === memberId)[0];
      if (!target) return { error: fail('unknown_member', '명단에 없는 이름이에요.', 409) };
      if (data.members.some((m) => m.id !== memberId && m.name === name)) {
        return { error: fail('duplicate_name', '이미 있는 이름이에요.', 409) };
      }
      const rec = { id: memberId, name: name, createdAt: target.createdAt };
      const ops = [{ type: 'put', key: K.member(memberId), value: JSON.stringify(rec) }];
      data.members = data.members.map((m) => (m.id === memberId ? { id: memberId, name: name, createdAt: target.createdAt } : m));
      return { ops: ops, date: null, applied: { op: op, member: { id: memberId, name: name } } };
    };
  }

  if (op === 'member.remove') {
    const memberId = typeof body.id === 'string' ? body.id : typeof body.member === 'string' ? body.member : '';
    return function apply(data) {
      if (!ID_RE.test(memberId)) return { error: fail('bad_member', '팀원을 확인해 주세요.') };
      if (!data.members.some((m) => m.id === memberId)) return { error: fail('unknown_member', '명단에 없는 이름이에요.', 409) };
      const ops = [{ type: 'del', key: K.member(memberId) }];
      data.members = data.members.filter((m) => m.id !== memberId);
      return { ops: ops, date: null, applied: { op: op, member: memberId } };
    };
  }

  if (op === 'photo.set' || op === 'photo.remove') {
    const parsed = parseDate(body.date);
    const data = typeof body.data === 'string' ? body.data : '';
    return function apply(snapshot) {
      if (!parsed) return { error: fail('bad_date', '날짜를 확인해 주세요.') };
      const iso = parsed.iso;
      if (op === 'photo.remove') {
        const ops = [{ type: 'del', key: K.photo(iso) }];
        delete snapshot.photoDays[iso];
        return { ops: ops, date: iso, applied: { op: op, date: iso } };
      }
      if (!PHOTO_PREFIX_RE.test(data)) {
        return { error: fail('bad_photo', '사진 파일이 아니에요. JPEG·PNG 사진으로 다시 골라 주세요.') };
      }
      if (countChars(data) > PHOTO_MAX_CHARS) {
        return { error: fail('photo_too_large', '사진이 너무 커요. 더 작은 사진으로 다시 시도해 주세요.', 413) };
      }
      const rec = { date: iso, data: data, updatedAt: new Date().toISOString() };
      const ops = [{ type: 'put', key: K.photo(iso), value: JSON.stringify(rec) }];
      snapshot.photoDays[iso] = true;
      return { ops: ops, date: iso, applied: { op: op, date: iso, chars: countChars(data) }, prune: iso };
    };
  }

  return null;
}

async function handlePost(input, store) {
  const body = input && typeof input === 'object' ? input : null;
  if (!body) return fail('bad_request', '요청을 읽지 못했어요.');

  const op = typeof body.op === 'string' ? body.op : '';
  const ctx = monthOf(body);
  let monthKey = ctx.monthKey;

  /* 날짜가 있는 작업(check·parts·photo.*)은 그 날짜의 달을 기준으로 답합니다. */
  if (body.date !== undefined && body.date !== null && String(body.date) !== '') {
    const d = parseDate(body.date);
    if (!d) return fail('bad_date', '날짜를 확인해 주세요.');
    monthKey = d.year + '-' + pad2(d.month);
  }

  const makeApply = buildApply(body, { op: op, newMemberId: newId() });
  if (!makeApply) return fail('bad_op', '무엇을 할지 확인해 주세요.');

  for (let attempt = 0; attempt < 3; attempt++) {
    /* 첫 시도는 12시간 이내 요약본을 그대로 쓰고, 저장이 충돌하면 다시 읽어 같은 변경을 다시 적용합니다. */
    const maxAgeMs = attempt === 0 ? SNAPSHOT_MAX_AGE_MS : SNAPSHOT_RETRY_AGE_MS;
    const monthState = await loadMonth(store, monthKey, { maxAgeMs: maxAgeMs });
    const result = makeApply(monthState.data);
    if (result.error) return result.error;

    await runKeyOps(store, result.ops);

    if (result.prune) {
      try {
        const removed = await prunePhotos(store, result.prune);
        for (let i = 0; i < removed.length; i++) delete monthState.data.photoDays[removed[i]];
      } catch (e) {
        /* 사진 정리는 실패해도 이번 저장은 살립니다. */
      }
    }

    monthState.data.builtAt = Date.now();
    const saved = await saveSnapshot(store, monthKey, monthState.data, monthState.etag);
    if (saved.ok) {
      const state = stateOf(monthKey, monthState.data, result.date, null);
      state.applied = result.applied;
      return ok(state);
    }
    if (saved.conflict && attempt < 2) continue;
    /* 요약본을 못 남겼으면 지워 두고(s/ 삭제는 무료) 다음 읽기에서 원본 키로 다시 만들게 합니다. */
    await dropSnapshot(store, monthKey);
    const state = stateOf(monthKey, monthState.data, result.date, null);
    state.applied = result.applied;
    return ok(state);
  }

  const last = await loadMonth(store, monthKey, { maxAgeMs: 0 });
  const state = stateOf(monthKey, last.data, null, null);
  state.applied = { op: op };
  return ok(state);
}

/* ── Vercel 진입점 ───────────────────────────── */
function send(res, result) {
  const payload = JSON.stringify(result.body);
  res.statusCode = result.status;
  if (typeof res.setHeader === 'function') {
    res.setHeader('content-type', 'application/json; charset=utf-8');
    res.setHeader('cache-control', 'no-store');
    res.setHeader('x-robots-tag', 'noindex');
  }
  if (typeof res.end === 'function') {
    res.end(payload);
    return;
  }
  res.body = payload;
}

function decodePart(text) {
  try {
    return decodeURIComponent(String(text).replace(/\+/g, ' '));
  } catch (e) {
    return String(text);
  }
}

function queryOf(req) {
  const params = {};
  const raw = req && req.url ? String(req.url) : '';
  const at = raw.indexOf('?');
  if (at >= 0) {
    const pairs = raw.slice(at + 1).split('#')[0].split('&');
    for (let i = 0; i < pairs.length; i++) {
      if (!pairs[i]) continue;
      const eq = pairs[i].indexOf('=');
      const key = decodePart(eq < 0 ? pairs[i] : pairs[i].slice(0, eq));
      const value = eq < 0 ? '' : decodePart(pairs[i].slice(eq + 1));
      if (key) params[key] = value;
    }
  }
  if (req && req.query && typeof req.query === 'object') {
    for (const k in req.query) {
      if (params[k] === undefined && req.query[k] !== undefined) params[k] = req.query[k];
    }
  }
  return params;
}

export default async function handler(req, res) {
  if (!storageReady()) {
    /* Blob 저장소를 아직 연결하지 않았을 때 — 화면은 이 기기에만 저장(localStorage)으로 내려갑니다. */
    return send(res, {
      status: 503,
      body: Object.assign(base(), {
        ok: false,
        code: 'storage_not_configured',
        error: 'storage_not_configured',
        message: 'Vercel Blob 저장소가 아직 연결되지 않았어요. Storage에서 Blob을 만들고 다시 배포해 주세요.',
      }),
    });
  }

  const method = String((req && req.method) || 'GET').toUpperCase();
  const params = queryOf(req);

  try {
    if (method === 'GET' || method === 'HEAD') {
      return send(res, await handleGet(params, blobStore));
    }
    if (method === 'POST') {
      let body = req ? req.body : null;
      if (typeof body === 'string') {
        try {
          body = JSON.parse(body);
        } catch (e) {
          return send(res, fail('bad_json', '요청 내용을 읽지 못했어요.'));
        }
      }
      if (!body || typeof body !== 'object') return send(res, fail('bad_json', '요청 내용을 읽지 못했어요.'));
      if (params.year !== undefined) body.year = params.year;
      if (params.month !== undefined) body.month = params.month;
      return send(res, await handlePost(body, blobStore));
    }
    return send(res, fail('method_not_allowed', 'GET·POST만 받을 수 있어요.', 405));
  } catch (e) {
    console.error('state function error', e);
    return send(res, fail('server_error', '저장소에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.', 500));
  }
}

export { API_VERSION, STORE_NAME, MAX_MEMBERS, NAME_MAX, PHOTO_MAX_CHARS, PHOTO_KEEP_DAYS, SNAPSHOT_MAX_AGE_MS, handleGet, handlePost, fingerprint, cleanName, parseDate, maskOf, blobStore, storageReady };
