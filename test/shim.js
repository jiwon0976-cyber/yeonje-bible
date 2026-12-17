// ── 공용 웹페이지 테스트용: 최소 DOM + 가짜 Netlify API ─────────────
var __store = (typeof __PRELOAD !== 'undefined' && __PRELOAD) ? __PRELOAD : {};

function __mkStorage(backing) {
  return {
    getItem: function (k) { return Object.prototype.hasOwnProperty.call(backing, k) ? backing[k] : null; },
    setItem: function (k, v) {
      if (__quotaKeys[k]) {
        var err = new Error('The quota has been exceeded.');
        err.name = 'QuotaExceededError';
        throw err;
      }
      backing[k] = String(v);
    },
    removeItem: function (k) { delete backing[k]; },
    key: function (i) { return Object.keys(backing)[i]; },
    get length() { return Object.keys(backing).length; }
  };
}
var __quotaKeys = {};
var localStorage = __mkStorage(__store);

var __timers = [], __nextTimer = 1;
function setTimeout(fn, ms) { var id = __nextTimer++; __timers.push({ id: id, fn: fn }); return id; }
function clearTimeout(id) { __timers = __timers.filter(function (t) { return t.id !== id; }); }
function setInterval(fn, ms) { var id = __nextTimer++; __intervals.push({ id: id, fn: fn }); return id; }
var __intervals = [];
function clearInterval(id) { __intervals = __intervals.filter(function (t) { return t.id !== id; }); }
function __flush() { var t = __timers; __timers = []; t.forEach(function (x) { x.fn(); }); }

function __ClassList() { this.s = {}; }
__ClassList.prototype.add = function () { for (var i = 0; i < arguments.length; i++) this.s[arguments[i]] = 1; };
__ClassList.prototype.remove = function () { for (var i = 0; i < arguments.length; i++) delete this.s[arguments[i]]; };
__ClassList.prototype.contains = function (c) { return !!this.s[c]; };
__ClassList.prototype.toggle = function (c, f) {
  if (f === undefined) f = !this.s[c];
  if (f) this.s[c] = 1; else delete this.s[c];
  return !!f;
};

function __El(id) {
  this.id = id; this._html = ''; this.textContent = ''; this.value = '';
  this.href = ''; this.className = ''; this.style = {}; this.dataset = {};
  this.hidden = false; this.attrs = {}; this.children = [];
  this.classList = new __ClassList(); this.listeners = {};
}
__El.prototype.addEventListener = function (t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); };
Object.defineProperty(__El.prototype, 'innerHTML', {
  get: function () { return this._html; },
  set: function (v) { this._html = String(v); }
});
__El.prototype.appendChild = function (c) {
  this._html += '<appended>';
  this.children.push(c);
  return c;
};
__El.prototype.removeChild = function () { };
__El.prototype.remove = function () { };
__El.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
__El.prototype.getAttribute = function (k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; };
__El.prototype.focus = function () { };
__El.prototype.click = function () { this._clicked = (this._clicked || 0) + 1; this.fire('click', {}); };
__El.prototype.getContext = function () { return __ctx; };
__El.prototype.toDataURL = function (type, q) {
  __toDataURLCalls.push({ type: type, q: q, w: this.width, h: this.height });
  var chars = Math.round((this.width * this.height) * 0.6);
  return 'data:image/jpeg;base64,' + __toDataURLCalls.length + new Array(chars + 1).join('J');
};
__El.prototype.select = function () { };
__El.prototype.setSelectionRange = function () { };
__El.prototype.getBoundingClientRect = function () { return { top: 100, left: 0, width: 320, height: 200 }; };
__El.prototype.querySelector = function () { return null; };
__El.prototype.fire = function (type, ev) {
  var ls = this.listeners[type] || [];
  for (var i = 0; i < ls.length; i++) ls[i](ev || {});
};

var __IDS = (typeof __ELEMENT_IDS !== 'undefined') ? __ELEMENT_IDS : [];
var __els = {};
__IDS.forEach(function (id) { __els[id] = new __El(id); });

var __created = [], __execCmds = [];
var __body = { appendChild: function (c) { __created.push(c); c.parentNode = __body; return c; }, removeChild: function (c) { c.parentNode = null; } };

var navigator = { clipboard: null, userAgent: 'shim' };

/* ── 사진 인증용 ───────────────────────────── */
var __readCalls = [], __toDataURLCalls = [], __imgSrcs = [];
var __IMG_W = (typeof __PRELOAD_IMG_W !== 'undefined') ? __PRELOAD_IMG_W : 1200;
var __IMG_H = (typeof __PRELOAD_IMG_H !== 'undefined') ? __PRELOAD_IMG_H : 900;
var __imgFail = false;
var __ctx = { drawImage: function () { } };
function FileReader() { this.result = null; this.onload = null; this.onerror = null; }
FileReader.prototype.readAsDataURL = function (file) {
  __readCalls.push(file);
  if (!file || file.failRead) { this.result = null; if (this.onerror) this.onerror({}); return; }
  this.result = file.dataUrl || 'data:image/png;base64,AAAA';
  if (this.onload) this.onload({ target: this });
};
function Image() { this.onload = null; this.onerror = null; this.naturalWidth = 0; this.naturalHeight = 0; this._src = ''; }
Object.defineProperty(Image.prototype, 'src', {
  get: function () { return this._src; },
  set: function (v) {
    this._src = v; __imgSrcs.push(v);
    if (__imgFail) { if (this.onerror) this.onerror({}); return; }
    this.naturalWidth = __IMG_W; this.naturalHeight = __IMG_H;
    if (this.onload) this.onload({ target: this });
  }
});

var document = {
  hidden: false,
  getElementById: function (id) { return __els[id] || null; },
  createElement: function (tag) { var e = new __El(tag); e.tagName = tag; return e; },
  execCommand: function (cmd) { __execCmds.push(cmd); return true; },
  body: __body,
  addEventListener: function () { },
  querySelector: function () { return null; },
  documentElement: { setAttribute: function () { }, removeAttribute: function () { } }
};
var __scrolled = [];
document.createRange = function () { return { selectNodeContents: function () { } }; };
var window = globalThis;
globalThis.getSelection = function () { return { removeAllRanges: function () { }, addRange: function () { } }; };
globalThis.pageYOffset = 0;
globalThis.scrollTo = function (o) { __scrolled.push(o); };
globalThis.innerWidth = 375;
globalThis.addEventListener = function () { };
globalThis.crypto = { randomUUID: function () { return 'xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx'.replace(/x/g, function () { return Math.floor(Math.random() * 16).toString(16); }); } };

/* ── 가짜 공유 서버 ─────────────────────────── */
var __mode = (typeof __API_MODE !== 'undefined') ? __API_MODE : 'remote';
var __DB = (typeof __PRELOAD_DB !== 'undefined' && __PRELOAD_DB) ? __PRELOAD_DB : { members: [], checks: {}, photos: {} };
if (typeof __DB.rev !== 'number') __DB.rev = 1;
if (!__DB.parts || typeof __DB.parts !== 'object') __DB.parts = {};
function __bumpRev() { __DB.rev = (__DB.rev || 1) + 1; }

var __calls = [];
function __pad2(n) { return (n < 10 ? '0' : '') + n; }
function __resp(status, text) {
  return { status: status, text: function () { return { then: function (f) { f(text); } }; } };
}
function __serverGet(q) {
  var year = parseInt(q.year, 10), month = parseInt(q.month, 10);
  if (q.date && !q.year) { year = parseInt(String(q.date).slice(0, 4), 10); }
  if (q.date && !q.month) { month = parseInt(String(q.date).slice(5, 7), 10); }
  var monthKey = year + '-' + __pad2(month);
  var days = {}, parts = {}, photoDays = {};
  Object.keys(__DB.checks).forEach(function (k) {
    var iso = k.slice(0, 10), id = k.slice(11);
    if (iso.indexOf(monthKey + '-') !== 0) return;
    if (!__DB.members.some(function (m) { return m.id === id; })) return;
    (days[iso] = days[iso] || []).push(id);
  });
  Object.keys(__DB.parts || {}).forEach(function (k) {
    var iso = k.slice(0, 10), id = k.slice(11);
    if (iso.indexOf(monthKey + '-') !== 0) return;
    if (!__DB.members.some(function (m) { return m.id === id; })) return;
    if (__DB.checks[k]) return;
    (parts[iso] = parts[iso] || {})[id] = __DB.parts[k];
  });
  Object.keys(__DB.photos).forEach(function (iso) {
    if (iso.indexOf(monthKey + '-') === 0) photoDays[iso] = true;
  });
  var photo = null;
  if (q.date && __DB.photos[q.date]) photo = { date: q.date, data: __DB.photos[q.date] };
  return {
    ok: true, version: 1, year: year, month: month, date: q.date || null,
    stateId: 'r' + __DB.rev, members: __DB.members.slice(), days: days, parts: parts,
    photoDays: photoDays, photo: photo
  };
}
function __stateFor(body) {
  var q = { year: body.year, month: body.month };
  if (body.date) q.date = body.date;
  return __serverGet(q);
}
function __serverPost(body) {
  var op = body && body.op;
  if (op === 'check') {
    if (!__DB.members.some(function (m) { return m.id === body.member; })) {
      return { ok: false, code: 'unknown_member', error: '명단에 없는 이름이에요. 새로고침한 뒤 다시 해 주세요.' };
    }
    var ck = body.date + '/' + body.member;
    if (body.checked) __DB.checks[ck] = '1';
    else delete __DB.checks[ck];
    delete __DB.parts[ck];
    __bumpRev();
  } else if (op === 'parts') {
    if (!__DB.members.some(function (m) { return m.id === body.member; })) {
      return { ok: false, code: 'unknown_member', error: '명단에 없는 이름이에요. 새로고침한 뒤 다시 해 주세요.' };
    }
    var flags = body.parts;
    if (!flags || !flags.length || flags.some(function (v) { return typeof v !== 'boolean'; })) {
      return { ok: false, code: 'bad_parts', error: '분량 체크 상태를 확인해 주세요.' };
    }
    var pk = body.date + '/' + body.member;
    var allOn = flags.every(function (v) { return v === true; });
    delete __DB.parts[pk];
    if (allOn) {
      __DB.checks[pk] = '1';
    } else {
      delete __DB.checks[pk];
      if (flags.indexOf(true) >= 0) {
        __DB.parts[pk] = flags.map(function (v) { return v ? '1' : '0'; }).join('');
      }
    }
    __bumpRev();
  } else if (op === 'member.add') {
    var name = String(body.name || '').replace(/\s+/g, ' ').trim();
    if (!name) return { ok: false, code: 'bad_name', error: '이름을 적어 주세요.' };
    if (__DB.members.some(function (m) { return m.name === name; })) {
      return { ok: false, code: 'duplicate_name', error: '이미 있는 이름이에요.' };
    }
    __DB.members.push({ id: 'srv' + (__DB.members.length + 1), name: name, createdAt: Date.now() });
    __bumpRev();
  } else if (op === 'member.rename') {
    __DB.members.forEach(function (m) { if (m.id === body.id) m.name = String(body.name || '').trim(); });
    __bumpRev();
  } else if (op === 'member.remove') {
    __DB.members = __DB.members.filter(function (m) { return m.id !== body.id; });
    __bumpRev();
  } else if (op === 'photo.set') {
    if (!/^data:image\/(jpeg|png|webp);base64,/.test(String(body.data || ''))) {
      return { ok: false, code: 'bad_photo', error: '사진 파일이 아니에요.' };
    }
    if (String(body.data).length > 420000) {
      return { ok: false, code: 'photo_too_large', error: '사진이 너무 커요. 더 작은 사진으로 다시 시도해 주세요.' };
    }
    __DB.photos[body.date] = body.data;
    __bumpRev();
  } else if (op === 'photo.remove') {
    delete __DB.photos[body.date];
    __bumpRev();
  } else {
    return { ok: false, code: 'bad_op', error: '무엇을 할지 확인해 주세요.' };
  }
  var state = __stateFor(body);
  state.applied = { op: op };
  return state;
}
function fetch(url, opt) {
  var method = (opt && opt.method) || 'GET';
  var body = null;
  if (opt && opt.body) { try { body = JSON.parse(opt.body); } catch (e) { body = null; } }
  __calls.push({ url: String(url), method: method, body: body, raw: opt && opt.body ? opt.body : null });
  if (__mode === 'down') return { then: function (ok, err) { err(new Error('network down')); } };
  if (__mode === 'missing') return { then: function (ok) { ok(__resp(404, '<!DOCTYPE html><html><body>Not Found</body></html>')); } };
  if (method === 'GET') {
    var q = {};
    var qs = String(url).split('?')[1];
    if (qs) qs.split('&').forEach(function (pair) {
      var kv = pair.split('=');
      q[decodeURIComponent(kv[0])] = decodeURIComponent(kv[1] || '');
    });
    return { then: function (ok) { ok(__resp(200, JSON.stringify(__serverGet(q)))); } };
  }
  var res = __serverPost(body || {});
  return { then: function (ok) { ok(__resp(res.ok === false ? 409 : 200, JSON.stringify(res))); } };
}
function __posts() { return __calls.filter(function (c) { return c.method === 'POST'; }); }
function __gets() { return __calls.filter(function (c) { return c.method === 'GET'; }); }
function __lastPost() { var p = __posts(); return p.length ? p[p.length - 1].body : null; }
function __lastGet() { var g = __gets(); return g.length ? g[g.length - 1] : null; }

/* ── 테스트 도우미 ─────────────────────────── */
function TT(act, id, i) {
  var node = {
    getAttribute: function (a) {
      if (a === 'data-act') return act;
      if (a === 'data-id') return id;
      if (a === 'data-i') return i === undefined ? null : String(i);
      return null;
    },
    dataset: {}
  };
  return { target: { closest: function (s) { return s === '[data-act]' ? node : null; } } };
}
function TAP(sel) {
  return { target: { closest: function (s) { return s === sel ? {} : null; } } };
}
function __rowOf(name) {
  for (var i = 0; i < S.members.length; i++) if (S.members[i].name === name) return memberRow(S.members[i]);
  return null;
}
