function aiDistribution(s) {
  const bands=s.stats.distribution, threshold=num(s.account.initial/1000,3);
  const labels=[`≤ −${threshold}`,'Pérdida menor','Sin cambio','Ganancia menor',`≥ +${threshold}`];
  return `<div class="ai-bands">${bands.map((n,i)=>`<div class="row">
    <span>${labels[i]}</span><progress class="band-${i}" aria-label="${labels[i]}" value="${n}" max="${Math.max(1,...bands)}"></progress>
    <b>${num(n,0)}</b></div>`).join('')}</div>`;
}
function aiByAsset(stats) {
  const rows=assets.map(a=>{
    const r=stats.by_asset[a];
    return `<tr><td>${aiAsset(a)}</td><td>${r?.count||0}</td>
      <td>${r?pc(r.wins/r.count,1):'—'}</td><td>${r?aiProfit(r.net):'—'}</td></tr>`;
  }).join('');
  return aiTable(['Activo','Cierres','Aciertos','Neto'],rows);
}
function aiResults(s) {
  const {account:a,config:c,stats:t}=s;
  const content=$('#agentContent');
  if(!a) {
    content.innerHTML=`<section class="panel">${empty('Todavía no hay resultados','Iniciá una demostración o abrí una sesión anterior para ver su análisis por separado.',
      btn('Ver sesiones','agentTab','clock','','data-value="sessions"'),'lab')}</section>`;
    return;
  }
  if(!$('#aiResults')) {
    content.innerHTML=`<div class="stack" id="aiResults">
      <div class="between wrap">
        <div class="row wrap">${synthetic()}<b>${aiModel(c)}</b><span class="label">${aiScenarios[c.scenario]} · Semilla ${c.seed} · ${s.id.slice(0,8)}</span></div>
        ${aiExportButtons()}
      </div>
      ${note('Solo describe esta sesión ficticia. Con pocos cierres las métricas son inestables. Ningún resultado demuestra rentabilidad futura.','shield')}
      <div class="ai-curves">
        ${['Capital virtual · USDT','Caída desde el máximo'].map((title,i)=>`<section class="panel">
          <div class="panel-head wrap"><h2>${title}</h2><span class="label" id="aiLine${i}"></span></div>
          <div class="canvas-wrap"><canvas id="aiCurve${i}" tabindex="0" aria-label="${title}. Explorá con las flechas."></canvas>
          <small class="ai-no-curve">Esperando el siguiente corte</small></div>
        </section>`).join('')}
      </div>
      <section class="panel ai-block"><div class="ai-numbers" id="aiPerformance"></div>
       <div class="ai-numbers" id="aiCosts"></div></section>
      <div class="ai-breakdown">
        <section class="panel"><div class="panel-head"><h2>Operaciones por activo</h2></div><div id="aiByAsset"></div></section>
        <section class="panel ai-block"><h2>Distribución neta</h2><div id="aiDistribution"></div><small>Por operación cerrada. El corte de cada extremo es el 0,1 % del capital inicial en USDT.</small></section>
        <section class="panel ai-block"><h2 id="aiRejectCount"></h2><div id="aiRejects"></div>${btn('Ver en el diario','agentRejects','research','text')}</section>
      </div>
      <p class="small" id="aiResultMeta"></p>
    </div>`;
  }
  $('#aiPerformance').innerHTML=
    metric('PnL bruto',signed(a.gross),'',signClass(a.gross))+
    metric('PnL neto',signed(a.net),'',signClass(a.net))+
    metric('Retorno ficticio',pc(a.net/a.initial),'',signClass(a.net))+
    metric('Caída máxima',pc(a.max_drawdown))+
    metric(term('Win Rate','Aciertos'),pc(t.win_rate,1))+
    metric(term('Profit Factor'),aiValue(t.profit_factor))+
    metric(term('Expectancy','Media por cierre'),aiValue(t.expectancy))+
    metric('Ganancia media',aiValue(t.average_win))+
    metric('Pérdida media',aiValue(t.average_loss))+
    metric('Racha ganadora',num(t.win_streak,0))+
    metric('Racha perdedora',num(t.loss_streak,0))+
    metric('Duración media',isNum(t.mean_duration)?num(t.mean_duration,1)+' min':'—');
  $('#aiCosts').innerHTML=metric('Comisiones',num(a.fees,3))+metric(term('Spread'),num(a.spread,3))+
    metric(term('Slippage'),num(a.slippage,3))+metric(term('Funding'),signed(a.funding,3))+
    metric('Costos netos',num(a.costs,3))+metric('Cierres',num(a.closed,0));
  $('#aiDistribution').innerHTML=aiDistribution(s);
  $('#aiByAsset').innerHTML=aiByAsset(t);
  const counts=Object.entries(t.rejections).sort((a,b)=>b[1]-a[1]);
  $('#aiRejectCount').textContent=`Rechazos · ${counts.reduce((sum,[,n])=>sum+n,0)}`;
  $('#aiRejects').innerHTML=counts.length?counts.map(([k,n])=>`<div class="between"><span>${esc(ai.setup.reasons[k])}</span><b>${n}</b></div>`).join(''):'Sin rechazos registrados.';
  $('#aiResultMeta').textContent=`Sesión ${s.id} · Corte ${s.seq} · ${when(s.time)}. La cuenta y las curvas incluyen posiciones abiertas. Las estadísticas de operaciones usan solo cierres. ${s.seq+1>s.curve.length?'Las curvas están muestreadas. Los cálculos usan todos los cortes.':''}`;
  if(s.curve.length<2) return;
  for(const e of $$('.ai-no-curve')) e.hidden=true;
  for(const i of [0,1]) {
    const canvas=$('#aiCurve'+i);
    if(ai.graphs[i]) {ai.graphs[i].update(s.curve);continue;}
    const get=r=>i?(r[2]?-r[2]:0):r[1];
    const format=v=>i?pc(v,3):num(v);
    ai.graphs.push(trend(canvas,s.curve,{
      get,format,axis:r=>aiStamp(r[0]),color:i?'sell':'teal',baseline:i?0:a.initial,
      onFocus:r=>{ $('#aiLine'+i).textContent=`${aiStamp(r[0])} · ${format(get(r))}`; }
    }));
  }
}
actions.agentRejects=()=>{
  ai.tab='journal';
  $$('[data-do=agentTab]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.value==='journal'));
  aiDestroy();
  main.scrollTop=0;
  return aiList('rejects');
};
