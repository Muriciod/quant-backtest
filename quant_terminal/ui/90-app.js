let inventoryTask;
function loadInventory(refresh=false) {
  if (!inventoryTask || refresh) {
    const task = api('datasets').then(rows=>{
      if(task===inventoryTask) {
        currentData = rows;
        if($('#located')) $('#located').textContent = datasetHint();
      }
      return rows;
    });
    inventoryTask=task;
  }
  return inventoryTask;
}
async function startApp() {
  try {
    install(await api('boot'));
    if(state.researcher) navigate('researcher');
    else if(state.alpha) navigate('discovery',{alpha:true});
    else {
      loadInventory().catch(e=>toast(e.message,true));
      navigate('home');
      nightSync();
      if (!prefs.welcomed) welcome();
    }
    if (state.warning) toast(state.warning,true);
    main.dataset.ready = 'true';
  } catch (e) {
    main.innerHTML = empty('No se pudo iniciar Quant Terminal',esc(e.message),btn('Reintentar','start','restart'),'info');
  }
}
actions.start = startApp;
window.addEventListener('pywebviewready', startApp, {once:true});
