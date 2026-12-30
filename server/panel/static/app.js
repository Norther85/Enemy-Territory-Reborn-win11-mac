'use strict';
{
const $ = id => document.getElementById(id);
// Everything the server or a player wrote goes in as text, never as markup.
const h = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k in e && k !== 'list') e[k] = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...kids.flat().filter(x => x != null && x !== false));
  return e;
};
let bots = null;
let state = null, maps = [], rotation = [], mode = '2', modes = {}, groups = [], values = {}, dirty = {}, section = 'match', find = '', later = new Set(), log = [];
const byId = id => maps.find(m => m.id === id);
const mapName = id => byId(id)?.name || id;
const humans = () => state.players.filter(p => !p.bot).length;
const crowd = () => { const n = humans(), b = state.players.length - n; return plural(n, 'player') + (b ? ` and ${plural(b, 'bot')}` : ''); };
const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;

let timer;
const toast = (t, bad) => { const e = $('toast'); e.textContent = t; e.className = bad ? 'show bad' : 'show'; clearTimeout(timer); timer = setTimeout(() => e.className = '', bad ? 6000 : 3200); };

async function call(path, body) {
  const r = await fetch('/api/' + path, body === undefined ? {} : {method: 'POST', headers: {'X-Panel': '1', 'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const d = await r.json().catch(() => ({}));
  if (r.status === 401) show(false);
  if (!r.ok) throw Error(d.error || 'That did not work.');
  return d;
}
// Runs an order with its button shut, tells how it went, and then looks at the server again.
async function run(button, order, done) {
  if (button) button.disabled = true;
  try { const d = await order(); if (done) toast(typeof done === 'function' ? done(d) : done); return d; }
  catch (e) { toast(e.message, true); }
  finally { if (button) button.disabled = false; setTimeout(poll, 700); }
}
const act = (what, extra, done) => ev => run(ev.currentTarget, () => call('do', {what, ...extra}), done);
// For what cannot be taken back: the first press asks, the second does it.
const sure = (label, question, go, props = {}) => {
  let t;
  return h('button', {type: 'button', ...props, onclick(ev) {
    const b = ev.currentTarget;
    if (b.classList.contains('sure')) { clearTimeout(t); b.classList.remove('sure'); b.textContent = label; go(ev); }
    else { b.classList.add('sure'); b.textContent = question; t = setTimeout(() => { b.classList.remove('sure'); b.textContent = label; }, 3500); }
  }}, label);
};

/* ---- simple ---- */
const pips = () => h('div', {className: 'pips', 'aria-hidden': 'true'}, Array.from({length: Math.min(state.slots, 64)}, (_, i) => h('i', {className: `${state.players[i]?.team || ''}${state.players[i]?.bot ? ' bot' : ''}`})));
let heroKey = '';
function drawHero() {
  const m = byId(state.map), busy = humans() > 0;
  const key = JSON.stringify([state.map, state.next, state.mode, state.timelimit, state.slots, state.players.map(p => p.team + p.bot), maps.length]);
  if (key === heroKey) return;
  heroKey = key;
  const order = (label, what, done) => busy ? sure(label, 'Interrupt the round?', act(what, {}, done)) : h('button', {onclick: act(what, {}, done)}, label);
  $('hero').replaceChildren(
    m?.shot ? h('img', {className: 'sky', src: `/pic/shot/${m.id}`, alt: ''}) : '',
    h('div', {className: 'in'},
      h('div', {},
        h('p', {}, 'Now playing'),
        h('h1', {}, mapName(state.map)),
        m?.about && h('p', {className: 'about'}, m.about),
        h('div', {className: 'facts'}, h('span', {}, h('b', {}, state.mode)), h('span', {}, 'Time limit ', h('b', {}, `${parseInt(state.timelimit) || 0} min`)),
          state.next && h('span', {}, 'Next ', h('b', {}, mapName(state.next)))),
        h('p', {}, h('b', {}, crowd()), ` in ${state.slots} places`), pips(),
        h('div', {className: 'acts'},
          busy ? sure('Next map', 'End this round?', act('skip', {}, 'On to the next map'), {className: 'primary'}) : h('button', {className: 'primary', onclick: act('skip', {}, 'On to the next map')}, 'Next map'),
          order('Restart map', 'restart', 'The map starts again'), order('Swap teams', 'swap', 'Teams swapped'), order('Shuffle teams', 'shuffle', 'Teams shuffled'))),
      m?.map ? h('img', {className: 'paper', src: `/pic/map/${m.id}`, alt: `Command map of ${m.name}`}) : ''));
}
let cardsKey = '';
function drawCards() {
  const busy = humans() > 0, key = JSON.stringify([state.map, state.next, busy, maps.map(m => m.id)]);
  if (key === cardsKey) return;
  cardsKey = key;
  $('cards').replaceChildren(...maps.map(m => {
    const now = m.id === state.map, next = m.id === state.next, go = act('map', {map: m.id}, `Loading ${m.name}`);
    return h('article', {className: now ? 'card now' : 'card'},
      h('div', {className: 'pic'}, m.shot && h('img', {src: `/pic/shot/${m.id}`, alt: '', loading: 'lazy'}), (now || next) && h('span', {className: 'tag'}, now ? 'Playing' : 'Next')),
      h('h3', {}, m.name),
      h('div', {className: 'pair'}, busy ? sure(now ? 'Again' : 'Play now', 'Sure?', go, {'aria-label': `Play ${m.name} now`}) : h('button', {onclick: go, 'aria-label': `Play ${m.name} now`}, now ? 'Again' : 'Play now'),
        h('button', {disabled: next, onclick: act('next', {map: m.id}, `${m.name} comes next`), 'aria-label': `Play ${m.name} next`}, 'Play next')));
  }));
}
const FEELS = [
  ['Classic', 'The game as it was', {g_gravity: '800', g_speed: '320', g_knockback: '1000', g_userTimeLimit: '0', g_userAxisRespawnTime: '0', g_userAlliedRespawnTime: '0'}],
  ['Quick', '15 minutes, fast respawns', {g_gravity: '800', g_speed: '320', g_knockback: '1000', g_userTimeLimit: '15', g_userAxisRespawnTime: '15', g_userAlliedRespawnTime: '10'}],
  ['Moon', 'High jumps, big blasts', {g_gravity: '300', g_speed: '320', g_knockback: '2500', g_userTimeLimit: '0', g_userAxisRespawnTime: '0', g_userAlliedRespawnTime: '0'}],
  ['Turbo', 'Everybody runs faster', {g_gravity: '700', g_speed: '480', g_knockback: '1500', g_userTimeLimit: '0', g_userAxisRespawnTime: '10', g_userAlliedRespawnTime: '10'}]];
const item = k => groups.flatMap(g => g.items).find(i => i.k === k);
const val = k => values[k]?.value ?? '';
const saveNow = (b, set, done) => run(b, async () => { const d = await call('save', {settings: set}); await loadSettings(); return d; }, d => d.later.length ? `Saved. From the next map: ${d.later.join(', ')}` : done);
function quickRow(k, name, control) {
  const i = item(k);
  return h('div', {className: i.t === 'bool' ? 'row flip' : 'row'}, h('label', {htmlFor: 'q-' + k}, h('span', {className: 't'}, name), i.h && h('span', {className: 'hint'}, i.h)), h('div', {className: 'ctl'}, control));
}
const BOTS = {
  MaxBots: ['Fill up with bots', 'A bot leaves for every friend who joins a team.', [['0', 'No bots'], ...[4, 6, 8, 10, 12, 16, 20, 24, 32].map(n => [String(n), `to ${n} players`])]],
  CurrentDifficulty: ['How good they are', '', [['-1', 'Mixed'], ['0', 'Helpless'], ['1', 'Very easy'], ['2', 'Easy'], ['3', 'Fair'], ['4', 'Normal'], ['5', 'Good'], ['6', 'Merciless']]],
  moveskill: ['How they move in a fight', '', [['0', 'Stand still'], ['1', 'Slow'], ['2', 'Medium'], ['3', 'Fast'], ['4', 'Mixed']]],
  BalanceTeams: ['Bots even out the teams', '', [['1', 'Yes'], ['0', 'No']]]};
function botRows(keys, prefix) {
  return !bots ? [] : keys.map(k => {
    const [name, hint, list] = BOTS[k], v = bots[k], o = list.some(x => x[0] === v) ? list : [...list, [v, v === '-1' ? 'By hand' : v]];
    return h('div', {className: 'row'}, h('label', {htmlFor: prefix + k}, h('span', {className: 't'}, name), hint && h('span', {className: 'hint'}, hint)),
      h('div', {className: 'ctl'}, h('select', {id: prefix + k, onchange: e => run(e.target, async () => { bots = (await call('bots', {key: k, value: e.target.value})).bots; }, `${name}: ${e.target.selectedOptions[0].text}`)}, o.map(x => h('option', {value: x[0], selected: x[0] === v}, x[1])))));
  });
}
function drawBots() {
  $('work').replaceChildren(h('h2', {}, 'Bots'), h('p', {}, 'Computer players for when there are too few of you. They know the six maps of the game and hundreds of others.'),
    ...bots ? botRows(Object.keys(BOTS), 'b-') : [h('p', {}, 'This server was built without bots.')],
    h('p', {className: 'hint'}, 'They stand still while no person is on the server. On a map without routes they do not know where to go.'));
}
function drawQuick() {
  const sw = (k, name) => quickRow(k, name, h('label', {className: 'sw'}, h('input', {type: 'checkbox', id: 'q-' + k, checked: val(k) === '1', onchange: e => saveNow(e.target, {[k]: e.target.checked ? '1' : '0'}, `${name}: ${e.target.checked ? 'on' : 'off'}`)}), h('span')));
  const pick = (k, name, list) => {
    if (!list.some(o => o[0] === val(k))) list = [...list, [val(k), val(k)]];
    return quickRow(k, name, h('select', {id: 'q-' + k, onchange: e => saveNow(e.target, {[k]: e.target.value}, `${name} saved`)}, list.map(o => h('option', {value: o[0], selected: o[0] === val(k)}, o[1]))));
  };
  const text = (k, name) => {
    const f = h('input', {type: 'text', id: 'q-' + k, value: val(k), maxLength: item(k).max, autocomplete: 'off', placeholder: k === 'g_password' ? 'open to all' : '', onkeydown: e => { if (e.key === 'Enter') b.click(); }});
    const b = h('button', {onclick: e => saveNow(e.currentTarget, {[k]: f.value}, `${name} saved`)}, 'Set');
    return quickRow(k, name, [f, b]);
  };
  $('quick').replaceChildren(
    h('div', {className: 'feel'}, FEELS.map(([n, t, set]) => h('button', {'aria-pressed': String(Object.entries(set).every(([k, v]) => val(k) === v)), onclick: e => saveNow(e.currentTarget, set, `${n} it is`)}, h('b', {}, n), h('small', {}, t)))),
    ...botRows(['MaxBots', 'CurrentDifficulty'], 'qb-'),
    pick('g_userTimeLimit', 'Time limit', [['0', "The map's own"], ...[10, 15, 20, 30, 45, 60].map(n => [String(n), `${n} minutes`])]),
    pick('sv_maxclients', 'Player slots', [4, 8, 12, 16, 24, 32, 48, 64].map(n => [String(n), `${n} players`])),
    sw('g_friendlyFire', 'Friendly fire'), sw('g_doWarmup', 'Warm-up'), sw('g_xpSave', 'Keep experience'), sw('g_teamForceBalance', 'Keep teams even'), sw('g_allowVote', 'Players may vote'),
    text('g_password', 'Join password'), text('sv_hostname', 'Server name'));
}
const TEAM = {axis: 'Axis', allies: 'Allies', spec: 'Watching', joining: 'Joining'};
let playersKey = '';
function drawPlayers() {
  if ($('players').contains(document.activeElement) && document.activeElement.tagName === 'SELECT') return;
  const key = JSON.stringify(state.players);
  if (key === playersKey && $('players').childElementCount) return;
  playersKey = key;
  const order = {axis: 0, allies: 1, spec: 2, joining: 3};
  $('players').replaceChildren(...state.players.length ? [...state.players].sort((a, b) => order[a.team] - order[b.team] || a.bot - b.bot || b.score - a.score).map(p =>
    h('div', {className: 'player'}, h('i', {className: p.team}), h('div', {}, h('b', {}, p.name || 'Unnamed'), h('span', {className: 'hint'}, `${TEAM[p.team]}, ${p.score} points${p.bot ? ', bot' : p.ping == null ? '' : `, ping ${p.ping}`}`)),
      h('div', {className: 'ctl'},
        h('select', {'aria-label': `Orders for ${p.name}`, onchange: e => { const w = e.target.value, l = e.target.selectedOptions[0].text; e.target.value = ''; e.target.blur(); if (w) run(null, () => call('do', {what: w, id: p.id}), `${p.name}: ${l}`); }},
          h('option', {value: ''}, 'Move…'), ...[['axis', 'to Axis'], ['allies', 'to Allies'], ['spec', 'to spectators'], ['mute', 'mute'], ['unmute', 'let speak again']].filter(o => o[0] !== p.team).map(o => h('option', {value: o[0]}, o[1]))),
        sure('Kick', 'Sure?', act('kick', {id: p.id}, `${p.name} is out`))))) : [h('div', {className: 'empty'}, h('b', {}, 'Nobody here yet'), 'Send your friends the address. Players show up here by themselves.')]);
}

/* ---- advanced ---- */
const EXTRA = [['bots', 'Bots'], ['rotation', 'Map rotation'], ['files', 'Map files'], ['console', 'Console']];
function setDirty(k, v) {
  if (v === val(k)) delete dirty[k]; else dirty[k] = v;
  document.querySelector(`[data-k="${k}"]`)?.classList.toggle('dirty', k in dirty);
  drawSave(); drawNav();
}
function drawSave() {
  const n = Object.keys(dirty).length;
  $('savebar').hidden = !n || $('advanced').hidden;
  $('save-count').textContent = `${plural(n, 'change')} not saved`;
}
function control(i) {
  const v = dirty[i.k] ?? val(i.k), id = 's-' + i.k, set = e => setDirty(i.k, e.target.value);
  if (i.t === 'bool') return h('label', {className: 'sw'}, h('input', {type: 'checkbox', id, checked: v === '1', onchange: e => setDirty(i.k, e.target.checked ? '1' : '0')}), h('span'));
  if (i.t === 'list' || i.t === 'limit') {
    const o = i.t === 'list' ? i.o.slice() : [['-1', 'No limit'], ['0', 'None'], ...Array.from({length: 10}, (_, n) => [String(n + 1), String(n + 1)])];
    if (!o.some(x => x[0] === v)) o.push([v, v]);
    return h('select', {id, onchange: set}, o.map(x => h('option', {value: x[0], selected: x[0] === v}, x[1])));
  }
  if (i.t === 'int') {
    const n = h('input', {type: 'number', id, value: v, min: i.min, max: i.max, oninput: e => { if (r) r.value = e.target.value; set(e); }});
    const r = i.range ? h('input', {type: 'range', min: i.min, max: i.max, step: i.step, value: v, 'aria-label': i.n, oninput: e => { n.value = e.target.value; set(e); }}) : null;
    return [r, n, h('span', {className: 'unit'}, i.u || '')];
  }
  return h('input', {type: 'text', id, value: v, maxLength: i.max, autocomplete: 'off', oninput: set, placeholder: i.t === 'secret' ? 'none' : ''});
}
function row(i) {
  if (!values[i.k]) return null;
  const x = values[i.k], wait = later.has(i.k) || (x.saved && x.live !== x.value);
  return h('div', {className: `row${i.t === 'bool' ? ' flip' : ''}${i.k in dirty ? ' dirty' : ''}`, 'data-k': i.k},
    h('label', {htmlFor: 's-' + i.k}, h('span', {className: 't'}, i.n), i.h && h('span', {className: 'hint'}, i.h + ' '), h('code', {}, i.k), wait && h('span', {className: 'later'}, ' Starts with the next map.')),
    h('div', {className: 'ctl'}, control(i)));
}
function drawNav() {
  if (!$('find')) {
    $('nav').append(h('input', {id: 'find', type: 'search', placeholder: 'Find a setting', 'aria-label': 'Find a setting', oninput: e => { find = e.target.value.trim().toLowerCase(); drawWork(); drawNav(); }}));
    for (const [id, name] of [...groups.map(g => [g.id, g.name]), null, ...EXTRA].map(x => x || [])) $('nav').append(id ? h('button', {'data-s': id, onclick: () => { section = id; find = $('find').value = ''; drawNav(); drawWork(); scrollTo(0, 0); }}, name) : h('hr'));
  }
  for (const b of $('nav').querySelectorAll('button')) {
    const n = groups.find(g => g.id === b.dataset.s)?.items.filter(i => i.k in dirty).length;
    b.setAttribute('aria-current', String(!find && b.dataset.s === section));
    b.querySelector('.n')?.remove();
    if (n) b.append(h('span', {className: 'n'}, String(n)));
  }
}
function drawWork() {
  const w = $('work');
  if (find) {
    const hit = groups.map(g => [g, g.items.filter(i => `${i.n} ${i.h || ''} ${i.k} ${g.name}`.toLowerCase().includes(find)).map(row).filter(Boolean)]).filter(x => x[1].length);
    return w.replaceChildren(h('h2', {}, hit.length ? 'Found' : 'Nothing found'), h('p', {}, hit.length ? plural(hit.reduce((a, x) => a + x[1].length, 0), 'setting') : 'Try another word, such as “time” or “medic”. Every other setting can be reached in the console.'), ...hit.flatMap(([g, r]) => [h('h3', {}, g.name), ...r]));
  }
  const g = groups.find(x => x.id === section);
  if (g) {
    const saved = g.items.filter(i => values[i.k]?.saved).map(i => i.k);
    return w.replaceChildren(h('h2', {}, g.name), h('p', {}, g.about), ...g.items.map(row).filter(Boolean),
      saved.length ? h('div', {className: 'chips'}, sure('Forget my changes here', `Forget ${plural(saved.length, 'change')}?`, e => run(e.currentTarget, async () => { await call('reset', {keys: saved}); await loadSettings(); drawWork(); }, 'Forgotten. The standard is back after a server restart.'), {className: 'quiet'})) : '');
  }
  ({bots: drawBots, rotation: drawRotation, files: drawFiles, console: drawConsole})[section]();
}
let rot = null;
function drawRotation() {
  rot ||= {maps: [...rotation], mode};
  const move = (i, d) => () => { const [m] = rot.maps.splice(i, 1); rot.maps.splice(i + d, 0, m); drawRotation(); };
  const changed = JSON.stringify(rot) !== JSON.stringify({maps: rotation, mode});
  $('work').replaceChildren(h('h2', {}, 'Map rotation'), h('p', {}, 'The order in which maps follow each other. After the last one it starts again.'),
    h('div', {className: 'row'}, h('label', {htmlFor: 'rot-mode'}, h('span', {className: 't'}, 'Game mode'), h('span', {className: 'hint'}, 'For every map in the list.')), h('div', {className: 'ctl'}, h('select', {id: 'rot-mode', onchange: e => { rot.mode = e.target.value; drawRotation(); }}, Object.entries(modes).map(([k, n]) => h('option', {value: k, selected: k === rot.mode}, n))))),
    ...rot.maps.map((m, i) => h('div', {className: 'rot'}, h('span', {className: 'no'}, String(i + 1)), byId(m)?.shot ? h('img', {className: 'thumb', src: `/pic/shot/${m}`, alt: ''}) : h('span', {className: 'thumb'}), h('span', {}, mapName(m)),
      h('div', {className: 'ctl'}, h('button', {disabled: !i, onclick: move(i, -1), 'aria-label': `${mapName(m)} earlier`}, '↑'), h('button', {disabled: i === rot.maps.length - 1, onclick: move(i, 1), 'aria-label': `${mapName(m)} later`}, '↓'), h('button', {disabled: rot.maps.length < 2, onclick: () => { rot.maps.splice(i, 1); drawRotation(); }, 'aria-label': `Take ${mapName(m)} out`}, 'Remove')))),
    h('h3', {}, 'Add a map'), h('div', {className: 'chips'}, maps.map(m => h('button', {onclick: () => { rot.maps.push(m.id); drawRotation(); }}, '+ ' + m.name))),
    h('div', {className: 'chips'}, h('button', {className: 'primary', disabled: !changed, onclick: e => run(e.currentTarget, async () => { await call('rotation', rot); rot = null; await loadMaps(); drawRotation(); }, 'Rotation saved')}, 'Save rotation'), changed && h('button', {className: 'quiet', onclick: () => { rot = null; drawRotation(); }}, 'Discard')));
}
function upload(f) {
  if (!f) return;
  const bar = h('progress', {max: 100, value: 0}), x = new XMLHttpRequest();
  $('drop-text').replaceChildren(h('b', {}, f.name), bar);
  x.open('POST', '/api/upload');
  x.setRequestHeader('X-Panel', '1'); x.setRequestHeader('X-File', encodeURIComponent(f.name));
  x.upload.onprogress = e => bar.value = e.loaded / e.total * 100;
  x.onloadend = async () => {
    let d = {}; try { d = JSON.parse(x.responseText); } catch { /* the line broke off */ }
    if (x.status === 200) { toast(`On the server: ${d.maps.join(', ')}`); await loadMaps(); } else toast(d.error || 'The upload broke off.', true);
    if (section === 'files') drawFiles();
  };
  x.send(f);
}
function drawFiles() {
  const own = maps.filter(m => m.file);
  const zone = h('label', {className: 'drop', ondragover: e => { e.preventDefault(); zone.classList.add('over'); }, ondragleave: () => zone.classList.remove('over'), ondrop: e => { e.preventDefault(); upload(e.dataTransfer.files[0]); }},
    h('input', {type: 'file', id: 'map-file', accept: '.pk3', onchange: e => upload(e.target.files[0])}), h('span', {id: 'drop-text'}, h('b', {}, 'Drop a .pk3 map here'), h('br'), 'or click to choose one'));
  $('work').replaceChildren(h('h2', {}, 'Map files'), h('p', {}, 'Players get new maps from this server by themselves when they join.'), zone, h('h3', {}, 'Added maps'),
    ...own.length ? own.map(m => h('div', {className: 'rot'}, h('span'), m.shot ? h('img', {className: 'thumb', src: `/pic/shot/${m.id}`, alt: ''}) : h('span', {className: 'thumb'}), h('div', {}, m.name, ' ', h('code', {}, `${m.file}, ${(m.size / 1048576).toFixed(1)} MB`)),
      h('div', {className: 'ctl'}, sure('Delete', 'Delete the file?', e => run(e.currentTarget, async () => { await call('delete', {file: m.file}); rot = null; await loadMaps(); drawFiles(); }, 'Deleted'))))) : [h('p', {className: 'hint'}, 'None yet. The six maps of the game are always there.')]);
}
function drawConsole() {
  const out = h('pre', {id: 'log', tabIndex: 0, 'aria-label': 'Log of the server'});
  const form = h('form', {className: 'join', onsubmit: async e => {
    e.preventDefault(); const f = $('command'), c = f.value.trim(); if (!c) return; f.value = '';
    const d = await run(null, () => call('console', {command: c}));
    log.push(['me', '> ' + c], ['', d ? d.answer.trimEnd() || '(no answer)' : '(failed)']); paint(true);
  }}, h('input', {id: 'command', 'aria-label': 'Command', placeholder: 'A command for the server, such as: status', autocomplete: 'off', spellcheck: false}), h('button', {className: 'primary'}, 'Run'));
  $('work').replaceChildren(h('h2', {}, 'Console'), h('p', {}, 'What the server writes, and any command it knows.'), out, h('br'), form,
    h('h3', {}, 'Server program'), h('div', {className: 'chips'}, sure('Restart the server', 'Everybody is thrown out. Sure?', act('reboot', {}, 'Restarting. Back in a few seconds'))));
  readLog();
}
function paint(down) {
  const p = $('log'); if (!p) return;
  const end = down || p.scrollTop + p.clientHeight > p.scrollHeight - 40;
  p.replaceChildren(...log.slice(-400).map(([c, t]) => h('div', {className: c}, t)));
  if (end) p.scrollTop = p.scrollHeight;
}
let lastLines = [];
async function readLog() {
  try {
    const {lines} = await call('log');
    let k = lines.length; // only what is new since the last look
    const tail = lastLines.slice(-3).join('\n');
    if (tail) for (; k > 0; k--) if (lines.slice(Math.max(0, k - 3), k).join('\n') === tail) break;
    for (const l of lines.slice(tail ? k : 0)) log.push(['', l]);
    lastLines = lines; paint();
  } catch { /* the next look comes soon */ }
}

/* ---- all of it ---- */
async function loadMaps() { const d = await call('maps'); maps = d.maps; rotation = d.rotation; mode = d.mode; modes = d.modes; cardsKey = heroKey = ''; if (state) { drawHero(); drawCards(); } }
async function loadSettings() { const d = await call('settings'); groups = d.groups; values = d.values; bots = d.bots; later = new Set(); drawQuick(); }
let polling = false;
async function poll() {
  if (polling || document.hidden || $('app').hidden) return;
  polling = true;
  try {
    state = await call('state');
    $('online').className = ''; $('online').textContent = state.players.length ? crowd() : 'Online';
    $('server-name').textContent = state.name || 'Server';
    drawHero(); drawCards(); drawPlayers();
    if (!Object.keys(values).length) { await loadSettings(); drawNav(); drawWork(); }
    if (section === 'console' && !$('advanced').hidden) readLog();
  } catch { $('online').className = 'off'; $('online').textContent = 'No answer'; }
  finally { polling = false; }
}
function view(v) {
  for (const x of ['simple', 'advanced']) { $(x).hidden = x !== v; $('tab-' + x).setAttribute('aria-selected', String(x === v)); }
  try { localStorage.view = v; } catch { /* private window */ }
  if (v === 'advanced' && groups.length) { drawNav(); drawWork(); } else if (groups.length) drawQuick();
  drawSave();
}
async function show(inside) {
  $('login').hidden = inside; $('app').hidden = !inside;
  if (!inside) return $('login-password').focus();
  try { await loadMaps(); } catch (e) { toast(e.message, true); }
  await poll();
}
const THEMES = {auto: 'Theme: auto', dark: 'Theme: dark', light: 'Theme: light'};
let theme = 'dark';
const setTheme = t => { theme = t in THEMES ? t : 'dark'; $('theme').textContent = THEMES[theme]; if (theme === 'auto') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = theme; try { localStorage.theme = theme; } catch { /* private window */ } };
let saved = {}; try { saved = {theme: localStorage.theme, view: localStorage.view}; } catch { /* private window */ }
setTheme(saved.theme || 'dark');
view(saved.view === 'advanced' ? 'advanced' : 'simple');
$('theme').onclick = () => { const k = Object.keys(THEMES); setTheme(k[(k.indexOf(theme) + 1) % k.length]); };
$('tab-simple').onclick = () => view('simple');
$('tab-advanced').onclick = () => view('advanced');
$('logout').onclick = async () => { await call('logout', {}).catch(() => {}); show(false); };
$('login-form').onsubmit = async e => { e.preventDefault(); $('login-error').textContent = ''; try { await call('login', {password: $('login-password').value}); $('login-password').value = ''; show(true); } catch (x) { $('login-error').textContent = x.message; } };
$('say').onsubmit = e => { e.preventDefault(); run(e.submitter, () => call('do', {what: 'say', text: $('say-text').value}).then(() => $('say-text').value = ''), 'Sent'); };
$('discard').onclick = () => { dirty = {}; drawSave(); drawNav(); drawWork(); };
$('save').onclick = e => run(e.currentTarget, async () => { const d = await call('save', {settings: dirty}); dirty = {}; await loadSettings(); drawSave(); drawNav(); drawWork(); return d; }, d => d.later.length ? `Saved. From the next map: ${d.later.join(', ')}` : 'Saved');
addEventListener('beforeunload', e => { if (Object.keys(dirty).length) e.preventDefault(); });
document.addEventListener('visibilitychange', poll);
setInterval(poll, 4000);
fetch('/api/state').then(r => show(r.status !== 401)).catch(() => show(false));
}
