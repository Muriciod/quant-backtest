const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
const isNum = n => typeof n === 'number' && Number.isFinite(n);
const logo = $('#brand').innerHTML;
const main = $('#main'), modal = $('#modal');
const nonce = document.currentScript.nonce;
const symbols = {BTC:'Bitcoin', ETH:'Ethereum', NEAR:'NEAR Protocol', AVAX:'Avalanche', LINK:'Chainlink'};
const assets = Object.keys(symbols);
const names = {home:'Inicio', researcher:'Research Lab', agent:'Agente IA', discovery:'Discovery Lab', market:'Mercado', flow:'Order Flow', lab:'Backtesting',
               research:'Investigaciones', data:'Datos', settings:'Configuración', live:'Monitor en vivo'};
const intervalNames = {'1m':'1 min', '5m':'5 min', '15m':'15 min', '1h':'1 h', '4h':'4 h', '1d':'1 d'};
const layerNames = {v:'Volumen', ema:'EMA 20', vwap:'VWAP', oi:'Interés abierto', funding:'Funding', cvd:'CVD', delta:'Delta'};
const strategies = {
  buy_and_hold:['Comprar y mantener','Simula una única entrada y conserva la posición hasta el final del ejemplo.'],
  ema_crossover:['Cruce de medias','Sigue dos promedios del precio. La línea rápida reacciona antes que la lenta.'],
  donchian:['Canal de Donchian','Compara el cierre con los máximos y mínimos de las velas anteriores.'],
  bollinger:['Bandas de Bollinger','Examina si el precio vuelve a su media tras caer por debajo de una banda.'],
  rsi:['Índice de fuerza relativa','Compara subidas y bajadas recientes con dos niveles elegidos.'],
  macd:['Cruce MACD','Observa los cambios en la distancia entre dos medias móviles.'],
  momentum:['Momentum','Compara el cierre con un precio anterior y un umbral de cambio.'],
};
const icons = {
  researcher:'M3 19h18M5 15l4-5 4 3 6-9m-5 0h5v5M4 4h4M4 7h2',
  discovery:'M9 3h6M10 3v6L4 18a2 2 0 0 0 1.7 3h12.6a2 2 0 0 0 1.7-3l-6-9V3M7.5 13h9M11 17h.2m3.3 1h.2',
  agent:'M3 12h4l3-7 4 14 3-7h4M5 5H3v2m16-2h2v2M3 17v2h2m14 0h2v-2',
  download:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
  home:'M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-8H9v8H4a1 1 0 0 1-1-1Z',
  market:'M5 3v4m0 9v5M3 7h4v9H3zM12 8v3m0 7v2m-2-9h4v7h-4zM19 2v3m0 8v4m-2-12h4v8h-4z',
  flow:'M3 12h2l3-8 4 16 3-12 3 7 2-3h2',
  lab:'M3 3v18h18M6 15l4-6 4 3 6-8m-5 0h5v5',
  research:'M4 4h5a3 3 0 0 1 3 3v14a4 4 0 0 0-4-3H2V4zm16 0h-5a3 3 0 0 0-3 3v14a4 4 0 0 1 4-3h6V4z',
  data:'M3 6c0-5.3 18-5.3 18 0S3 11.3 3 6Zm0 0v12c0 5.3 18 5.3 18 0V6M3 12c0 5.3 18 5.3 18 0',
  settings:'M4 7h7m6 0h3M4 17h3m6 0h7M17 7a3 3 0 1 1-6 0 3 3 0 0 1 6 0Zm-4 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
  live:'M14 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM7.8 7.5a6.2 6.2 0 0 0 0 9m8.4-9a6.2 6.2 0 0 1 0 9M5 4.6a10 10 0 0 0 0 14.8m14-14.8a10 10 0 0 1 0 14.8',
  arrow:'M4 12h16m-6-6 6 6-6 6', upRight:'M6 18 18 6M7 6h11v11',
  left:'M15 5l-7 7 7 7', right:'M9 5l7 7-7 7', down:'M6 9l6 6 6-6',
  search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0ZM16 16l5 5',
  sun:'M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0ZM12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4',
  moon:'M21 14A9 9 0 0 1 10 3a9.2 9.2 0 1 0 11 11Z',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 11v5m0-9v.25',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM9 9a3 3 0 1 1 4 2.82c-1 .4-1 1.15-1 1.8m0 3.38v.1',
  plus:'M5 12h14M12 5v14', minus:'M5 12h14', close:'M6 6l12 12M18 6 6 18', check:'M4 12l5 5L20 6',
  verified:'M12 2 3 5v6c0 5 4.4 9 9 11 4.6-2 9-6 9-11V5zM8 12l3 3 5-6',
  folder:'M2 7V5a1 1 0 0 1 1-1h6l3 3h9a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1zM2 10h20',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 6v6l4 2',
  restart:'M3 11a9 9 0 1 1 1 5M3 5v6h6', step:'M5 5v14l11-7ZM19 5v14',
  play:'M6 4v16l13-8Z', pause:'M8 5v14m8-14v14', stop:'M5 5h14v14H5z',
  filter:'M3 4h18l-7 8v7l-4 2v-9z', layers:'M12 3 2 8l10 5 10-5zM2 12l10 5 10-5M2 16l10 5 10-5',
  star:'m12 3 2.8 5.8 6.3.9-4.6 4.5 1.1 6.3-5.6-3-5.6 3 1.1-6.3-4.6-4.5 6.3-.9Z',
  chart:'M3 4v16h18M6 14l4-5 4 3 6-7',
  document:'M6 2h8l5 5v15H5V2zM14 2v6h5M8 12h8m-8 4h6',
  shield:'M12 2 3 5v6c0 5 4.4 9 9 11 4.6-2 9-6 9-11V5zM12 8v4m0 3v.1',
  expand:'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',
  shrink:'M9 4v5H4m16 0h-5V4m0 16v-5h5M4 15h5v5',
  table:'M3 4h18v16H3zm0 5h18M3 14h18M10 9v11',
  calendar:'M4 5h16v16H4zM8 3v4m8-4v4M4 10h16', reset:'M4 5v5h5M4 10a8.5 8.5 0 1 1 1 7',
  screen:'M3 4h18v13H3zM8 21h8m-4-4v4', bin:'M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3',
  offline:'M2 2l20 20M3 9l1-1m4-3a17 17 0 0 1 14 4M5 13q2-2 4-2.5m6 0 4 2.5M9 17l3-1 3 1m-3 3h.1',
};
function icon(id, size=18) {
  return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[id]}"/></svg>`;
}
const coinShapes = {
  BTC:'M10 5v14m-2-13h6c4 0 4 6 0 6H9m5 0c5 0 5 6 0 6H8m3-15v2m3-2v2m-3 14v2m3-2v2',
  ETH:'M12 2 5 12l7 4 7-4L12 2Zm0 0v14M5 15l7 7 7-7',
  AVAX:'M12 4 4 19h6zm1 15h7l-3.5-6z', LINK:'M12 3 4 7.5v9l8 4.5 8-4.5v-9Z',
  NEAR:'M5 20V4l14 16V4l-5 6M5 20l5-6',
};
function coin(a, small=false) {
  return `<span class="coin ${a} ${small?'small':''}" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.9"><path d="${coinShapes[a]}"/></svg></span>`;
}

let state, prefs, view, epoch = 0, release, activeStatus, repaint;
let currentData = null, catalogue = null, prices = null;
const advanced = () => prefs.mode === 'advanced';
const actions = {};
const pages = {};
const css = name => getComputedStyle(document.documentElement).getPropertyValue('--'+name).trim();
const fmts = new Map();
function num(n, digits=2, compact=false) {
  if (!isNum(n)) return '—';
  const short = compact && prefs.units==='compact' && Math.abs(n)>=10000;
  const id = digits+(short?'s':'');
  if (!fmts.has(id)) fmts.set(id, new Intl.NumberFormat('es-ES', {
    minimumFractionDigits:short?0:digits, maximumFractionDigits:digits,
    notation:short?'compact':'standard', useGrouping:'always',
  }));
  return fmts.get(id).format(n===0?0:n);
}
const price = n => num(n, isNum(n) && n<100 ? 4 : 2);
const pc = (n, digits=2) => isNum(n) ? num(n*100,digits)+' %' : '—';
const signed = (n, digits=2) => (isNum(n) && n>0 ? '+' : '')+num(n,digits);
const signClass = n => n===0 || !isNum(n) ? '' : n>0 ? 'positive' : 'negative';
const dateKey = ms => new Date(ms).toISOString().slice(0,10);
const time = (ms,sec=false) => isNum(ms) ? new Date(ms).toISOString().slice(11,sec?19:16) : '—';
const months = 'ene feb mar abr may jun jul ago sep oct nov dic'.split(' ');
function day(ms,year=true) {
  if (ms==null) return '—';
  const d = new Date(ms);
  return Number.isFinite(+d) ? `${d.getUTCDate()} ${months[d.getUTCMonth()]}${year?' '+d.getUTCFullYear():''}` : '—';
}
function bytes(n) {
  if (!isNum(n)) return '—';
  const i = clamp(Math.floor(Math.log(n||1)/Math.log(1024)),0,4);
  return num(n/(1024**i),i && n%(1024**i) ? 1:0)+' '+['B','KiB','MiB','GiB','TiB'][i];
}
const when = ms => isNum(ms) ? day(ms)+' · '+time(ms)+' UTC' : '—';
function btn(text, action, glyph='', cls='', extra='') {
  return `<button class="btn ${cls}" type="button" data-do="${action}" ${extra}>${glyph?icon(glyph):''}${text}</button>`;
}
function ibtn(label, action, glyph, extra='') {
  return btn('',action,glyph,'icon',`title="${esc(label)}" aria-label="${esc(label)}" ${extra}`);
}
function link(label, to, glyph='', cls='') {
  return `<button type="button" class="btn ${cls}" data-go="${to}">${glyph?icon(glyph):''}${label}</button>`;
}
function options(values,selected) {
  const entries = Array.isArray(values)?values.map(v=>[v,v]):Object.entries(values);
  return entries.map(([v,t])=>`<option value="${esc(v)}" ${v==selected?'selected':''}>${esc(t)}</option>`).join('');
}
function choices(values, selected, action, label, cls='') {
  return `<div class="seg ${cls}" role="group" aria-label="${esc(label)}">${Object.entries(values).map(([id,t])=>`<button type="button" data-do="${action}" data-value="${id}" aria-pressed="${id===selected}">${t}</button>`).join('')}</div>`;
}
function heading(title, intro='', controls='') {
  return `<div class="page-head"><div><h1>${title}</h1>${intro?`<p>${intro}</p>`:''}</div>${controls?`<div class="row wrap">${controls}</div>`:''}</div>`;
}
function note(body, glyph='info', cls='') {
  return `<div class="note ${cls}">${icon(glyph,17)}<div>${body}</div></div>`;
}
function tag(label, type='historical') {
  return `<span class="tag ${type}">${icon({historical:'clock',demo:'lab',live:'live',local:'screen',waiting:'pause'}[type],14)}${label}</span>`;
}
const synthetic = () => tag('Datos sintéticos','demo');
const metric = (label, value, sub='', cls='') => `<div class="metric"><div class="label">${label}</div><strong class="${cls}">${value}</strong>${sub?`<small>${sub}</small>`:''}</div>`;
const loading = (text='Cargando…') => `<div class="loading" role="status"><progress aria-label="${text}"></progress>${text}</div>`;
function empty(title, body, buttons='', glyph='data') {
  return `<div class="empty">${icon(glyph,30)}<h3>${title}</h3><p>${body}</p>${buttons?`<div class="row wrap">${buttons}</div>`:''}</div>`;
}
let toastTimer;
function clearToast() {
  clearTimeout(toastTimer);
  $('#toast').className='';
  $('#toast').textContent='';
}
function toast(message, error=false) {
  const node = $('#toast');
  node.textContent = message;
  node.className = error?'on bad':'on';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(()=>node.className='', error?5500:3000);
}
async function api(action, payload={}) {
  const res = await window.pywebview.api.request(action, payload);
  if (!res?.ok) throw new Error(res?.error || 'No se pudo completar la acción.');
  return res.data;
}
async function pending(button, fn) {
  if (button.disabled) return;
  button.disabled = true;
  button.setAttribute('aria-busy','true');
  try { return await fn(); }
  finally { button.disabled = false; button.removeAttribute('aria-busy'); }
}
function dialog(title, body, cls='', footer='') {
  modal.className = cls;
  modal.innerHTML = `<div class="dialog-head"><h2 id="dialogTitle">${title}</h2>${ibtn('Cerrar','close','close')}</div><div class="dialog-body">${body}</div>${footer?`<div class="dialog-foot">${footer}</div>`:''}`;
  if (!modal.open) modal.showModal();
  $('.dialog-body',modal).scrollTop = 0;
}
function closeDialog() {
  if (modal.open) modal.close();
  modal.replaceChildren();
}
function apply() {
  const root = document.documentElement;
  root.dataset.theme = prefs.theme;
  root.dataset.mode = prefs.mode;
  root.classList.toggle('still',!prefs.motion);
  root.classList.toggle('contrast',prefs.contrast);
  root.classList.toggle('large',prefs.large);
}
function install(value) {
  state = value;
  prefs = value.prefs;
  apply();
}
async function save(patch) {
  install(await api('save',patch));
  if (view) syncBarPreferences();
}
function navigate(to, extra={}) {
  if (!pages[to]) return;
  clearToast();
  if (release) release();
  release = null;
  repaint = null;
  closeDialog();
  view = to;
  const id = ++epoch;
  document.body.classList.remove('fullscreen');
  chromeUI();
  main.dataset.page = to;
  main.scrollTop = 0;
  main.innerHTML = '<div id="page"></div>';
  main.focus({preventScroll:true});
  Promise.resolve(pages[to]($('#page'), extra, id)).catch(err=>{
    if (id===epoch) $('#page').innerHTML = empty('No se pudo abrir la vista',esc(err.message),link('Volver a Inicio','home'),'info');
  });
}
document.addEventListener('click', async event=>{
  const b = event.target.closest('[data-go],[data-do],[data-doc]');
  if (!b || b.disabled) return;
  try {
    if (b.dataset.go) return navigate(b.dataset.go);
    if (b.dataset.doc) return await readDocument(b.dataset.doc);
    if (actions[b.dataset.do]) await actions[b.dataset.do](b,b.dataset.value);
  } catch (e) {
    if (modal.open) {
      $('.dialog-error',modal)?.remove();
      $('.dialog-body',modal).insertAdjacentHTML('afterbegin',`<div class="dialog-error" role="alert">${note(esc(e.message),'info','warn')}</div>`);
      $('.dialog-body',modal).scrollTop=0;
    } else toast(e.message,true);
  }
});
actions.close = ()=>{
  if(modal.classList.contains('confirm-live')) return actions.cancelLive();
  if(modal.classList.contains('welcome')) return actions.finishWelcome();
  closeDialog();
};
