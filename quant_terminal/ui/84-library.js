/* El editor y el motor emplean el mismo contrato del servicio. */
function rlTake(rule,id=''){
  rl.rule=structuredClone(rule);
  rl.rule.origin='human';
  rl.ruleId=id;
  if(!id)rl.rule.version=1;
  rl.side=rule.direction==='short'?'short':'long';
  rl.mode='visual';
  rl.json=null;
}
function rlLibrary(personal){
  const rows=personal?rl.saved:rl.opt.templates.map(rule=>({rule}));
  const buttons=rlGo('editor','Editor','plus','sm')+btn('Importar JSON','rlImport','document','sm');
  rlFrame(`<div class="between wrap"><div><h2>${personal?'Mis estrategias':'Biblioteca de estrategias'}</h2>
    <p>${personal?'Versiones locales. Cada guardado conserva el historial.':'Catorce hipótesis editables. Los parámetros son decisiones de investigación sin rendimiento acreditado.'}</p></div>
    <div class="row wrap">${buttons}</div></div>
    ${rl.basket.length?note(`${rl.basket.length} reglas en la comparación · ${rlGo('start','Revisar investigación','arrow','text')}`,'layers'):''}
    <div class="rl-catalog">${rows.map(({id,rule:r,archived,date},i)=>{
      const args=rlArg(i);
      return `<section class="panel rl-card"><div class="between wrap"><span class="rl-kicker">${rlStyle[r.style]} · ${rlStep[r.step]} · v${r.version}</span>
      <small>${archived?'Archivada':date?day(Date.parse(date)):rlSide[r.direction]}</small></div>
      <h3>${esc(r.name)}</h3><p>${esc(r.hypothesis)}</p>
      <div class="row wrap">${btn('Editar','rlEdit','settings','sm',args)}
      ${!archived?btn('Comparar','rlAdd','plus','sm',args):''}
      ${btn('Duplicar','rlDuplicate','','sm ghost',args)}
      ${id?btn(archived?'Restaurar':'Archivar','rlArchive','','sm ghost',args):''}</div></section>`;
    }).join('')}
    <section class="panel rl-card"><span class="rl-kicker">Ficha privada · Pendiente</span><h3>VWAP ANASHEI V.2</h3>
      <p>Resultados de terceros sin reglas ni mercado verificados. Excluida de todas las simulaciones.</p>
      <div>${rlGo('pending','Completar ficha','document','sm')}</div></section></div>`);
}
function rlFrom(k){return rl.tab==='mine'?rl.saved[+k]:{rule:rl.opt.templates[+k]};}
actions.rlEdit=(_,k)=>{const {rule,id}=rlFrom(k);rlTake(rule,id);return rlOpen('editor');};
actions.rlDuplicate=(_,k)=>{rlTake(rlFrom(k).rule);rl.rule.name=('Copia · '+rl.rule.name).slice(0,100);return rlOpen('editor');};
actions.rlArchive=async(_,k)=>{
  const record=rl.saved[+k];
  await rlApi('save',{id:record.id,archive:!record.archived});
  return rlOpen('mine');
};
function rlAdd(r){
  if(rl.basket.length>=10)throw new Error('La comparación admite hasta diez reglas.');
  if(rl.basket.some(v=>JSON.stringify(v)===JSON.stringify(r)))throw new Error('La regla ya está en la comparación.');
  rl.basket.push(structuredClone(r));
  const c=rl.cfg;
  if(c.source==='calibration'){
    c.source='historical';
    if(rl.beforeCal)Object.assign(c,rl.beforeCal);
    rl.beforeCal=null;
  }
  if(r.style==='scalp')c.source='synthetic';
  c.mode='manual';c.preset='local';c.consent=false;c.specific=true;
  const union=(a,b)=>[...new Set([...a,...b])];
  c.assets=union(c.assets,r.assets);c.styles=union(c.styles,[r.style]);
  c.steps=union(c.steps,[r.step]);
  c.directions=union(c.directions,r.direction==='both'?['long','short']:[r.direction]);
}
actions.rlAdd=(_,k)=>{rlAdd(rlFrom(k).rule);rlLibrary(rl.tab==='mine');toast('Agregada a la comparación.');};
function rlPending(fields){
  const keys={market:'Mercado y 11 instrumentos',clock:'Período, reloj y sesiones',entry:'Señales de entrada y confirmación',
    exit:'SL, TP y break even',risk:'Riesgo, comisiones y tamaño',evidence:'Procedencia y verificaciones'};
  rlFrame(rlPanel('VWAP ANASHEI V.2',`${note('Datos informados por terceros para seis meses y 11 pares. Falta acreditar mercado, reglas y costos. La ficha no genera señales.','shield','warn')}
    <div class="metrics">${metric('Operaciones','218')+metric('TP','66')+metric('SL','94')+metric('BE','58')+metric('R bruto','+37,45')}</div>
    <div class="form-grid">${Object.entries(keys).map(([k,label])=>rlField(label,`<textarea rows="4" maxlength="1500" data-note="${k}">${esc(fields[k])}</textarea>`)).join('')}</div>
    <div class="row wrap">${btn('Guardar ficha privada','rlSavePending','check','primary')}${rlGo('mine','Mis estrategias','left')}</div>`,tag('Pendiente','waiting')));
}
actions.rlSavePending=async b=>pending(b,async()=>{
  await rlApi('save_pending',{fields:Object.fromEntries($$('[data-note]').map(x=>[x.dataset.note,x.value]))});
  toast('Ficha guardada fuera de las exportaciones.');
});
actions.rlImport=()=>dialog('Importar una regla declarativa',`<div class="stack"><p>Archivo JSON v1 de hasta 64 KiB. Se validan los campos, los indicadores y la profundidad de las condiciones.</p>
  <input type="file" id="rlFile" accept=".json,application/json" aria-label="Regla JSON"></div>`,'',btn('Validar y abrir','rlReadFile','document','primary'));
actions.rlReadFile=async()=>{
  const f=$('#rlFile').files[0];
  if(!f||f.size>65536)throw new Error('Elegí un archivo de hasta 64 KiB.');
  const rule=await rlApi('validate',{text:await f.text()});
  rlTake(rule);closeDialog();return rlOpen('editor');
};
function rlText(){
  return `<div class="stack">
    ${rlPanel('Describir una idea',`<p>Definí mercado, período, señales, entrada, riesgo y salida. Una descripción incompleta requiere aclaraciones antes de poder simular.</p>
      ${rlField('Texto para interpretar',`<textarea rows="5" id="rlIdea" maxlength="1600" placeholder="Tendencia en 4 h, retroceso en 1 h y recuperación del VWAP en 15 min…">${esc(rl.idea||'')}</textarea>`)}
      <div class="row wrap">${btn('Preparar consulta manual','rlPacket','document')}
      ${btn('Interpretar con Codex','rlAsk','agent','',rl.cli?.ready?'':'disabled')}${rlGo('cli','Ver compatibilidad','shield','text')}</div>
      <small>Revisá el texto antes de compartirlo. No incluyas datos privados, claves ni períodos reservados. Se envía únicamente si aceptás una consulta compatible.</small>
      ${rl.packet?rlField('Solicitud compacta para copiar',`<textarea id="rlPacket" readonly rows="6" class="mono">${esc(rl.packet)}</textarea>`):''}`)}
    ${rlPanel('Revisar la interpretación',`${rlField('Respuesta estructurada de Codex',`<textarea id="rlReply" rows="5" class="mono" maxlength="65536" placeholder="Pegá la respuesta JSON completa">${esc(rl.reply||'')}</textarea>`)}
      <div>${btn('Validar propuesta','rlParse','check','primary')}</div>`)}
    </div>`;
}
async function rlPreview(value){
  rl.proposals=value.strategies;
  dialog('Interpretación propuesta',`<div class="stack"><p>${esc(value.review)}</p>
    ${value.missing.length?note(`Falta precisar ${value.missing.map(esc).join(' · ')}`,'info','warn'):''}
    ${value.strategies.map((r,i)=>`<details><summary>${esc(r.name)}</summary><pre>${esc(JSON.stringify(r,null,2))}</pre>
      ${btn('Aceptar en el editor','rlAccept','check','primary',rlArg(i))}</details>`).join('')}</div>`,'rl-wide');
}
actions.rlPacket=async()=>{
  if(!rl.idea?.trim())throw new Error('Primero describí tu hipótesis.');
  rl.packet=await rlApi('idea',{text:rl.idea});
  rlEditor(false);$('#rlPacket').select();
};
actions.rlParse=async()=>rlPreview(await rlApi('interpret',{text:rl.reply||''}));
actions.rlAsk=()=>{
  if(!rl.idea?.trim())throw new Error('Primero describí tu hipótesis.');
  dialog('Autorizar una consulta',`<div class="stack"><p>Se enviará esta idea usando tu suscripción. Podrían consumirse créditos existentes al agotarse la cuota.</p><p>${esc(rl.idea)}</p></div>`,'',
    btn('Volver','close')+btn('Enviar una vez','rlAskYes','agent','primary'));
};
actions.rlAskYes=b=>pending(b,async()=>{
  const reply=await rlApi('connection',{consent:true,model:rl.cfg.model,text:rl.idea});
  await rlPreview(reply.value);
});
actions.rlAccept=(_,i)=>{rlTake(rl.proposals[+i]);closeDialog();rlEditor();};
