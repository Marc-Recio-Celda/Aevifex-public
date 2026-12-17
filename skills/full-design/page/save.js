(() => {
  'use strict';
  const DOCS = @@DOCS@@;       // every document of opiniones/ this page reads and writes
  const CUENTAN = @@CUENTAN@@; // the parts the count runs over
  const LS = @@DRAFTS@@;
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const str = (v) => (typeof v === 'string' ? v : '');
  const strMap = (v) => { const out = {}; if (v && typeof v === 'object' && !Array.isArray(v)) Object.keys(v).forEach((k) => { out[k] = str(v[k]); }); return out; };
  const blank = () => ({ texto: '', marcas: {}, respuestas: {} });
  const clone = (o) => ({ texto: o.texto, marcas: Object.assign({}, o.marcas), respuestas: Object.assign({}, o.respuestas) });
  const key = (o) => JSON.stringify([o.texto, Object.entries(o.marcas).sort(), Object.entries(o.respuestas).sort()]);

  let db = null, confirmed = false, dead = false, loadTimer = 0, lastFocus = null;
  const local = {}, remote = {}, exists = {}, dirty = {}, touched = {}, busy = {}, again = {}, timers = {}, retried = {};
  DOCS.forEach((id) => { local[id] = blank(); touched[id] = {}; });

  const sec = (id) => document.getElementById(id);
  const docOf = (el) => { const s = el.closest('[data-doc]'); return s ? s.dataset.doc : ''; };
  const has = (o) => !!(o && (o.texto.trim() || Object.values(o.marcas).some(Boolean) || Object.values(o.respuestas).some((v) => v.trim())));
  const hhmm = (d) => d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  const cuando = (iso) => { const d = new Date(iso); return isNaN(d) ? '' : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }) + ', ' + hhmm(d); };

  function grow(ta) { if (!ta.scrollHeight) return; ta.style.height = 'auto'; ta.style.height = (ta.scrollHeight + 2) + 'px'; }
  function banner(text) { const b = $('#estado'); b.hidden = !text; b.textContent = text || ''; }
  function status(id, text, kind) { const e = $('.st', sec(id)); if (!e) return; e.textContent = text || ''; e.className = 'st' + (kind ? ' ' + kind : ''); }

  function tick(id) {
    const done = has(local[id]);
    $$('.toc a[href="#' + id + '"], .mapa a[href="#' + id + '"]').forEach((a) => a.classList.toggle('hecho', done));
    const s = sec(id); if (s) s.classList.toggle('opinada', !!(remote[id] && remote[id].texto.trim()));
    const n = CUENTAN.filter((d) => has(local[d])).length;
    $$('.n-hechos').forEach((e) => { e.textContent = String(n); });
  }
  function paint(id) {
    const s = sec(id); if (!s) return; const l = local[id];
    $$('.mark', s).forEach((b) => b.setAttribute('aria-pressed', String(l.marcas[b.dataset.prop] === b.dataset.val)));
    $$('textarea', s).forEach((ta) => {
      if (ta === document.activeElement) return; // never rewrite the field he is in
      const v = ta.dataset.campo === 'texto' ? l.texto : str(l.respuestas[ta.dataset.q]);
      if (ta.value !== v) ta.value = v;
      grow(ta);
    });
    tick(id);
  }

  // A draft is a convenience of this browser alone: only the fields he touched and that did not reach the store.
  function draftSet(id) {
    const t = touched[id], d = { respuestas: {} };
    if (t.texto) d.texto = local[id].texto;
    Object.keys(local[id].respuestas).forEach((k) => { if (t['q:' + k]) d.respuestas[k] = local[id].respuestas[k]; });
    try { localStorage.setItem(LS + 'borrador:' + id, JSON.stringify(d)); } catch (e) { /* no storage here */ }
  }
  function draftDrop(id) { try { localStorage.removeItem(LS + 'borrador:' + id); } catch (e) { /* no storage here */ } }
  function draftGet(id) {
    try { const v = JSON.parse(localStorage.getItem(LS + 'borrador:' + id) || 'null'); return v && typeof v === 'object' ? v : null; } catch (e) { return null; }
  }
  function restoreDrafts() {
    DOCS.forEach((id) => {
      const d = draftGet(id); if (!d) return;
      const r = remote[id] || blank(); let differs = false;
      if (typeof d.texto === 'string' && d.texto !== r.texto) { local[id].texto = d.texto; touched[id].texto = true; differs = true; }
      const qs = strMap(d.respuestas);
      Object.keys(qs).forEach((k) => { if (qs[k] !== str(r.respuestas[k])) { local[id].respuestas[k] = qs[k]; touched[id]['q:' + k] = true; differs = true; } });
      if (!differs) { draftDrop(id); return; }
      dirty[id] = true; paint(id);
      status(id, 'Recovered unsaved local draft from this browser.', 'warn');
      const b = $('.descartar', sec(id)); if (b) b.hidden = false;
    });
  }

  function touch(id, field, ms) {
    dirty[id] = true; touched[id][field] = true;
    status(id, 'Unsaved');
    clearTimeout(timers[id]); timers[id] = setTimeout(() => save(id), ms);
  }
  async function save(id) {
    clearTimeout(timers[id]);
    if (!dirty[id]) return;
    if (!db || dead) { status(id, 'Read-only view: notes stay in this browser.', 'err'); return; }
    if (!confirmed) { status(id, 'Waiting to load existing saved decisions…', 'warn'); timers[id] = setTimeout(() => save(id), 2000); return; }
    if (busy[id]) { again[id] = true; return; }
    busy[id] = true; status(id, 'Saving…');
    const sent = clone(local[id]), was = key(sent);
    const body = { texto: sent.texto, marcas: sent.marcas, respuestas: sent.respuestas, at: new Date().toISOString() };
    try {
      const ref = db.doc('opiniones/' + id);
      if (exists[id]) await ref.update(body); else await ref.set(body);
      exists[id] = true; retried[id] = false;
      remote[id] = Object.assign(clone(sent), { at: body.at });
      if (key(local[id]) === was) {
        dirty[id] = false; touched[id] = {}; draftDrop(id);
        const b = $('.descartar', sec(id)); if (b) b.hidden = true;
        status(id, 'Saved · ' + hhmm(new Date()), 'ok');
      } else { again[id] = true; }
      tick(id);
    } catch (e) {
      const code = str(e && e.code) || 'error';
      if (code === 'unavailable' && !retried[id]) { retried[id] = true; again[id] = true; status(id, 'Saving…'); }
      else {
        if (['revoked', 'not_granted', 'capability_disabled', 'capability_removed'].includes(code)) dead = true;
        status(id, 'Could not save (' + code + '). Your draft is still here; click Save to retry.', 'err');
      }
    } finally {
      busy[id] = false;
      if (again[id]) { again[id] = false; timers[id] = setTimeout(() => save(id), 700 + Math.random() * 600); }
    }
  }

  // What the store holds wins on every field he has not touched since the last save.
  function adopt(id) {
    const r = remote[id], l = local[id], t = touched[id];
    if (!t.texto) l.texto = r.texto;
    Object.keys(r.marcas).forEach((k) => { if (!t['m:' + k]) l.marcas[k] = r.marcas[k]; });
    Object.keys(r.respuestas).forEach((k) => { if (!t['q:' + k]) l.respuestas[k] = r.respuestas[k]; });
  }
  function onSnap(snap) {
    const cached = !!(snap && snap.metadata && snap.metadata.fromCache === true);
    const seen = {};
    ((snap && snap.docs) || []).forEach((d) => {
      const id = d.id; if (!local[id] || d.exists === false) return;
      const x = d.data() || {};
      seen[id] = true;
      if (busy[id]) return; // this page's own write is on its way
      remote[id] = { texto: str(x.texto), marcas: strMap(x.marcas), respuestas: strMap(x.respuestas), at: str(x.at) };
      if (dirty[id]) adopt(id); else local[id] = clone(remote[id]);
      paint(id);
      if (!dirty[id]) status(id, remote[id].at && has(remote[id]) ? 'Saved on ' + cuando(remote[id].at) : '', 'ok');
    });
    if (cached) return;
    DOCS.forEach((id) => { if (!busy[id]) exists[id] = !!seen[id]; });
    if (!confirmed) {
      confirmed = true; clearTimeout(loadTimer); banner('');
      $$('textarea, .mark, .guardar').forEach((e) => { e.disabled = false; });
      restoreDrafts();
    }
  }

  function openLuz(btn) {
    const fig = btn.closest('figure'), cap = fig ? $('figcaption', fig) : null;
    lastFocus = btn;
    $('#luz-img').src = btn.dataset.src; $('#luz-img').alt = cap ? cap.textContent : '';
    $('#luz-cap').textContent = cap ? cap.textContent : '';
    $('#luz').hidden = false; $('#luz').scrollTop = 0; $('#luz-x').focus();
  }
  function closeLuz() {
    if ($('#luz').hidden) return;
    $('#luz').hidden = true; $('#luz-img').removeAttribute('src');
    if (lastFocus) lastFocus.focus();
  }

  document.addEventListener('click', (ev) => {
    if (!$('#luz').hidden && ev.target.closest('#luz')) { closeLuz(); return; }
    const t = ev.target.closest('button'); if (!t) return;
    if (t.classList.contains('shot')) { openLuz(t); return; }
    if (t.classList.contains('revelar')) { t.closest('.seccion').classList.add('revelada'); return; }
    const id = docOf(t); if (!id) return;
    if (t.classList.contains('mark')) {
      const p = t.dataset.prop, v = t.dataset.val, l = local[id];
      l.marcas[p] = l.marcas[p] === v ? '' : v;
      paint(id); touch(id, 'm:' + p, 350);
    } else if (t.classList.contains('guardar')) {
      if (dirty[id]) save(id); else status(id, has(local[id]) ? 'Already saved.' : 'Nothing entered here yet.');
    } else if (t.classList.contains('descartar')) {
      clearTimeout(timers[id]); dirty[id] = false; touched[id] = {}; draftDrop(id);
      local[id] = clone(remote[id] || blank()); t.hidden = true;
      $$('textarea', sec(id)).forEach((ta) => { if (ta === document.activeElement) ta.blur(); });
      paint(id); status(id, 'Draft discarded.');
    }
  });
  document.addEventListener('input', (ev) => {
    const ta = ev.target; if (!(ta instanceof HTMLTextAreaElement)) return;
    const id = docOf(ta); if (!id) return;
    if (ta.dataset.campo === 'texto') { local[id].texto = ta.value; touch(id, 'texto', 1600); }
    else { local[id].respuestas[ta.dataset.q] = ta.value; touch(id, 'q:' + ta.dataset.q, 1600); }
    grow(ta); draftSet(id); tick(id);
  });
  document.addEventListener('focusout', (ev) => {
    const ta = ev.target; if (!(ta instanceof HTMLTextAreaElement)) return;
    const id = docOf(ta); if (id && dirty[id]) { clearTimeout(timers[id]); timers[id] = setTimeout(() => save(id), 250); }
  });
  document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') closeLuz(); });

  const sw = $('#yo-primero');
  try { if (localStorage.getItem(LS + 'yo-primero') === '1') { sw.checked = true; document.body.classList.add('yo-primero'); } } catch (e) { /* no storage here */ }
  sw.addEventListener('change', () => {
    document.body.classList.toggle('yo-primero', sw.checked);
    try { localStorage.setItem(LS + 'yo-primero', sw.checked ? '1' : '0'); } catch (e) { /* no storage here */ }
  });

  DOCS.forEach(paint);
  if (!window.claude || typeof window.claude.use !== 'function') {
    banner('Previewing offline outside claude.ai: read-only mode (no remote persistence).');
    return;
  }
  banner('Loading previously saved decisions…');
  window.claude.use('db').then((ns) => {
    db = ns;
    if (!db) { banner('Cannot persist decisions here; open inside an authenticated artifact host.'); return; }
    loadTimer = setTimeout(() => {
      if (!confirmed) banner('Still loading saved decisions; wait for this notice to clear before editing.');
    }, 10000);
    db.collection('opiniones').onSnapshot(onSnap, (e) => {
      clearTimeout(loadTimer); dead = true;
      banner('Could not load saved decisions (' + (str(e && e.code) || 'error') + '). Reopen the page later.');
    });
  }, () => { banner('This view cannot persist decisions.'); });
})();
