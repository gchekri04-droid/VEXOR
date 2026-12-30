// The conversation, the box you type in and the tool list. VEXOR (Python) does the work; this only shows it.
'use strict';
{
const $ = s => document.querySelector(s), key = new URLSearchParams(location.search).get('k');
const log = $('#log'), box = $('#box'), dialog = $('#tools'), find = $('#find');
const LOOK = {strong: 'b', inline: 'code', code: 'pre'}, S = {};
let tools = [], live = null, waitTimer = 0, asked = [], choose = null, found = [], at = 0, named = false;

const send = (what, text = '') => fetch('/do', {method: 'POST', headers: {'X-Vexor': key}, body: JSON.stringify({do: what, text})}).catch(() => {});
const make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };

// ---------- the conversation ----------
const atEnd = () => log.scrollHeight - log.scrollTop - log.clientHeight < 60;
const toEnd = () => { log.scrollTop = log.scrollHeight; };
function fill(el, bits) {
  el.replaceChildren(...bits.map(([text, look], i) => {
    if (bits[i + 1]?.[1] === 'code') text = text.replace(/\n+$/, '');
    if (look === 'code') return make('pre', '', text.replace(/\n$/, ''));
    return LOOK[look] ? make(LOOK[look], '', text) : document.createTextNode(text);
  }));
}
function copyButton(el, text) {
  const b = make('button', 'copy', 'Copy');
  b.onclick = async () => { try { await navigator.clipboard.writeText(text); b.textContent = 'Copied'; } catch { b.textContent = 'Could not copy'; } setTimeout(() => { b.textContent = 'Copy'; }, 1500); };
  el.append(b);
}
function draw(m, el = make('article')) {
  el.className = 'msg ' + (m.who === 'you' ? 'you' : m.who === 'bot' ? 'bot' : 'aside') + (m.tag === 'err' || m.tag === 'alarm' ? ' ' + m.tag : '');
  fill(el, m.bits);
  if (m.who === 'you') el.append(make('time', '', m.time));
  if (m.foot) el.append(make('span', 'foot', m.foot));
  if (m.who === 'bot' && !m.tag) copyButton(el, m.bits.map(b => b[0]).join('').trim());
  return el;
}
function add(m) {
  const follow = atEnd() || m.who === 'you';
  if (m.who === 'you') asked.push(m.bits.map(b => b[0]).join(''));
  log.append(draw(m)); start(); if (follow) toEnd();
}
function begin() {
  live = make('article', 'msg bot live'); log.append(live); start(); toEnd();
  const from = Date.now(), tick = () => { if (live && !live.dataset.words) live.replaceChildren(make('span', 'wait', `Thinking${Date.now() - from > 1500 ? ', ' + Math.round((Date.now() - from) / 1000) + ' s' : ''}`)); };
  tick(); clearInterval(waitTimer); waitTimer = setInterval(tick, 500);
}
function words(bits) {
  if (!live) begin();
  const follow = atEnd(); live.dataset.words = 1; fill(live, bits); orbit.word(); if (follow) toEnd();
}
function end(m) {
  clearInterval(waitTimer); const follow = atEnd();
  if (live) { delete live.dataset.words; draw(m, live); live = null; } else log.append(draw(m));
  if (follow) toEnd();
}
function start() { $('#start').hidden = log.childElementCount > 0; }

// ---------- the numbers ----------
function fact(id, value, detail = '', level = '') {
  const f = $(id); f.querySelector('b').textContent = value; f.querySelector('small').textContent = detail; f.classList.toggle('amber', level === 'warn'); f.classList.toggle('red', level === 'fault');
}
const many = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
function state(s) {
  Object.assign(S, s);
  document.title = $('#name').textContent = S.name;
  $('#hello').textContent = S.hello; $('#brief').textContent = S.brief;
  $('#who').hidden = named || !S.ask_name;
  fact('#f-brain', ...S.brain); $('#mini').textContent = S.brain[0] === 'Ready' ? '' : S.brain[0];
  fact('#f-first', S.first ? S.first[0] : 'No answers yet', S.speed ? `then ${S.speed}` : '', S.first && S.first[1] ? 'warn' : '');
  fact('#f-next', S.next ? S.next[0] : 'None', S.next ? `${S.next[1]}, ${S.next[2]}` : '');
  fact('#f-know', many(S.notes, 'note'), many(S.files, 'file'));
  $('#status').textContent = S.status;
  $('#m-chat').setAttribute('aria-pressed', !S.docs); $('#m-docs').setAttribute('aria-pressed', S.docs);
  $('#aloud').textContent = S.speak ? 'Reads aloud: on' : 'Reads aloud: off';
  $('#talk').textContent = S.listening ? 'Listening' : 'Talk'; $('#talk').classList.toggle('on', S.listening);
  const stop = S.busy && !S.listening; $('#go').textContent = stop ? 'Stop' : 'Ask'; $('#go').classList.toggle('stop', stop);
  box.placeholder = S.docs ? 'Ask about your documents' : 'Ask anything, or type / for all tools';
  orbit.set({think: stop ? 1 : 0, moons: S.moons, still: S.still, docs: S.docs, fault: S.brain[2] === 'fault', listen: S.listening});
}

// ---------- the box you type in ----------
function grow() { box.style.height = 'auto'; box.style.height = Math.min(box.scrollHeight, 166) + 'px'; }
function put(text) { box.value = text; grow(); box.focus(); box.setSelectionRange(text.length, text.length); }
function submit(e) {
  e?.preventDefault();
  if (S.busy) { send('stop'); return; }
  if (box.value.trim()) { send('ask', box.value); put(''); }
}
$('#ask').onsubmit = submit;
box.oninput = grow;
box.onkeydown = e => {
  if (e.isComposing) return;
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); if (!S.busy) submit(); }
  else if (e.key === '/' && !box.value) { e.preventDefault(); openTools(); }
  else if (e.key === 'ArrowUp' && !box.value && asked.length) { e.preventDefault(); put(asked.at(-1)); }
};
$('#who').onsubmit = e => { e.preventDefault(); named = true; $('#who').hidden = true; send('name', $('#myname').value); box.focus(); };
$('#talk').onclick = () => send('tool', 'Talk');
$('#all').onclick = () => openTools();
document.addEventListener('click', e => {
  const b = e.target.closest('[data-tool],[data-ask],[data-put]'); if (!b) return;
  if (b.dataset.tool) send('tool', b.dataset.tool); else if (b.dataset.ask) send('ask', b.dataset.ask); else put(b.dataset.put);
  if (!b.dataset.put) box.focus();
});
addEventListener('keydown', e => {
  if (e.ctrlKey && e.key.toLowerCase() === 'k') { e.preventDefault(); dialog.open ? dialog.close() : openTools(); }
  else if (e.ctrlKey && e.code === 'Space') { e.preventDefault(); send('tool', 'Talk'); }
  else if (e.key === 'Escape' && !dialog.open) send('stop');
  else if (!dialog.open && document.activeElement === document.body && e.key.length === 1 && !e.ctrlKey && !e.altKey && !e.metaKey) box.focus();
});

// ---------- the tool list ----------
function openTools(question = null) {
  choose = question; $('#tools-title').textContent = question ? question.title : ''; find.value = ''; find.placeholder = question ? 'Type or paste here' : 'What do you need?';
  if (!dialog.open) dialog.showModal();
  search(); find.focus();
}
function search() {
  const q = find.value.trim(), w = q.toLowerCase().split(/\s+/), all = choose ? choose.options : tools;
  found = all.filter(t => w.every(x => `${t[0]} ${t[1]}`.toLowerCase().includes(x)));
  if (!choose) found.sort((a, b) => b[0].toLowerCase().startsWith(q.toLowerCase()) - a[0].toLowerCase().startsWith(q.toLowerCase()));
  if (q && !found.length) found = [[choose ? q : `Ask VEXOR: ${q}`, choose ? 'use this' : '', q]];
  at = 0; list();
}
function list() {
  $('#found').replaceChildren(...found.map((t, i) => {
    const li = make('li', '', t[0]); li.setAttribute('role', 'option'); li.setAttribute('aria-selected', i === at); li.id = 'found-' + i;
    if (t[1]) li.append(make('small', '', t[1]));
    li.onclick = () => run(i); return li;
  }));
  find.setAttribute('aria-activedescendant', found.length ? 'found-' + at : '');
  $('#found-' + at)?.scrollIntoView({block: 'nearest'});
}
function run(i) {
  const t = found[i]; if (!t) return;
  const answer = choose; choose = null; dialog.close(); box.focus();
  if (answer) send('chose', t[0]); else if (t[2]) send('ask', t[2]); else send('tool', t[0]);
}
find.oninput = search;
find.onkeydown = e => {
  if (e.key === 'Enter') { e.preventDefault(); run(at); }
  else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : -1) + found.length) % (found.length || 1); list(); }
};
dialog.onclick = e => { if (e.target === dialog) dialog.close(); };

// ---------- news from VEXOR ----------
let lost = 0;
const line = new EventSource('/events?k=' + encodeURIComponent(key));
line.onopen = () => { clearTimeout(lost); lost = 0; $('#gone').hidden = true; };
line.onerror = () => { lost ||= setTimeout(() => { $('#gone').hidden = false; }, 4000); };
line.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.t === 'all') {
    clearInterval(waitTimer); live = null; asked = []; log.replaceChildren(); tools = m.tools; state(m.state); m.messages.forEach(add);
    if (m.answering) { begin(); if (m.live.length) words(m.live); }
    if (m.messages.at(-1)?.tag === 'alarm') orbit.ring();
    start(); toEnd(); ($('#who').hidden ? box : $('#myname')).focus();
  } else if (m.t === 'state') state(m.state);
  else if (m.t === 'add') add(m.message);
  else if (m.t === 'begin') begin();
  else if (m.t === 'live') words(m.bits);
  else if (m.t === 'end') end(m.message);
  else if (m.t === 'clear') { log.replaceChildren(); asked = []; start(); }
  else if (m.t === 'put') put(m.text);
  else if (m.t === 'choose') openTools(m);
  else if (m.t === 'ring') orbit.ring();
};
}
