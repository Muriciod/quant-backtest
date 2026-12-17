function dlStats(s) {
  const out=s.rows.filter(r=>r.stage==='external'), inner=s.rows.filter(r=>r.stage==='internal');
  const reasons=Object.entries(s.reasons).sort((a,b)=>b[1]-a[1]);
  const net=dlMean(out,'net');
  const summary=out.length?`<section class="panel dl-counts">
    ${metric('Exteriores',out.length+' / 3')}
    ${metric(term('Rentabilidad bruta','Bruto medio'),pc(dlMean(out,'gross'),3))}
    ${metric(term('Rentabilidad neta','Neto medio'),pc(net,3),'Base',signClass(net))}
    ${metric('Neto adverso',pc(dlMean(out,'adverse'),3))}
    ${metric('Exceso vs. pasiva',pc(dlMean(out,'excess'),3))}</section>`:'';
  const decisions=!reasons.length?'<p>Todavía no se completaron ensayos.</p>':
    `<div class="dl-reasons">${reasons.map(([reason,n])=>`<div>
      <div class="between"><span>${esc(reason)}</span><b>${n}</b></div>
      <progress max="${inner.length}" value="${n}" aria-label="${esc(reason)}"></progress></div>`).join('')}</div>
      <p class="small">Un estado por ensayo interno. Una regla elegida se cuenta una sola vez con el resultado conjunto.</p>`;
  const models=s.config.models.map(m=>{
    const rows=inner.filter(r=>r.rule.model===m);
    return `<tr><td>${dl.models[m]}</td><td>${rows.length}</td><td>${rows.filter(r=>r.eligible).length}</td>
      <td>${pc(dlMean(rows,'gross'),3)}</td><td>${pc(dlMean(rows,'net'),3)}</td>
      <td>${pc(dlMean(rows,'adverse'),3)}</td><td>${pc(dlMean(rows,'drawdown'),3)}</td></tr>`;
  }).join('');
  const bars=out.length?dlReturns(out):'<p>Cuando se termine un exterior se verá aquí el resultado de la regla elegida o del efectivo.</p>';
  return `${summary}
    <div class="dl-layout">
      <div class="stack">
        ${dlCard('Resultado por corte',bars,tag('Exterior'))}
        ${dlCard('Modelos en la selección',`<div class="scroll-table"><table aria-label="Medias internas por modelo"><thead>
          <tr><th>Modelo</th><th>Ensayos</th><th>Aptos</th><th>Bruto</th><th>Neto</th><th>Adverso</th><th>Caída</th></tr></thead>
          <tbody>${models}</tbody></table></div>
          <small>Aptos para competir por actividad y riesgo. Se muestran medias de ensayos internos dependientes, incluida la media de sus peores caídas.</small>`,tag('Interior'))}
      </div>
      <div class="stack">
        ${dlCard('Clasificación',decisions,`<b>${inner.length} ensayos</b>`)}
        ${dlCard('Lectura de resultados',`${dlOutcome(s)}
          <p class="small">Los cortes comienzan con el mismo capital. El promedio incluye los cortes en efectivo. Comparar con mantener los activos ayuda a distinguir el resultado de la tendencia general.</p>
          ${note('Confirmación bloqueada. Sin evidencia independiente.','shield')}`)}
      </div>
    </div>`;
}
function dlReturns(rows) {
  const series={net:'Neto base',adverse:'Adverso',passive:'Pasiva'};
  const bound=Math.max(.00001,...rows.flatMap(r=>Object.keys(series).map(k=>Math.abs(r.metrics[k]))));
  return `<div class="dl-returns">${rows.map(r=>`<div class="dl-return-row">
    <div>${dlInspectButton(r)}<small>${dl.models[r.rule?.model]||'Efectivo'}</small></div>
    <div>${Object.entries(series).map(([k,name])=>{
      const v=r.metrics[k],span=Math.abs(v)*50/bound;
      return `<div class="dl-result-bar"><span>${name}</span>
        <div><i class="dl-${k}" style="width:${span}%;left:${v<0?50-span:50}%"></i></div>
        <b>${pc(v,3)}</b></div>`;
    }).join('')}</div>
  </div>`).join('')}</div>
  <small>El centro marca el 0 % del efectivo. Cada exterior se evalúa una vez, con capital reiniciado.</small>`;
}
function dlRuleText(rule,c) {
  const threshold=rule.model==='ridge'?num(rule.threshold,0)+' pb':pc(rule.threshold,0);
  return `La regla compra si ${rule.model==='ridge'?'el retorno estimado':'la probabilidad'} alcanza ${threshold}${rule.min_rms?
    ` y la volatilidad de las últimas 24 velas es de al menos ${rule.min_rms} pb`:''}. Si no, espera. La primera apertura permitida es una vela completa después de observar el cierre. Sale tras ${c.horizon} velas.`;
}
function dlPolicy(c) {
  return `<div class="stack">
    ${dlSource(c)}
    <p>Se comparan dos niveles de complejidad por modelo y dos reglas de entrada. La grilla sigue un orden fijo y se detiene en el máximo de ensayos indicado.</p>
    <div class="dl-facts">
      <div><span>Capital simulado</span><b>${num(dlCash(c),0)} USDT · 5.000 por activo</b></div>
      <div><span>Compra fija</span><b>1.000 USDT · Una posición por activo</b></div>
      <div><span>Volumen mínimo de la vela</span><b>1.000.000 USDT</b></div>
      <div><span>Caída límite por cuenta</span><b>8 % · Se bloquean nuevas entradas</b></div>
      <div><span>Entrada y salida</span><b>Una vela de espera · Mantener ${c.horizon} velas</b></div>
    </div>
    <p>El volumen en USDT se aproxima con volumen por cierre si falta. Sin deuda, cortos, financiación ni órdenes reales.</p>
    <div class="scroll-table"><table><thead><tr><th>Escenario</th><th>Comisiones E / S</th><th>Medio spread</th><th>Deslizamiento</th></tr></thead>
      <tbody><tr><td>Base</td><td>10 / 12 pb</td><td>1 pb</td><td>4 pb</td></tr>
      <tr><td>Adverso</td><td>25 / 25 pb</td><td>4 pb</td><td>16 pb</td></tr></tbody></table></div>
    <small>Spread y deslizamiento por lado. Un punto básico equivale a 0,01 %.</small>
    <p>En cada corte se requieren seis operaciones cerradas en cada período interno y respetar el límite de riesgo. Compite el mejor puntaje, incluso si es negativo. Se penalizan costo, rotación, exposición, caída, complejidad e inestabilidad.</p>
    <p>Para ser candidato, en ambos interiores y el exterior se exigen también un neto y un exceso sobre la pasiva de al menos 0,10 %, neto adverso positivo, menor error que la referencia constante y ninguna operación con más del 60 % de las ganancias.</p>
    ${note('La muestra se reutiliza solo para explorar. El laboratorio no confirma estrategias ni habilita operaciones.','shield')}
  </div>`;
}
actions.dlRules=()=>dialog('Reglas y límites',dlPolicy(dl.screen==='config'?dl.cfg:dl.run.config),'dl-compare',
  btn('Entendido','close','','primary'));
