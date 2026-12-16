const statusWords={idle:'Detenido',starting:'Iniciando',running:'En captura',stopping:'Cerrando archivos',stopped:'Finalizado',error:'Error'};
const msgWords={depthUpdate:'Cambios del libro',snapshot:'Foto del libro',bookTicker:'Mejor punta',aggTrade:'Operaciones',markPriceUpdate:'Precio de marca',openInterest:'Interés abierto'};
let liveView=false, selectedSeconds, liveTimer, liveChanges=0;
const running=s=>s && ['running','starting','stopping'].includes(s.state);
function liveStatus(s) {
  const active=running(s);
  const lost=s.state==='running' && (s.stale||!s.assets.every(a=>a.synced));
  const state=lost?'Sin sincronización':statusWords[s.state];
  const warning=lost || s.state==='error' || s.state==='running' && s.clock_ok!==true;
  const elapsed=active||s.state==='stopped'?num(s.elapsed,1)+' de '+s.seconds+' s':'Sin captura activa';
  const current=s.state==='idle';
  return `<div class="between wrap"><h2 class="${warning?'warn-text':active?'positive':''}">${state}</h2>
    <span class="label">${elapsed}</span></div>
    ${active?`<progress aria-label="Duración de la demostración" value="${Math.min(s.elapsed,s.seconds)}" max="${s.seconds}"></progress>`:''}
    ${note(esc(current?'Solo se conecta cuando confirmás una demostración.':s.message),warning?'shield':'info',warning?'warn':'')}
    <div class="metrics monitor-metrics">
      ${metric('Mensajes recibidos',current?'—':num(s.received,0))}
      ${metric('Espacio usado',current?'—':bytes(s.bytes))}
      ${metric('Espacio libre',bytes(s.free),s.free==null?'Se revisa antes de iniciar':'En la unidad de destino')}
      ${metric('Reloj',s.clock_ok==null?'Sin verificar':s.clock_ok?'En tolerancia':'Fuera de tolerancia','',s.clock_ok===false?'warn-text':'')}
    </div>
    ${s.path?`<div><small>Carpeta de la sesión</small><div class="path">${esc(s.path)}</div></div>`:''}`;
}
function liveAsset(a,s) {
  const symbol=a.symbol.replace('USDT','');
  const active=running(s);
  const valid=active && a.synced && isNum(a.bid) && isNum(a.ask);
  const tag=!active?'Sin transmisión':valid?'Libro sincronizado':a.synced?'Esperando puntas actuales':'Sin sincronización L2';
  const fields=Object.entries(a.latest).sort((a,b)=>b[1]-a[1]).slice(0,7);
  const vol=v=>isNum(v)?num(v,4,true):'—';
  return `<section class="panel inset stack">
    <div class="between wrap"><div class="row">${coin(symbol)}<h2>${symbol}/USDT</h2></div>
    <span class="small ${active?valid?'positive':'warn-text':'muted'}">${tag}</span></div>
    <div class="flow-metrics">
      ${metric('Compra',price(a.bid),'USDT')}
      ${metric('Venta',price(a.ask),'USDT')}
      ${metric(term('Spread'),num(a.spread,4),'pb')}
      ${metric(term('OBI'),pc(a.obi,1),'10 pb')}
      ${metric(term('CVD'),vol(a.cvd),symbol)}
      ${metric(term('Open Interest'),vol(a.oi),symbol)}
    </div>
    <hr>
    ${valid?depthLevels(a,symbol):note('Se ocultan las puntas y la profundidad cuando el libro no está actualizado.')}
    ${advanced()?`<div class="flow-metrics">
      ${metric('Mensajes/s',active?num(a.messages_s,1):'—')}${metric('Resincronizaciones',s.updated_us?num(a.resyncs,0):'—')}${metric('Segundos ausentes',s.updated_us?num(a.missing_seconds,0):'—')}
      ${metric('Desfase medio',num(a.mean_lag_ms,1),'ms')}${metric('Compras ejecutadas',vol(a.buy),symbol)}${metric('Ventas ejecutadas',vol(a.sell),symbol)}
    </div>`:''}
    <h3>Últimos mensajes</h3>
    ${fields.length?`<div class="log-list">${fields.map(([k,t])=>`<div class="between"><span>${esc(msgWords[k]||k)}</span><small>${time(t/1000,true)} UTC</small></div>`).join('')}</div>`:'<p>Todavía no se recibieron mensajes.</p>'}
  </section>`;
}
function showLiveState(s) {
  if(!$('#liveStatus')) return;
  const active=running(s);
  $('#liveStatus').innerHTML=liveStatus(s);
  $('#demoSeconds').disabled=Boolean(active);
  $('#demoSeconds').value=active?s.seconds:selectedSeconds;
  $('#preview').disabled=Boolean(active);
  $('#stopDemo').disabled=!active || s.state==='stopping';
  $('#changeStore').disabled=Boolean(active);
  $('#liveAssets').innerHTML=liveView?s.assets.map(a=>liveAsset(a,s)).join(''):'';
  const issues=s.errors?.map(e=>`<div>${time(e.received_us/1000,true)} UTC · ${esc(e.symbol)} · ${esc(e.error)}</div>`);
  $('#liveErrors').innerHTML=issues?.length?`<div class="panel inset stack"><h3>Incidencias</h3><div class="log-list">${issues.join('')}</div></div>`:'';
  $('#liveHistory').innerHTML=s.history.length?`<div class="panel inset stack"><h3>Demostraciones en esta sesión</h3>
    <div class="log-list">${s.history.map(x=>`<div class="between wrap"><span>${esc(x.message)}</span>
      <span class="label">${num(x.elapsed,1)} s · ${num(x.received,0)} mensajes · ${bytes(x.bytes)}</span></div>`).join('')}</div></div>`:'';
}
function acceptStatus(s) {
  activeStatus=s;
  clearTimeout(liveTimer);
  if(view==='agent'&&ai.mode==='observer') {
    aiRefresh();
    return;
  }
  updateService();
  if(view==='live') showLiveState(s);
  if(running(s)) liveTimer=setTimeout(()=>refreshLive().catch(e=>toast(e.message,true)),1000);
}
async function refreshLive() {
  const seq=++liveChanges;
  const status=await api('status');
  if (seq===liveChanges) acceptStatus(status);
}
actions.refreshLive=b=>pending(b,refreshLive);
actions.preview=b=>pending(b,async()=>{
  const id=epoch;
  const plan=await api('preview',{seconds:selectedSeconds});
  if(id!==epoch) {await api('stop');return;}
  dialog('Confirmar captura pública',`<div class="stack">
    ${note('Se conectará a Binance USDⓈ-M para recibir información pública y guardarla en tu equipo.','live')}
    <dl class="facts">${fact('Activos',plan.symbols.join(' · '))}${fact('Duración',plan.seconds+' segundos')}
    ${fact('Perfil',plan.profile)}${fact('Cuota de la demo',bytes(plan.limit))}${fact('Reserva mínima',bytes(plan.reserve))}
    ${fact('Espacio libre',bytes(plan.free))}</dl>
    <div><b>Directorio nuevo</b><div class="path">${esc(plan.path)}</div></div>
    <p>La demo se detiene al alcanzar el tiempo o los límites de espacio. Los archivos se conservan. No se inicia la campaña L2I-01.</p>
   </div>`,'confirm-live wide',btn('Cancelar','cancelLive','','ghost')+btn('Confirmar e iniciar','startLive','play','primary',`data-value="${plan.seconds}"`));
});
actions.cancelLive=async ()=>{closeDialog();await api('stop');};
actions.startLive=(b,seconds)=>pending(b,async()=>{
  if(!modal.open||!modal.classList.contains('confirm-live')) return;
  ++liveChanges;
  const status=await api('capture',{seconds:Number(seconds)});
  closeDialog();
  liveView=true;
  liveLayout();
  acceptStatus(status);
});
actions.stopLive=async b=>{
  ++liveChanges;
  const status=await pending(b,()=>api('stop'));
  if(status) acceptStatus(status);
};
function liveLayout() {
  if(!$('#liveConfig')) return;
  $('#liveConfig').hidden=liveView;
  $('#liveAssets').hidden=!liveView;
  $('#liveColumns').classList.toggle('viewer',liveView);
  $('#viewer').innerHTML=liveView?icon('settings')+'Configurar demo':icon('market')+'Abrir visor';
  $('#viewer').setAttribute('aria-pressed',String(liveView));
  if(activeStatus) showLiveState(activeStatus);
}
actions.viewer=()=>{liveView=!liveView;liveLayout();};
pages.live=async (el,extra)=>{
  if(!extra.resume) {liveView=Boolean(running(activeStatus));selectedSeconds=prefs.seconds;}
  el.innerHTML=`${heading('Monitor en vivo','Demostración pública de BTC y ETH. Sin cuenta, sin órdenes y sin inicio automático.',ibtn('Consultar estado','refreshLive','restart')+btn('Abrir visor','viewer','market','','id="viewer"'))}
   <div id="liveColumns">
     <section id="liveConfig" class="panel inset stack">
       <h2>Configurar demostración</h2>
       <div class="row">${coin('BTC',true)}<b>BTC/USDT</b> ${coin('ETH',true)}<b>ETH/USDT</b></div>
       <label class="field">Duración<select id="demoSeconds">${options({30:'30 segundos',60:'60 segundos'},selectedSeconds)}</select></label>
       <dl class="facts">${fact('Perfil','RESEARCH · Binance USDⓈ-M')+fact('Límite','64 MiB por captura')+fact('Reserva','4 GiB libres como mínimo')}</dl>
       <div><div class="between"><b>Destino local</b>${btn('Elegir','chooseFolder','folder','text','id="changeStore" data-value="storage"')}</div>
         <div class="path">${esc(state.folders.storage)}\\QuantTerminal-demo</div></div>
       ${btn('Revisar e iniciar demo','preview','play','primary','id="preview" disabled')}
     </section>
     <section class="panel inset stack monitor-state">
       <div class="between wrap"><h2>Estado del monitor</h2>${btn('Detener captura','stopLive','stop','danger','id="stopDemo" disabled')}</div>
       <hr><div id="liveStatus" class="stack" aria-live="polite">${loading('Consultando estado…')}</div>
     </section>
   </div>
   <div id="liveAssets" class="form-grid"></div>
   <div id="liveErrors"></div>
   ${note('Las órdenes visibles pueden cambiar antes de ejecutarse. El visor oculta datos desactualizados. Las capturas son breves, independientes de L2I-01 y se guardan fuera de Git y OneDrive.','verified')}
   <div id="liveHistory"></div>`;
  $('#demoSeconds').onchange=e=>selectedSeconds=Number(e.target.value);
  liveLayout();await refreshLive();
};
