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
// Every question and its answer is a "turn". The newest one fills the screen; scroll up for the others.
let turn = $('#start'), answered = true;
const toTurn = () => { log.scrollTop += turn.getBoundingClientRect().top - log.getBoundingClientRect().top; };
const text = bits => bits.map(b => b[0]).join('');
function newTurn(question = '', time = '') {
  turn = make('section', 'turn'); answered = false;
  if (question) { const q = make('p', 'q', question); q.title = time; turn.append(q); }
  log.append(turn); toTurn();
}
/** The first sentence of an answer is shown large. Returns [that sentence, the rest]. */
function split(bits) {
  const all = text(bits);
  if (!all.trim() || bits[0][1] === 'code' || /^\s*(•|\d+\.\s)/.test(all)) return ['', bits];
  const end = /(?<!\b(?:e\.g|i\.e|etc|vs|approx|Dr|Mr|Mrs|Ms|No|St))[.!?]["”’)]*(?=\s|$)|\n/.exec(all), size = end ? end.index + end[0].length : all.length;
  if (size > 160) return ['', bits];
  let left = size; const rest = [];
  for (const [t, look] of bits) { if (left >= t.length) left -= t.length; else { rest.push([t.slice(left), look]); left = 0; } }
  while (rest.length && !(rest[0][0] = rest[0][0].replace(/^\s+/, ''))) rest.shift();
  return [all.slice(0, size).trim().replace(/\s+/g, ' '), rest];
}
function fill(el, bits) {
  el.replaceChildren(...bits.map(([t, look], i) => {
    if (bits[i + 1]?.[1] === 'code') t = t.replace(/\n+$/, '');
    if (look === 'code') return make('pre', '', t.replace(/\n$/, ''));
    return LOOK[look] ? make(LOOK[look], '', t) : document.createTextNode(t);
  }));
}
/** Show an answer, or what there is of it so far. The large line stays the same element, so it doesn't flicker. */
function show(bits) {
  if (answered) newTurn();
  turn.classList.remove('wait'); turn.querySelector('.slow')?.remove();
  const [line, rest] = split(bits); let big = turn.querySelector('.big'), more = turn.querySelector('.more');
  if (!more) { more = make('div', 'more'); turn.append(more); }
  if (line) {
    if (!big) { big = make('h2'); more.before(big); }
    big.className = 'big' + (line.length > 90 ? ' s' : line.length > 42 ? ' m' : '');
    if (big.textContent !== line) { big.textContent = line; dust.gather(big); }
  } else if (big) { big.remove(); big = null; }
  fill(more, rest); const t = text(rest);
  more.classList.toggle('long', t.length > 240 || /\n/.test(t.trim()) || rest.some(b => b[1] === 'code'));
  if (!big) dust.gather(more);
}
function finish(m) {
  show(m.bits); answered = true;
  if (m.tag) turn.classList.add(m.tag);
  if (m.foot) turn.append(make('span', 'foot', m.foot));
  if (!m.tag && m.bits.length) {
    const b = make('button', 'copy', 'Copy'), words = text(m.bits).trim();
    b.onclick = async () => { try { await navigator.clipboard.writeText(words); b.textContent = 'Copied'; } catch { b.textContent = 'Could not copy'; } setTimeout(() => { b.textContent = 'Copy'; }, 1500); };
    turn.append(b);
  }
}
function add(m) {
  if (m.who === 'you') { asked.push(text(m.bits)); newTurn(text(m.bits), m.time); }
  else if (m.who === 'bot') { if (m.tag === 'alarm') newTurn('Reminder', m.time); finish(m); }
  else {
    const low = log.scrollHeight - log.scrollTop - log.clientHeight < 60, a = make('p', 'aside' + (m.tag === 'err' ? ' err' : ''), text(m.bits));
    turn.append(a); if (low) a.scrollIntoView({block: 'nearest'});
  }
}
function begin() {
  if (answered) newTurn();
  live = turn; turn.classList.add('wait'); dust.think();
  const from = Date.now(), slow = make('p', 'slow'); turn.append(slow); clearInterval(waitTimer);
  waitTimer = setInterval(() => { const s = Math.round((Date.now() - from) / 1000); if (s > 1) slow.textContent = `Working on it, ${s} s`; }, 500);
}
function words(bits) { if (!live) begin(); if (text(bits).trim()) { clearInterval(waitTimer); show(bits); } }
function end(m) {
  clearInterval(waitTimer); live = null;
  if (text(m.bits).trim()) finish(m); else { turn.classList.remove('wait'); turn.querySelector('.slow')?.remove(); finish({...m, bits: [[m.foot || 'Stopped.', 'body']], foot: ''}); }
}
/** A calm minute: the words stand in the middle of the breath. */
function breathe(m) {
  if (m.step === 'start') { newTurn(); turn.classList.add('breathe'); turn.append(make('h2', 'big m'), make('p', 'q')); dust.breathe(0, 1); }
  else if (m.step === 'end') {
    dust.breathe(null); turn.remove(); turn = log.lastElementChild; answered = true; toTurn(); dust.gather(turn.querySelector('.big') || turn);
  } else {
    if (!turn.classList.contains('breathe')) breathe({step: 'start'}); // the page was opened in the middle
    if (turn.querySelector('.big').textContent !== m.words) turn.querySelector('.big').replaceWith(make('h2', 'big m', m.words));
    turn.querySelector('.q').textContent = m.line; dust.breathe(m.step === 'in' ? 1 : 0, m.seconds);
  }
}
function clear() {
  clearInterval(waitTimer); live = null; asked = []; answered = true; turn = $('#start');
  log.replaceChildren(turn); turn.querySelectorAll('.aside').forEach(a => a.remove()); log.scrollTop = 0; dust.gather($('#hello'));
}

// ---------- the numbers ----------
function state(s) {
  Object.assign(S, s);
  document.title = $('#name').textContent = S.name;
  if ($('#hello').textContent !== S.hello) { $('#hello').textContent = S.hello; if (turn.id === 'start') dust.gather($('#hello')); }
  $('#who').hidden = named || !S.ask_name;
  const [brain, detail, level] = S.brain; // only shown when it matters
  $('#brain').hidden = brain === 'Ready' || brain === 'Thinking'; $('#brain').textContent = detail ? `${brain}, ${detail}` : brain; $('#brain').classList.toggle('red', level === 'fault');
  $('#next').hidden = !S.next; $('#next').textContent = S.next || '';
  $('#docs').hidden = !S.docs; $('#status').textContent = S.status;
  box.placeholder = S.docs ? 'Ask about your documents' : 'Ask anything';
  dust.set({still: S.still, docs: S.docs, fault: level === 'fault', listen: S.listening}); buttons();
}
/** One button: Talk, Ask once you type, Stop while VEXOR answers. */
function buttons() {
  const stop = S.busy && !S.listening, ask = stop || !!box.value.trim();
  $('#go').hidden = !ask; $('#go').textContent = stop ? 'Stop' : 'Ask';
  $('#talk').hidden = ask; $('#talk').textContent = S.listening ? 'Listening' : 'Talk'; $('#talk').classList.toggle('on', S.listening);
}

// ---------- the box you type in ----------
function grow() { box.style.height = 'auto'; box.style.height = Math.min(box.scrollHeight, 166) + 'px'; buttons(); }
function put(words) { box.value = words; grow(); box.focus(); box.setSelectionRange(words.length, words.length); }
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
let line;
function connect() {
line = new EventSource('/events?k=' + encodeURIComponent(key));
line.onopen = () => { clearTimeout(lost); lost = 0; $('#gone').hidden = true; };
line.onerror = () => {
  lost ||= setTimeout(() => { $('#gone').hidden = false; }, 4000);
  if (line.readyState === 2) setTimeout(connect, 2000); // the browser gave up: try again
};
line.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.t === 'all') {
    clear(); tools = m.tools; state(m.state); m.messages.forEach(add);
    if (m.answering) { begin(); if (m.live.length) words(m.live); }
    if (m.messages.at(-1)?.tag === 'alarm') dust.ring();
    ($('#who').hidden ? box : $('#myname')).focus();
  } else if (m.t === 'state') state(m.state);
  else if (m.t === 'add') add(m.message);
  else if (m.t === 'begin') begin();
  else if (m.t === 'live') words(m.bits);
  else if (m.t === 'end') end(m.message);
  else if (m.t === 'clear') clear();
  else if (m.t === 'breathe') breathe(m);
  else if (m.t === 'put') put(m.text);
  else if (m.t === 'choose') openTools(m);
  else if (m.t === 'ring') dust.ring();
};
}
connect();

// a window that hangs over the edge of the screen is made to fit
if (screenY + outerHeight > screen.availTop + screen.availHeight + 8 && outerHeight > 300) {
  resizeTo(Math.min(outerWidth, screen.availWidth), screen.availHeight - 20); moveTo(Math.max(screen.availLeft, screenX), screen.availTop + 10);
}
}
