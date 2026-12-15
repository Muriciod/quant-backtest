const switchControl=(key,text)=>`<button role="switch" aria-label="${text}" aria-checked="${prefs[key]}" class="switch" type="button" data-do="switch" data-value="${key}"><span></span></button>`;
const preference=(name,note,control)=>`<div class="setting-row"><div class="fill"><b>${name}</b><p>${note}</p></div>${control}</div>`;
function preferenceGroup(key,options,label) {
  return choices(options,prefs[key],'pref'+key,label);
}
function syncSettings() {
  const top=main.scrollTop;
  pages.settings($('#page'),{});
  main.scrollTop=top;
}
for (const key of ['theme','mode','units']) actions['pref'+key]=async (_,v)=>{await save({[key]:v});syncSettings();};
actions.switch=async (_,key)=>{await save({[key]:!prefs[key]});syncSettings();$('[data-value="'+key+'"][role=switch]').focus({preventScroll:true});};
actions.favorite=async (b,a)=>{
  await save({favorites:toggleList(prefs.favorites,a)});
  b.setAttribute('aria-pressed',prefs.favorites.includes(a));
};
actions.prefsLayers=()=>dialog('Capas predeterminadas',`<p>Al abrir un gráfico se muestran solo las capas compatibles con su fuente.</p><div class="layer-list">${layerOptions(prefs.layers)}</div>`,'',
    btn('Cancelar','close','','ghost')+btn('Guardar','saveLayers','check','primary'));
actions.saveLayers=async ()=>{
  await save({layers:$$('input[name=layer]:checked',modal).map(n=>n.value)});
  closeDialog();syncSettings();
};
actions.confirmReset=()=>dialog('Restaurar preferencias',`<div class="stack"><p>Se restablecerán el tema, los favoritos, las opciones del gráfico y las rutas. También se limpiará la lista de simulaciones recientes.</p>${note('Los conjuntos de datos y los archivos de captura se conservan.','verified')}</div>`,'',btn('Cancelar','close','','ghost')+btn('Restaurar','resetPrefs','restart','primary'));
actions.resetPrefs=async ()=>{
  install(await api('reset'));
  currentData=null;prices=null;homePrices=null;
  loadInventory(true).catch(e=>toast(e.message,true));
  lab=defaultLab('ETH');labResult=null;
  navigate('settings');
  toast('Preferencias restauradas. La bienvenida se mostrará al abrir de nuevo.');
};
pages.settings=(el,extra)=>{
  const interval=`<select aria-label="Temporalidad predeterminada" id="prefInterval">${options(intervalNames,prefs.interval)}</select>`;
  const duration=`<select aria-label="Duración de la captura" id="prefSeconds">${options({30:'30 segundos',60:'60 segundos'},prefs.seconds)}</select>`;
  const layerList=prefs.layers.map(k=>layerNames[k]).join(', ');
  el.innerHTML=`${heading('Configuración','Tus preferencias se guardan en este equipo.',btn('Ver bienvenida','welcome','home'))}
    <div class="prefs-layout">
     <div class="stack">
       <section class="panel inset"><h2>Experiencia</h2><div class="setting-list">
        ${preference('Nivel de detalle','Las protecciones están activas en ambos modos.',preferenceGroup('mode',{simple:'Simple',advanced:'Avanzado'},'Nivel de detalle'))}
        ${preference('Tema','Colores de la interfaz y los gráficos.',preferenceGroup('theme',{dark:'Oscuro',light:'Claro'},'Tema'))}
        ${preference('Unidades','Abreviá los volúmenes grandes.',preferenceGroup('units',{full:'Completas',compact:'Cortas'},'Unidades'))}
        ${preference('Animaciones','Se respeta el movimiento reducido de Windows.',switchControl('motion','Animaciones'))}
        ${preference('Texto ampliado','Aumentá el tamaño de lectura.',switchControl('large','Texto ampliado'))}
        ${preference('Mayor contraste','Resaltá textos y divisiones.',switchControl('contrast','Mayor contraste'))}
       </div></section>
       <section class="panel inset stack"><h2>Ayuda y accesos rápidos</h2>
         <p><kbd>Ctrl K</kbd> Buscar · <kbd>F1</kbd> Glosario · <kbd>Esc</kbd> Cerrar panel</p>
         <div class="row wrap">${btn('Glosario','glossary','help')}${documentLink('quant-terminal-user-guide.md','Guía de uso')}</div>
       </section>
     </div>
     <div class="stack">
       <section class="panel inset" id="favoritesSettings"><h2>Mercado y favoritos</h2>
         ${favorites(prefs.favorites,'favorite')}
         <div class="setting-list">
           ${preference('Temporalidad','Intervalo inicial de las velas históricas.',interval)}
           ${preference('Capas visibles',layerList||'Solo precio.',btn('Cambiar','prefsLayers','layers'))}
         </div>
       </section>
       <section class="panel inset"><h2>Carpetas y almacenamiento</h2>
         <div id="folderRows" class="setting-list">${folderRows()}</div>
         ${preference('Duración del monitor','Inicio manual · 64 MiB por demo · 4 GiB de reserva.',duration)}
       </section>
     </div>
    </div>
    <div class="between wrap"><small>Quant Terminal · Quant Backtest ${state.version} · Uso local sin cuenta</small>
      ${btn('Restaurar preferencias','confirmReset','restart','ghost')}</div>`;
  $('#prefInterval').onchange=e=>save({interval:e.target.value}).catch(e=>toast(e.message,true));
  $('#prefSeconds').onchange=e=>save({seconds:Number(e.target.value)}).catch(e=>toast(e.message,true));
  if(extra.favorites) $('#favoritesSettings').scrollIntoView({block:'nearest'});
};
actions.welcome=welcome;
