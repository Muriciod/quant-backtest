const folderLabels={
  project:['Proyecto Quant Backtest','Carpeta con results, docs y market-data.'],
  local:['Datos de minutos e interés abierto','Carpeta local con um-0150 y oi-0220.'],
  external:['Piloto del libro histórico','Carpeta externa que contiene L2-0170.'],
  storage:['Almacenamiento de demostraciones','Destino local de las capturas, fuera de Git y OneDrive.'],
};
function folderRows(includeStorage=true) {
  return Object.entries(folderLabels).filter(([k])=>includeStorage||k!=='storage').map(([key,[name,desc]])=>
    `<div class="setting-row"><div class="fill"><b>${name}</b><p>${desc}</p><div class="path">${esc(state.folders[key])}</div></div>
    ${btn('Elegir','chooseFolder','folder','',`data-value="${key}" aria-label="Elegir carpeta · ${name}"`)}</div>`).join('');
}
actions.chooseFolder=async (b,key)=>pending(b,async()=>{
  const prev=state.folders[key], id=epoch;
  const updated=await api('choose',{key});
  if(prev===updated.folders[key]) return;
  install(updated);
  if(key!=='storage') {
    currentData=null;prices=null;homePrices=null;
    loadInventory(true).catch(e=>toast(e.message,true));
  }
  if(id!==epoch) return;
  if(view==='data') {
    dataSettings();
    renderData();
  } else if(view==='settings') {
    $('#folderRows').innerHTML=folderRows();
  } else if(view==='live') navigate('live');
  toast('Carpeta actualizada. Los archivos se mantienen en su ubicación.');
});
function dataSettings() {
  dialog('Localizar datos',`<p>Elegí las carpetas que ya usabas con Quant Backtest. La aplicación solo lee archivos conocidos y no mueve ni descarga datos.</p>
    <div class="setting-list">${folderRows(false)}</div>`,'wide',btn('Listo','close','check','primary'));
}
actions.localize=dataSettings;
let dataKind='all', dataQuery='', dataSelection=null;
const groups={all:'Todos',um:'Perpetuos',spot:'Contado',pilot:'Pilotos',demo:'Sintéticos'};
const dataGroup=row=>row.id.includes('-')?row.id.split('-')[0]:'pilot';
function datasetPath(row) {
  if(row.id.startsWith('demo-')) return row.path;
  const base=state.folders[row.id==='book'?'external':'project'];
  const extra=row.id==='um-oi'?`${state.folders.local}\\oi-0220 · otras fuentes registradas en ${state.folders.project}\\market-data\\raw`:row.id==='um-minute'?state.folders.local+'\\um-0150':'';
  const path=base+'\\'+row.path.replaceAll('/','\\');
  return extra?extra+' · Inventario en '+path:path;
}
function dataDetails(row) {
  const id=row.id;
  const facts=`${fact('Activos',row.assets.join(', '))}${fact('Intervalos',row.intervals.map(i=>intervalNames[i]||i).join(' · '))}
    ${fact('Rango UTC',row.dates?row.dates.map(d=>day(d)).join(' y '):row.start?day(row.start)+' a '+day(row.end):'No determinado')}
    ${fact('Fuente',row.source)}${fact('Tamaño',bytes(row.bytes))}${fact('Cobertura',row.coverage||'No disponible')}
    ${fact('Integridad',row.quality)}${fact('Faltantes y límites',row.missing||(row.available?'Sin faltantes informados':'No se pudo comprobar'))}
    ${fact('Verificación',row.verified?when(Date.parse(row.verified)):'Sin comprobar en esta sesión')}`;
  const open=row.available && (id.startsWith('demo-')||['book','footprint','um-hourly','um-minute','um-oi'].includes(id));
  dialog(esc(row.label),`<dl class="facts">${facts}</dl><div class="source-path"><b>Ubicación</b><div class="path">${esc(datasetPath(row))}</div></div>
    ${id.startsWith('spot-')?note('Contado se conserva para inventario y verificación. Los gráficos históricos se basan en contratos perpetuos.'):''}
    ${id==='um-oi'?note('Cantidad abierta en la vista histórica. No se evaluaron retornos posteriores de OI-01.'):''}
    ${note('La verificación compara la huella de los archivos contra las referencias del proyecto.','verified')}`,
    'wide',btn('Verificar','verifyOne','verified','',`data-value="${id}"`)+(open?btn('Abrir visor','viewData','arrow','primary',`data-value="${id}"`):btn('Localizar datos','localize','folder','primary')));
}
actions.dataDetails=(_,id)=>{
  dataSelection=id;
  dataDetails(currentData.find(x=>x.id===id));
};
actions.viewData=(_,id)=>{
  if(['footprint','book'].includes(id)) return navigate('flow',{tab:id});
  if(id.startsWith('demo-')) return navigate('market',{demo:true,asset:id.split('-')[1]});
  navigate('market',{interval:id==='um-minute'?'5m':'1h',oi:id==='um-oi'});
};
actions.verifyOne=(button,key)=>pending(button,async()=>{
  const rows=currentData;
  const row=rows.find(r=>r.id===key);
  try {
    const checked=await api('verify',{id:key});
    Object.assign(row,{available:true,missing:null},checked);
  } catch(e) {
    row.verified=null;row.quality='Verificación fallida';row.available=false;row.missing=e.message;
  }
  if (currentData!==rows||view!=='data') return;
  renderRows();
  if (modal.open && dataSelection===key && $('[data-do=verifyOne]',modal)) dataDetails(row);
});
function renderRows() {
  const rows=currentData.filter(r=>(dataKind==='all'||dataGroup(r)===dataKind) &&
    norm([r.label,r.assets.join(' '),r.source,r.intervals.join(' ')].join(' ')).includes(norm(dataQuery)));
  const list=$('#dataRows');
  const qty=currentData.filter(r=>r.available).length;
  $('#dataSummary').textContent=qty+' de '+currentData.length+' conjuntos disponibles · '+rows.length+' en la vista';
  list.innerHTML=rows.length?`<div class="data-row data-caption"><span>Conjunto y fuente</span><span>Activos</span><span>Rango UTC</span><span>Tamaño</span><span>Estado</span><span></span></div>`+rows.map(row=>{
    const dates=row.dates?row.dates.map(d=>day(d)).join(' y '):row.start?day(row.start)+' – '+day(row.end):'Sin rango';
    const status=!row.available?'No disponible':row.verified?'Verificado':row.quality.includes('parcial')?'Parcial':'Por verificar';
    return `<button type="button" class="data-row" data-do="dataDetails" data-value="${row.id}">
      <span><b>${esc(row.label)}</b><small>${esc(row.source)}</small></span>
      <span>${row.assets.join(' · ')}</span>
      <span>${dates}<small>${row.intervals.map(v=>intervalNames[v]||v).join(' · ')}</small></span>
      <span>${bytes(row.bytes)}</span>
      <span class="row quality ${row.available?(row.verified?'positive':''):'warn-text'}">${icon(row.available?(row.verified?'verified':'clock'):'info',16)}${status}</span>
      ${icon('right',16)}</button>`;
  }).join(''):empty('Sin coincidencias','Cambiá la búsqueda o elegí otro tipo de datos.',btn('Mostrar todos','dataGroup','reset','','data-value="all"'),'data');
}
async function renderData(refresh=false) {
  const id=epoch;
  $('#dataRows').innerHTML=loading('Revisando el inventario de fuentes autorizadas…');
  $('#dataSummary').textContent='Comprobación local en curso';
  const rows=await loadInventory(refresh);
  if(id!==epoch||currentData!==rows) return;
  renderRows();
}
actions.dataGroup=(_,kind)=>{
  dataKind=kind;
  if(kind==='all') {dataQuery='';$('#dataSearch').value='';}
  $$('[data-do=dataGroup]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.value===kind));
  if(currentData) renderRows();
};
actions.reloadData=b=>pending(b,async()=>{
  prices=null;homePrices=null;
  await renderData(true);
});
pages.data=async (el,extra)=>{
  if(!extra.resume) {dataKind='all';dataQuery='';}
  el.innerHTML=`${heading('Datos locales','Elegí un conjunto para consultar su cobertura, ubicación e integridad.',ibtn('Actualizar inventario','reloadData','restart')+btn('Localizar carpetas','localize','folder','primary'))}
    <div class="between wrap">${choices(groups,dataKind,'dataGroup','Tipo de fuente','tabs')}
      <label class="finder">${icon('search')}<input type="search" id="dataSearch" aria-label="Filtrar datos" placeholder="Activo o fuente" value="${esc(dataQuery)}"></label></div>
    <div class="between wrap"><span class="label" id="dataSummary" role="status"></span>${note('2025 reservado · Solo lectura','shield')}</div>
    <section class="panel" id="dataRows"></section>
    ${note('El inventario describe los archivos que reconoce la aplicación. Una huella válida confirma la identidad del archivo, incluso si la serie original tiene huecos.') }`;
  $('#dataSearch').oninput=e=>{dataQuery=e.target.value;if(currentData)renderRows();};
  await renderData();
};
