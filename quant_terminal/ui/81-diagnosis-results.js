/* Las tasas usan campañas completas. Cada intervalo llega calculado por CAL-032. */
const calCases={long:'Tendencia Long',short:'Tendencia Short',both:'Flujo en ambos sentidos',localized:'Un solo activo',
  interaction:'Interacción de flujo y volumen',iid:'Ruido independiente',dependent:'Ruido dependiente',tails:'Colas pesadas',
  volatility:'Volatilidad cambiante',friction:'Fricciones',rare:'Señal escasa',weak:'Señal débil',decay:'Señal que caduca',
  gap:'Hueco en la apertura',stress:'Costos adversos',hidden:'Señal oculta',redundant:'Filtro redundante'};
const calTiers={reduced:'60 ensayos',mirror:'Espejo · 60',intermediate:'Espejo · 180',full:'Espejo · 101.100'};
const calYes=v=>v===true?'Sí':v===false?'No':'No aplica';
const calCI=(a,unit='%')=>a?a.map(x=>num(x*100,1)).join(' a ')+' '+unit:'Sin datos';
const calRate=x=>x?.n?`<b>${calLabel(x.k,x.n)} · ${pc(x.rate,1)}</b><small>IC 95 % · ${calCI(x.ci)}</small>`:'No aplica';
const calHit=x=>x?.n?calLabel(x.k,x.n):'No aplica';
const calDelta=v=>isNum(v)?signed(v*100,1)+' pp':'Sin datos';
const calGlossary=()=>`<details class="cal-definitions"><summary>Cómo interpretar estos datos</summary>
  <dl><dt>Oráculo</dt><dd>Conoce la ventaja programada. Sirve para comprobar que existe aunque el investigador no la vea.</dd>
  <dt>Falso positivo</dt><dd>Una campaña sin señal conocida que termina proponiendo una estrategia.</dd>
  <dt>Potencia</dt><dd>La probabilidad de recuperar la regla correcta y superar los controles al repetir la campaña.</dd>
  <dt>Abstención</dt><dd>El investigador conserva efectivo cuando ninguna regla cumple los mínimos.</dd>
  <dt>Intervalo de confianza</dt><dd>Expresa la incertidumbre al medir una tasa con pocas campañas. Los límites para decidir son más estrictos porque se revisan varios escenarios.</dd></dl></details>`;
const calReadout=(label,x)=>`<div class="cal-readout"><h3>${label}</h3>
  ${[['old','0.31.0'],['new','0.32.0']].map(([k,v])=>`<div class="cal-line"><span>${v}</span>
  <div class="cal-bar" aria-hidden="true"><i style="width:${(x[k].rate??0)*100}%"></i></div>
  <span>${calRate(x[k])}</span></div>`).join('')}
  <p>Variación de <b>${calDelta(x.paired.delta)}</b> · IC 95 % de ${calCI(x.paired.ci,'pp')}</p></div>`;
async function calHome(id=null){
  calPage('compare',loading('Verificando resultados y pares…'));
  const serial=dl.serial;
  try{
    const s=await calApi(id?'report':'pilot',id?{id}:{});
    if(serial!==dl.serial) return;
    Object.assign(cal,{id,report:s,example:null,filters:{},fold:0});
    calCompare();
  }catch(e){
    if(serial!==dl.serial) return;
    cal.report=null;
    calPage('compare',empty('Comparación bloqueada',esc(e.message),btn('Ver historial','calHistory','clock')+btn('Nueva comprobación','calSetup','play'),'info'));
  }
}
function calCompare(){
  const s=cal.report,m=s.metrics,test=s.preset==='test',p=s.primary;
  const failed=Object.values(s.by_case).filter(r=>r.new.n&&r.field==='success'&&
    r.viable.limits?.[0]>=.8&&r.new.limits[1]<.8);
  const names=failed.map(r=>calCases[r.case]).map(label=>label[0].toLowerCase()+label.slice(1));
  const issue=failed.length?'La detección quedó por debajo del 80 % en '+new Intl.ListFormat('es').format(names)+'.':
    (test?'Esta comprobación prueba el funcionamiento local. No certifica la detección.':'El resultado se limita a los escenarios y presupuestos medidos.');
  const status=test?'Comprobación finalizada':s.status[0].toUpperCase()+s.status.slice(1);
  const row=(label,value)=>`<li>${icon(value?'check':'info',16)}<span>${label}</span><b>${test?'No aplica':value?'Cumple':'Sin acreditar'}</b></li>`;
  const criteria=`<ul class="cal-criteria">
    ${row('Viabilidad de la regla causal ≥ 80 %',p.causal)}
    ${row('Recuperación por señal fuerte ≥ 80 %',p.detection)}
    ${row('Falsos por escenario nulo ≤ 5 %',p.false_control)}
    ${row('Deterioro por escenario ≤ 5 pp',p.stable)}
    ${row('Mejora pareada con control de falsos',s.relative)}</ul>`;
  const stageKeys=Object.keys(calCases).filter(k=>s.by_case[k].new.n);
  const table=(title,keys)=>fpTable(title,['Escenario','0.31.0','0.32.0','Variación','Límite 0.32','Ejemplo'],
    keys.map(k=>{
      const r=s.by_case[k],neg=r.field==='candidate';
      const cert=neg?'Máx. '+pc(r.new.limits[1],1):'Mín. '+pc(r.new.limits[0],1)+'<small>Máx. '+pc(r.new.limits[1],1)+'</small>';
      return [calCases[k],calRate(r.old),calRate(r.new),
        `<b>${calDelta(r.paired.delta)}</b><small>${calCI(r.paired.ci,'pp')}</small>`,cert,
        btn('Ver señal','calTrace','right','text',`data-value="${k}" aria-label="Ver señal de ${calCases[k]}"`)];
    }));
  const group=(a,b)=>stageKeys.filter(k=>Object.keys(calCases).slice(a,b).includes(k));
  const other=group(10);
  const diagnostic=other.length?dlCard('Controles de diagnóstico',fpTable('Escenarios de apoyo',['Escenario','Oráculo','Causal viable','0.31 genérica','0.32 genérica','Ejemplo'],
    other.map(k=>{const r=s.by_case[k];return [calCases[k],calHit(r.oracle),calHit(r.viable),calHit(r.old.candidate),calHit(r.new.candidate),
      btn('Ver señal','calTrace','right','text',`data-value="${k}" aria-label="Ver señal de ${calCases[k]}"`)];}))+
      '<small>Sin exigencia del 80 %. La ventaja puede estar oculta, ser débil o haber caducado.</small>'):'';
  const details=advanced()?dlCard('Mecanismo, selección y discordancias',fpTable('Resultados por versión',
    ['Escenario','Motor','Mecanismo','Candidatura','Inyección','Causal','Efectivo / cortes','Gana 0.32 / gana 0.31'],
    stageKeys.flatMap(k=>['old','new'].map(key=>{
      const r=s.by_case[k],v=r[key],known=r.viable.n>0;
      return [calCases[k],key==='old'?'0.31':'0.32',known?calHit(v.mechanism):'No aplica',calHit(v.candidate),
        calHit(v.injected),calHit(r.viable),calLabel(v.cash,3*v.n),r.paired.wins+' / '+r.paired.losses];
    })))+'<small>En nulos las discordancias cuentan falsas candidaturas exclusivas. Efectivo cuenta cortes. Límite inferior de mejora conjunta '+calDelta(p.gain_lower)+'.</small>'+
    alphaHash('Huella científica',s.result_hash)+fpFacts([['Tiempo activo',nightClock(m.seconds)],['CPU',nightClock(m.cpu)],
      ['CPU de búsqueda 0.31',nightClock(m.search_cpu['0.31.0'])],['CPU de búsqueda 0.32',nightClock(m.search_cpu['0.32.0'])],
      ['Pico de RAM',alphaSize(m.peak)],['Tamaño del diario',bytes(m.bytes)],['Despachos',calCount(m.charges)],['Eventos',calCount(m.events)]])):'';
  calPage('compare',`<section class="panel dl-card cal-overview" id="calCompare">
      <div class="between wrap"><div>${synthetic()} <span class="cal-meta">${calModes[s.preset]} · ${calLabel(s.done,s.planned)} pares</span></div>
        ${cal.id?btn('Volver al piloto publicado','calHome','left','text'):btn('Comprobar en esta PC','calSetup','play','primary')}</div>
      <div class="cal-verdict"><div><h2>${esc(status)}</h2><p>${esc(issue)}</p></div>
      <div class="cal-bound">${icon('shield')}<b>Promoción bloqueada</b></div></div>
      <div class="cal-split">${calReadout('Recuperación de señales fuertes',s.groups.strong)}${calReadout('Falsas candidaturas',s.groups.null)}</div>
      <small>60 ensayos por motor y campaña. Cada par comparte mercado, calendario y presupuesto. Las diferencias se miden en puntos porcentuales.</small>
      <div class="between wrap">${btn('Seguir una señal','calTrace','arrow','primary')}${calExportButtons(!!cal.id||s.full)}</div>
    </section>
    <div class="cal-split">
      ${dlCard('Criterios registrados',criteria,tag('Por escenario','local'))}
      ${dlCard('Qué falta para otra investigación',`<p>${p.false_control?'Se acreditó el límite de falsas candidaturas a escala reducida.':'El límite superior de falsas candidaturas todavía no acredita el máximo del 5 % en todos los nulos.'}</p>
        <p>Quedan ${calCount(s.missing_full)} pares para medir los diez escenarios a 101.100 ensayos por motor. La noche incluye un par a esa escala.</p>
        ${calGlossary()}${documentLink('protocolo-cal-032.md','Consultar el protocolo')}`)}
    </div>
    ${dlCard('Señales fuertes',table('Recuperación de mecanismos',group(0,5))+
       '<small>Se exige identificar la misma regla en los tres cortes y pasar los controles exteriores. El límite unilateral simultáneo se usa para decidir.</small>')}
    ${dlCard('Mercados sin señal',table('Falsas candidaturas',group(5,10))+'<small>Se cuenta toda candidatura de la búsqueda autónoma. Las pruebas inyectadas se informan por separado.</small>')}
    ${diagnostic}${details}${calScale(s)}`);
}
function calScale(s){
  const rows=Object.values(s.ladder);
  if(!rows.length) return '';
  return dlCard('Presupuesto nocturno en el mismo mercado ficticio',fpTable('Escala sin mezclar con el piloto',
    ['Nivel','Propuestas 0.31','Propuestas 0.32','Éxito 0.31','Éxito 0.32','Ejemplo'],rows.map(r=>{
      const a=r.engines['0.31.0'],b=r.engines['0.32.0'];
      return [calTiers[r.tier],calCount(a.proposed),calCount(b.proposed),calYes(a.success),calYes(b.success),
        btn('Ver señal','calTraceIndex','right','text',`data-value="${r.index}"`)];
    }))+'<small>El mismo panel se reutiliza en tres tamaños. No son repeticiones independientes.</small>');
}

actions.calAudit=(_,id)=>calAudit(id);
async function calAudit(id){
  cal.audit=null;
  calPage('audit',dlCard('Verificación de solo lectura','<div class="cal-transfer" id="calAuditProgress" role="status"></div>'));
  const serial=dl.serial;
  try{
    const s=await calTransfer($('#calAuditProgress'),'Verificando el diario y el ZIP',()=>calApi('audit',id?{id}:{}));
    if(serial!==dl.serial) return;
    cal.audit=s;cal.auditId=id;
    calAuditView();
  }catch(e){
    if(serial===dl.serial) calPage('audit',empty('Auditoría bloqueada',esc(e.message),
      btn('Historial ASD-05','multiHistory','clock')+btn('Ver evidencia publicada','calAudit','document'),'info'));
  }
}
function calAuditView(){
  const d=cal.audit,t=d.totals,s=d.stats,historical=d.source==='asd05';
  const rows=d.folds.map((f,k)=>[f.inner?.key||'Efectivo',msName(f.rule),
    f.rule?esc(f.rule.model+' · '+f.rule.profile):'No aplica',f.inner?pc(f.inner.net):'No aplica',pc(f.net),pc(f.free),
    (f.sides.long||0)+' / '+(f.sides.short||0),msRatio(f.exposure)]);
  const categories={step:'Minutos',scope:'Rama principal',branches:'Alcance conjunto',confirm:'Confirmaciones',meta:'Ramas'};
  const names={all:'Generalista',specialist:'Especialista',global:'Solo generalista',local:'Solo especialista',
    mixed:'Especialista + cruce generalista',pair:'Dos',single:'Una'};
  const groups=Object.entries(categories).flatMap(([name,label])=>Object.entries(d.groups[name]||{}).map(([value,r])=>[
    esc(label+' · '+(names[value]||value)),calCount(r.trials),
    calCount(r.eligible),r.trials?pc(r.eligible/r.trials,3):'Sin datos',calCount(r.opportunities),calCount(r.days)]));
  const score=d.folds.map((f,i)=>{
    const a=f.inner,b=a?.parts;
    return a?[esc(a.key),fpBp(b.floor),fpBp(b.dd),fpBp(b.dispersion),fpBp(b.complexity),fpBp(a.score),a.long+' / '+a.short]:
      [i+1,'Sin datos','Sin datos','Sin datos','Sin datos','No aplica','Efectivo'];
  });
  const archived=Object.entries(d.calibration||{});
  const side=historical?`<p>Los primeros dos cortes solo cerraron Long. Las reglas admitían ambos lados y ya habían hecho 52 y 44 cierres Long en sus ventanas interiores. No quedó registrado el signo de las oportunidades rechazadas.</p>
    <p>Boosting produjo Short en otras reglas. Las pruebas de signo y caché no mostraron una inversión doble. La causa exacta sigue abierta.</p>`:
    '<p>Este diario es de práctica. Los resultados no corresponden a la primaria.</p>';
  calPage('audit',`<section class="panel dl-card" id="calAudit">
    <div class="between wrap"><h2>ASD-05 · ${historical?'Desarrollo histórico reutilizado':'Ejercicio ficticio'}</h2>
      ${tag(cal.auditId?'Diario y ZIP verificados':'Informe publicado','local')}</div>
    <p>${historical?'Cinco futuros perpetuos de 2021–2022. ':''}Se verificaron ${calCount(s.done)} ensayos ya guardados. Cortes en efectivo · ${calLabel(d.decision.cash,3)}.</p>
    <div class="fp-band">${metric('Neto agregado',msAmount(t.net)+' USDT',msAmount(t.gross)+' USDT brutos',signClass(Number(t.net)))}
      ${metric('Media de tres cuentas',pc(d.decision.mean,3),'10.000 USDT por separado',signClass(d.decision.mean))}
      ${metric('Cierres',calCount(t.count),(t.long||0)+' Long · '+(t.short||0)+' Short')}
      ${metric('Elegibles',calCount(s.eligible),calCount(s.eligible_signatures)+' firmas de cierre')}</div>
    ${fpTable('Elecciones guardadas',['Regla','Patrón','Modelo · perfil','Interior','Exterior','Sin costos','Long / Short','Exposición'],rows)}
    ${historical?note('Los tres cortes perdieron incluso sin costos. El segundo registró 34 stops, un objetivo, 14 vencimientos y tres salidas de riesgo. En el tercero hubo una liquidación de ETH.','info','warn'):''}
    <div class="between wrap">${multiHistoryButton()}${calExportButtons()}</div></section>
    <div class="cal-split">${dlCard('Sentido de las operaciones',side)}
      ${dlCard('Conciliación en USDT',fpFacts([['Comisiones',msAmount(t.fees)],['Spread',msAmount(t.spread)],['Deslizamiento',msAmount(t.slippage)],
        ['Funding',num(Number(t.funding),4)],['Liquidación',msAmount(t.liquidation_fee)],['Error máximo',esc(d.max_error)],['Tolerancia',esc(d.tolerance)]])+
        '<small>El spread y el deslizamiento ya están incluidos en los precios ejecutados. No se descuentan dos veces.</small>')}</div>
    ${dlCard('Qué pasó antes de la elección',fpFacts([['Propuestas brutas',calCount(s.proposed)],['Configuraciones distintas',calCount(s.unique)],['Podas',calCount(s.pruned)],['Sin cierres',calCount(s.empty)]])+
      fpTable('Cohortes interiores',['Grupo','Ensayos','Elegibles','Tasa','Oportunidades','Días con cierre'],groups)+
      '<small>Las cohortes se superponen. No se registraron las horas de exposición de todos los ensayos. Una regla sin confirmaciones puede tener contexto y modelo.</small>')}
    ${advanced()?dlCard('Puntaje interior en puntos básicos',fpTable('Aportes al score',['Regla','Piso','Caída','Dispersión','Complejidad','Total','Long / Short'],score)+
      fpTable('Exclusiones de reglas',['Condición','Primera exclusión','Total con solapamiento'],Object.entries(d.reasons).map(([k,v])=>[esc(k),calCount(d.first_veto[k]||0),calCount(v)]))+
      alphaHash('Resultado científico',d.result_hash)+alphaHash('SHA-256 del diario',d.database_sha256)+alphaHash('SHA-256 del ZIP',d.archive_sha256)):''}
    ${archived.length?dlCard('Calibración ficticia archivada · 0.31.0',`<p>Se incluye aparte del histórico. Cada campaña distribuyó 60 ensayos en tres cortes de 12 + 8.</p>${fpTable('Repeticiones archivadas',
      ['Escenario','Campañas','Propuestas','Mutaciones','Candidaturas','Oráculo'],archived.map(([k,v])=>[esc(multiCases[k]||k),v.n,calCount(v.proposals),calCount(v.mutations),v.candidates,v.oracle]))}`,synthetic()):''}`);
}
