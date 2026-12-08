/* PM Job Hunt: vanilla JS front end. All rendering escapes user/remote text via esc(). */
'use strict';

const S = {
  settings: {}, opps: [], leads: null, sources: null, audits: null, today: '', leadCounts: {},
  sort: load('sort', {}), filters: {}, drawer: null,
};

// ------------------------------------------------------------ constants
const APP = {
  not_started: ['Not started', 'gray'], interested: ['Interested', 'blue'], applied: ['Applied', 'violet'],
  no_answer: ['No answer', 'gray'], recruiter: ['Recruiter conversation', 'teal'], interview: ['Interview', 'amber'],
  offer: ['Offer', 'green'], declined: ['Declined offer', 'orange'], rejected: ['Rejected', 'red'], withdrawn: ['Withdrawn', 'rose'],
};
const APP_ORDER = Object.keys(APP);
const ACTIVE = ['applied', 'recruiter', 'interview', 'offer'];
const CLS = { catalogue: ['Catalogue', 'teal'], verify: ['To Verify', 'amber'], unsuitable: ['Unsuitable', 'red'], archive: ['Archive', 'gray'] };
const MODES = {
  worldwide: 'Remote, worldwide', europe: 'Remote, Europe / EMEA', countries: 'Remote, listed countries',
  one_country: 'Remote, one country', hybrid: 'Hybrid', onsite: 'On-site', remote_unclear: 'Remote, scope unclear', unclear: 'Unclear',
};
const GEO = { eligible: ['Eligible from CZ', 'green'], ineligible: ['Not eligible', 'red'], unknown: ['Eligibility unknown', 'amber'] };
const POSTING = { active: ['Posting live', 'green'], unknown: ['Posting unverified', 'gray'], closed: ['Posting closed', 'red'] };
const HINT = { cz: ['Czech Republic', 'teal'], remote: ['Remote-friendly', 'green'], contract: ['Contract possible', 'violet'], check: ['Needs check', 'amber'], out: ['Not workable', 'red'],
  likely: ['Czech / remote', 'green'], unclear: ['Needs check', 'amber'], unlikely: ['Not workable', 'red'] };
const TIERS = ['cz', 'remote', 'contract', 'check', 'out'];
const tierOf = (l) => ({ likely: 'remote', unclear: 'check', unlikely: 'out' }[l.geo_hint] || l.geo_hint);
const FAMILIES = ['', 'Product Manager', 'Senior Product Manager', 'Product Owner', 'Lead / Group PM', 'Head of Product', 'Product Strategy', 'Product Ops', 'Project / Program Manager', 'Other'];
const RESEARCH = [
  ['role_mandate', 'Role and mandate', 'Ownership and decision authority, team, product area, customer segment, business model, discovery vs delivery, strategy/roadmap expectations, success metrics, reporting line, IC vs people management, team size, role archetype (product owner, growth, platform, technical PM, leadership).'],
  ['requirements', 'Requirements', 'Experience and seniority, domain, technical depth, analytics and experimentation, customer research, pricing / monetisation / GTM, AI/ML, leadership and influence.'],
  ['company_context', 'Company and product', 'What they sell and who pays, product maturity, competitors, funding / revenue / growth signals (with date and source), culture signals (company-wide reviews vs this team).'],
  ['compensation_benefits', 'Compensation and benefits', 'Base (currency + period), bonus, commission, equity separately, geographic applicability, employment vs contract, meaningful benefits.'],
  ['fit', 'Fit assessment', 'How this role maps to my demonstrated experience. Do not infer qualifications the profile does not establish.'],
  ['risks', 'Risks and unknowns', 'Material role-specific risks and open questions.'],
  ['interview_prep', 'Interview preparation', 'Which stories and examples demonstrate fit: strategy, discovery, prioritisation, experimentation, leadership.'],
  ['recruiter_questions', 'Questions for the recruiter', 'Specific questions and gaps to clarify.'],
  ['evidence_links', 'Evidence links', 'One URL per line, with what it supports.'],
];

// ------------------------------------------------------------ utils
function load(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } }
function save(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
// Icons: one drawn family (24 grid, 1.75 stroke, round caps), sized by CSS, colored by currentColor.
const ICON_PATHS = {
  x: 'M6 6l12 12M18 6L6 18', left: 'M15 6l-6 6 6 6', right: 'M9 6l6 6-6 6', up: 'M6 15l6-6 6 6', down: 'M6 9l6 6 6-6',
  ext: 'M14 5h5v5M19 5l-8 8M17 14v4a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1h4',
  sun: 'M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4',
  moon: 'M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z',
  system: 'M12 4a8 8 0 1 0 0 16a8 8 0 1 0 0-16M12 4v16',
};
const icon = (n, label) => `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" ${label ? `role="img" aria-label="${label}"` : 'aria-hidden="true"'}><path d="${ICON_PATHS[n]}"/></svg>`;

// Only http(s) links from feeds and snapshots; anything else (javascript:, data:) becomes inert.
const safeUrl = (u) => (/^https?:\/\//i.test(String(u || '').trim()) ? String(u).trim() : '#');
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

async function api(method, url, body) {
  const r = await fetch('/api/' + url, { method, headers: body ? { 'Content-Type': 'application/json', 'X-PMJH': '1' } : { 'X-PMJH': '1' }, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || ('HTTP ' + r.status));
  return j;
}
function toast(msg, ms = 2600) {
  const t = $('#toast'); t.textContent = msg; t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), ms);
}
function pad(n) { return String(n).padStart(2, '0'); }
function fmtDate(iso) {
  if (!iso) return '';
  const m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? `${m[3]}.${m[2]}.${m[1]}` : esc(iso);
}
function fmtDT(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d)) return fmtDate(iso);
  const p = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Prague', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(d);
  const g = (t) => (p.find((x) => x.type === t) || {}).value;
  return `${g('day')}.${g('month')}.${g('year')} ${g('hour')}:${g('minute')}`;
}
function dateCell(iso, unknownLabel = 'Unknown') { return iso ? fmtDate(iso) : `<span class="muted">${unknownLabel}</span>`; }
function badge(map, key, extra = '') { const v = map[key] || [key || '—', 'gray']; return `<span class="badge c-${v[1]}" ${extra}>${esc(v[0])}</span>`; }
function hashColor(s) { let h = 0; for (const c of s || '?') h = (h * 31 + c.charCodeAt(0)) >>> 0; return `hsl(${h % 360} 35% 42%)`; }
function initials(name) { const w = (name || '?').replace(/[^\p{L}\p{N} ]/gu, ' ').trim().split(/\s+/); return ((w[0] || '?')[0] + (w[1] ? w[1][0] : (w[0] || '').slice(1, 2))).toUpperCase(); }
function logoHtml(o, lg = false) {
  const cls = lg ? ' lg' : '';
  const ini = `<span class="initials${cls}" style="background:${hashColor(o.company)}">${esc(initials(o.company))}</span>`;
  if (o.logo) return `<img class="logo${cls}" src="/logos/${encodeURIComponent(o.logo)}" alt="" onerror="this.outerHTML=this.dataset.fb" data-fb="${esc(ini)}">`;
  return ini;
}
function scoreHtml(n) {
  if (n == null || n === '') return '<span class="muted">—</span>';
  return `<span class="score ${n >= 70 ? 'hi' : n >= 45 ? 'mid' : 'lo'}">${n}</span>`;
}
function money(n) { return n >= 10000 ? Math.round(n / 1000) + 'k' : String(Math.round(n)); }
function compText(o, withNote = true) {
  const has = o.comp_min != null || o.comp_max != null;
  let out = '';
  if (has) {
    const cur = o.comp_currency || '';
    const rng = [o.comp_min, o.comp_max].filter((x) => x != null).map(money);
    const per = { month: '/mo', year: '/yr', day: '/day', hour: '/h' }[o.comp_period || 'month'];
    out = `${esc(cur)} ${rng.join('–')}${per}`;
    if (o.comp_monthly_czk != null && (cur !== 'CZK' || o.comp_period !== 'month')) out += ` <span class="muted tiny">≈ CZK ${money(o.comp_monthly_czk)}/mo</span>`;
    const basis = { published: '', estimate: 'estimate', recruiter: 'from recruiter' }[o.comp_basis];
    if (basis) out += ` <span class="badge plain c-gray">${basis}</span>`;
  } else out = '<span class="muted">Unknown</span>';
  if (withNote && o.comp_note) out += `<div class="tiny muted wrap">${esc(o.comp_note)}</div>`;
  return out;
}
function locText(o) {
  const mode = MODES[o.work_mode] && o.work_mode !== 'unclear' ? MODES[o.work_mode] : '';
  return `${esc(o.location_text || '')}${mode ? `<div class="tiny muted">${esc(mode)}</div>` : ''}${!o.location_text && !mode ? '<span class="muted">Unclear</span>' : ''}`;
}
function overdue(d) { return d && d < S.today; }

// ------------------------------------------------------------ data
async function refresh() {
  const b = await api('GET', 'bootstrap');
  S.settings = b.settings; S.opps = b.opportunities; S.today = b.today; S.leadCounts = b.lead_counts;
}
function oppById(id) { return S.opps.find((o) => o.id === id); }

// ------------------------------------------------------------ nav + routing
const VIEWS = [
  ['overview', 'Overview'], ['market', 'Market'], ['applications', 'My Applications'], ['insights', 'Insights'], ['verify', 'To Verify'],
  ['unsuitable', 'Unsuitable'], ['archive', 'Archive'], ['-'], ['sources', 'Sources & audits'], ['settings', 'Settings & data'],
];
function counts() {
  const c = { verify: 0, unsuitable: 0, archive: 0 };
  for (const o of S.opps) if (c[o.classification] != null && !(o.classification === 'verify' && o.app_status !== 'not_started')) c[o.classification]++;
  c.applications = S.opps.filter((o) => o.classification !== 'archive' && o.app_status !== 'not_started').length;
  c.market = S.leadCounts.new || 0;
  return c;
}
function renderNav(view) {
  const c = counts();
  $('#nav').innerHTML = VIEWS.map(([k, l]) => (k === '-' ? '<div class="sep"></div>' :
    `<a href="#/${k}" class="${k === view ? 'active' : ''}"><span>${l}</span>${c[k] != null ? `<span class="count">${c[k]}</span>` : ''}</a>`)).join('');
  $('#todayLabel').textContent = 'Today ' + fmtDate(S.today) + ' · Europe/Prague';
}
function currentView() { const m = location.hash.match(/^#\/(\w+)/); return m ? m[1] : 'overview'; }
async function route() {
  const v = currentView();
  renderNav(v);
  const fn = { overview: viewOverview, market: viewMarket, applications: viewApplications, insights: viewInsights, verify: viewVerify, unsuitable: viewUnsuitable, archive: viewArchive, sources: viewSources, settings: viewSettings }[v] || viewOverview;
  await fn();
  const m = location.hash.match(/role=(\d+)/);
  if (m && (!S.drawer || S.drawer.id !== +m[1])) openRole(+m[1]);
}
window.addEventListener('hashchange', route);

// ------------------------------------------------------------ table component
const COLS = {
  role: { label: 'Role and company', key: (o) => (o.title + ' ' + o.company).toLowerCase(), type: 'str',
    html: (o) => `<div class="rolecell">${logoHtml(o)}<div style="min-width:0"><div class="t">${esc(o.title || '(untitled)')}</div><div class="c">${esc(o.company)}${o.team ? ' · ' + esc(o.team) : ''}${o.is_sample ? ' <span class="badge plain c-orange">sample</span>' : ''}</div></div></div>` },
  location: { label: 'Location / remote', key: (o) => (o.location_text || '').toLowerCase() || null, type: 'str', html: (o) => `<div class="loccell">${locText(o)}</div>` },
  comp: { label: 'Monthly comp.', key: (o) => o.comp_monthly_czk, type: 'num', html: (o) => `<div class="compcell">${compText(o)}</div>` },
  priority: { label: 'Priority', key: (o) => o.priority_score, type: 'num', html: (o) => scoreHtml(o.priority_score), cls: 'num' },
  status: { label: 'Application', key: (o) => APP_ORDER.indexOf(o.app_status), type: 'num', html: (o) => badge(APP, o.app_status) },
  added: { label: 'First added', key: (o) => o.date_added || null, type: 'str', html: (o) => dateCell(o.date_added), cls: 'date' },
  archived: { label: 'Archived on', key: (o) => o.archived_at || null, type: 'str', html: (o) => dateCell(o.archived_at), cls: 'date' },
  question: { label: 'Open question', key: (o) => (o.verify_question || '').toLowerCase() || null, type: 'str', html: (o) => `<div class="reasoncell">${o.verify_question ? esc(o.verify_question) : '<span class="muted">No question recorded</span>'}${o.geo_evidence ? `<div class="tiny muted">Evidence: ${esc(o.geo_evidence)}</div>` : ''}</div>` },
  reason: { label: 'Reason', key: (o) => (o.unsuitable_reason || '').toLowerCase() || null, type: 'str', html: (o) => `<div class="reasoncell">${o.unsuitable_reason ? esc(o.unsuitable_reason) : '<span class="muted">No reason recorded</span>'}</div>` },
  areason: { label: 'Archive reason', key: (o) => (o.archive_reason || '').toLowerCase() || null, type: 'str', html: (o) => `<div class="reasoncell">${o.archive_reason ? esc(o.archive_reason) : '<span class="muted">—</span>'}</div>` },
  restore: { label: '', nosort: true, html: (o) => `<button class="btn small" data-restore="${o.id}">Restore</button>` },
};

function sortRows(rows, view, cols) {
  const s = S.sort[view];
  if (!s || !COLS[s.col]) return rows;
  const c = COLS[s.col];
  const dir = s.dir === 'desc' ? -1 : 1;
  return rows.slice().sort((a, b) => {
    const x = c.key(a), y = c.key(b);
    const xn = x == null || x === '' || (c.type === 'num' && isNaN(x)), yn = y == null || y === '' || (c.type === 'num' && isNaN(y));
    if (xn && yn) return 0;
    if (xn) return 1; // missing values always last
    if (yn) return -1;
    if (c.type === 'num') return (x - y) * dir;
    return String(x).localeCompare(String(y)) * dir;
  });
}

function filterDefs(view) {
  const f = S.filters[view] || (S.filters[view] = { q: '', app: '', mode: '', posting: '', family: '' });
  return f;
}
function applyFilters(rows, view) {
  const f = filterDefs(view);
  const q = f.q.trim().toLowerCase();
  return rows.filter((o) => {
    if (q && !`${o.title} ${o.company} ${o.team} ${o.location_text} ${o.notes} ${o.verify_question} ${o.unsuitable_reason} ${o.archive_reason}`.toLowerCase().includes(q)) return false;
    if (f.app === 'active' ? !ACTIVE.includes(o.app_status) : f.app && o.app_status !== f.app) return false;
    if (f.mode && o.work_mode !== f.mode) return false;
    if (f.posting && o.posting_status !== f.posting) return false;
    if (f.family && o.role_family !== f.family) return false;
    return true;
  });
}

function oppTable(view, rows, colKeys, container) {
  const f = filterDefs(view);
  const filtered = sortRows(applyFilters(rows, view), view, colKeys);
  const s = S.sort[view];
  const chips = [];
  if (s) chips.push(`<span class="chip">Sorted: ${esc(COLS[s.col].label)} ${s.dir === 'asc' ? 'ascending' : 'descending'} <button data-clear="sort" title="Clear sort" aria-label="Clear sort">${icon('x')}</button></span>`);
  if (f.q) chips.push(`<span class="chip">Search: “${esc(f.q)}” <button data-clear="q" aria-label="Clear filter">${icon('x')}</button></span>`);
  if (f.app) chips.push(`<span class="chip">Application: ${esc(f.app === 'active' ? 'Active' : APP[f.app][0])} <button data-clear="app" aria-label="Clear filter">${icon('x')}</button></span>`);
  if (f.mode) chips.push(`<span class="chip">Work mode: ${esc(MODES[f.mode])} <button data-clear="mode" aria-label="Clear filter">${icon('x')}</button></span>`);
  if (f.posting) chips.push(`<span class="chip">Posting: ${esc(POSTING[f.posting][0])} <button data-clear="posting" aria-label="Clear filter">${icon('x')}</button></span>`);
  if (f.family) chips.push(`<span class="chip">Family: ${esc(f.family)} <button data-clear="family" aria-label="Clear filter">${icon('x')}</button></span>`);
  const opt = (obj, cur, lbl) => `<option value="">${lbl}</option>` + Object.entries(obj).map(([k, v]) => `<option value="${k}" ${cur === k ? 'selected' : ''}>${esc(Array.isArray(v) ? v[0] : v)}</option>`).join('');
  container.innerHTML = `
    <div class="toolbar">
      <input type="search" placeholder="Search role, company, notes…" value="${esc(f.q)}" data-f="q">
      <select data-f="app"><option value="">All application stages</option><option value="active" ${f.app === 'active' ? 'selected' : ''}>Active applications</option>${APP_ORDER.map((k) => `<option value="${k}" ${f.app === k ? 'selected' : ''}>${APP[k][0]}</option>`).join('')}</select>
      <select data-f="mode">${opt(MODES, f.mode, 'All work modes')}</select>
      <select data-f="posting">${opt(POSTING, f.posting, 'Any posting status')}</select>
      <select data-f="family"><option value="">All role families</option>${FAMILIES.filter(Boolean).map((x) => `<option ${f.family === x ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select>
      <span class="spacer"></span><span class="muted tiny">${filtered.length} of ${rows.length}</span>
    </div>
    ${chips.length ? `<div class="chips">${chips.join('')}</div>` : ''}
    <div class="table-wrap"><table>
      <thead><tr>${colKeys.map((k) => { const c = COLS[k]; const on = s && s.col === k; return `<th class="${c.nosort ? '' : 'sortable'} ${on ? 'sorted' : ''}" data-sort="${c.nosort ? '' : k}" ${on ? `aria-sort="${s.dir === 'asc' ? 'ascending' : 'descending'}"` : ''}>${esc(c.label)}${on ? `<span class="arrow">${icon(s.dir === 'asc' ? 'up' : 'down')}</span>` : ''}</th>`; }).join('')}</tr></thead>
      <tbody>${filtered.length ? filtered.map((o) => `<tr data-id="${o.id}" tabindex="0">${colKeys.map((k) => `<td class="${COLS[k].cls || ''}">${COLS[k].html(o)}</td>`).join('')}</tr>`).join('') : `<tr><td colspan="${colKeys.length}" class="empty">${rows.length ? '<b>No roles match</b>Clear a filter or the search to see more.' : EMPTY[view] || '<b>Nothing here yet</b>'}</td></tr>`}</tbody>
    </table></div>`;
  const rerender = () => oppTable(view, rows, colKeys, container);
  $$('[data-f]', container).forEach((el) => el.addEventListener(el.tagName === 'INPUT' ? 'input' : 'change', () => {
    f[el.dataset.f] = el.value;
    if (el.tagName === 'INPUT') { clearTimeout(rerender._t); rerender._t = setTimeout(() => { rerender(); const i = $('input[data-f=q]', container); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }, 180); } else rerender();
  }));
  $$('[data-clear]', container).forEach((b) => b.addEventListener('click', () => { const k = b.dataset.clear; if (k === 'sort') { delete S.sort[view]; save('sort', S.sort); } else f[k] = ''; rerender(); }));
  $$('th[data-sort]', container).forEach((th) => th.dataset.sort && th.addEventListener('click', () => {
    const k = th.dataset.sort; const cur = S.sort[view];
    S.sort[view] = { col: k, dir: cur && cur.col === k && cur.dir === 'asc' ? 'desc' : 'asc' };
    save('sort', S.sort); rerender();
  }));
  $$('tbody tr[data-id]', container).forEach((tr) => tr.addEventListener('click', (e) => {
    const rb = e.target.closest('[data-restore]');
    if (rb) { e.stopPropagation(); return restoreRole(+rb.dataset.restore); }
    openRole(+tr.dataset.id);
  }));
}

const EMPTY = {
  overview: '<b>No roles in the catalogue yet</b>Track openings from Market, or add one with “Add role”.',
  verify: '<b>Nothing to verify</b>Roles you track from Market land here until you confirm you can work them from home.',
  unsuitable: '<b>No unsuitable roles</b>Roles you rule out, with the reason, collect here.',
  archive: '<b>Archive is empty</b>Closed, rejected or abandoned roles move here with their history.',
};

// ------------------------------------------------------------ views
function pageHead(title, sub, actions = '') {
  return `<div class="page-head"><div><h1>${esc(title)}</h1>${sub ? `<p>${sub}</p>` : ''}</div><div class="row">${actions}</div></div>`;
}
const addBtn = `<button class="btn primary" data-add>+ Add role</button>`;
function bindAdd(root) { $$('[data-add]', root).forEach((b) => b.addEventListener('click', () => addRoleModal())); }

function appCard(o, controls = false) {
  const idx = APP_ORDER.indexOf(o.app_status);
  return `<div class="app-card" data-id="${o.id}" tabindex="0">
    <div class="who">${logoHtml(o)}<div style="min-width:0"><div class="t">${esc(o.title)}</div><div class="muted small wrap">${esc(o.company)}</div></div></div>
    <div>${badge(APP, o.app_status)} ${o.classification !== 'catalogue' ? badge(CLS, o.classification) : ''}</div>
    <dl class="kv">
      <dt>Applied</dt><dd>${o.app_date ? fmtDate(o.app_date) : '<span class="muted">—</span>'}</dd>
      <dt>Next step</dt><dd>${o.next_step ? esc(o.next_step) : '<span class="muted">None set</span>'}</dd>
      <dt>Next date</dt><dd class="${overdue(o.next_step_date) ? 'overdue' : ''}">${o.next_step_date ? fmtDate(o.next_step_date) + (overdue(o.next_step_date) ? ' · overdue' : '') : '<span class="muted">—</span>'}</dd>
    </dl>
    ${controls ? `<div class="stage-controls" data-stop>
      <button class="btn small" data-move="${o.id}" data-to="${APP_ORDER[idx - 1] || ''}" ${idx <= 1 ? 'disabled' : ''} title="Previous stage" aria-label="Previous stage">${icon('left')}</button>
      <select data-stage="${o.id}" aria-label="Stage">${APP_ORDER.map((k) => `<option value="${k}" ${k === o.app_status ? 'selected' : ''}>${APP[k][0]}</option>`).join('')}</select>
      <button class="btn small" data-move="${o.id}" data-to="${APP_ORDER[idx + 1] || ''}" ${idx >= APP_ORDER.length - 1 ? 'disabled' : ''} title="Next stage" aria-label="Next stage">${icon('right')}</button>
    </div>` : ''}
  </div>`;
}
function bindCards(root) {
  $$('.app-card', root).forEach((c) => c.addEventListener('click', (e) => { if (!e.target.closest('[data-stop]')) openRole(+c.dataset.id); }));
  $$('[data-move]', root).forEach((b) => b.addEventListener('click', () => b.dataset.to && setStage(+b.dataset.move, b.dataset.to)));
  $$('[data-stage]', root).forEach((s) => s.addEventListener('change', () => setStage(+s.dataset.stage, s.value)));
}
async function setStage(id, st) {
  await api('PATCH', 'opportunities/' + id, { app_status: st });
  await refresh(); toast('Stage → ' + APP[st][0]); route();
}

async function viewOverview() {
  const main = $('#main');
  const live = S.opps.filter((o) => o.classification !== 'archive');
  const active = live.filter((o) => ACTIVE.includes(o.app_status)).sort((a, b) => (a.next_step_date || '9999').localeCompare(b.next_step_date || '9999'));
  const interviews = live.filter((o) => o.app_status === 'interview').length;
  const upcoming = live.filter((o) => o.next_step_date).sort((a, b) => a.next_step_date.localeCompare(b.next_step_date)).slice(0, 6);
  main.innerHTML = pageHead('Overview', 'What you are pursuing and what happens next.', addBtn) + `
    <div class="cards">
      <a class="stat" href="#/overview"><div class="n">${live.length}</div><div class="l">Roles tracked</div></a>
      <a class="stat" href="#/applications"><div class="n">${active.length}</div><div class="l">Active applications</div></a>
      <a class="stat" href="#/applications"><div class="n">${interviews}</div><div class="l">In interview</div></a>
      <a class="stat" href="#/verify"><div class="n">${counts().verify}</div><div class="l">To verify</div></a>
      <a class="stat" href="#/market"><div class="n">${S.leadCounts.new || 0}</div><div class="l">New in Market</div></a>
      <a class="stat" href="#/archive"><div class="n">${counts().archive}</div><div class="l">Archived</div></a>
    </div>
    <div class="section"><div class="row"><h2>Active applications</h2><span class="spacer"></span><a class="small" href="#/applications">Board →</a></div>
      ${active.length ? `<div class="app-cards" id="activeCards">${active.map((o) => appCard(o)).join('')}</div>` : `<div class="panel pad muted">No active applications yet. Set a role's stage to Applied or later and it shows here.</div>`}
    </div>
    ${upcoming.length ? `<div class="section"><h2>Upcoming next steps</h2><div class="panel pad"><ul class="timeline">${upcoming.map((o) => `<li><span class="d ${overdue(o.next_step_date) ? 'overdue' : ''}">${fmtDate(o.next_step_date)}</span><span class="wrap"><a href="#" data-open="${o.id}">${esc(o.company)}: ${esc(o.title)}</a> · ${esc(o.next_step || 'Next step')}</span><span>${badge(APP, o.app_status)}</span></li>`).join('')}</ul></div></div>` : ''}
    <div class="section"><h2>Opportunity catalogue</h2><div id="tbl"></div></div>`;
  bindAdd(main); bindCards(main);
  $$('[data-open]', main).forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); openRole(+a.dataset.open); }));
  oppTable('overview', S.opps.filter((o) => o.classification === 'catalogue'), ['role', 'location', 'comp', 'priority', 'status', 'added'], $('#tbl'));
}

async function viewApplications() {
  const main = $('#main');
  const rows = S.opps.filter((o) => o.classification !== 'archive' && o.app_status !== 'not_started');
  const archivedApps = S.opps.filter((o) => o.classification === 'archive' && o.app_status !== 'not_started').length;
  const cols = APP_ORDER.filter((k) => k !== 'not_started');
  main.innerHTML = pageHead('My Applications', `Move a role between stages with the arrows on its card, or in the role editor. ${archivedApps ? `${archivedApps} archived application(s) are in <a href="#/archive">Archive</a>.` : ''}`, addBtn) +
    `<div class="kanban">${cols.map((k) => { const items = rows.filter((o) => o.app_status === k).sort((a, b) => (a.next_step_date || '9999').localeCompare(b.next_step_date || '9999'));
      return `<div class="col"><div class="col-head">${badge(APP, k)}<span class="muted tiny">${items.length}</span></div>${items.map((o) => appCard(o, true)).join('') || '<div class="muted tiny" style="padding:8px">Empty</div>'}</div>`; }).join('')}</div>`;
  bindAdd(main); bindCards(main);
}

// ------------------------------------------------------------ Insights
const OUT = {
  waiting: ['Waiting for reply', 'violet'], active: ['In progress', 'teal'], no_answer: ['No answer', 'gray'], rejected: ['Rejected', 'red'],
  withdrawn: ['Withdrawn', 'rose'], declined: ['Declined offer', 'orange'], offer: ['Offer', 'green'],
};
const OUT_ORDER = ['offer', 'active', 'waiting', 'no_answer', 'rejected', 'withdrawn', 'declined'];
const REACHED = ['Applied', 'Recruiter', 'Interview', 'Offer'];

function sankeySvg(flow) {
  const total = flow[0].reached;
  if (!total) return '';
  const unit = Math.min(44, 220 / total), top = 32, nw = 14, X = [0, 150, 300, 450], OX = 590;
  const outTotals = Object.fromEntries(OUT_ORDER.map((k) => [k, flow.reduce((n, f) => n + (f.stopped[k] || 0), 0)]));
  let oy = top; const outPos = {};
  for (const k of OUT_ORDER) if (outTotals[k]) { outPos[k] = { y: oy, h: outTotals[k] * unit, cur: oy }; oy += outTotals[k] * unit + 16; }
  const band = (x0, y0, x1, y1, h) => { const xm = (x0 + x1) / 2; return `M${x0},${y0} C${xm},${y0} ${xm},${y1} ${x1},${y1} L${x1},${y1 + h} C${xm},${y1 + h} ${xm},${y0 + h} ${x0},${y0 + h}Z`; };
  let links = '', nodes = '', labels = '';
  flow.forEach((f, i) => {
    let cur = top;
    nodes += `<rect class="sk-node sk-stage" x="${X[i]}" y="${top}" width="${nw}" height="${Math.max(f.reached * unit, 1)}" rx="2"/>`;
    labels += `<text class="sk-label" x="${X[i]}" y="${top - 12}"><tspan class="sk-strong">${REACHED[i]}</tspan><tspan dx="6" class="sk-muted">${f.reached}</tspan></text>`;
    if (i < flow.length - 1 && flow[i + 1].reached) {
      const h = flow[i + 1].reached * unit;
      links += `<path class="sk-link sk-stage" d="${band(X[i] + nw, cur, X[i + 1], top, h)}"><title>${REACHED[i]} to ${REACHED[i + 1]}: ${flow[i + 1].reached}</title></path>`;
      cur += h;
    }
    for (const k of OUT_ORDER) {
      const n = f.stopped[k] || 0; if (!n) continue;
      const h = n * unit, o = outPos[k];
      links += `<path class="sk-link sk-${OUT[k][1]}" d="${band(X[i] + nw, cur, OX, o.cur, h)}"><title>Stopped at ${REACHED[i].toLowerCase()}: ${OUT[k][0]} ${n}</title></path>`;
      cur += h; o.cur += h;
    }
  });
  for (const k of OUT_ORDER) if (outPos[k]) {
    const o = outPos[k];
    nodes += `<rect class="sk-node sk-${OUT[k][1]}" x="${OX}" y="${o.y}" width="${nw}" height="${o.h}" rx="2"/>`;
    labels += `<text class="sk-label" x="${OX + nw + 8}" y="${o.y + Math.min(o.h, 28) / 2 + 4}"><tspan class="sk-strong">${OUT[k][0]}</tspan><tspan dx="6" class="sk-muted">${outTotals[k]}</tspan></text>`;
  }
  const H = Math.max(top + total * unit, oy) + 12;
  return `<svg class="sankey" viewBox="0 0 ${OX + 170} ${H}" role="img" aria-label="Flow of ${total} applications through the stages to their outcomes">${links}${nodes}${labels}</svg>`;
}

function weeksSvg(weeks) {
  if (!weeks.length) return '';
  const all = [], t0 = new Date(weeks[0].week + 'T00:00:00Z'), t1 = new Date(weeks[weeks.length - 1].week + 'T00:00:00Z');
  const byWeek = Object.fromEntries(weeks.map((w) => [w.week, w]));
  for (let t = t0; t <= t1; t = new Date(t.getTime() + 7 * 864e5)) { const k = t.toISOString().slice(0, 10); all.push(byWeek[k] || { week: k, total: 0 }); }
  const max = Math.max(...all.map((w) => w.total), 1), bw = 40, gap = 16, ch = 150, left = 28, W = left + all.length * (bw + gap) + gap;
  let bars = '';
  all.forEach((w, i) => {
    const x = left + gap + i * (bw + gap); let y = ch + 8;
    for (const k of OUT_ORDER) { const n = w[k] || 0; if (!n) continue; const h = n / max * ch; y -= h;
      bars += `<rect class="sk-node sk-${OUT[k][1]}" x="${x}" y="${y}" width="${bw}" height="${h - 1}" rx="2"><title>${OUT[k][0]}: ${n}</title></rect>`; }
    bars += `<text class="sk-label sk-strong" x="${x + bw / 2}" y="${y - 6}" text-anchor="middle">${w.total || ''}</text><text class="sk-label sk-muted" x="${x + bw / 2}" y="${ch + 28}" text-anchor="middle">${fmtDate(w.week).slice(0, 5)}</text>`;
  });
  return `<svg class="weeks" viewBox="0 0 ${W} ${ch + 62}" style="width:${W}px" role="img" aria-label="Applications sent per week, colored by current outcome"><g transform="translate(0,22)"><line class="sk-axis" x1="${left}" x2="${W}" y1="${ch + 8}" y2="${ch + 8}"/>${bars}</g></svg>`;
}

async function viewInsights() {
  const main = $('#main');
  main.innerHTML = pageHead('Insights', 'Every application you have sent, where it went, and when. Built from your stage changes.') + '<div class="muted">Loading…</div>';
  const d = await api('GET', 'insights');
  const t = d.totals, apps = d.applications;
  const pct = (n) => (t.applications ? Math.round(n / t.applications * 100) + '%' : '–');
  if (!apps.length) { main.innerHTML = pageHead('Insights', 'Every application you have sent, where it went, and when.') + '<div class="empty"><b>No applications yet</b>Mark a role Applied and it shows up here.</div>'; return; }
  const legend = OUT_ORDER.filter((k) => apps.some((a) => a.outcome === k)).map((k) => `<span class="badge plain c-${OUT[k][1]}">${OUT[k][0]}</span>`).join(' ');
  const gaps = apps.filter((a) => !a.outcome_date_known);
  main.innerHTML = pageHead('Insights', `Every application you have sent, where it went, and when. Built from your stage changes. “No answer” is set automatically after ${d.no_answer_days} days without a reply, or by hand.`) + `
    <div class="cards ins-cards">
      <div class="stat"><div class="n">${t.applications}</div><div class="l">Applications</div></div>
      <div class="stat"><div class="n">${t.companies}</div><div class="l">Companies</div></div>
      <div class="stat"><div class="n">${t.replied} <span class="muted small">${pct(t.replied)}</span></div><div class="l">Got a reply</div></div>
      <div class="stat"><div class="n">${t.interviews}</div><div class="l">Reached interview</div></div>
      <div class="stat"><div class="n">${t.offers}</div><div class="l">Offers</div></div>
      <div class="stat"><div class="n">${t.open}</div><div class="l">Still open</div></div>
    </div>
    <div class="section"><h2>Where applications went</h2>
      <div class="panel pad"><div class="chart-scroll">${sankeySvg(d.flow)}</div>
        <details class="small" style="margin-top:12px"><summary>Show as a table</summary>
          <div class="table-wrap" style="margin-top:8px"><table><thead><tr><th>Stage</th><th class="num">Reached</th>${OUT_ORDER.map((k) => `<th class="num">${OUT[k][0]}</th>`).join('')}</tr></thead>
          <tbody>${d.flow.map((f, i) => `<tr><td>${REACHED[i]}</td><td class="num">${f.reached}</td>${OUT_ORDER.map((k) => `<td class="num">${f.stopped[k] || '–'}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
          <p class="muted tiny">Each outcome column counts the applications that ended at that stage. “Reached” counts everything that got at least that far.</p>
        </details></div></div>
    <div class="section"><h2>Applications per week</h2>
      <div class="panel pad"><div class="chart-scroll">${weeksSvg(d.weeks)}</div><div class="row" style="margin-top:12px;flex-wrap:wrap">${legend}</div></div></div>
    <div class="section"><h2>All applications</h2>
      ${gaps.length ? `<div class="callout">${gaps.length} application(s) have no logged date for their outcome (shown as “date unknown”). Open the role to add a note, or tell Claude the date.</div>` : ''}
      <div class="table-wrap"><table><thead><tr><th>Company</th><th>Role</th><th>Applied</th><th>Furthest stage</th><th>Outcome</th><th>Outcome date</th><th class="num">Days</th></tr></thead>
      <tbody>${apps.map((a) => { const days = a.applied && a.outcome_date ? Math.round((new Date(a.outcome_date) - new Date(a.applied)) / 864e5) : null;
        return `<tr><td><b>${esc(a.company)}</b></td><td class="wrap"><a href="#" data-open="${a.id}">${esc(a.title)}</a></td><td class="date">${fmtDate(a.applied) || '<span class="muted">unknown</span>'}</td>
        <td>${REACHED[a.reached]}</td><td>${badge(OUT, a.outcome)}${a.auto_no_answer ? ' <span class="tiny muted">auto</span>' : ''}</td>
        <td class="date">${a.outcome_date ? fmtDate(a.outcome_date) : (a.outcome_date_known ? '<span class="muted">–</span>' : '<span class="muted">date unknown</span>')}</td><td class="num">${days ?? '–'}</td></tr>`; }).join('')}</tbody></table></div></div>`;
  $$('[data-open]', main).forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); openRole(+a.dataset.open); }));
}

async function viewVerify() {
  const main = $('#main');
  main.innerHTML = pageHead('To Verify', 'Roles with an open question, usually whether you can work them from home. A “remote” label alone is not proof. Once a role is marked Interested or beyond, it moves to My Applications.', addBtn) + '<div id="tbl"></div>';
  bindAdd(main);
  oppTable('verify', S.opps.filter((o) => o.classification === 'verify' && o.app_status === 'not_started'), ['role', 'question', 'location', 'comp', 'priority', 'status', 'added'], $('#tbl'));
}
async function viewUnsuitable() {
  const main = $('#main');
  main.innerHTML = pageHead('Unsuitable', 'Roles that conflict with your criteria, each with the reason.') + '<div id="tbl"></div>';
  oppTable('unsuitable', S.opps.filter((o) => o.classification === 'unsuitable'), ['role', 'reason', 'location', 'comp', 'priority', 'status', 'added'], $('#tbl'));
}
async function viewArchive() {
  const main = $('#main');
  main.innerHTML = pageHead('Archive', 'Closed, rejected or abandoned roles. Research, history and saved copies stay here.') + '<div id="tbl"></div>';
  oppTable('archive', S.opps.filter((o) => o.classification === 'archive'), ['role', 'areason', 'location', 'comp', 'priority', 'status', 'archived', 'restore'], $('#tbl'));
}
async function restoreRole(id) {
  await api('POST', `opportunities/${id}/restore`, {});
  await refresh(); toast('Restored'); route(); if (S.drawer && S.drawer.id === id) openRole(id, S.drawer.tab);
}

// ------------------------------------------------------------ Market (feeds backlog)
async function viewMarket() {
  const main = $('#main');
  main.innerHTML = pageHead('Market', 'New openings for your target titles, grouped by where you can work them. Track the ones worth a closer look.',
    `<a class="btn" href="#/sources">Manage sources</a><button class="btn primary" id="fetchAll">Fetch all</button>`) + '<div id="mk"><div class="empty">Loading…</div></div>';
  $('#fetchAll').addEventListener('click', fetchAllNow);
  S.leads = await api('GET', 'leads');
  renderMarket();
}
async function fetchAllNow() {
  const b = $('#fetchAll'); if (b) { b.disabled = true; b.textContent = 'Fetching…'; }
  try {
    const res = await api('POST', 'sources/run-all');
    const errs = res.filter((r) => r.status === 'error');
    const n = res.reduce((a, r) => a + (r.new || 0), 0);
    toast(`${n} new matching opening(s) from ${res.length} source(s)${errs.length ? ` · ${errs.length} failed (see Sources)` : ''}`, 4500);
  } catch (e) { toast('Fetch failed: ' + e.message); }
  await refresh(); route();
}
function renderMarket() {
  const box = $('#mk');
  const f = S.filters.market || (S.filters.market = { q: '', status: 'open', tier: 'workable', source: '', listed: '1', contract: '' });
  const s = S.sort.market || { col: 'tier', dir: 'asc' };
  const sources = [...new Set(S.leads.map((l) => l.source_name).filter(Boolean))].sort();
  const base = S.leads.filter((l) => (!f.status || (f.status === 'open' ? l.status === 'new' || l.status === 'tracked' : l.status === f.status)) && (!f.source || l.source_name === f.source) && (!f.listed || String(l.still_listed) === f.listed)
    && (!f.contract || l.contract) && (!f.q || `${l.title} ${l.company} ${l.location}`.toLowerCase().includes(f.q.toLowerCase())));
  const tc = {}; TIERS.forEach((k) => (tc[k] = 0)); base.forEach((l) => tc[tierOf(l)]++);
  tc.workable = base.length - tc.out;
  const isContract = (l) => tierOf(l) === 'contract' || (l.contract && tierOf(l) !== 'out');
  tc.contract = base.filter(isContract).length;
  let rows = base.filter((l) => f.tier === 'all' || (f.tier === 'workable' ? tierOf(l) !== 'out' : f.tier === 'contract' ? isContract(l) : tierOf(l) === f.tier));
  const core = (l) => (/product (manager|owner|lead)|group product|head of product/i.test(l.title) ? 0 : 1);
  const key = { tier: (l) => TIERS.indexOf(tierOf(l)) * 1e11 + core(l) * 1e10 - (Date.parse(l.posted_at || l.first_seen) / 1000 || 0), role: (l) => (l.title + l.company).toLowerCase(), location: (l) => (l.location || '').toLowerCase() || null, posted: (l) => l.posted_at || null, first_seen: (l) => l.first_seen || null, source: (l) => l.source_name || null }[s.col] || ((l) => TIERS.indexOf(tierOf(l)));
  rows = rows.slice().sort((a, b) => { const x = key(a), y = key(b); if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return (typeof x === 'number' ? x - y : String(x).localeCompare(String(y))) * (s.dir === 'desc' ? -1 : 1); });
  const th = (k, l) => `<th class="sortable ${s.col === k ? 'sorted' : ''}" data-sort="${k}">${l}${s.col === k ? `<span class="arrow">${icon(s.dir === 'asc' ? 'up' : 'down')}</span>` : ''}</th>`;
  const lastFetch = (S.settings.meta || {}).last_auto_fetch;
  const seg = (k, label) => `<button class="seg ${f.tier === k ? 'on' : ''}" data-tier="${k}">${label} <span class="muted">${tc[k] ?? base.length}</span></button>`;
  box.innerHTML = `
    <div class="segs">${seg('workable', 'All workable')}${seg('cz', 'Czech Republic')}${seg('remote', 'Remote-friendly')}${seg('contract', 'Contract')}${seg('check', 'Needs check')}${seg('out', 'Not workable')}</div>
    <div class="toolbar">
      <input type="search" placeholder="Search openings…" value="${esc(f.q)}" data-f="q">
      <select data-f="status">${[['open', 'New and tracked'], ['new', 'New only'], ['', 'Any status'], ['tracked', 'Tracked'], ['dismissed', 'Dismissed'], ['duplicate', 'Duplicates']].map(([k, l]) => `<option value="${k}" ${f.status === k ? 'selected' : ''}>${l}</option>`).join('')}</select>
      <select data-f="source"><option value="">All sources</option>${sources.map((x) => `<option ${f.source === x ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select>
      <select data-f="listed">${[['1', 'Still listed'], ['0', 'No longer listed'], ['', 'Listed or not']].map(([k, l]) => `<option value="${k}" ${f.listed === k ? 'selected' : ''}>${l}</option>`).join('')}</select>
      <label class="small"><input type="checkbox" data-f="contract" ${f.contract ? 'checked' : ''}> Contract mentioned</label>
      <span class="spacer"></span><span class="muted tiny">${rows.length} shown · last fetch ${lastFetch ? fmtDT(lastFetch) : 'never'}</span>
      ${rows.some((l) => l.status === 'new') ? `<button class="btn small" id="dismissShown">Dismiss new shown</button>` : ''}
    </div>
    ${f.tier === 'out' ? '<div class="callout red" style="margin-bottom:8px">Not workable: office or remote scope outside Czech Republic with no contract option mentioned. Kept for the audit trail only.</div>' : ''}
    <div class="table-wrap"><table><thead><tr>${th('role', 'Role and company')}${th('location', 'Location')}${th('tier', 'Where you can work it')}${th('posted', 'Posted')}${th('source', 'Source')}<th></th></tr></thead>
    <tbody>${rows.length ? rows.map((l) => `<tr data-lead="${l.id}" tabindex="0">
      <td><div class="rolecell">${logoHtml(l)}<div style="min-width:0"><div class="t">${esc(l.title)}</div><div class="c">${esc(l.company)}${l.comp_text ? ' · ' + esc(l.comp_text) : ''}</div></div></div></td>
      <td><div class="loccell"><div class="clamp" title="${esc(l.location)}">${esc(l.location || '—')}</div>${l.employment ? `<div class="tiny muted">${esc(l.employment)}</div>` : ''}</div></td>
      <td><div class="reasoncell" style="min-width:170px">${badge(HINT, tierOf(l))}${l.contract && tierOf(l) !== 'contract' ? ' <span class="badge plain c-violet">contract mentioned</span>' : ''}<div class="tiny muted">${esc(l.geo_hint_reason)}</div></div></td>
      <td class="date">${dateCell(l.posted_at, '—')}<div class="tiny muted">seen ${fmtDate(l.first_seen)}</div></td>
      <td class="small">${esc(l.source_name || '')}${l.still_listed ? '' : '<div class="tiny overdue">no longer listed</div>'}</td>
      <td data-stop style="white-space:nowrap">${l.status === 'tracked' ? `<button class="btn small" data-openrole="${l.opp_id}">Open role</button>` : l.status === 'dismissed' ? `<button class="btn small" data-restorelead="${l.id}">Restore</button>` : l.status === 'duplicate' ? '<span class="tiny muted">duplicate</span>' : `<button class="btn small primary" data-track="${l.id}">Track</button> <button class="btn small ghost" data-dismiss="${l.id}">Dismiss</button>`}</td>
    </tr>`).join('') : `<tr><td colspan="6" class="empty">${S.leads.length ? 'No openings match these filters.' : '<b>Nothing fetched yet</b>Press “Fetch all”, or add sources under Sources & audits.'}</td></tr>`}</tbody></table></div>`;
  $$('[data-tier]', box).forEach((b) => b.addEventListener('click', () => { f.tier = b.dataset.tier; renderMarket(); }));
  $$('[data-f]', box).forEach((el) => el.addEventListener(el.tagName === 'INPUT' && el.type !== 'checkbox' ? 'input' : 'change', () => { f[el.dataset.f] = el.type === 'checkbox' ? (el.checked ? '1' : '') : el.value; if (el.type === 'search') { clearTimeout(renderMarket._t); renderMarket._t = setTimeout(() => { renderMarket(); const i = $('#mk input[data-f=q]'); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }, 180); } else renderMarket(); }));
  $$('th[data-sort]', box).forEach((h) => h.addEventListener('click', () => { const k = h.dataset.sort; S.sort.market = { col: k, dir: s.col === k && s.dir === 'asc' ? 'desc' : 'asc' }; save('sort', S.sort); renderMarket(); }));
  $$('tr[data-lead]', box).forEach((tr) => tr.addEventListener('click', (e) => { if (!e.target.closest('[data-stop]')) leadModal(+tr.dataset.lead); }));
  $$('[data-track]', box).forEach((b) => b.addEventListener('click', () => trackLead(+b.dataset.track)));
  $$('[data-dismiss]', box).forEach((b) => b.addEventListener('click', async () => { await api('POST', `leads/${b.dataset.dismiss}/dismiss`); S.leads.find((l) => l.id === +b.dataset.dismiss).status = 'dismissed'; S.leadCounts.new = Math.max(0, (S.leadCounts.new || 1) - 1); renderNav('market'); renderMarket(); }));
  $$('[data-restorelead]', box).forEach((b) => b.addEventListener('click', async () => { await api('POST', `leads/${b.dataset.restorelead}/restore`); S.leads.find((l) => l.id === +b.dataset.restorelead).status = 'new'; renderMarket(); }));
  $$('[data-openrole]', box).forEach((b) => b.addEventListener('click', () => openRole(+b.dataset.openrole)));
  const ds = $('#dismissShown');
  if (ds) ds.addEventListener('click', async () => {
    const fresh = rows.filter((l) => l.status === 'new');
    if (!confirm(`Dismiss the ${fresh.length} new openings shown? Tracked roles stay. You can restore them from the Dismissed filter.`)) return;
    for (const l of fresh) { await api('POST', `leads/${l.id}/dismiss`); l.status = 'dismissed'; }
    await refresh(); renderNav('market'); renderMarket();
  });
}
async function trackLead(id, opts = {}) {
  const r = await api('POST', `leads/${id}/promote`, opts);
  if (r.duplicates) {
    return modal(`<h2>Possible duplicate</h2><p>You already track similar roles at this company. Is this the same opportunity (for example republished), or a different role?</p>
      ${r.duplicates.map((d) => `<div class="row" style="margin:8px 0"><span class="wrap" style="flex:1">#${d.id} ${esc(d.title)} ${badge(CLS, d.classification)}</span><button class="btn small" data-link="${d.id}">Same role: link to it</button></div>`).join('')}
      <div class="modal-actions"><button class="btn" data-close>Cancel</button><button class="btn primary" id="forceNew">Different role: track separately</button></div>`, (m) => {
      $('#forceNew', m).addEventListener('click', () => { closeModal(); trackLead(id, { force: true }); });
      $$('[data-link]', m).forEach((b) => b.addEventListener('click', () => { closeModal(); trackLead(id, { link_to: +b.dataset.link }); }));
    });
  }
  await refresh();
  toast(r.linked ? 'Linked to existing role' : 'Tracked in To Verify');
  if (currentView() === 'market') { S.leads = await api('GET', 'leads'); renderNav('market'); renderMarket(); }
  openRole(r.id);
}
async function leadModal(id) {
  const l = await api('GET', 'leads/' + id);
  modal(`<div class="row"><h2 style="margin:0;flex:1" class="wrap">${esc(l.title)}</h2>${badge(HINT, tierOf(l))}</div>
    <p class="muted wrap">${esc(l.company)} · ${esc(l.location)} ${l.work_mode ? '· ' + esc(l.work_mode) : ''} ${l.posted_at ? '· posted ' + fmtDate(l.posted_at) : ''}</p>
    <div class="callout gray">Where you can work it: ${esc(l.geo_hint_reason)}${l.employment ? ' · ' + esc(l.employment) : ''}. Read from the feed, not verified.</div>
    ${l.comp_text ? `<p><b>Compensation in feed:</b> ${esc(l.comp_text)}</p>` : ''}
    <div class="snap-text" style="margin-top:12px;max-height:50vh">${esc(l.description || 'No description in feed.')}</div>
    <div class="modal-actions"><a class="btn" href="${esc(safeUrl(l.url))}" target="_blank" rel="noopener noreferrer">Open posting ${icon('ext')}</a><button class="btn" data-close>Close</button>
    ${l.status === 'new' ? `<button class="btn primary" id="trk">Track this role</button>` : ''}</div>`, (m) => {
    const t = $('#trk', m); if (t) t.addEventListener('click', () => { closeModal(); trackLead(id); });
  }, true);
}

// ------------------------------------------------------------ Sources & audits
async function viewSources() {
  const main = $('#main');
  const [sources, audits] = await Promise.all([api('GET', 'sources'), api('GET', 'audits')]);
  const kindLabel = { ashby: 'Ashby board', greenhouse: 'Greenhouse board', lever: 'Lever board', linkedin: 'LinkedIn public search', myproductjobs: 'My Product Jobs', rss: 'RSS feed', himalayas: 'Himalayas remote board', jobicy: 'Jobicy remote board' };
  main.innerHTML = pageHead('Sources & audits', `Employer job boards are fetched every ${esc((S.settings.feeds || {}).auto_fetch_hours || 0)} h while the app runs; matching titles go to Market, once a day. Aggregators (LinkedIn, My Product Jobs, RSS) are for discovery only: verify on the employer posting.`,
    `<button class="btn primary" id="fetchAll">Fetch all</button>`) + `
    <div class="table-wrap"><table><thead><tr><th>Source</th><th>Type</th><th>Last run</th><th>Result</th><th>Market</th><th></th></tr></thead><tbody>
    ${sources.map((s) => `<tr data-src="${s.id}" style="cursor:default">
      <td><div class="rolecell" style="min-width:160px">${logoHtml({ company: s.name, logo: logoFor(s.website) })}<div><div class="t">${esc(s.name)}</div><div class="c">${esc(s.config.board || s.config.actor || s.config.dataset_id || s.config.url || (s.config.queries ? 'queries: ' + s.config.queries.join(', ') : '') || (s.config.geo ? 'geo: ' + s.config.geo : ''))}</div></div></div></td>
      <td class="small">${esc(kindLabel[s.kind] || s.kind)}</td>
      <td class="date small">${s.last_run ? fmtDT(s.last_run) : '<span class="muted">never</span>'}</td>
      <td><div class="reasoncell small">${s.last_status === 'error' ? `<span class="badge c-red">Failed</span> ` : s.last_status === 'ok' ? '<span class="badge c-green">OK</span> ' : ''}${esc(s.last_message)}</div></td>
      <td class="num small">${s.new_leads} new / ${s.total_leads}</td>
      <td style="white-space:nowrap"><label class="small"><input type="checkbox" data-toggle="${s.id}" ${s.enabled ? 'checked' : ''}> on</label> <button class="btn small" data-run="${s.id}">Run</button> <button class="btn small ghost danger" data-del="${s.id}" title="Remove source" aria-label="Remove source">${icon('x')}</button></td>
    </tr>`).join('') || '<tr><td colspan="6" class="empty">No sources yet.</td></tr>'}
    </tbody></table></div>
    <div class="grid2 section">
      <div class="panel pad"><h2>Add a company job board</h2>
        <p class="small muted">Use the board name from the company's careers URL, for example jobs.ashbyhq.com/<b>company</b>, job-boards.greenhouse.io/<b>gitlab</b>, jobs.lever.co/<b>company</b>.</p>
        <div class="grid2"><label class="field">Company name<input id="sName" placeholder="Acme"></label><label class="field">Website (for logo)<input id="sWeb" placeholder="acme.com"></label>
        <label class="field">Board name<input id="sSlug" placeholder="acme"></label><label class="field">Type<select id="sKind"><option value="">Detect automatically</option><option value="ashby">Ashby</option><option value="greenhouse">Greenhouse</option><option value="lever">Lever</option></select></label></div>
        <div class="row" style="margin-top:12px"><button class="btn primary" id="sAdd">Add board</button><span class="small muted" id="sMsg"></span></div>
      </div>
      <div class="panel pad"><h2>Add RSS source</h2>
        <p class="small muted">Any RSS job feed. Titles must still pass your feed filters in Settings.</p>
        <div class="grid2"><label class="field">Name<input id="aName" placeholder="Remote product jobs"></label>
        <label class="field">RSS URL<input id="aRef" placeholder="https://…"></label></div>
        <div class="row" style="margin-top:12px"><button class="btn primary" id="aAdd">Add source</button><span class="small muted" id="aMsg"></span></div>
      </div>
    </div>
    <div class="section"><h2>Audits</h2><p class="small muted">Every feed run and import is logged with each item and its outcome. Failed runs are not proof that roles closed.</p>
    <div class="table-wrap"><table><thead><tr><th>When</th><th>What</th><th>Summary</th></tr></thead><tbody>
      ${audits.map((a) => `<tr data-audit="${a.id}"><td class="date small">${fmtDT(a.created_at)}</td><td class="small">${esc(a.title)}</td><td><div class="reasoncell small">${esc(a.summary)}</div></td></tr>`).join('') || '<tr><td colspan="3" class="empty">No audits yet.</td></tr>'}
    </tbody></table></div></div>`;
  $('#fetchAll').addEventListener('click', fetchAllNow);
  $$('[data-run]', main).forEach((b) => b.addEventListener('click', async () => { b.disabled = true; b.textContent = '…'; const r = await api('POST', `sources/${b.dataset.run}/run`); toast(r.message || r.status, 4000); await refresh(); viewSources(); renderNav('sources'); }));
  $$('[data-toggle]', main).forEach((c) => c.addEventListener('change', () => api('PATCH', 'sources/' + c.dataset.toggle, { enabled: c.checked ? 1 : 0 })));
  $$('[data-del]', main).forEach((b) => b.addEventListener('click', async () => { if (!confirm('Remove this source? Untracked openings from it are removed from Market; tracked roles stay.')) return; await api('DELETE', 'sources/' + b.dataset.del); await refresh(); viewSources(); }));
  $$('[data-audit]', main).forEach((tr) => tr.addEventListener('click', () => auditModal(+tr.dataset.audit)));
  $('#sAdd').addEventListener('click', async () => {
    const name = $('#sName').value.trim(), slug = $('#sSlug').value.trim().toLowerCase(); let kind = $('#sKind').value;
    if (!name || !slug) return ($('#sMsg').textContent = 'Name and board name are required.');
    if (!kind) {
      $('#sMsg').textContent = 'Detecting…';
      const found = await api('POST', 'sources/detect', { slug });
      if (!found.length) return ($('#sMsg').textContent = 'No Ashby, Greenhouse or Lever board found with that name.');
      kind = found[0].kind; $('#sMsg').textContent = `Found ${kind} board with ${found[0].jobs} jobs.`;
    }
    await api('POST', 'sources', { name, kind, website: $('#sWeb').value.trim(), config: { board: slug } });
    toast('Source added'); viewSources();
  });
  $('#aAdd').addEventListener('click', async () => {
    const ref = $('#aRef').value.trim(), name = $('#aName').value.trim() || ref;
    if (!ref) return ($('#aMsg').textContent = 'RSS URL required.');
    await api('POST', 'sources', { name, kind: 'rss', config: { url: ref } });
    toast('Source added'); viewSources();
  });
}
function logoFor(website) { if (!website) return ''; const d = website.replace(/^https?:\/\/(www\.)?/, '').split('/')[0].toLowerCase(); return d ? d.replace(/[^a-z0-9.-]/g, '') + '.png' : ''; }
async function auditModal(id) {
  const a = await api('GET', 'audits/' + id);
  modal(`<h2>${esc(a.title)}</h2><p class="muted small">${fmtDT(a.created_at)}</p><div class="callout gray">${esc(a.summary)}</div>
    <div class="table-wrap" style="margin-top:12px"><table><thead><tr><th>Item</th><th>Outcome</th></tr></thead><tbody>
    ${a.items.map((i) => `<tr style="cursor:default"><td><div class="reasoncell">${i.url ? `<a href="${esc(safeUrl(i.url))}" target="_blank" rel="noopener noreferrer">${esc(i.title || i.url)}</a>` : esc(i.title)}<div class="tiny muted">${esc(i.company || '')}${i.unmapped ? ' · unmapped: ' + esc(i.unmapped) : ''}</div></div></td><td class="small">${esc(i.outcome)}${i.geo_hint ? ' · ' + badge(HINT, i.geo_hint) : ''}</td></tr>`).join('') || '<tr><td colspan="2" class="empty">No matching items (filtered items are counted in the summary only).</td></tr>'}
    </tbody></table></div><div class="modal-actions"><button class="btn" data-close>Close</button></div>`, null, true);
}

// ------------------------------------------------------------ Settings & data
function listVal(a) { return (a || []).join('\n'); }
function valList(s) { return s.split('\n').map((x) => x.trim()).filter(Boolean); }
async function viewSettings() {
  const st = S.settings, p = st.profile || {}, t = st.targets || {}, fd = st.feeds || {}, fx = st.fx_to_czk || {};
  const backups = await api('GET', 'backup');
  const main = $('#main');
  main.innerHTML = pageHead('Settings & data', 'Your profile and criteria drive fit assessments and feed filters. Stored only in the local database.') + `
    <div class="grid2">
      <div class="panel pad"><h2>Profile</h2><div class="grid2">
        <label class="field">Location<input data-s="profile.location" value="${esc(p.location)}"></label>
        <label class="field">Residency / work permit<input data-s="profile.residency" value="${esc(p.residency)}"></label>
        <label class="field span2">Acceptable work arrangements<textarea data-s="profile.work_arrangements">${esc(p.work_arrangements)}</textarea></label>
        <label class="field span2">Professional summary (used for fit)<textarea data-s="profile.summary" style="min-height:120px">${esc(p.summary)}</textarea></label>
        <label class="field span2">Demonstrated strengths<textarea data-s="profile.strengths">${esc(p.strengths)}</textarea></label>
        <label class="field span2">Known gaps (keeps fit honest)<textarea data-s="profile.gaps">${esc(p.gaps)}</textarea></label>
        <label class="field span2">Languages<input data-s="profile.languages" value="${esc(p.languages)}"></label>
      </div></div>
      <div class="panel pad"><h2>Targets</h2><div class="grid2">
        <label class="field">Primary roles (one per line)<textarea data-l="targets.primary">${esc(listVal(t.primary))}</textarea></label>
        <label class="field">Stretch roles<textarea data-l="targets.stretch">${esc(listVal(t.stretch))}</textarea></label>
        <label class="field">Adjacent roles<textarea data-l="targets.adjacent">${esc(listVal(t.adjacent))}</textarea></label>
        <label class="field">Preferred domains<textarea data-l="targets.domains">${esc(listVal(t.domains))}</textarea></label>
        <label class="field">Minimum monthly gross<input type="number" data-n="targets.compensation_min_monthly" value="${t.compensation_min_monthly ?? ''}" placeholder="not set"></label>
        <label class="field">Currency<select data-s="targets.compensation_currency">${['CZK', 'EUR', 'USD', 'GBP'].map((c) => `<option ${t.compensation_currency === c ? 'selected' : ''}>${c}</option>`).join('')}</select></label>
        <label class="field span2">Compensation note<input data-s="targets.compensation_note" value="${esc(t.compensation_note)}"></label>
        <label class="field span2">Employment type<input data-s="targets.employment" value="${esc(t.employment)}"></label>
      </div>
      <h2 style="margin-top:24px">Feed filters</h2><div class="grid2">
        <label class="field">Title must contain one of<textarea data-l="feeds.include_keywords" style="min-height:140px">${esc(listVal(fd.include_keywords))}</textarea></label>
        <label class="field">…and none of<textarea data-l="feeds.exclude_keywords" style="min-height:140px">${esc(listVal(fd.exclude_keywords))}</textarea></label>
        <label class="field">Auto-fetch every (hours, 0 = off)<input type="number" data-n="feeds.auto_fetch_hours" value="${fd.auto_fetch_hours ?? 12}"></label>
        <label class="field">Count as “No answer” after (days)<input type="number" min="1" data-n="insights.no_answer_days" value="${(st.insights || {}).no_answer_days ?? 21}"></label>
      </div>
      <h2 style="margin-top:24px">Exchange rates to CZK (for sorting)</h2><div class="grid3">
        ${Object.keys(fx).map((k) => `<label class="field">${k}<input type="number" step="0.01" data-fx="${k}" value="${fx[k]}"></label>`).join('')}
      </div></div>
    </div>
    <div class="row" style="margin-top:12px"><button class="btn primary" id="saveSettings">Save settings</button><span class="muted small">Dates: dd.mm.yyyy · Timezone: Europe/Prague · Language: English</span></div>
    <div class="grid2 section">
      <div class="panel pad"><h2>Backup and export</h2>
        <p class="small">A backup is a zip with the database, all saved job description snapshots, logos and a JSON export. Saved in the <code>backups/</code> folder of the project.</p>
        <div class="row"><button class="btn primary" id="doBackup">Create backup</button><a class="btn" href="/api/export">Download JSON export</a></div>
        <ul class="small">${backups.files.slice(0, 5).map((f) => `<li><a href="/backups/${encodeURIComponent(f)}">${esc(f)}</a></li>`).join('') || '<li class="muted">No backups yet</li>'}</ul>
      </div>
      <div class="panel pad"><h2>Import spreadsheet (CSV)</h2>
        <p class="small">Export your sheet as CSV. Known columns (company, role/title, url, location, status, applied, added, next step, contact, notes, salary…) are mapped; every original value is kept in the role's <b>Historical source</b> section. Missing “added” dates stay Unknown.</p>
        <input type="file" id="csvFile" accept=".csv,text/csv"><div class="row" style="margin-top:8px"><button class="btn" id="doImport">Import</button><span class="small muted" id="impMsg"></span></div>
      </div>
    </div>`;
  $('#saveSettings').addEventListener('click', async () => {
    const out = JSON.parse(JSON.stringify(S.settings));
    const set = (path, v) => { const [a, b] = path.split('.'); out[a] = out[a] || {}; out[a][b] = v; };
    $$('[data-s]', main).forEach((el) => set(el.dataset.s, el.value));
    $$('[data-l]', main).forEach((el) => set(el.dataset.l, valList(el.value)));
    $$('[data-n]', main).forEach((el) => set(el.dataset.n, el.value === '' ? null : +el.value));
    $$('[data-fx]', main).forEach((el) => { out.fx_to_czk[el.dataset.fx] = +el.value; });
    const { meta, ...body } = out;
    S.settings = await api('PUT', 'settings', body);
    await refresh(); toast('Settings saved');
  });
  $('#doBackup').addEventListener('click', async () => { const r = await api('POST', 'backup'); toast('Backup created: ' + r.file, 4000); viewSettings(); });
  $('#doImport').addEventListener('click', async () => {
    const f = $('#csvFile').files[0]; if (!f) return ($('#impMsg').textContent = 'Choose a CSV file first.');
    const text = await f.text();
    if (!confirm(`Import ${f.name}? Each row becomes a new role; nothing existing is changed.`)) return;
    const r = await api('POST', 'import/csv', { text, filename: f.name });
    $('#impMsg').textContent = r.summary + ' · see Sources & audits for the row-by-row audit.'; await refresh(); renderNav('settings');
  });
}

// ------------------------------------------------------------ Add role
function addRoleModal() {
  modal(`<h2>Add role</h2>
    <p class="small muted">Paste the original employer posting URL when there is one. For recruiter outreach or a general application, leave the URL empty and paste the message as source text.</p>
    <div class="grid2">
      <label class="field">Company *<input id="nCompany"></label><label class="field">Role title *<input id="nTitle"></label>
      <label class="field span2">Employer job URL<input id="nUrl" placeholder="https://…"></label>
      <label class="field">Company website<input id="nWeb" placeholder="company.com (for logo)"></label>
      <label class="field">Location as stated<input id="nLoc"></label>
      <label class="field">Classification<select id="nCls">${Object.entries(CLS).filter(([k]) => k !== 'archive').map(([k, v]) => `<option value="${k}" ${k === 'verify' ? 'selected' : ''}>${v[0]}</option>`).join('')}</select></label>
      <label class="field">Application stage<select id="nApp">${APP_ORDER.map((k) => `<option value="${k}">${APP[k][0]}</option>`).join('')}</select></label>
      <label class="field">Origin<select id="nOrigin"><option value="">—</option><option value="self">I applied myself</option><option value="recruiter">A recruiter contacted me</option></select></label>
      <label class="field">Role family<select id="nFam">${FAMILIES.map((x) => `<option>${esc(x)}</option>`).join('')}</select></label>
      <label class="field span2">Source text (recruiter message, pasted job description)<textarea id="nText"></textarea></label>
      <label class="span2 small"><input type="checkbox" id="nSnap" checked> Capture an offline copy of the job URL now</label>
    </div>
    <div class="modal-actions"><button class="btn" data-close>Cancel</button><button class="btn primary" id="nSave">Add role</button></div>`, (m) => {
    $('#nSave', m).addEventListener('click', async () => {
      const body = { company: $('#nCompany').value.trim(), title: $('#nTitle').value.trim(), job_url: $('#nUrl').value.trim(), company_website: $('#nWeb').value.trim(),
        location_text: $('#nLoc').value.trim(), classification: $('#nCls').value, app_status: $('#nApp').value, app_origin: $('#nOrigin').value, role_family: $('#nFam').value, source_text: $('#nText').value.trim() };
      if (!body.company || !body.title) return toast('Company and role title are required');
      if (body.classification === 'verify') body.verify_question = 'Confirm location eligibility from CZ and that the posting is live.';
      if (body.app_origin === 'recruiter' && !body.channel) body.channel = 'Recruiter outreach';
      const snap = $('#nSnap', m).checked && !!body.job_url;
      $('#nSave').disabled = true; $('#nSave').textContent = 'Saving…';
      const o = await api('POST', 'opportunities', body);
      closeModal();
      await refresh(); route(); openRole(o.id, snap ? 'sources' : 'summary');
      if (snap) captureSnapshot(o.id);
    });
  });
}

// ------------------------------------------------------------ Role drawer
async function openRole(id, tab) {
  const o = await api('GET', 'opportunities/' + id).catch(() => null);
  if (!o) return toast('Role not found');
  S.drawer = { id, tab: tab || (S.drawer && S.drawer.id === id ? S.drawer.tab : 'summary'), o, dirty: false };
  if (!location.hash.includes('role=' + id)) history.replaceState(null, '', `#/${currentView()}?role=${id}`);
  renderDrawer();
}
function closeDrawer() {
  if (S.drawer && S.drawer.dirty && !confirm('Discard unsaved changes?')) return;
  S.drawer = null; $('#drawer').hidden = true; $('#drawer').innerHTML = '';
  history.replaceState(null, '', `#/${currentView()}`);
}
document.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.matches && e.target.matches('tr[tabindex], .app-card[tabindex]')) { e.preventDefault(); e.target.click(); return; } if (e.key === 'Escape') { if (!$('#modal').hidden) closeModal(); else if (S.drawer) closeDrawer(); } });

function fld(label, key, val, type = 'text', extra = '', cls = '') {
  if (type === 'textarea') return `<label class="field ${cls}">${label}<textarea data-k="${key}" ${extra}>${esc(val)}</textarea></label>`;
  return `<label class="field ${cls}">${label}<input type="${type}" data-k="${key}" value="${esc(val == null ? '' : val)}" ${extra}></label>`;
}
function sel(label, key, map, val, cls = '') {
  return `<label class="field ${cls}">${label}<select data-k="${key}">${Object.entries(map).map(([k, v]) => `<option value="${k}" ${k === (val || '') ? 'selected' : ''}>${esc(Array.isArray(v) ? v[0] : v)}</option>`).join('')}</select></label>`;
}

function renderDrawer() {
  const d = S.drawer, o = d.o;
  const dr = $('#drawer'); dr.hidden = false;
  const tabs = [['summary', 'Overview'], ['application', 'Application'], ['research', 'Research'], ['sources', `Source copies (${o.snapshots.length})`], ['history', `History (${o.activities.length})`]];
  dr.innerHTML = `<div class="drawer-panel" role="dialog" aria-label="Role detail">
    <div class="drawer-head">
      <div class="drawer-title">${logoHtml(o, true)}<div style="flex:1;min-width:0"><div class="t">${esc(o.title || '(untitled)')}</div>
        <div class="muted wrap">${esc(o.company)}${o.team ? ' · ' + esc(o.team) : ''}${o.job_url ? ` · <a href="${esc(safeUrl(o.job_url))}" target="_blank" rel="noopener noreferrer">Employer posting ${icon('ext')}</a>` : ' · <span>no public URL</span>'}</div>
        <div class="row" style="margin-top:8px">${badge(CLS, o.classification)} ${badge(APP, o.app_status)} ${badge(GEO, o.geo_eligibility)} ${badge(POSTING, o.posting_status)} ${o.priority_score != null ? `<span class="small">Priority ${scoreHtml(o.priority_score)}</span>` : ''} ${o.is_sample ? '<span class="badge plain c-orange">sample data</span>' : ''}</div>
      </div><button class="btn ghost" id="dClose" aria-label="Close">${icon('x')}</button></div>
      <div class="tabs">${tabs.map(([k, l]) => `<button data-tab="${k}" class="${d.tab === k ? 'active' : ''}">${l}</button>`).join('')}</div>
    </div>
    <div class="drawer-body" id="dBody"></div></div>`;
  dr.onclick = (e) => { if (e.target === dr) closeDrawer(); };
  $('#dClose').addEventListener('click', closeDrawer);
  $$('[data-tab]', dr).forEach((b) => b.addEventListener('click', () => { if (d.dirty && !confirm('Discard unsaved changes?')) return; d.dirty = false; d.tab = b.dataset.tab; renderDrawer(); }));
  const body = $('#dBody');
  ({ summary: tabSummary, application: tabApplication, research: tabResearch, sources: tabSources, history: tabHistory })[d.tab](body, o);
  $$('[data-k]', body).forEach((el) => el.addEventListener('input', () => { d.dirty = true; const x = $('#dirty'); if (x) x.hidden = false; }));
}
function saveBar(extra = '') {
  return `<div class="savebar"><button class="btn primary" id="dSave">Save changes</button><span class="dirty-dot" id="dirty" hidden>Unsaved changes</span><span class="spacer"></span>${extra}</div>`;
}
function bindSave(body, transform) {
  $('#dSave', body).addEventListener('click', async () => {
    const patch = {};
    $$('[data-k]', body).forEach((el) => {
      const k = el.dataset.k;
      if (k.startsWith('research.')) { patch.research = patch.research || { ...S.drawer.o.research }; patch.research[k.slice(9)] = el.type === 'checkbox' ? el.checked : el.value; }
      else patch[k] = el.type === 'checkbox' ? (el.checked ? 1 : 0) : el.value;
    });
    if (transform) transform(patch);
    try {
      const o = await api('PATCH', 'opportunities/' + S.drawer.id, patch);
      S.drawer.o = o; S.drawer.dirty = false; await refresh(); toast('Saved'); renderDrawer(); rerenderMain();
    } catch (e) { toast('Save failed: ' + e.message, 4000); }
  });
}
function rerenderMain() { const v = currentView(); renderNav(v); ({ overview: viewOverview, applications: viewApplications, verify: viewVerify, unsuitable: viewUnsuitable, archive: viewArchive })[v]?.(); }

function tabSummary(body, o) {
  const clsNote = { verify: `<div class="callout">Open question: ${esc(o.verify_question || 'none recorded')}</div>`, unsuitable: `<div class="callout red">Unsuitable: ${esc(o.unsuitable_reason || 'no reason recorded')}</div>`,
    archive: `<div class="callout gray">Archived ${fmtDate(o.archived_at)}: ${esc(o.archive_reason || 'no reason recorded')}</div>` }[o.classification] || '';
  const r = o.research || {};
  const nextAction = o.classification === 'verify' ? `Answer the open question, then move it to Catalogue or mark it Unsuitable.`
    : o.classification === 'unsuitable' || o.classification === 'archive' ? 'Nothing to do. Kept for history.'
    : o.app_status === 'not_started' ? (r.fit ? 'Decide: set stage to Interested or Applied, or archive it.' : 'Decide whether it is worth it. Ask Claude to “scan role #' + o.id + '” for research and a priority score.')
    : ['rejected', 'withdrawn'].includes(o.app_status) ? 'Archive it with the reason.'
    : 'Keep the next step and its date current. Log calls and interviews in Application.';
  const glance = `<div class="glance">
      <div class="callout teal"><b>Next:</b> ${esc(nextAction)}</div>
      <div class="qa">
        <label class="field">Stage<select id="qStage">${APP_ORDER.map((k) => `<option value="${k}" ${k === o.app_status ? 'selected' : ''}>${APP[k][0]}</option>`).join('')}</select></label>
        <label class="field" style="flex:2">Next step<input id="qNext" value="${esc(o.next_step)}" placeholder="e.g. Send CV via referral"></label>
        <label class="field">Date<input type="date" id="qDate" value="${esc(o.next_step_date)}"></label>
        <button class="btn primary" id="qSave">Save</button>
      </div>
      <dl class="facts">
        <dt>Where</dt><dd>${badge(GEO, o.geo_eligibility)} ${esc(MODES[o.work_mode] || '')}${o.location_text ? `<div class="small muted wrap">${esc(o.location_text)}</div>` : ''}</dd>
        <dt>Pay</dt><dd>${compText(o, false)}</dd>
        <dt>Priority</dt><dd>${scoreHtml(o.priority_score)} <span class="small muted">confidence ${esc(o.research_confidence || 'low')}${r.fit_provisional !== false && o.priority_score != null ? ', fit provisional' : ''}</span>${o.priority_explanation ? `<div class="small wrap" style="margin-top:4px">${esc(o.priority_explanation)}</div>` : ''}</dd>
        <dt>Posting</dt><dd>${badge(POSTING, o.posting_status)} <span class="small muted">added ${o.date_added ? fmtDate(o.date_added) : 'unknown'}${o.published_at ? ' · published ' + fmtDate(o.published_at) : ''}${o.last_verified ? ' · verified ' + fmtDate(o.last_verified) : ''}</span></dd>
        ${r.fit ? `<dt>Fit</dt><dd class="small pre">${esc(r.fit)}</dd>` : ''}
      </dl>
    </div>`;
  body.innerHTML = `${clsNote}${glance}
    <div class="row" style="margin:12px 0 4px">
      ${o.classification !== 'catalogue' && o.classification !== 'archive' ? '<button class="btn small" data-mv="catalogue">Move to Catalogue</button>' : ''}
      ${o.classification !== 'verify' && o.classification !== 'archive' ? '<button class="btn small" data-mv="verify">Move to To Verify…</button>' : ''}
      ${o.classification !== 'unsuitable' && o.classification !== 'archive' ? '<button class="btn small" data-mv="unsuitable">Mark Unsuitable…</button>' : ''}
      ${o.classification === 'archive' ? '<button class="btn small primary" id="dRestore">Restore from Archive</button>' : '<button class="btn small" id="dArchive">Archive…</button>'}
    </div>
    <details class="editall"><summary>Edit all details <span class="muted small">(optional: filled automatically from the feed or by Claude's research)</span></summary>
    <h3>Identity and source</h3><div class="grid2">
      ${fld('Company', 'company', o.company)}${fld('Role title', 'title', o.title)}
      ${fld('Product area / team', 'team', o.team)}<label class="field">Role family<select data-k="role_family">${FAMILIES.map((x) => `<option ${x === o.role_family ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label>
      ${fld('Employer job URL', 'job_url', o.job_url, 'url', '', 'span2')}
      ${fld('Other discovery / source URLs (one per line)', 'source_urls', (o.source_urls || []).join('\n'), 'textarea', 'style="min-height:56px"', 'span2')}
      ${fld('Requisition ID', 'req_id', o.req_id)}${fld('Company website', 'company_website', o.company_website)}
    </div>
    <h3>Location and eligibility <span class="legend">(kept separate from priority)</span></h3><div class="grid2">
      ${fld('Location as stated by employer', 'location_text', o.location_text, 'text', '', 'span2')}
      ${sel('Work arrangement', 'work_mode', MODES, o.work_mode)}${sel('Eligibility from CZ', 'geo_eligibility', GEO, o.geo_eligibility)}
      ${fld('Eligibility evidence (quote the posting)', 'geo_evidence', o.geo_evidence, 'textarea', '', 'span2')}
      ${fld('Open question (To Verify)', 'verify_question', o.verify_question, 'textarea', 'style="min-height:56px"', 'span2')}
      ${fld('Unsuitable reason', 'unsuitable_reason', o.unsuitable_reason, 'textarea', 'style="min-height:56px"', 'span2')}
    </div>
    <h3>Priority <span class="legend">(attractiveness, not hiring probability)</span></h3><div class="grid2">
      ${fld('Priority score 0–100', 'priority_score', o.priority_score, 'number', 'min="0" max="100"')}${sel('Research confidence', 'research_confidence', { low: 'Low', medium: 'Medium', high: 'High' }, o.research_confidence)}
      ${fld('Why this score (main reasons, what would change it)', 'priority_explanation', o.priority_explanation, 'textarea', '', 'span2')}
    </div>
    <h3>Compensation</h3><div class="grid3">
      ${fld('Min', 'comp_min', o.comp_min, 'number')}${fld('Max', 'comp_max', o.comp_max, 'number')}${fld('Currency', 'comp_currency', o.comp_currency, 'text', 'placeholder="CZK / EUR"')}
      ${sel('Period', 'comp_period', { month: 'Per month', year: 'Per year', day: 'Per day', hour: 'Per hour' }, o.comp_period)}
      ${sel('Basis', 'comp_basis', { unknown: 'Unknown', published: 'Published by employer', recruiter: 'Stated by recruiter', estimate: 'My estimate' }, o.comp_basis)}
      <div class="field"><span class="small muted">Monthly CZK equivalent</span><div>${o.comp_monthly_czk != null ? 'CZK ' + money(o.comp_monthly_czk) : '<span class="muted">Unknown</span>'}</div></div>
      ${fld('Compensation note (bonus, equity, contract vs employment)', 'comp_note', o.comp_note, 'textarea', 'style="min-height:56px"', 'span3')}
    </div>
    <h3>Dates and posting</h3><div class="grid3">
      ${fld('First added to tracker', 'date_added', o.date_added || '', 'date')}${fld('Employer published', 'published_at', o.published_at, 'date')}${fld('Last verified', 'last_verified', o.last_verified, 'date')}
      ${sel('Posting status', 'posting_status', POSTING, o.posting_status)}
      <label class="field">Sample data<select data-k="is_sample"><option value="0" ${!o.is_sample ? 'selected' : ''}>No, real</option><option value="1" ${o.is_sample ? 'selected' : ''}>Yes, sample</option></select></label>
    </div>
    ${saveBar(`<button class="btn small ghost danger" id="dDelete">Delete permanently</button>`)}</details>`;
  $('#qSave', body).addEventListener('click', async () => {
    const o2 = await api('PATCH', 'opportunities/' + o.id, { app_status: $('#qStage').value, next_step: $('#qNext').value.trim(), next_step_date: $('#qDate').value });
    S.drawer.o = o2; await refresh(); toast('Saved'); renderDrawer(); rerenderMain();
  });
  bindSave(body, (p) => { p.source_urls = valList(p.source_urls || ''); p.is_sample = +p.is_sample; if (p.date_added === '') p.date_added = null; });
  $$('[data-mv]', body).forEach((b) => b.addEventListener('click', () => moveClassification(o, b.dataset.mv)));
  const ar = $('#dArchive', body); if (ar) ar.addEventListener('click', () => archiveModal(o));
  const rs = $('#dRestore', body); if (rs) rs.addEventListener('click', () => restoreRole(o.id));
  $('#dDelete', body).addEventListener('click', async () => {
    if (!confirm(`Permanently delete “${o.title}” at ${o.company}, with its history and saved copies? Archive keeps everything; delete does not.`)) return;
    await api('DELETE', 'opportunities/' + o.id); S.drawer.dirty = false; closeDrawer(); await refresh(); route(); toast('Deleted');
  });
}
function moveClassification(o, to) {
  if (to === 'catalogue') return doMove(o.id, { classification: 'catalogue' });
  const isV = to === 'verify';
  modal(`<h2>${isV ? 'Move to To Verify' : 'Mark as Unsuitable'}</h2>
    <label class="field">${isV ? 'What exactly is unresolved?' : 'Concrete reason it conflicts with your criteria'}<textarea id="mvText">${esc(isV ? o.verify_question : o.unsuitable_reason)}</textarea></label>
    ${!isV ? '<p class="small muted">“Remote” alone is not proof a role is open to CZ, and not proof it is closed to CZ either. Quote the posting.</p>' : ''}
    <div class="modal-actions"><button class="btn" data-close>Cancel</button><button class="btn primary" id="mvOk">Save</button></div>`, (m) => {
    $('#mvOk', m).addEventListener('click', async () => {
      const t = $('#mvText').value.trim(); if (!t) return toast('Please record the ' + (isV ? 'question' : 'reason'));
      closeModal(); doMove(o.id, isV ? { classification: 'verify', verify_question: t } : { classification: 'unsuitable', unsuitable_reason: t, ...(o.geo_eligibility === 'unknown' && /locat|remote|countr|eligib|relocat|visa/i.test(t) ? { geo_eligibility: 'ineligible' } : {}) });
    });
  });
}
async function doMove(id, patch) { const o = await api('PATCH', 'opportunities/' + id, patch); S.drawer && (S.drawer.o = o); await refresh(); toast('Moved to ' + CLS[patch.classification][0]); renderDrawer(); rerenderMain(); }
function archiveModal(o) {
  const reasons = ['Posting removed by employer', 'Rejected', 'Withdrawn by me', 'Not pursuing: low priority', 'Role filled', 'Duplicate'];
  modal(`<h2>Archive role</h2><p class="small muted">Research, application history and source copies are kept. You can restore it later.</p>
    <div class="row" style="margin-bottom:8px">${reasons.map((r) => `<button class="btn small" data-r="${esc(r)}">${esc(r)}</button>`).join('')}</div>
    <label class="field">Reason (dated automatically: ${fmtDate(S.today)})<textarea id="arText"></textarea></label>
    <div class="modal-actions"><button class="btn" data-close>Cancel</button><button class="btn primary" id="arOk">Archive</button></div>`, (m) => {
    $$('[data-r]', m).forEach((b) => b.addEventListener('click', () => { $('#arText').value = b.dataset.r; }));
    $('#arOk', m).addEventListener('click', async () => {
      const reason = $('#arText').value.trim(); if (!reason) return toast('Please record a reason');
      closeModal(); const r = await api('POST', `opportunities/${o.id}/archive`, { reason });
      S.drawer.o = r; await refresh(); toast('Archived'); renderDrawer(); rerenderMain();
    });
  });
}

function tabApplication(body, o) {
  body.innerHTML = `<div class="grid2">
      ${sel('Application stage', 'app_status', APP, o.app_status)}${fld('Application date', 'app_date', o.app_date, 'date')}
      ${sel('Origin', 'app_origin', { '': '—', self: 'I applied myself', recruiter: 'A recruiter contacted me' }, o.app_origin)}${fld('Channel', 'channel', o.channel, 'text', 'placeholder="Company site, LinkedIn, referral…"')}
      ${fld('Recruiter / contact', 'contact', o.contact, 'textarea', 'style="min-height:56px"', 'span2')}
      ${fld('Next step', 'next_step', o.next_step)}${fld('Next-step date', 'next_step_date', o.next_step_date, 'date')}
      ${fld('Interview details (rounds, people, format, dates)', 'interview_details', o.interview_details, 'textarea', 'style="min-height:100px"', 'span2')}
      ${fld('Notes', 'notes', o.notes, 'textarea', 'style="min-height:100px"', 'span2')}
    </div>${saveBar()}
    <h3>Add dated activity</h3>
    <div class="row"><input type="date" id="actDate" value="${S.today}"><select id="actKind"><option value="note">Note</option><option value="call">Call</option><option value="email">Email</option><option value="interview">Interview</option><option value="task">Task</option></select><input id="actText" style="flex:1;min-width:200px" placeholder="What happened"><button class="btn" id="actAdd">Add</button></div>
    <ul class="timeline" style="margin-top:12px">${o.activities.slice(0, 8).map(actLi).join('')}</ul>`;
  bindSave(body);
  $('#actAdd', body).addEventListener('click', () => addActivity(o.id));
  $('#actText', body).addEventListener('keydown', (e) => { if (e.key === 'Enter') addActivity(o.id); });
}
function actLi(a) { return `<li><span class="d">${fmtDate(a.date)}</span><span class="wrap"><span class="badge plain c-gray">${esc(a.kind)}</span> ${esc(a.text)}</span><span>${['system', 'stage', 'classification', 'snapshot', 'import', 'source', 'next_step'].includes(a.kind) ? '' : `<button class="btn small ghost" data-delact="${a.id}" title="Delete note" aria-label="Delete note">${icon('x')}</button>`}</span></li>`; }
async function addActivity(id) {
  const text = $('#actText').value.trim(); if (!text) return;
  S.drawer.o = await api('POST', `opportunities/${id}/activities`, { text, date: $('#actDate').value, kind: $('#actKind').value });
  renderDrawer();
}

function tabResearch(body, o) {
  const r = o.research || {};
  body.innerHTML = `<div class="callout teal">Label every statement: <b>[Fact]</b> verified from a source, <b>[Employer claim]</b> what the posting or company says, <b>[Estimate]</b>, <b>[Interpretation]</b>. Never fill gaps with guesses. Research updates never overwrite application stage, dates, contacts or notes.</div>
    <label class="small" style="display:block;margin:12px 0"><input type="checkbox" data-k="research.fit_provisional" ${r.fit_provisional !== false ? 'checked' : ''}> Fit assessment is provisional (not yet checked against a full CV for this role)</label>
    ${RESEARCH.map(([k, l, hint]) => `<div class="research-sec"><label class="field">${esc(l)}<textarea data-k="research.${k}" placeholder="${esc(hint)}" style="min-height:${k === 'evidence_links' ? 64 : 96}px">${esc(r[k] || '')}</textarea></label></div>`).join('')}
    ${r.researched_at ? `<p class="tiny muted">Last research update: ${fmtDT(r.researched_at)}</p>` : ''}
    ${saveBar()}`;
  bindSave(body, (p) => { if (p.research) p.research.researched_at = new Date().toISOString(); });
  $$('textarea', body).forEach(autoGrow);
}
function autoGrow(t) { const f = () => { t.style.height = 'auto'; t.style.height = Math.min(600, t.scrollHeight + 2) + 'px'; }; t.addEventListener('input', f); setTimeout(f, 0); }

function tabSources(body, o) {
  const imp = o.import_rows || [];
  body.innerHTML = `<div class="row"><button class="btn primary" id="snapNow" ${o.job_url ? '' : 'disabled'}>${o.job_url ? 'Capture fresh copy of employer posting' : 'No job URL to capture'}</button><span class="small muted">Earlier copies are kept.</span></div>
    <div style="margin-top:12px">${o.snapshots.map((s) => `<div class="snap">
      <div class="row"><span class="badge c-${{ ok: 'green', supplied: 'blue', partial: 'amber', failed: 'red' }[s.status] || 'gray'}">${esc({ ok: 'Saved', supplied: 'Supplied text', partial: 'Partial', failed: 'Capture failed' }[s.status] || s.status)}</span>
        <span class="small">${fmtDT(s.captured_at)}</span><span class="small muted">${esc(s.method)}</span><span class="spacer"></span>
        ${s.chars ? `<button class="btn small" data-view="${s.id}">Read saved copy (${Math.round(s.chars / 100) / 10}k chars)</button>` : ''}${s.raw_file ? ` <a class="btn small ghost" href="/raw/${encodeURI(s.raw_file)}" target="_blank">Original source</a>` : ''}</div>
      ${s.url ? `<div class="tiny wrap" style="margin-top:4px"><a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.url)}</a></div>` : ''}
      ${s.reason ? `<div class="tiny ${s.status === 'failed' ? 'overdue' : 'muted'}" style="margin-top:4px">${esc(s.reason)}</div>` : ''}
    </div>`).join('') || '<div class="panel pad muted">No saved copy yet.</div>'}</div>
    <h3>Add source text</h3><p class="small muted">For recruiter messages, emails or a posting that blocks automatic capture: paste the full text.</p>
    <textarea id="srcText" placeholder="Paste text…"></textarea><div class="row" style="margin-top:8px"><input id="srcUrl" placeholder="Where it came from (optional URL)" style="flex:1"><button class="btn" id="srcAdd">Save as source</button></div>
    ${o.leads && o.leads.length ? `<h3>Feed listings</h3><ul class="small">${o.leads.map((l) => `<li class="wrap"><a href="${esc(safeUrl(l.url))}" target="_blank" rel="noopener noreferrer">${esc(l.title)}</a> · first seen ${fmtDate(l.first_seen)} · ${l.still_listed ? 'still listed' : '<span class="overdue">no longer listed on employer board</span>'}</li>`).join('')}</ul>` : ''}
    ${imp.length ? `<h3>Historical source (imported)</h3>${imp.map((r) => { const row = JSON.parse(r.row_json || '{}'); return `<div class="snap"><div class="small muted">From ${esc(r.filename)} · imported ${fmtDT(r.imported_at)}</div><dl class="kv" style="margin-top:8px">${Object.entries(row).map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v) || '<span class="muted">—</span>'}</dd>`).join('')}</dl></div>`; }).join('')}` : ''}`;
  const sn = $('#snapNow', body); if (sn && o.job_url) sn.addEventListener('click', () => captureSnapshot(o.id));
  $$('[data-view]', body).forEach((b) => b.addEventListener('click', () => viewSnapshot(+b.dataset.view)));
  $('#srcAdd', body).addEventListener('click', async () => {
    const text = $('#srcText').value.trim(); if (!text) return;
    S.drawer.o = await api('POST', `opportunities/${o.id}/source-text`, { text, url: $('#srcUrl').value.trim() }); renderDrawer(); toast('Source text saved');
  });
}
async function captureSnapshot(id) {
  const b = $('#snapNow'); if (b) { b.disabled = true; b.textContent = 'Capturing…'; }
  try {
    const r = await api('POST', `opportunities/${id}/snapshot`, {});
    if (S.drawer && S.drawer.id === id) { S.drawer.o = r.opportunity; S.drawer.tab = 'sources'; renderDrawer(); }
    toast(r.result.status === 'ok' ? 'Offline copy saved' : 'Capture ' + r.result.status + ': ' + r.result.reason, 5000);
    await refresh(); rerenderMain();
  } catch (e) { toast('Capture error: ' + e.message, 5000); if (b) { b.disabled = false; b.textContent = 'Retry capture'; } }
}
async function viewSnapshot(sid) {
  const s = await api('GET', 'snapshots/' + sid);
  modal(`<h2 class="wrap">${esc(s.title || 'Saved copy')}</h2><p class="small muted wrap">Captured ${fmtDT(s.captured_at)} · ${esc(s.method)}${s.url ? ` · <a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.url)}</a>` : ''}</p>
    ${s.reason ? `<div class="callout">${esc(s.reason)}</div>` : ''}
    <div class="snap-text" style="margin-top:12px">${esc(s.text)}</div><div class="modal-actions"><button class="btn" data-close>Close</button></div>`, null, true);
}
function tabHistory(body, o) {
  body.innerHTML = `<p class="small muted">Stage changes, moves, snapshots and notes, newest first. First added: ${dateCell(o.date_added)} · created in database ${fmtDT(o.created_at)}.</p>
    <ul class="timeline">${o.activities.map(actLi).join('') || '<li class="muted">No history.</li>'}</ul>`;
  $$('[data-delact]', body).forEach((b) => b.addEventListener('click', async () => { if (!confirm('Delete this note?')) return; await api('DELETE', 'activities/' + b.dataset.delact); openRole(o.id, 'history'); }));
}
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-delact]');
  if (b && S.drawer && S.drawer.tab === 'application') { e.stopPropagation(); if (!confirm('Delete this note?')) return; api('DELETE', 'activities/' + b.dataset.delact).then(() => openRole(S.drawer.id, 'application')); }
}, true);

// ------------------------------------------------------------ modal
function modal(html, bind, wide = false) {
  const m = $('#modal');
  m.innerHTML = `<div class="modal-box ${wide ? 'wide' : ''}">${html}</div>`; m.hidden = false;
  m.onclick = (e) => { if (e.target === m || e.target.closest('[data-close]')) closeModal(); };
  if (bind) bind(m);
  const f = m.querySelector('input, textarea, select'); if (f) f.focus();
}
function closeModal() { $('#modal').hidden = true; $('#modal').innerHTML = ''; }

// ------------------------------------------------------------ theme
function themeLabel() { const t = document.documentElement.dataset.theme; $('#themeBtn').innerHTML = t === 'dark' ? icon('moon') + ' Dark' : t === 'light' ? icon('sun') + ' Light' : icon('system') + ' System'; }
$('#themeBtn').addEventListener('click', () => {
  const cur = document.documentElement.dataset.theme || '';
  const next = cur === '' ? 'dark' : cur === 'dark' ? 'light' : '';
  if (next) document.documentElement.dataset.theme = next; else delete document.documentElement.dataset.theme;
  try { next ? localStorage.setItem('theme', next) : localStorage.removeItem('theme'); } catch (e) {}
  themeLabel();
});

// ------------------------------------------------------------ boot
(async function boot() {
  themeLabel();
  try { await refresh(); } catch (e) { $('#main').innerHTML = `<div class="callout red">Cannot reach the local server: ${esc(e.message)}</div>`; return; }
  route();
})();
