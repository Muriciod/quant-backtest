const rlOps={gt:'Mayor que',ge:'Mayor o igual',lt:'Menor que',le:'Menor o igual',eq:'Igual',ne:'Distinto',
  cross_up:'Cruza hacia arriba',cross_down:'Cruza hacia abajo',and:'Todas · Y',or:'Alguna · O',not:'Negar',
  within:'Ocurre dentro de',consecutive:'Velas seguidas',sequence:'Secuencia',retest:'Retesteo',window:'Ventana horaria'};
const rlBlock={setup:'Preparación',confirm:'Confirmación',trigger:'Gatillo de entrada',invalidation:'Invalidación y salida',abstain:'Abstención'};
const rlOpsList=Object.keys(rlOps).slice(0,8);
const rlTree=path=>path.split('.').reduce((obj,k)=>obj[k],rl.rule);
function rlAssign(path,v){
  const parts=path.split('.'),key=parts.pop();
  (parts.length?rlTree(parts.join('.')):rl.rule)[key]=v;
  rl.json=null;
}
function rlNode(op){
  const test=()=>({op:'gt',left:'close',right:'ema:20'});
  if(['and','or'].includes(op))return {op,args:[test(),test()]};
  if(op==='not')return {op,arg:test()};
  if(['within','consecutive'].includes(op))return {op,bars:3,arg:test()};
  if(op==='sequence')return {op,bars:3,first:test(),then:test()};
  if(op==='window')return {op,zone:'UTC',start:'09:30',end:'10:30'};
  if(op==='retest')return {op,bars:3,level:'vwap_day',side:rl.side};
  return {...test(),op};
}
function rlRef(path,ref){
  const [body,native]=ref.split('@'),[name,period]=body.split(':');
  const keys=Object.keys(rl.opt.units).filter(n=>!path.endsWith('.level')||rl.opt.units[n]==='price');
  const refs=Object.fromEntries(keys.map(k=>[k,k.toUpperCase().replaceAll('_',' ')]));
  const clocks={'':'Base',...Object.fromEntries(rl.rule.context.map(k=>[k,rlStep[k]]))};
  return `<div class="rl-ref" data-ref="${path}">
    <select aria-label="Indicador" data-refkey="name">${options(refs,name)}</select>
    ${rl.opt.periods[name]?`<input type="number" aria-label="Período" min="2" max="250" step="1" value="${period??''}" data-refkey="period" required>`:''}
    <select aria-label="Temporalidad del indicador" data-refkey="native">${options(clocks,native||'')}</select></div>`;
}
function rlCondition(path,n,optional=false){
  if(!n)return btn('Agregar condición','rlCreate','plus','sm',rlArg(path));
  const op=n.op;
  let children='';
  const field=(k,label)=>`data-node="${path}.${k}" aria-label="${label}"`;
  if(n.args){
    children=n.args.map((v,i)=>rlCondition(path+'.args.'+i,v,n.args.length>2)).join('')+
      (n.args.length<8?btn('Otra condición','rlNewChild','plus','sm',rlArg(path)):'');
  }else if(n.arg)children=rlCondition(path+'.arg',n.arg);
  else if(op==='sequence'){
    children=`<small>Primero</small>${rlCondition(path+'.first',n.first)}<small>Después</small>${rlCondition(path+'.then',n.then)}`;
  }else if(op==='retest'){
    children=`<div class="row wrap">${rlRef(path+'.level',n.level)}<select ${field('side','Dirección')}>${options({long:'Long',short:'Short'},n.side)}</select></div>`;
  }else if(op==='window'){
    children=`<div class="row wrap"><select ${field('zone','Zona horaria')}>${options(['UTC','America/New_York'],n.zone)}</select>
      <input type="time" ${field('start','Desde')} value="${n.start}" required><input type="time" ${field('end','Hasta')} value="${n.end}" required></div>`;
  }else{
    children=`<div class="row wrap">${rlRef(path+'.left',n.left)}<span class="muted">con</span>
      ${typeof n.right==='string'?rlRef(path+'.right',n.right):`<input ${field('right','Umbral')} type="number" step="any" value="${n.right??''}" required>`}
      ${btn(typeof n.right==='string'?'Usar número':'Usar indicador','rlThreshold','','text',rlArg(path))}</div>`;
  }
  return `<div class="rl-node"><div class="row wrap">
    <select data-op="${path}" aria-label="Tipo de condición">${options(rlOps,op)}</select>
    ${'bars' in n?`<label class="row"><input ${field('bars','Velas')} type="number" min="1" max="500" value="${n.bars??''}" required> velas</label>`:''}
    ${optional?ibtn('Quitar condición','rlDrop','close',rlArg(path)):''}</div>${children}</div>`;
}
function rlDescribe(n){
  if(!n)return '';
  if(n.args)return '('+n.args.map(rlDescribe).join(n.op==='and'?' Y ':' O ')+')';
  if(n.arg)return rlOps[n.op]+' '+(n.bars?n.bars+' velas · ':'')+rlDescribe(n.arg);
  if(n.first)return rlDescribe(n.first)+' → '+rlDescribe(n.then)+' en '+n.bars+' velas';
  if(n.level)return 'Retesteo '+n.side+' de '+n.level+' en '+n.bars+' velas';
  if(n.zone)return n.start+' a '+n.end+' '+n.zone;
  return n.left+' '+rlOps[n.op].toLowerCase()+' '+n.right;
}
function rlReview(r){
  return `<div class="stack"><h3>${esc(r.name)} · ${rlStyle[r.style]} · ${rlStep[r.step]}</h3>
    <p>${esc(r.hypothesis)}</p><p>${r.assets.join(', ')} · ${r.hold} velas como máximo · ${r.risk_bp} pb en riesgo · Entrada en i+2</p>
    ${['long','short'].filter(s=>[s,'both'].includes(r.direction)).map(s=>`<h3>${rlSide[s]}</h3>${Object.entries(rlBlock).filter(([k])=>r[s][k]).map(([k,title])=>`<p><b>${title}</b> · ${esc(rlDescribe(r[s][k]))}</p>`).join('')}`).join('')}
    <p>Stop ${r.stop==='structure'?'estructural':'de '+r.atr_mult+' ATR'} · Objetivo ${r.target==='structure'?'estructural':r.reward+' R'} · Espera ${r.cooldown} velas</p>
    <small>${esc(r.limitations)}</small></div>`;
}
function rlVisual(r){
  const numeric=(k,title,min,max,step=1)=>rlInput(title,r[k],`type="number" data-node="${k}" min="${min}" max="${max}" step="${step}" required`);
  const choice=(k,title,vals)=>rlSelect(title,vals,r[k],`data-node="${k}"`);
  const clocks=rl.opt.schema.oneOf.map(x=>x.properties).filter(p=>p.style.const===r.style);
  const steps=Object.fromEntries(clocks.map(p=>[p.step.const,rlStep[p.step.const]]));
  const duration=clocks.find(p=>r.step===p.step.const)?.hold||{};
  const context=Object.fromEntries(Object.entries(rlStep).filter(([m])=>+m>r.step));
  return `<div class="rl-layout rl-editor"><div class="stack">
    ${rlPanel('Definición',`<div class="rl-fields">
      ${rlInput('Nombre',r.name,'data-node="name" maxlength="100" required')}
      ${choice('style','Modalidad',rlStyle)}${choice('direction','Dirección',rlSide)}
      ${choice('step','Vela principal',steps)}
      ${numeric('hold','Duración en velas',duration.minimum||1,duration.maximum||168)}
      ${numeric('cooldown','Espera tras salida',0,500)}</div>
      <h3>Contratos USDT</h3>${rlPick('assets',Object.fromEntries(assets.map(k=>[k,k])),r.assets,'rlRulePick')}
      ${Object.keys(context).length?`<h3>Contexto superior</h3>${rlPick('context',context,r.context,'rlRulePick')}`:''}
      <details><summary>Hipótesis, justificación y límites</summary><div class="stack">${Object.entries({hypothesis:'Hipótesis económica',rationale:'Justificación',refutation:'Refutación',limitations:'Limitaciones'}).map(([k,t])=>rlInput(t,r[k],`data-node="${k}" maxlength="1000" required`)).join('')}</div></details>`)}
    ${rlPanel('Bloques de condiciones',`<small>Las señales opuestas se anulan. Se usan únicamente velas completadas. Los valores iniciales son editables.</small>
      ${Object.entries(rlBlock).map(([k,title])=>`<div class="rl-block"><h3>${title}</h3>${rlCondition(rl.side+'.'+k,r[rl.side][k],k!=='trigger')}</div>`).join('')}`,
      choices({long:'Long',short:'Short'},rl.side,'rlSide','Reglas por lado'))}</div>
    <div class="stack">${rlPanel('Salidas y riesgo',`<div class="form-grid">${choice('stop','Stop loss',{atr:'ATR',structure:'Estructura'})}
      ${numeric('atr_mult','Múltiplo de ATR',.1,10,'any')}${choice('target','Take profit',{fixed:'R fijo',structure:'Estructura'})}
      ${numeric('reward','Objetivo en R',.1,20,'any')}${numeric('risk_bp','Riesgo (pb)',1,25)}</div>
      ${Object.entries({partial:'Salida parcial a 1 R',trailing:'Trailing stop',breakeven:'Mover stop a entrada'}).map(([k,t])=>
        `<label class="row"><input type="checkbox" data-node="${k}" ${r[k]?'checked':''}>${t}</label>`).join('')}
      <small>Los parámetros ATR y R fijo solo intervienen con la salida correspondiente. La invalidación permite salir por señal o pérdida de impulso.</small>`)}
      ${rlPanel('Revisión',`<small>${r.direction==='both'?'Se usan ambos lados.':'Solo se opera '+rlSide[r.direction]+'.'} Hipótesis exploratoria. Cada guardado local conserva una versión.</small>
      ${btn('Validar y revisar reglas','rlReview','verified')}${btn('Guardar versión','rlStore','check')}
      ${btn('Preparar backtest','rlBacktest','arrow','primary')}${btn('Exportar regla JSON','rlRuleExport','download','ghost')}`)}
    </div></div>`;
}
function rlEditor(reset=true){
  if(!rl.rule)rlTake(rl.opt.templates[0]);
  const r=rl.rule;
  const modes=choices({visual:'Visual',text:'Texto',json:'JSON v1'},rl.mode,'rlMode','Modo del editor');
  rlFrame(`<div class="between wrap">${modes}<div class="row wrap">${rlGo('templates','Cambiar plantilla','layers','sm')}
    ${btn('Importar','rlImport','document','sm')}${btn('Nueva','rlBlank','plus','sm')}</div></div>
    ${rl.mode==='visual'?rlVisual(r):rl.mode==='text'?rlText():rlPanel('Contrato declarativo',`<textarea aria-label="JSON de estrategia" id="rlJson" rows="20" class="mono" maxlength="65536">${esc(rl.json??JSON.stringify(r,null,2))}</textarea>
      <div class="row wrap">${btn('Validar y editar','rlJsonApply','check','primary')}${btn('Exportar regla JSON','rlRuleExport','download')}</div>`)}`,reset);
  if(rl.mode==='text'){
    $('#rlIdea').oninput=e=>{rl.idea=e.target.value;rl.packet=null;$('#rlPacket')?.closest('label').remove();};
    $('#rlReply').oninput=e=>rl.reply=e.target.value;
    return;
  }
  if(rl.mode==='json'){$('#rlJson').oninput=e=>rl.json=e.target.value;return;}
  $$('[data-node]',rl.root).forEach(input=>{
    const path=input.dataset.node;
    input.oninput=()=>{
      const v=input.type==='number'?(input.value?input.valueAsNumber:null):input.type==='checkbox'?input.checked:path==='step'?+input.value:input.value;
      rlAssign(path,v);
      if(path==='direction'&&v!=='both')rl.side=v;
      if(path==='style'||path==='step'){
        const steps=rl.opt.schema.oneOf.map(x=>x.properties).filter(p=>p.style.const===r.style);
        const defaults=steps.find(p=>p.step.const===r.step)||steps[0];
        r.step=defaults.step.const;
        if(r.hold!==null)r.hold=clamp(r.hold,defaults.hold.minimum||1,defaults.hold.maximum);
        r.context=r.context.filter(m=>m>r.step);
        toast('Revisá el contexto y la duración ajustada antes de validar.');
      }
      if(['style','step','direction'].includes(path))rlEditor(false);
    };
  });
  $$('[data-op]',rl.root).forEach(el=>el.onchange=()=>{
    const node=rlTree(el.dataset.op);
    if(rlOpsList.includes(node.op)&&rlOpsList.includes(el.value))node.op=el.value;
    else if(node.args&&['and','or'].includes(el.value))node.op=el.value;
    else rlAssign(el.dataset.op,rlNode(el.value));
    rlEditor(false);
  });
  $$('[data-ref]',rl.root).forEach(box=>{
    const value=k=>$(`[data-refkey="${k}"]`,box)?.value;
    box.oninput=e=>{
      const name=value('name'),native=value('native'),changed=e.target.dataset.refkey==='name';
      const period=rl.opt.periods[name]&&(changed?rl.opt.periods[name]:value('period'));
      rlAssign(box.dataset.ref,name+(rl.opt.periods[name]?':'+period:'')+(native?'@'+native:''));
      if(changed)rlEditor(false);
    };
  });
}
actions.rlBlank=()=>{
  rlTake(rl.opt.templates[0]);
  const blocks=()=>({setup:null,confirm:null,trigger:rlNode('gt'),invalidation:null,abstain:null});
  Object.assign(rl.rule,{id:'custom',name:'Mi estrategia',direction:'long',hypothesis:'',rationale:'',context:[],long:blocks(),short:blocks()});
  rl.rule.short.trigger.op='lt';
  rlEditor();
};
actions.rlRulePick=(b,k)=>{
  const g=b.dataset.group,v=g==='assets'?k:+k,list=rl.rule[g];
  if(list.includes(v)){
    if(g==='assets'&&list.length===1)return toast('Elegí al menos un activo.');
    if(g==='context'&&JSON.stringify([rl.rule.long,rl.rule.short]).includes('@'+k+'"'))return toast('El contexto todavía se usa en un bloque.',true);
    list.splice(list.indexOf(v),1);
  }else list.push(v);
  rlEditor(false);
};
actions.rlMode=(_,mode)=>{rl.mode=mode;rlEditor();};
actions.rlSide=(_,side)=>{rl.side=side;rlEditor(false);};
actions.rlCreate=(_,path)=>{rlAssign(path,rlNode('gt'));rlEditor(false);};
actions.rlThreshold=(_,path)=>{rlAssign(path+'.right',typeof rlTree(path).right==='string'?0:'close');rlEditor(false);};
actions.rlNewChild=(_,path)=>{rlTree(path).args.push(rlNode('gt'));rlEditor(false);};
actions.rlDrop=(_,path)=>{
  if(path.includes('.args.'))rlTree(path.slice(0,path.lastIndexOf('.'))).splice(+path.split('.').at(-1),1);
  else rlAssign(path,null);
  rlEditor(false);
};
function rlRuleText(){
  if(rl.mode==='json')return $('#rlJson').value;
  for(const el of $$('[data-node], [data-refkey]',rl.root)){
    if(!el.reportValidity())throw new Error('Revisá los campos de la regla.');
    if(el.type==='number'&&el.dataset.node)rlAssign(el.dataset.node,el.valueAsNumber);
  }
  return JSON.stringify(rl.rule);
}
const rlValid=()=>rlApi('validate',{text:rlRuleText()});
actions.rlJsonApply=async()=>{rl.rule=await rlValid();rl.rule.origin='human';rl.json=null;rl.mode='visual';rlEditor();};
actions.rlReview=async()=>dialog('Reglas validadas',rlReview(await rlValid()),'rl-wide',
  btn('Volver','close')+btn('Preparar backtest','rlBacktest','arrow','primary'));
actions.rlStore=b=>pending(b,async()=>{
  const result=await rlApi('save',{id:rl.ruleId,text:rlRuleText()});
  rl.ruleId=result.id;rl.rule=result.rule;rl.json=null;
  toast('Versión '+result.rule.version+' guardada en Mis estrategias.');
});
actions.rlBacktest=async()=>{
  const r=await rlValid();
  if(!rl.basket.some(v=>JSON.stringify(v)===JSON.stringify(r)))rlAdd(r);
  closeDialog();await rlOpen('start');
};
actions.rlRuleExport=async()=>toast('Regla guardada en la carpeta de resultados · '+await rlApi('rule',{text:rlRuleText()}));
