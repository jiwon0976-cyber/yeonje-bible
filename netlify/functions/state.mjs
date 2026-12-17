/* 연제교회 소그룹 매일성경 — 공용 체크 저장소 API
 *
 * 저장 키 (Netlify Blobs, 스토어 `group-bible`)
 *   m/{memberId}                   {"id","name","createdAt"}   팀원 한 명
 *   c/{YYYY-MM-DD}/{memberId}      "1"                         그날 그 팀원 완료 (분량을 다 읽음)
 *   q/{YYYY-MM-DD}/{memberId}/{i}  "1"                         그날 i번째 분량만 읽음 (구약·신약·시편/잠언)
 *   p/{YYYY-MM-DD}                 {"date","data","updatedAt"} 사진 인증 1장(작게 줄인 JPEG Data URL)
 *   meta/init                      "1"                         기본 명단을 한 번만 넣기 위한 표시
 *
 * 체크는 '날짜 + 사람'마다 키가 따로 있어서, 여러 자매님이 동시에 눌러도
 * 서로의 체크를 덮어쓰지 않습니다(전체 덮어쓰기 없음).
 * 분량별 체크(q/)는 키에 몇 번째 분량인지가 들어 있어, 값을 하나씩 읽지 않고 목록만으로
 * 그 달 상태를 만들 수 있습니다. 예전 버전이 남긴 c/... = "1" 도 그대로 '다 읽음'으로 읽힙니다.
 */

import { getStore } from '@netlify/blobs';

const STORE_NAME = 'group-bible';
const API_VERSION = 1;

const MAX_MEMBERS = 30;
const NAME_MAX = 12;
const PHOTO_MAX_CHARS = 420000; // data URL 길이 기준(대략 300KB 원본)
const PHOTO_PREFIX_RE = /^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/=\s]+$/;
const PHOTO_KEEP_DAYS = 14;

const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const MONTH_RE = /^(\d{4})-(\d{2})$/;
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
function parseMonth(text) {
  const m = MONTH_RE.exec(String(text || ''));
  if (!m) return null;
  const y = parseInt(m[1], 10), mo = parseInt(m[2], 10);
  if (mo < 1 || mo > 12) return null;
  return { year: y, month: mo, key: y + '-' + pad2(mo) };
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

/* ── 저장소 읽기 ─────────────────────────────── */
async function listAll(store, prefix) {
  const out = [];
  let it = null;
  try {
    it = store.list({ prefix: prefix, paginate: true });
  } catch (e) {
    it = null;
  }
  if (it && typeof it[Symbol.asyncIterator] === 'function') {
    for await (const page of it) {
      const blobs = (page && page.blobs) || [];
      for (let i = 0; i < blobs.length; i++) out.push(blobs[i]);
    }
    return out;
  }
  let res = null;
  try {
    res = await store.list({ prefix: prefix });
  } catch (e) {
    res = null;
  }
  const blobs = (res && res.blobs) || [];
  for (let i = 0; i < blobs.length; i++) out.push(blobs[i]);
  return out;
}

async function ensureSeed(store) {
  const marker = await store.get('meta/init', { type: 'text' });
  if (marker === '1') return false;
  for (let i = 0; i < DEFAULT_MEMBERS.length; i++) {
    const m = DEFAULT_MEMBERS[i];
    await store.set('m/' + m.id, JSON.stringify({ id: m.id, name: m.name, createdAt: m.createdAt }));
  }
  await store.set('meta/init', '1');
  return true;
}

async function readMembers(store) {
  const blobs = await listAll(store, 'm/');
  const out = [];
  for (let i = 0; i < blobs.length; i++) {
    const rec = await store.get(blobs[i].key, { type: 'json' });
    if (!rec || typeof rec !== 'object') continue;
    const id = typeof rec.id === 'string' ? rec.id : blobs[i].key.slice(2);
    const name = cleanName(rec.name);
    if (!ID_RE.test(id) || !name) continue;
    if (out.some((m) => m.id === id)) continue;
    const createdAt = typeof rec.createdAt === 'number' && isFinite(rec.createdAt) ? rec.createdAt : 0;
    out.push({ id: id, name: name, createdAt: createdAt });
  }
  out.sort((a, b) => (a.createdAt - b.createdAt) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  return out;
}

async function readMonthDays(store, monthKey, members) {
  const prefix = 'c/' + monthKey + '-';
  const blobs = await listAll(store, prefix);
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
  const prefix = 'q/' + monthKey + '-';
  const blobs = await listAll(store, prefix);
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

/* 한 사람·하루의 분량별 키를 모두 지웁니다(전부 읽음/해제로 바뀔 때 정리). */
async function clearParts(store, iso, memberId) {
  const blobs = await listAll(store, 'q/' + iso + '/' + memberId + '/');
  for (let i = 0; i < blobs.length; i++) await store.delete(blobs[i].key);
}

async function readPhotoDays(store, monthKey) {
  const prefix = 'p/' + monthKey + '-';
  const blobs = await listAll(store, prefix);
  const out = {};
  for (let i = 0; i < blobs.length; i++) out[blobs[i].key.slice(2)] = true;
  return out;
}

async function readPhoto(store, iso) {
  const rec = await store.get('p/' + iso, { type: 'json' });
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

async function buildState(store, opts) {
  const includePhoto = !!opts.includePhoto;
  const members = await readMembers(store);
  const days = await readMonthDays(store, opts.monthKey, members);
  const parts = await readMonthParts(store, opts.monthKey, members);
  const photoDays = await readPhotoDays(store, opts.monthKey);
  let photo = null;
  if (includePhoto && opts.date) photo = await readPhoto(store, opts.date);
  return {
    year: opts.year,
    month: opts.month,
    date: opts.date || null,
    stateId: fingerprint(members, days, parts, photoDays),
    members: members,
    days: days,
    parts: parts,
    photoDays: photoDays,
    photo: photo,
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

  await ensureSeed(store);
  const state = await buildState(store, { year: year, month: month, monthKey: monthKey, date: date, includePhoto: true });
  return ok(state);
}

/* ── POST ────────────────────────────────────── */
async function handlePost(input, store) {
  const body = input && typeof input === 'object' ? input : null;
  if (!body) return fail('bad_request', '요청을 읽지 못했어요.');

  const op = typeof body.op === 'string' ? body.op : '';
  const fallback = nowParts();
  let year = fallback.year;
  let month = fallback.month;

  if (body.year !== undefined && String(body.year) !== '') {
    const y = parseInt(String(body.year), 10);
    if (isFinite(y) && y >= 2000 && y <= 2100) year = y;
  }
  if (body.month !== undefined && String(body.month) !== '') {
    const m = parseInt(String(body.month), 10);
    if (isFinite(m) && m >= 1 && m <= 12) month = m;
  }

  let applied = { op: op };
  let monthKey = year + '-' + pad2(month);
  let echoDate = null;

  await ensureSeed(store);

  if (op === 'check') {
    const parsed = parseDate(body.date);
    if (!parsed) return fail('bad_date', '날짜를 확인해 주세요.');
    const memberId = typeof body.member === 'string' ? body.member : '';
    if (!ID_RE.test(memberId)) return fail('bad_member', '팀원을 확인해 주세요.');
    if (typeof body.checked !== 'boolean') return fail('bad_checked', '체크 상태를 확인해 주세요.');

    const members = await readMembers(store);
    if (!members.some((m) => m.id === memberId)) {
      return fail('unknown_member', '명단에 없는 이름이에요. 새로고침한 뒤 다시 해 주세요.', 409);
    }
    const key = 'c/' + parsed.iso + '/' + memberId;
    await clearParts(store, parsed.iso, memberId);
    if (body.checked) await store.set(key, '1');
    else await store.delete(key);

    year = parsed.year;
    month = parsed.month;
    monthKey = year + '-' + pad2(month);
    applied = { op: op, date: parsed.iso, member: memberId, checked: body.checked };
  } else if (op === 'parts') {
    /* 분량별 체크: [구약, 신약, 시편·잠언] 처럼 그날 분량 수만큼 true/false.
     * 다 켜지면 그 사람은 그날 완료(c/)가 되고, 부분이면 q/ 키만 남습니다. */
    const parsed = parseDate(body.date);
    if (!parsed) return fail('bad_date', '날짜를 확인해 주세요.');
    const memberId = typeof body.member === 'string' ? body.member : '';
    if (!ID_RE.test(memberId)) return fail('bad_member', '팀원을 확인해 주세요.');
    const flags = Array.isArray(body.parts) ? body.parts : null;
    if (!flags || flags.length < 1 || flags.length > 8) return fail('bad_parts', '분량 체크 상태를 확인해 주세요.');
    for (let i = 0; i < flags.length; i++) {
      if (typeof flags[i] !== 'boolean') return fail('bad_parts', '분량 체크 상태를 확인해 주세요.');
    }

    const members = await readMembers(store);
    if (!members.some((m) => m.id === memberId)) {
      return fail('unknown_member', '명단에 없는 이름이에요. 새로고침한 뒤 다시 해 주세요.', 409);
    }
    const cKey = 'c/' + parsed.iso + '/' + memberId;
    const allOn = flags.every((v) => v === true);
    await clearParts(store, parsed.iso, memberId);
    if (allOn) {
      await store.set(cKey, '1');
    } else {
      await store.delete(cKey);
      for (let i = 0; i < flags.length; i++) {
        if (flags[i]) await store.set('q/' + parsed.iso + '/' + memberId + '/' + i, '1');
      }
    }
    year = parsed.year;
    month = parsed.month;
    monthKey = year + '-' + pad2(month);
    applied = { op: op, date: parsed.iso, member: memberId, parts: flags, checked: allOn };
  } else if (op === 'member.add') {
    const name = cleanName(body.name);
    if (!name) return fail('bad_name', '이름을 적어 주세요.');
    if (String(body.name || '').replace(/\s+/g, ' ').trim().length > NAME_MAX) {
      return fail('name_too_long', '이름은 ' + NAME_MAX + '자까지 넣을 수 있어요.');
    }
    const members = await readMembers(store);
    if (members.length >= MAX_MEMBERS) return fail('too_many_members', '팀원은 ' + MAX_MEMBERS + '명까지 넣을 수 있어요.', 409);
    if (members.some((m) => m.name === name)) return fail('duplicate_name', '이미 있는 이름이에요.', 409);
    const rec = { id: newId(), name: name, createdAt: Date.now() };
    await store.set('m/' + rec.id, JSON.stringify(rec));
    applied = { op: op, member: { id: rec.id, name: rec.name } };
  } else if (op === 'member.rename') {
    const memberId = typeof body.id === 'string' ? body.id : typeof body.member === 'string' ? body.member : '';
    if (!ID_RE.test(memberId)) return fail('bad_member', '팀원을 확인해 주세요.');
    const name = cleanName(body.name);
    if (!name) return fail('bad_name', '이름을 적어 주세요.');
    const members = await readMembers(store);
    const target = members.filter((m) => m.id === memberId)[0];
    if (!target) return fail('unknown_member', '명단에 없는 이름이에요.', 409);
    if (members.some((m) => m.id !== memberId && m.name === name)) return fail('duplicate_name', '이미 있는 이름이에요.', 409);
    const rec = { id: memberId, name: name, createdAt: target.createdAt };
    await store.set('m/' + memberId, JSON.stringify(rec));
    applied = { op: op, member: { id: memberId, name: name } };
  } else if (op === 'member.remove') {
    const memberId = typeof body.id === 'string' ? body.id : typeof body.member === 'string' ? body.member : '';
    if (!ID_RE.test(memberId)) return fail('bad_member', '팀원을 확인해 주세요.');
    const members = await readMembers(store);
    if (!members.some((m) => m.id === memberId)) return fail('unknown_member', '명단에 없는 이름이에요.', 409);
    await store.delete('m/' + memberId);
    applied = { op: op, member: memberId };
  } else if (op === 'photo.set' || op === 'photo.remove') {
    const parsed = parseDate(body.date);
    if (!parsed) return fail('bad_date', '날짜를 확인해 주세요.');
    echoDate = parsed.iso;
    if (op === 'photo.remove') {
      await store.delete('p/' + parsed.iso);
      applied = { op: op, date: parsed.iso };
    } else {
      const data = typeof body.data === 'string' ? body.data : '';
      if (!PHOTO_PREFIX_RE.test(data)) return fail('bad_photo', '사진 파일이 아니에요. JPEG·PNG 사진으로 다시 골라 주세요.');
      if (countChars(data) > PHOTO_MAX_CHARS) {
        return fail('photo_too_large', '사진이 너무 커요. 더 작은 사진으로 다시 시도해 주세요.', 413);
      }
      await store.set('p/' + parsed.iso, JSON.stringify({ date: parsed.iso, data: data, updatedAt: new Date().toISOString() }));
      await prunePhotos(store, parsed.iso);
      applied = { op: op, date: parsed.iso, chars: countChars(data) };
    }
    year = parsed.year;
    month = parsed.month;
    monthKey = year + '-' + pad2(month);
  } else {
    return fail('bad_op', '무엇을 할지 확인해 주세요.');
  }

  const state = await buildState(store, { year: year, month: month, monthKey: monthKey, date: echoDate, includePhoto: false });
  state.applied = applied;
  return ok(state);
}

/* 사진은 최근 2주 것만 남기고 지웁니다(무료 저장소 절약). */
async function prunePhotos(store, keepIso) {
  const blobs = await listAll(store, 'p/');
  for (let i = 0; i < blobs.length; i++) {
    const iso = blobs[i].key.slice(2);
    if (iso === keepIso) continue;
    if (!parseDate(iso)) continue;
    if (dayGap(iso, keepIso) > PHOTO_KEEP_DAYS) await store.delete(blobs[i].key);
  }
}

/* ── Netlify 진입점 ──────────────────────────── */
function jsonResponse(res) {
  return new Response(JSON.stringify(res.body), {
    status: res.status,
    headers: {
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store',
      'x-robots-tag': 'noindex',
    },
  });
}

export default async function handler(req) {
  let store;
  try {
    store = getStore({ name: STORE_NAME, consistency: 'strong' });
  } catch (e) {
    return jsonResponse(fail('store_unavailable', '저장소를 열지 못했어요.', 500));
  }

  const url = new URL(req.url);
  const params = {};
  url.searchParams.forEach((v, k) => {
    params[k] = v;
  });

  try {
    if (req.method === 'GET' || req.method === 'HEAD') {
      return jsonResponse(await handleGet(params, store));
    }
    if (req.method === 'POST') {
      let body = null;
      try {
        body = await req.json();
      } catch (e) {
        return jsonResponse(fail('bad_json', '요청 내용을 읽지 못했어요.'));
      }
      if (params.year !== undefined) body.year = params.year;
      if (params.month !== undefined) body.month = params.month;
      return jsonResponse(await handlePost(body, store));
    }
    return jsonResponse(fail('method_not_allowed', 'GET·POST만 받을 수 있어요.', 405));
  } catch (e) {
    console.error('state function error', e);
    return jsonResponse(fail('server_error', '저장소에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.', 500));
  }
}

export { API_VERSION, STORE_NAME, MAX_MEMBERS, NAME_MAX, PHOTO_MAX_CHARS, PHOTO_KEEP_DAYS, handleGet, handlePost, fingerprint, cleanName, parseDate };
