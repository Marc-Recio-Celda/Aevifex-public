/* the switches and the lightbox; it stores nothing and runs beside save.js */
(() => {
  'use strict';
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const luz = $('#luz'), img = $('#luz-img'), cap = $('#luz-cap'), num = $('#luz-n'), prev = $('#luz-prev'), next = $('#luz-next');
  let group = [], at = 0, back = null;

  function pick(box, i) {
    $$('.seg', box).forEach((b, j) => b.setAttribute('aria-pressed', String(j === i)));
    $$('figure', box).forEach((f, j) => { f.hidden = j !== i; });
  }
  function words(btn) {
    const f = btn.closest('figure'); if (!f) return '';
    const ct = $('.ct', f), name = f.dataset.name || '';
    return (name ? name + ' · ' : '') + (ct ? ct.textContent.trim() : '');
  }
  function show(i) {
    at = (i + group.length) % group.length;
    const btn = group[at];
    img.src = btn.dataset.src; img.alt = words(btn); cap.textContent = words(btn);
    const many = group.length > 1;
    prev.hidden = next.hidden = !many; num.textContent = many ? (at + 1) + ' / ' + group.length : '';
    const box = btn.closest('.switch'); if (box) pick(box, group.indexOf(btn)); // he sees on the page the option he last looked at
  }
  function open(btn) {
    const block = btn.closest('.vis');
    group = block ? $$('.pic', block) : [btn];
    back = btn; show(group.indexOf(btn));
    luz.hidden = false; luz.scrollTop = 0; $('#luz-x').focus();
  }
  function focusBack() {
    if (!back) return;
    const box = back.closest('.switch');
    const target = box ? $('figure:not([hidden]) .pic', box) : back;
    if (target) target.focus();
    back = null;
  }

  document.addEventListener('click', (ev) => {
    if (luz.hidden && back && ev.target.closest('#luz')) { focusBack(); return; } // the borrowed script has just closed it
    const t = ev.target.closest('button'); if (!t) return;
    if (t.classList.contains('seg')) { const box = t.closest('.switch'); pick(box, $$('.seg', box).indexOf(t)); return; }
    if (t.classList.contains('pic')) open(t);
  });
  [prev, next].forEach((b, k) => b.addEventListener('click', (ev) => { ev.stopPropagation(); show(at + (k ? 1 : -1)); }));
  document.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') { if (luz.hidden) focusBack(); return; }
    if (luz.hidden || group.length < 2) return;
    if (ev.key === 'ArrowRight' || ev.key === 'ArrowLeft') { ev.preventDefault(); show(at + (ev.key === 'ArrowRight' ? 1 : -1)); }
  });
})();
