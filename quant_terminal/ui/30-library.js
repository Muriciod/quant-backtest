const categories = {
  candidata:'A · Candidata para investigación adicional', insuficiente:'B · Evidencia insuficiente',
  desfavorable:'C · Económicamente desfavorable', datos:'D · Limitaciones de datos',
  técnica:'Desarrollo técnico', pendiente:'Pendiente de factibilidad', 'NO-GO':'NO-GO · No avanzar',
};
const docKinds = {informe:'Informes',protocolo:'Protocolos',guía:'Documentación',gráfico:'Gráficos',panel:'Paneles'};
let docStack=[], currentDoc=null, readSerial=0;
function docButton(d,compact=false) {
  const label=compact?`${({informe:'Informe',protocolo:'Protocolo',guía:'Anexo',gráfico:'Gráfico',panel:'Panel'})[d.kind]} ${d.version}`:esc(d.title);
  return `<button type="button" class="btn sm doc-button" title="${esc(d.title)}" data-doc="${esc(d.id)}">${icon(['gráfico','panel'].includes(d.kind)?'chart':'document',15)}${label}</button>`;
}
async function readDocument(key, back=false) {
  if(!modal.open) {docStack=[]; currentDoc=null;}
  if(currentDoc && !back && currentDoc!==key) docStack.push(currentDoc);
  const serial=++readSerial;
  currentDoc=key;
  dialog('Biblioteca',loading('Abriendo el documento local…'),'reader');
  try {
    const d=await api('document',{id:key});
    if(!modal.open || currentDoc!==d.id || serial!==readSerial || !modal.classList.contains('reader')) return;
    const prev=docStack.length?ibtn('Documento anterior','docBack','left'):'';
    const title=prev+`<span>${esc(d.title)}</span>`;
    if(d.kind==='gráfico') {
      dialog(title,`<button type="button" class="figure" data-do="figure" aria-label="Alternar tamaño del gráfico"><img src="${d.body}" alt="${esc(d.title)}"></button>`,'reader graphic');
    } else if(d.kind==='panel') {
      dialog(title,`<iframe sandbox="allow-scripts" title="${esc(d.title)}"></iframe>`,'reader original');
      // Los únicos scripts admitidos en el marco proceden del panel cuyo SHA-256 comprobó Python.
      $('iframe',modal).srcdoc=d.body.replace(/<script(?=\s|>)/gi,`<script nonce="${nonce}"`);
    } else {
      dialog(title,`<article class="prose">${d.body}</article>`,'reader');
      for(const table of $$('.prose table',modal)) {
        const parent=document.createElement('div');
        parent.className='scroll-table';parent.tabIndex=0;
        table.replaceWith(parent);parent.append(table);
      }
    }
  } catch(err) {
    if(serial===readSerial && modal.open && modal.classList.contains('reader'))
      dialog('Documento no disponible',note(esc(err.message),'info','warn'),'',btn('Cerrar','close','','primary'));
  }
}
actions.docBack=()=>readDocument(docStack.pop(),true);
actions.figure=b=>b.classList.toggle('natural');
const documentLink = (file,label)=>`<button type="button" class="btn" data-doc="${file}">${icon('document',17)}${label}</button>`;
let research;
function filterSection() {
  const r=research;
  const studies=catalogue.studies, docs=catalogue.documents;
  const unique=(rows,k)=>[...new Set(rows.map(s=>s[k]).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'es'));
  const versions=unique(docs,'version').sort((a,b)=>b.localeCompare(a,'es',{numeric:true}));
  function select(k,label,items) {
    const vals=Array.isArray(items)?Object.fromEntries(items.map(v=>[v,v])):items;
    return `<select data-filter="${k}" aria-label="${label}" title="${label}">${options({'':label,...vals},r[k])}</select>`;
  }
  const records=r.tab==='studies';
  return `<div class="research-filters">
    <label class="finder">${icon('search')}<input type="search" id="researchSearch" aria-label="Buscar en la biblioteca" value="${esc(r.query)}" placeholder="${records?'Nombre o identificador':'Título del documento'}"></label>
    ${select('version','Versión',versions)}
    ${records?select('asset','Activo',assets)+select('category','Estado científico',categories)+btn('Más filtros','moreFilters','filter','ghost',`aria-expanded="${r.more}"`):select('type','Tipo de documento',docKinds)}
    ${ibtn('Quitar filtros','resetFilters','restart')}
   </div>
   ${records&&r.more?`<div class="research-filters extra">${select('family','Familia',unique(studies,'family'))}${select('kind','Tipo de estrategia',unique(studies,'kind'))}${select('horizon','Horizonte',unique(studies,'horizon').filter(x=>x!=='NA'))}</div>`:''}`;
}
function studyMatches(s) {
  const r=research;
  return (!r.asset||s.symbols.includes(r.asset)) && (!r.version||s.version.split(' ').includes(r.version)) &&
    ['category','family','kind','horizon'].every(k=>!r[k]||s[k]===r[k]) &&
    norm([s.id,s.mechanism,s.family,s.kind,s.lesson,s.assets,s.original_decision,s.variables_variants].join(' ')).includes(norm(r.query.trim()));
}
function scientificKey(k) {
  return `<span class="decision ${esc(k)}">${esc(categories[k])}</span>`;
}
const fact=(title,text)=>text && text!=='NA'?`<div><dt>${title}</dt><dd>${esc(text)}</dd></div>`:'';
function studyDetail(s) {
  const versions=s.version.split(' ');
  const linked=catalogue.documents.filter(d=>versions.includes(d.version)||s.id==='OFA-01' && d.id==='protocolo-0.14.0.md');
  const sources=linked.filter(d=>['informe','protocolo','gráfico','panel'].includes(d.kind)||d.id.startsWith('plan-0.1.'));
  const more=linked.filter(d=>!sources.includes(d));
  const noReturns=!s.net && !s.gross;
  const reason = s.category==='técnica'?'Piloto técnico sin evaluación económica.':'No se calcularon retornos para esta hipótesis.';
  const n=advanced();
  return `<div class="between wrap"><span class="code-id">${esc(s.id)}</span>${scientificKey(s.category)}</div>
    <h2>${esc(s.mechanism)}</h2>
    <p class="lesson">${esc(s.lesson)}</p>
    <div class="outcome"><small>Decisión original</small><b>${esc(s.original_decision)}</b>
    ${noReturns?`<p>${reason}</p>`:''}</div>
    <dl class="facts">
      ${fact('Activos',s.assets.replace('UM cinco','perpetuos de BTC, ETH, NEAR, AVAX y LINK').replace('UM ','Perpetuos · '))}
      ${fact('Horizonte',s.horizon)}${fact('Versiones',versions.join(' · '))}${fact('Período',s.period)}
      ${fact('Limitaciones',s.limits)}
      ${n?fact('Condición de reapertura',s.reopening):''}
      ${n?fact('Variables y variantes',s.variables_variants)+fact('Intervalo',s.interval)+fact('Muestra',s.sample)+fact('Potencia',s.power)+fact('Costos · registro',s.costs):''}
    </dl>
    ${noReturns?'':`<section class="published"><h3>Resultado registrado</h3>
      <div class="form-grid">${metric('Bruto',esc(s.gross||'Sin dato'))}${metric('Neto',esc(s.net||'Sin dato'))}</div>
      <p>${esc(s.unit_scope)}. Cada cifra conserva su unidad y alcance originales. Las barras separan resultados.</p></section>`}
    <section><h3>Fuentes y gráficos</h3><div class="row wrap source-links">${sources.map(d=>docButton(d,['informe','protocolo'].includes(d.kind))).join('')}</div>
      ${more.length?`<details><summary>Más documentación (${more.length})</summary><div class="row wrap source-links">${more.map(d=>docButton(d)).join('')}</div></details>`:''}
    </section>`;
}
function updateResearch(preserveList=false) {
  const r=research, root=$('#libraryResults');
  if(r.tab==='studies') {
    const items=catalogue.studies.filter(studyMatches);
    if(!items.length) {root.innerHTML=empty('Sin coincidencias','Ninguna entrada cumple todos los filtros.',btn('Limpiar filtros','resetFilters','reset'),'search');return;}
    const selected=items.find(x=>x.id===r.selected)||items[0];
    r.selected=selected.id;
    if(!preserveList) {
      root.innerHTML=`<div class="study-layout">
        <div class="panel study-menu"><div class="panel-head"><h2>Registro</h2><span class="label">${items.length} de ${catalogue.studies.length}</span></div>
        <div class="study-scroll">${items.map(s=>`<button type="button" data-do="selectStudy" data-value="${esc(s.id)}">
          <span class="between"><span class="code-id">${esc(s.id)}</span><small>${s.version.split(' ').at(-1)}</small></span>
          <b>${esc(s.mechanism)}</b><small>${esc(s.original_decision)}</small></button>`).join('')}</div></div>
        <article id="studyDetail" class="panel inset stack" aria-live="polite"></article></div>`;
    }
    $$('[data-do=selectStudy]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.value===selected.id));
    $('#studyDetail').innerHTML=studyDetail(selected);
    $('#studyDetail').scrollTop=0;
    if(!preserveList) {
      const b=$('[data-do=selectStudy][aria-pressed=true]');
      if(b) $('.study-scroll').scrollTop=b.offsetTop;
    }
    return;
  }
  const choices=catalogue.documents.filter(d=>(!r.version||d.version===r.version) &&
    (!r.type||d.kind===r.type) && (r.tab!=='figures'||['panel','gráfico'].includes(d.kind)) &&
    norm(d.title+' '+d.id).includes(norm(r.query.trim()))).sort((a,b)=>b.version.localeCompare(a.version,'es',{numeric:true}));
  root.innerHTML=choices.length ? `<div class="panel document-list">${choices.map(d=>`<button type="button" data-doc="${d.id}">${icon(['panel','gráfico'].includes(d.kind)?'chart':'document',20)}<b>${esc(d.title)}</b>
    <small>${d.version}</small><span class="doc-kind">${d.kind}</span>${icon('right',16)}</button>`).join('')}</div>`:empty('Sin documentos','Probá otra versión o palabra.',btn('Limpiar filtros','resetFilters','reset'),'research');
}
function buildLibrary() {
  $('#libraryFilters').innerHTML=filterSection();
  $('#researchSearch').oninput=e=>{research.query=e.target.value;updateResearch();};
  $$('[data-filter]').forEach(node=>node.onchange=e=>{research[node.dataset.filter]=node.value;updateResearch();});
  updateResearch();
}
function newFilter(tab='studies') {
  return {tab,query:'',version:'',type:'',more:false,selected:''};
}
actions.selectStudy=(_,v)=>{
  research.selected=v;updateResearch(true);
  if(window.innerWidth<930) $('#studyDetail').scrollIntoView({block:'start'});
};
actions.resetFilters=()=>{research=newFilter(research.tab);buildLibrary();};
actions.moreFilters=()=>{research.more=!research.more;buildLibrary();};
actions.libraryTab=(_,v)=>{
  research=newFilter(v);
  $$('[data-do=libraryTab]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.value===v));
  buildLibrary();
};
actions.taxonomy=()=>dialog('Cómo leer el registro',`<div class="stack">
  ${Object.keys(categories).map(scientificKey).join('')}
  <p>Las letras orientan la lectura. Cada ficha conserva el veredicto original, incluso cuando sea anterior a esta clasificación.</p>
  <p>Las cifras de estudios distintos pueden tener otras unidades, costos y períodos. No sirven para hacer un ranking.</p>
  ${documentLink('research-audit.md','Leer la auditoría completa')}</div>`);
pages.research=async (el,extra,id)=>{
  if(!extra.resume||!research) research=newFilter();
  el.innerHTML=loading('Abriendo la biblioteca local…');
  catalogue??=await api('library');
  if (id!==epoch) return;
  el.innerHTML=`${heading('Investigaciones','Archivo científico. La confirmación de una '+term('Ventaja económica','ventaja económica')+' sigue pendiente.',btn('Guía de estados','taxonomy','help'))}
    ${choices({studies:'Hipótesis y pilotos',docs:'Documentos',figures:'Gráficos y paneles'},research.tab,'libraryTab','Biblioteca','tabs')}
    <div id="libraryFilters"></div><div id="libraryResults"></div>`;
  buildLibrary();
};
