// El reloj corre en Python. La ventana solo solicita proyecciones del último corte confirmado.
const ai = {
  mode:'demo', asset:'BTC', interval:'1m', tab:'panel', layers:['ema','v'],
  auto:true, request:0, listRequest:0, graphs:[], config:null, archive:null, data:null,
};
const aiScenarios={mixed:'Mixto',bull:'Alcista',bear:'Bajista',range:'Lateral',volatile:'Volátil',quiet:'Sin movimiento'};
const aiModes={demo:'Demostración',observer:'Observador',paper:'Paper Trading'};
const aiStates={idle:'Detenido',running:'Activo',paused:'En pausa',stopped:'Detenido',error:'Error'};
const aiSteps={'1m':1,'5m':5,'15m':15,'1h':60,'4h':240,'1d':1440};
const aiLabels={WAIT:'Espera',WATCH:'Seguimiento',HOLD:'Mantiene',ENTER_LONG:'Largo',ENTER_SHORT:'Corto',EXIT:'Cierre',REJECT:'Rechazo',PAUSE:'Pausa'};
const aiActive = s=>!s?.archive && ['running','paused'].includes(s?.state);
const aiClock = seconds=>[Math.floor(seconds/3600),Math.floor(seconds/60)%60,Math.floor(seconds)%60].map(n=>String(n).padStart(2,'0')).join(':');
const aiValue = (n,d=2)=>isNum(n)?num(n,d):'—';
const aiChange = n=>isNum(n)?signed(n/100,n!==0&&Math.abs(n)<.5?4:2)+' %':'—';
const aiSide = n=>n===1?'Long':'Short';
const aiSelection=()=>({asset:ai.asset,interval:ai.interval});
const aiModel = c=>c.model==='rules'?'Reglas · Donchian':'Modelo · Regresión logística';
async function aiBadge() {
  clearTimeout(ai.badgeTimer);
  const box=$('#aiBadge');
  if(view==='agent'||!box||!ai.started) return;
  try {
    const s=await api('agent_status');
    if(!box.isConnected) return;
    const active=aiActive(s);
    ai.started=active||s.state==='error';
    box.hidden=!ai.started;
    if(!ai.started) return;
    const label=`Demo · ${aiStates[s.state]}`;
    if(!box.childElementCount) {
      box.innerHTML=`<button data-go="agent" id="aiBadgeLink">${icon('agent',17)}<b></b><span></span></button>`+
        ibtn('Detener el agente virtual','agentStop','stop');
    }
    $('#aiBadgeLink b').textContent=label;
    $('#aiBadgeLink span').textContent=`${s.positions} pos. · Caída ${pc(s.drawdown)}`;
    $('#aiBadgeLink').title=label+' · '+(s.problem?ai.setup.reasons[s.problem]:$('#aiBadgeLink span').textContent);
    $('#aiBadgeLink').className=s.problem||s.state==='error'?'warn-text':'accent';
    $('[data-do=agentStop]',box).hidden=!active;
    if(!active) return;
  } catch(e) {
    if(!box.isConnected) return;
    toast(e.message,true);
  }
  ai.badgeTimer=setTimeout(aiBadge,document.hidden?5000:1500);
}
function aiDestroy() {
  ai.graphs.forEach(g=>g.destroy());
  ai.graphs=[];
  ai.chart=null;
}
function aiRepaint() {
  ai.graphs.forEach(g=>g.paint());
  ai.detailChart?.paint();
}
modal.addEventListener('close',()=>{ai.detailChart?.destroy();ai.detailChart=null;});

function aiBase(s) {
  const c=s.config, live=aiActive(s);
  const demo=ai.mode==='demo', disabled=live?'disabled':'';
  const archived=s.archive;
  const status=archived?(s.state==='stopped'?'Guardada':'Interrumpida'):aiStates[s.state];
  const configBtn=btn(live||archived?'Límites':'Configurar','agentConfig','settings');
  const blocked=s.state==='paused'&&['daily','drawdown','exposure'].includes(s.problem);
  const runButton=btn(s.state==='paused'?'Reanudar':s.id?'Nueva sesión':'Iniciar','agentStart','play','primary',`id="agentStart" ${blocked?'disabled':''}`);
  const pause=btn('Pausar','agentPause','pause','','id="agentPause"');
  const stop=btn('Detener','agentStop','stop','danger',`id="agentStop" ${live?'':'disabled'} title="Parada general. Cancela entradas y solicita el cierre de todas las posiciones virtuales."`);
  const mode=`<select aria-label="Modo de funcionamiento" id="agentMode" ${disabled}>${options(aiModes,ai.mode)}</select>`;
  const controls=archived?configBtn+btn('Volver al agente','agentReturn','left','primary'):
    mode+(demo?configBtn+(s.state==='running'?pause:runButton)+stop:'');
  const summary=archived?`${when(s.created)} · ${esc(s.id.slice(0,8))} · Solo lectura · ${num(s.seal.frames,0)} cortes verificados`:
    demo?`${icon('screen',15)} Local · Sin conexión externa <i></i>${aiModel(c)} <i></i>${aiScenarios[c.scenario]} · ${c.speed} min/s`:
    ai.mode==='observer'?'Información pública descriptiva · Solo lectura':'Evaluación prospectiva sobre mercados reales';
  const tabs=archived?{results:'Resultados',...(s.positions.length?{positions:'Posiciones'}:{}),history:'Historial',journal:'Diario',sessions:'Sesiones'}:
    {panel:'Panel',positions:'Posiciones',history:'Historial',journal:'Diario',results:'Resultados',sessions:'Sesiones'};
  const alert=s.warning || (s.problem ? ai.setup.reasons[s.problem]+(blocked?' Detené esta sesión para volver a empezar.':'') : '') ||
    (s.state==='stopped'&&s.positions?.length?'Quedaron posiciones congeladas por falta de liquidez. Revisá Posiciones y el diario.':'')||
    (archived && status==='Interrumpida'?'Sesión interrumpida. Se conserva el último corte confirmado. Las posiciones no se reanudan.':'');
  $('#page').innerHTML=`<div class="agent-top">
    <div class="stack"><div class="row wrap"><h1>${archived?'Sesión guardada':'Agente IA'}</h1>
      ${demo?`<span role="status" class="agent-state ${archived?'archive':s.state}" id="agentStatus">${status}</span>
      ${archived?'':`<span class="agent-timer" id="agentElapsed">${aiClock(s.elapsed||0)}</span>`}`:''}</div>
    <div class="agent-sub">${summary}</div></div>
    <div class="row wrap agent-actions">${controls}</div></div>
    ${alert&&demo?`<div class="agent-alert" role="alert">${note(esc(alert),'shield','warn')}</div>`:''}
    ${demo?`<div class="panel agent-account" id="agentAccount"></div>
    <div class="between wrap agent-menu">${choices(tabs,ai.tab,'agentTab','Vistas del agente','tabs')}
     <button type="button" data-do="agentConfig" id="riskState" class="risk-state"></button></div>`:''}
    <div id="agentContent"></div>`;
  if($('#agentMode')) $('#agentMode').onchange=e=>{
    clearToast();
    ai.mode=e.target.value; ai.tab='panel'; ai.archive=null;
    aiRefresh(true);
  };
}
function aiAccount(s) {
  const a=s.account||{initial:s.config.capital,equity:s.config.capital,available:s.config.capital,
    realized:0,unrealized:0,drawdown:0,closed:0,costs:0,exposure:0};
  const box=$('#agentAccount');
  box.innerHTML=metric(`${term('Equity')} · USDT virtuales`,num(a.equity))+
    metric('Capital inicial',num(a.initial))+metric('Disponible',num(a.available))+
    metric(term('PnL','PnL realizado'),signed(a.realized),'',signClass(a.realized))+
    metric('PnL abierto',signed(a.unrealized),'',signClass(a.unrealized))+
    metric(term('Drawdown','Caída actual'),pc(a.drawdown))+metric('Cierres',num(a.closed,0))+
    metric('Costos netos',num(a.costs));
  const risk=$('#riskState');
  risk.classList.toggle('warning',!!s.problem || s.state==='error');
  risk.innerHTML=icon('verified',16)+(s.problem||s.state==='error'?'Riesgo · Revisar':`Riesgo · ${pc(a.exposure/a.equity,1)} expuesto`);
  const b=$('[data-do=agentTab][data-value=positions]');
  if(b) b.innerHTML=`Posiciones <span>${s.positions?.length||0}</span>`;
  if($('#agentElapsed')) $('#agentElapsed').textContent=aiClock(s.elapsed||0);
}

function aiRender(s, full) {
  const old=ai.data;
  if(ai.mode==='demo'&&!s.archive) ai.started=aiActive(s)||s.state==='error';
  full=full||!old||s.id!==old.id||s.state!==old.state||s.problem!==old.problem||s.warning!==old.warning;
  ai.data=s;
  if(full) {
    aiDestroy();
    aiBase(s);
  }
  if(ai.mode!=='demo') return aiPublic(s);
  aiAccount(s);
  if(full) aiShowTab();
  else if(ai.tab==='panel') aiPanel(s);
  else if(ai.tab==='positions') aiPositions(s);
  else if(ai.tab==='results') aiResults(s);
  else if(['history','journal'].includes(ai.tab)&&aiActive(s)) {
    const b=$('#agentNewRows');
    if(b && s.seq>ai.listAt) b.hidden=false;
  }
  if(!full && s.state==='running') {
    const e=s.events.find(x=>x.seq>old.seq&&['exit','fill'].includes(x.phase));
    if(e && $('#aiNotice')) {
      const notice=$('#aiNotice');
      notice.textContent=`${time(e.time)} · ${e.asset} · ${e.phase==='fill'?'Entrada virtual '+aiSide(e.estimate.side):'Cierre '+signed(e.net)+' USDT'}`;
      aiFlash(notice);
      clearTimeout(ai.noticeTimer);
      ai.noticeTimer=setTimeout(()=>{notice.textContent='';},4200);
    }
  }
}

async function aiRefresh(full=false) {
  if(view!=='agent') return;
  clearTimeout(ai.timer);
  const request=++ai.request, current=()=>request===ai.request&&view==='agent';
  try {
    let s;
    if(ai.mode==='observer') {
      ++liveChanges;
      clearTimeout(liveTimer);
      s=await api('agent_observe');
    }
    else if(ai.mode==='paper') s={state:'locked'};
    else if(ai.archive) s=ai.archive;
    else {
      s=await api('agent_state',{...aiSelection(),since:full?null:ai.data?.revision});
      if(!current()) return;
      if(s.unchanged) {
        if($('#agentElapsed')) $('#agentElapsed').textContent=aiClock(s.elapsed);
        return;
      }
      if(s.state==='idle'||(ai.draft&&!aiActive(s))) {
        ai.config??=ai.setup.defaults;
        s=await api('agent_preview',{...aiSelection(),config:ai.config});
      } else {
        ai.config=s.config;
        const first=s.positions?.[0]?.asset;
        if(ai.tab==='panel' && ai.auto && first && first!==ai.asset && !s.positions.some(p=>p.asset===ai.asset)) {
          ai.asset=first;
          s=await api('agent_state',aiSelection());
          full=true;
        }
      }
    }
    if(current()) aiRender(s,full);
  } catch(e) {
    if(current()) {
      toast(e.message,true);
      if(!$('#agentContent')) $('#page').innerHTML=empty('No se pudo leer el agente',esc(e.message),link('Volver al agente','agent'));
    }
  } finally {
    if(current() && (ai.mode==='observer'?running(ai.data):aiActive(ai.data))) {
      ai.timer=setTimeout(()=>aiRefresh(),ai.mode==='observer'?1000:document.hidden?2500:430);
    }
  }
}
function aiShowTab() {
  ++ai.listRequest;
  aiDestroy();
  const s=ai.data;
  $('#agentContent').replaceChildren();
  if(ai.tab==='panel') aiPanel(s);
  if(ai.tab==='positions') aiPositions(s);
  if(ai.tab==='journal'||ai.tab==='history') aiList().catch(e=>toast(e.message,true));
  if(ai.tab==='results') aiResults(s);
  if(ai.tab==='sessions') aiSessions().catch(e=>toast(e.message,true));
}
actions.agentTab=(_,name)=>{
  ai.tab=name;
  $$('[data-do=agentTab]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.value===name));
  aiShowTab();
};
async function aiCommand(b,cmd) {
  if(ai.busy) return;
  ai.busy=true;
  if($('#agentMode')) $('#agentMode').disabled=true;
  clearTimeout(ai.timer);
  ++ai.request;
  try {
    const args=cmd==='start'?{mode:'demo',config:ai.config}:{};
    const result=await pending(b,()=>api('agent_'+cmd,args));
    ai.started=aiActive(result)||result?.state==='error';
    ai.draft=false;
    if(cmd==='start') {clearToast();ai.tab='panel';ai.archive=null;ai.auto=true;}
    if(cmd==='stop'&&result.state==='stopped') toast('Sesión detenida. Podés volver a abrirla en Sesiones.');
    if(result.state==='error') toast(result.warning,true);
  } finally {
    ai.busy=false;
    if(view==='agent'&&ai.mode==='demo') await aiRefresh(true);
    else {
      if(!ai.started&&$('#aiBadge')) $('#aiBadge').hidden=true;
      aiBadge();
    }
  }
}
actions.agentStart=b=>aiCommand(b,ai.data?.state==='paused'?'resume':'start');
actions.agentPause=b=>aiCommand(b,'pause');
actions.agentStop=b=>aiCommand(b,'stop');
actions.agentReturn=()=>{ai.archive=null;ai.tab='panel';aiRefresh(true);};
pages.agent=async (el,extra,id)=>{
  el.innerHTML=loading('Preparando el agente local…');
  release=()=>{
    clearTimeout(ai.timer);++ai.request;aiDestroy();
    if(ai.mode==='observer') refreshLive().catch(e=>toast(e.message,true));
  };
  repaint=aiRepaint;
  ai.setup??=await api('agent_setup');
  if(id!==epoch) return;
  if(!extra.resume) {
    ai.archive=null;ai.tab='panel';ai.mode='demo';
  }
  await aiRefresh(true);
};
