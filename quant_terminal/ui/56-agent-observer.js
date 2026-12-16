function aiPublic(s) {
  const root=$('#agentContent');
  if(ai.mode==='paper') {
    root.innerHTML=`<section class="panel inset stack ai-locked">
      <div class="row wrap">${tag('Sin habilitar','waiting')}<h2>Paper Trading en mercados reales</h2></div>
      <h3>Pendiente de habilitación científica</h3>
      <p>Para iniciar una evaluación prospectiva hace falta una hipótesis elegible, un protocolo aprobado y una fuente con cobertura y calidad suficientes.</p>
      <p>La infraestructura de ejecución virtual funciona en la demostración. Esta versión no conecta cuentas financieras ni permite enviar órdenes a un mercado.</p>
      <div class="row wrap">${btn('Abrir demostración','agentDemo','lab','primary')}${link('Ver investigaciones','research','research')}</div>
      </section>`;
    return;
  }
  const active=running(s);
  if(!active) activeStatus=null;
  updateService(s);
  if(!$('#agentObserver')) {
    selectedSeconds=active?s.seconds:prefs.seconds;
    root.innerHTML=`<div id="agentObserver" class="stack">
      <section class="panel inset stack">
        <div class="between wrap"><div class="row wrap"><h2>Monitor público</h2>
          <span class="agent-state" id="observerState"></span><span class="label" id="observerTime"></span></div>
          <div class="row wrap">
           <select aria-label="Duración de la captura" id="observerSeconds">${options({30:'30 segundos',60:'60 segundos'},selectedSeconds)}</select>
           ${btn('Revisar captura','preview','live','primary','id="observerStart"')}
           ${btn('Detener captura','stopLive','stop','danger','id="observerStop"')}
          </div></div>
        <div id="observerMessage"></div>
        <small>Binance USDⓈ-M · BTC y ETH · Se comparte la captura del Monitor en vivo. Solo se conecta al confirmar. No se generan señales ni resultados económicos.</small>
      </section>
      <div class="ai-curves">${['BTC','ETH'].map(a=>`<section class="panel inset stack">
        <div class="between wrap"><div class="row">${coin(a)}<h2>${a}/USDT</h2></div><b id="quality${a}"></b></div>
        <div class="ai-stat-grid" id="observe${a}"></div>
        <div class="between wrap"><small id="timestamp${a}"></small>${btn('Variables y huella','agentFootprint','flow','text',`data-value="${a}"`)}</div>
      </section>`).join('')}</div>
      <div class="panel inset between wrap"><div class="row wrap">${['NEAR','AVAX','LINK'].map(aiAsset).join('')}</div>
       <span class="label">Sin cobertura L2 verificada · Fuera de la captura</span></div>
      ${note('Si falta sincronización, cobertura bilateral o un reloj válido se ocultan las medidas. Una concentración de órdenes visibles no demuestra intención de compra o venta.','shield')}
      <div class="row wrap">${link('Abrir Monitor en vivo','live','live')}${btn('Volver a la demo','agentDemo','left','ghost','id="observerBack"')}</div>
    </div>`;
    $('#observerSeconds').onchange=e=>selectedSeconds=Number(e.target.value);
  }
  $('#observerState').textContent=statusWords[s.state];
  $('#observerState').className='agent-state '+s.state;
  $('#observerTime').textContent=active||s.state==='stopped'?`${num(s.elapsed,1)} de ${s.seconds} s`:'';
  $('#observerMessage').textContent=s.message;
  $('#observerSeconds').disabled=active;
  $('#observerStart').disabled=active||$('#observerStart').hasAttribute('aria-busy');
  $('#observerStop').disabled=!active||s.state==='stopping';
  $('#observerBack').disabled=active;
  $('#agentMode').disabled=active;
  for(const a of ['BTC','ETH']) {
    const r=s.rows[a],v=r.features;
    const valid=r.quality==='ok';
    const label=$('#quality'+a);
    label.textContent=valid?'Libro sincronizado':aiQuality[r.quality];
    label.className=valid?'positive':active?'warn-text':'muted';
    const fields={price:'Precio medio',spread:'Spread · pb',volume:'Volumen · 1 s',delta:'Delta · 1 s',
      obi:'OBI · 10 pb',cvd:'CVD',oi:'Open Interest',funding:'Tasa indicativa'};
    $('#observe'+a).innerHTML=Object.entries(fields).map(([k,title])=>metric(title,aiFeature(k,v[k].value))).join('');
    const stamp=$('#timestamp'+a);
    const next=r.time?`Corte ${time(r.time,true)} UTC`:'Sin corte reciente';
    if(valid&&stamp.textContent!==next) aiFlash(stamp);
    stamp.textContent=next;
  }
}
actions.agentFootprint=(_,asset)=>{
  const r=ai.data.rows[asset];
  const rows=r.prints.map(([p,buy,sell])=>`<tr><td>${price(p)}</td><td>${num(buy,5)}</td><td>${num(sell,5)}</td><td>${aiProfit(buy-sell)}</td></tr>`).join('');
  dialog(`Observación de ${asset}/USDT`,`<div class="stack ai-data">
    ${note('Corte fijo del monitor. La tasa de funding es indicativa. No representa una liquidación ni un pago.')}
    <h3>Huella ejecutada · 1 s</h3>
    ${rows?`<small>Se muestran ${r.prints.length} de ${r.levels} precios. Volumen en ${asset}.</small>
      ${aiTable(['Precio','Compra agresora','Venta agresora','Delta'],rows)}`:
      '<p>Sin ejecuciones verificadas para mostrar en este corte.</p>'}
    <h3>Disponibilidad y calidad</h3>${aiFeatures({...r,asset})}
    </div>`,'ai-dialog',btn('Volver al observador','close','left','primary'));
};
actions.agentDemo=()=>{ai.mode='demo';ai.tab='panel';aiRefresh(true);};
