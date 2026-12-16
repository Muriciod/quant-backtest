const aiAsset = a=>`<span class="row">${coin(a,true)}<b>${a}</b></span>`;
const aiProfit = x=>`<b class="${signClass(x)}">${signed(x)}</b>`;
const aiStamp = t=>`${day(t,false)} · ${time(t)}`;
function aiTable(cols,rows,cls='') {
  return `<div class="scroll-table ${cls}"><table><thead><tr>${cols.map(c=>`<th scope="col">${c}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
}
function aiAmounts(p) {
  return `<div class="ai-numbers">
    ${metric('Cantidad · '+p.asset,num(Math.abs(p.quantity),6))}
    ${metric('Entrada',price(p.entry))}
    ${metric(p.closed?'Salida':'Último cierre',price(p.closed?p.exit:p.mark))}
    ${metric('Stop Loss',price(p.stop))}${metric('Take Profit',price(p.target))}
    ${metric(p.closed?'Riesgo inicial':'Riesgo restante',num(p.closed?p.risk:p.remaining))}
    ${metric('PnL bruto',signed(p.gross),'',signClass(p.gross))}
    ${metric('Comisiones',num(p.fees,3))}${metric('Spread',num(p.spread,3))}
    ${metric('Deslizamiento',num(p.slippage,3))}${metric('Funding',signed(p.funding,3))}
    ${metric('Costos netos',num(p.costs,3))}</div>`;
}
function aiPositions(s) {
  const content=$('#agentContent');
  if(!s.positions?.length) {
    if(!$('#noPositions')) content.innerHTML=`<section id="noPositions" class="panel">${empty('Sin posiciones abiertas',
      'Las propuestas solo se ejecutan si pasan todos los controles en la siguiente apertura habilitada. El agente puede seguir esperando.',
      btn('Ver el panel','agentTab','market','','data-value="panel"'),'market')}</section>`;
    return;
  }
  const key=s.positions.map(p=>p.id).join();
  if(content.querySelector('.ai-positions')?.dataset.key!==key) {
    content.innerHTML=`<div class="stack ai-positions" data-key="${key}">
      <div class="between wrap"><h2>Posiciones virtuales</h2><small>USDT · ${!s.archive&&s.state==='running'?'Actualización al cierre de cada minuto':'Último corte guardado'}</small></div>
      ${s.positions.map(p=>`<section class="panel ai-block">
       <div class="between wrap">
         <div class="row wrap">${aiAsset(p.asset)}<h2>${aiSide(p.side)}</h2><small>${p.id} · ${when(p.opened)}</small></div>
         <div class="row wrap"><span id="aiNet${p.asset}"></span>${s.archive?'':btn('Ver en el gráfico','agentLocate','market','sm',`data-value="${p.asset}"`)}</div>
       </div>
       <div id="aiSize${p.asset}"></div>
       <div class="ai-motive"><b>Entrada</b> ${esc(p.entry_reason)}</div>
       <div id="aiClose${p.asset}"></div>
      </section>`).join('')}
      ${note('El riesgo restante estima cuánto se perdería desde la marca actual hasta el stop con costos. Una apertura con salto puede excederlo.')}
    </div>`;
  }
  for(const p of s.positions) {
    $('#aiNet'+p.asset).innerHTML=`<small>${p.duration} de ${s.config.duration} min</small> · PnL neto ${aiProfit(p.net)}`;
    $('#aiSize'+p.asset).innerHTML=aiAmounts(p);
    $('#aiClose'+p.asset).innerHTML=p.exit_reason?note('Salida pendiente por liquidez. '+esc(ai.setup.reasons[p.exit_reason]),'shield','warn'):'';
  }
}
actions.agentLocate=(_,asset)=>{
  ai.tab='panel';ai.interval='1m';actions.agentAsset(null,asset);
};

function aiExportButtons() {
  return `<div class="row wrap">
     ${btn('Verificar','agentVerify','verified','sm ghost')}
     ${btn('CSV','agentExport','download','sm','data-value="csv"')}
     ${btn('JSON','agentExport','download','sm','data-value="json"')}</div>`;
}
actions.agentExport=(b,format)=>pending(b,async()=>{
  const id=ai.data.id;
  const path=await api('agent_export',{id,format});
  if(view!=='agent') return;
  dialog('Diario exportado',`<div class="stack">
   <p>Se creó una copia ${format.toUpperCase()} de la sesión sintética ${esc(id.slice(0,8))}. La copia incluye los cortes confirmados al iniciar la lectura.</p>
   <p class="ai-copy" tabindex="0">${esc(path)}</p></div>`,'wide',btn('Listo','close','','primary'));
});
actions.agentVerify=b=>pending(b,async()=>{
  const {frames,hash}=await api('agent_verify',{id:ai.data.id});
  if(view!=='agent') return;
  dialog('Integridad del diario',`<div class="stack">
   ${note(`Se comprobaron ${num(frames,0)} cortes consecutivos y su cadena SHA-256.`,'verified')}
   <p>Huella del último corte verificado</p><p class="ai-copy" tabindex="0">${esc(hash)}</p>
   <p>La comprobación detecta alteraciones accidentales. La huella se guarda localmente y no certifica el origen del archivo.</p></div>`);
});

function aiTradeRow(t) {
  return `<tr><td>${aiAsset(t.asset)}</td><td>${aiSide(t.side)}</td>
    <td>${aiStamp(t.closed)}</td><td>${t.duration} min</td>
    <td>${price(t.entry)}</td><td>${price(t.exit)}</td><td>${num(t.costs)}</td>
    <td>${aiProfit(t.net)}</td>
    <td>${btn('Ver operación','tradeDetail','market','text',aiRef(t))}</td></tr>`;
}
function aiEventRow(e) {
  return `<tr class="${e.action}"><td><span>${aiStamp(e.time)}</span><small> · #${e.seq}.${e.index}</small></td>
    <td>${e.asset?aiAsset(e.asset):'Sesión'}</td><td><b>${aiReason(e)}</b>${advanced()?`<small class="ai-code">${esc(e.action)}</small>`:''}</td>
    <td class="ai-message">${esc(e.reason)}${isNum(e.net)?' '+aiProfit(e.net)+' USDT.':''}</td>
    <td>${btn('Explicar','agentWhy','info','text',aiRef(e))}</td></tr>`;
}
async function aiList(kind=ai.tab==='history'?'trades':'events',pages=[]) {
  const content=$('#agentContent'), id=ai.data.id, history=kind==='trades';
  if(!id) {
    content.innerHTML=`<section class="panel">${empty(history?'Todavía no hay operaciones':'El diario comienza con la sesión',
      'Al iniciar, cada decisión se guarda en este equipo. Podés consultar también tus demostraciones anteriores.',
      btn('Ver sesiones','agentTab','clock','','data-value="sessions"'),'research')}</section>`;
    return;
  }
  const token=++ai.listRequest;
  ai.listAt=ai.data.seq;
  const {rows,before}=await api('agent_page',{id,kind,before:pages.at(-1)??null});
  if(!content.isConnected||token!==ai.listRequest||!['history','journal'].includes(ai.tab)) return;
  ai.listKind=kind;
  ai.listPages=pages;
  ai.next=before;
  const cols=history?['Mercado','Sentido','Cierre UTC','Duración','Entrada','Salida','Costos','PnL neto','Detalle']:
    ['Hora UTC · registro','Mercado','Decisión','Motivo','Detalle'];
  const body=rows.length?aiTable(cols,rows.map(history?aiTradeRow:aiEventRow).join(''),'ai-scroll'):
    empty(history?'Sin operaciones cerradas':kind==='rejects'?'Sin rechazos':'Sin registros',
      history?'Los cierres aparecerán acá con sus costos y resultado neto.':'Los registros se conservan aunque no haya operaciones.','','research');
  content.innerHTML=`<section class="panel ai-ledger">
    <div class="panel-head wrap">
      <div class="row wrap"><h2>${history?'Operaciones cerradas':'Diario de decisiones'}</h2>
      ${history?'':choices({events:'Todas',rejects:'Rechazos'},kind,'agentFilter','Filtrar decisiones')}
      ${btn('Actualizar','agentFilter','reset','text',`id="agentNewRows" data-value="${kind}" ${ai.data.seq>ai.listAt?'':'hidden'}`)}</div>
      ${aiExportButtons()}
    </div>
    ${body}
    <div class="between wrap ai-pager"><small>${id.slice(0,8)} · ${aiModel(ai.data.config)} · ${history?'USDT virtuales':'Más recientes primero'}</small>
    <div class="row">
      ${ibtn('Más recientes','agentPrevious','left',pages.length?'':'disabled')}
      <span>Página ${pages.length+1}</span>${ibtn('Anteriores','agentNext','right',before==null?'disabled':'')}
    </div></div>
  </section>`;
}
actions.agentFilter=(_,kind)=>aiList(kind);
actions.agentNext=()=>aiList(ai.listKind,[...ai.listPages,ai.next]);
actions.agentPrevious=()=>aiList(ai.listKind,ai.listPages.slice(0,-1));

async function aiSessions(offset=0) {
  const content=$('#agentContent'), token=++ai.listRequest, busy=aiActive(ai.data);
  const rows=await api('agent_sessions',{offset});
  if(!content.isConnected||token!==ai.listRequest||ai.tab!=='sessions') return;
  const body=rows.map(s=>{
    if(s.damaged) return `<tr><td>${esc(s.id.slice(0,8))}</td><td colspan="7" class="negative">No se pudo comprobar la integridad de la sesión.</td></tr>`;
    const c=s.config, a=s.account;
    const state=s.interrupted?'Interrumpida':s.state==='stopped'?'Detenida':aiStates[s.state];
    return `<tr><td>${when(s.created)}<small class="ai-code">${s.id.slice(0,8)}</small></td>
      <td>${aiModel(c)}<small class="ai-code">v${esc(s.model.version)} · ${aiScenarios[c.scenario]} · Semilla ${c.seed}</small></td>
      <td>${state}</td><td data-label="Capital">${num(a.initial)}</td><td data-label="Cierres">${num(a.closed,0)}</td>
      <td data-label="PnL neto">${aiProfit(a.net)}</td><td data-label="Caída máx.">${pc(a.max_drawdown)}</td>
      <td>${btn('Abrir','agentOpen','right','text',`data-value="${s.id}" ${busy?'disabled':''}`)}</td></tr>`;
  }).join('');
  content.innerHTML=`<section class="panel ai-ledger">
    <div class="panel-head wrap"><div class="row wrap"><h2>Sesiones locales</h2>${synthetic()}</div>
    ${btn('Actualizar','agentSessions','reset','text','data-value="0"')}</div>
    ${busy?note('Esta lista es una instantánea. Detené la demostración para consultar otra sesión. La cuenta activa sigue visible arriba.'):''}
    ${body?aiTable(['Inicio real UTC','Motor y escenario','Estado','Capital','Cierres','PnL neto','Caída máx.','Detalle'],body,'ai-scroll ai-sessions'):
      empty('Sin sesiones en esta página','Cada nueva demostración se guarda de forma independiente.','','clock')}
    <div class="between wrap ai-pager"><small>USDT virtuales · Cada fila corresponde a una configuración independiente.</small>
      <div class="row">${ibtn('Más recientes','agentSessions','left',`data-value="${offset-30}" ${offset?'':'disabled'}`)}
      <span>Página ${offset/30+1}</span>${ibtn('Anteriores','agentSessions','right',`data-value="${offset+30}" ${rows.length===30?'':'disabled'}`)}</div></div>
    </section>`;
}
actions.agentSessions=(_,value)=>aiSessions(+value);
actions.agentOpen=(b,id)=>pending(b,async()=>{
  const s=await api('agent_archive',{id,asset:ai.asset});
  if(!b.isConnected||ai.busy||aiActive(ai.data)) return;
  clearToast();
  ai.archive=s;ai.tab='results';await aiRefresh(true);
});
