function alphaCalibration(s){
  const local=s.config.source==='calibration', rows=Object.entries(s.calibration),q=s.supplement;
  const names={iid:'Nula',common:'Nula',tails:'Nula',dependence:'Nula',friction:'Nula',break:'Degradación'};
  const count=rows.reduce((n,[,x])=>n+x.n,0);
  const table=data=>fpTable('Resultados sintéticos por escenario',
      ['Escenario','Tipo','Candidaturas','Intervalo 95 %','Superior 95 %','Error MC','Algún corte favorable','Cortes favorables','Cortes en efectivo'],
      data.map(([k,x])=>[alphaScenarios[k],names[k]||'Alternativa',x.candidates+' / '+x.n,
        x.interval.map(v=>pc(v,1)).join(' a '),pc(x.upper95,2),pc(x.mcse,1),x.partial+' / '+x.n,x.favorable+' / '+(3*x.n),x.cash+' / '+(3*x.n)]));
  return dlCard('Calibración reducida e inconclusa',`
    <p>${local?'Sesión ficticia local':'Diagnóstico ficticio de la versión'} · ${count} campañas de 60 ensayos. Cada campaña tiene tres cortes. Las cinco nulas representan mercados sin ventaja económica prevista.</p>
    ${table(rows)}
    ${q?`<h3>Calibración adicional</h3><p>${q.completed} de ${q.limit} campañas sintéticas registradas en la cola opcional. La selección ya estaba cerrada.</p>
      ${q.completed?table(Object.entries(q.aggregate)):''}`:''}
    <small>Intervalos binomiales exactos por escenario, bilateral y superior unilateral, y error de Monte Carlo estabilizado. Una candidatura completa en una nula cuenta como falso positivo. En una alternativa mide detección.</small>
    ${note('Incluso sin falsos positivos, tan pocas campañas dejan mucho margen de error. Este ejercicio no estima la tasa de falsos candidatos de Deep Research. La confirmación independiente sigue cerrada.','shield')}`);
}
function alphaStats(s){
  const a=s.stats,t=a.totals, d=a.distinct, hist=a.histograms;
  const labels={family:'Familias',step:'Frecuencias',model:'Modelos',context:'Contextos'};
  const reasons=Object.entries(a.reasons).sort((a,b)=>b[1]-a[1]);
  const bars=Object.entries(hist).map(([key,bins])=>dlCard(alphaParts[key]+' · pb',nightBars(bins.map(([lo,hi,n],i)=>[
    num(lo,0)+(i===bins.length-1?' a ':' a < ')+num(hi,0),n]),Math.max(...bins.map(r=>r[2]))))).join('');
  const table=Object.entries(a.groups).map(([group,totals])=>dlCard(labels[group]+' · Interiores',
    fpTable(labels[group],['Grupo','Ensayos','Podas','Elegibles','Elegidas','Media base · pb','Media adversa · pb'],Object.entries(totals).map(([k,x])=>[
      nightFamilies[k]||dl.models[k]||alphaContexts[k]||esc(k)+' h',num(x.total,0),num(x.pruned||0,0),num((x.eligible||0)+(x.selected||0),0),x.selected||0,
      x.completed?signed(10000*x.net/x.completed):'—',x.completed?signed(10000*x.adverse/x.completed):'—'])))).join('');
  return `<div class="fp-pair">
    ${dlCard('Exploración interna',nightBars([['Ensayos',t.inside],['Completos',t.inside-t.pruned],['Positivos en los tres¹',t.positive_both],['Elegibles',t.eligible],['Elegidos',t.selected]],t.inside)+
      '<small>¹ En base y adverso. El efectivo cubre los cortes sin una regla admisible.</small>')}
    ${dlCard('Coincidencias en la misma muestra',nightBars([['Reglas distintas',s.unique],['Predicciones distintas',d.forecast_sha],['Recorridos distintos',d.signature],['Grupos similares',d.similarity],['Sin cierres',t.empty]],t.inside)+
      '<small>Se comparan predicciones y ejecuciones por corte y ventanas observadas. El grupo aproxima por contrato, día y sentido. Las coincidencias no demuestran equivalencia en otros datos.</small>')}
    </div>
    ${dlCard('Filtros de selección',reasons.length?fpTable('Vetos interiores',['Motivo','Casos','Primer veto'],reasons.map(([k,v])=>[s.why[k],num(v,0),num(a.first[k]||0,0)])):'Sin descartes.')}
    <p>Medias sobre configuraciones completas. Los grupos comparten observaciones y la búsqueda asigna más ensayos a unas regiones que a otras. Las diferencias no demuestran causalidad.</p>
    <div class="fp-pair">${table}</div>
    <h2>Distribución del puntaje y sus componentes</h2>
    <p>Sobre ${num(t.inside-t.pruned,0)} ensayos completos. El puntaje suma el menor neto medio y tres penalizaciones. La referencia queda fuera de la suma.</p>
    <div class="fp-pair">${bars||'<p>Sin ensayos completos para puntuar.</p>'}</div>
    ${dlCard('Trabajo computado',fpFacts([['Propuestas',num(s.proposed,0)],['Lotes',num(s.batches,0)],['Ajustes efectivos',num(s.fits,0)],
      ['Ajustes solicitados en interiores',num(t.fits,0)],['Predicciones solicitadas en interiores',num(t.predictions,0)],
      ['Predicciones calculadas',num(s.counts.predictions,0)],['Reutilizaciones de caché',num(s.counts.hits,0)],['Cálculos sin caché previa',num(s.counts.misses,0)],
      ['Cierres interiores base',num(t.operations,0)],['Simulaciones interiores base y adverso',num(t.simulations,0)],
      ['Simulaciones de auditoría',num(s.audit_simulations,0)],['Simulaciones totales',num(s.simulations,0)]]))}`;
}
async function alphaExplorer(s){
  const field=(k,v,values)=>fpField(k,v,{'':'Todas',...values},'');
  $('#fpPanel').innerHTML=dlCard('Configuraciones interiores',`<div class="fp-selectors">
    ${field('Familia','Family',nightFamilies)}${field('Frecuencia','Step',{1:'1 hora',4:'4 horas'})}
    ${field('Modelo','Model',{rule:'Regla simple',ridge:'Ridge',boost:'Boosting',hist:'Histogramas'})}
    ${field('Estado','State',nightLabels)}${field('Contexto','Context',alphaContexts)}
    <label class="field">Número exacto de regla<input id="fpNumber" type="search" inputmode="numeric" placeholder="Todas"></label>
    ${fpField('Orden','Sort',{ordinal:'Propuesta',score:'Mayor puntaje completo',net:'Mayor neto observado'},'ordinal')}
    <span class="small" id="alphaMatches" role="status"></span></div>
    <div id="alphaTable"></div><small>Neto medio de las ventanas observadas. Una poda carece de puntaje y jamás compite con una evaluación completa.</small>`);
  for(const field of $$('#fpPanel select,#fpNumber')) field.onchange=()=>alphaRows(0);
  $('#fpNumber').onkeydown=e=>{if(e.key==='Enter') alphaRows(0);};
  return alphaRows(0);
}
async function alphaRows(offset){
  const panel=$('#alphaTable'), s=fp.report, rev=++alpha.rev;
  const filters=Object.fromEntries(['Family','Step','Model','State','Context','Number'].map(k=>[k.toLowerCase(),$('#fp'+k).value.trim()]));
  panel.innerHTML=loading('Leyendo configuraciones…');
  try{
    const {items,total}=await alphaApi('trials',{id:s.id,fold:fp.fold,offset,filters,sort:$('#fpSort').value});
    if(!panel.isConnected||rev!==alpha.rev) return;
    alpha.items=items;
    const rows=items.map((r,i)=>{
      const rule=r.rule,m=r.metrics,status=nightSelection(r,s);
      return [btn('#'+rule.number,'alphaInspect','right','text',`data-value="${i}" aria-label="Ver regla ${rule.number}"`)+
        `<small>${rule.step} h · ${nightFamilies[rule.family]}</small>`,dl.models[rule.model],alphaContexts[rule.context],r.periods+' / 3',
        signed(10000*m.net),signed(10000*m.adverse),r.score==null?'Sin puntuar':signed(r.score),nightLabels[status],
        status==='selected'?signed(s.outer[r.fold].net*10000):'No evaluado'];
    });
    $('#alphaMatches').textContent=num(total,0)+' del corte '+(fp.fold+1);
    panel.innerHTML=total?fpTable('Configuraciones por corte',
      ['Regla','Modelo','Contexto','Ventanas','Neto · USDT','Adverso','Puntaje · pb','Estado','Exterior · USDT'],rows)+`<div class="between night-pager">
        ${btn('Anteriores','alphaPage','left','ghost',`data-value="${offset-20}" ${offset?'':'disabled'}`)}<span>${offset+1}–${offset+items.length} de ${total}</span>
        ${btn('Siguientes','alphaPage','right','ghost',`data-value="${offset+20}" ${offset+20>=total?'disabled':''}`)}</div>`:
      empty('Sin coincidencias','Revisá el número y los filtros.','','search');
  }catch(e){if(panel.isConnected&&rev===alpha.rev) panel.innerHTML=note(esc(e.message),'info','warn');}
}
actions.alphaPage=async(_,v)=>{await alphaRows(Number(v));$('#alphaTable .scroll-table')?.focus();};
actions.alphaInspect=(_,i)=>{
  const s=fp.report,r=alpha.items[Number(i)],status=nightSelection(r,s),rule=r.rule,m=r.metrics,selected=status==='selected';
  const rows=r.summaries.map((w,n)=>[n+1,signed(10000*w.metrics.net),signed(10000*w.adverse.net),w.metrics.count,pc(w.metrics.exposure),pc(w.metrics.drawdown)]);
  const why=r.reasons.map(([p,_,k])=>[p==null?'Conjunto':'Interior '+(p+1),s.why[k]]);
  dialog('Regla '+rule.number+' · '+nightLabels[status],`<div class="stack">
    <p>${alphaParams(rule)}</p>
    ${fpTable('Importes por ventana en USDT',['Ventana','Neto','Adverso','Cierres','Exposición','Caída'],rows)}
    ${fpFacts([['Puntaje',r.pruned?'Sin puntuar':fpBp(r.score)],['Tres mayores ganancias',pc(m.concentration)],['Mayor día',pc(m.day_share)],
      ['Exterior',selected?signed(s.outer[r.fold].net*10000)+' USDT':'No evaluado']])}
    ${r.pruned?'':fpFacts(Object.entries(r.components).map(([k,v])=>[alphaParts[k],fpBp(v)]))}
    ${why.length?fpTable('Condiciones incumplidas',['Ventana','Motivo'],why):note(selected?'Elección congelada antes de abrir el exterior.':s.why.outscored)}
    <h3>Datos al decidir</h3><p>${rule.columns.map(k=>nightTerms[k]).join(' · ')}</p>
    <small>Disponibles tras cerrar cada vela de ${rule.step} h. El contexto superior requiere las cuatro horas completas. Se espera una hora para intentar la entrada.</small>
    ${selected?'':note('El archivo compacto conserva las métricas interiores. El detalle de predicciones y ejecuciones se reserva a los finalistas y auditorías.')}
    ${advanced()?alphaHash('Huella de ejecuciones interiores',r.signature)+alphaHash('Predicciones',r.forecast_sha):''}
    </div>`,'dl-compare',btn('Volver','close','','ghost')+(selected?btn('Ver decisiones','nightInside','right','primary',`data-value="f${r.fold}"`):''));
};
