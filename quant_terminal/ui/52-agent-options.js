const aiSpeeds={1:'1 min/s',4:'4 min/s',12:'12 min/s',30:'30 min/s'};
const aiFields={
  capital:'Capital inicial · USDT',seed:'Semilla',size:'Tamaño por entrada · %',risk:'Riesgo por posición · %',
  exposure:'Exposición total · %',positions:'Posiciones simultáneas',concentration:'Por activo · %',
  daily:'Pérdida diaria · %',drawdown:'Caída máxima · %',correlated:'Mismo sentido · %',
  duration:'Duración máxima · min',errors:'Errores antes de pausar',stop:'Stop · pb',target:'Objetivo · pb',
  fee:'Comisión por lado · pb',slippage:'Deslizamiento por lado · pb',spread:'Spread total · pb',latency:'Latencia adicional · min'
};
const aiGroups=[
  ['Cuenta y reproducción',['capital','seed','size','duration']],
  ['Límites de riesgo',['risk','exposure','positions','concentration','daily','drawdown','correlated','errors']],
  ['Protección y costos',['stop','target','fee','slippage','spread','latency']]
];
actions.agentConfig=()=>{
  const s=ai.data, c=s.config, locked=s.archive||aiActive(s), attr=locked?'disabled':'';
  const select=(k,title,items)=>`<label class="field">${title}<select name="${k}" ${attr}>${options(items,c[k])}</select></label>`;
  function field(k) {
    const [min,max]=ai.setup.bounds[k],step=['positions','duration','seed','errors','latency'].includes(k)?1:'any';
    return `<label class="field">${aiFields[k]}<input required type="number" name="${k}" min="${min}" max="${max}" step="${step}" value="${c[k]}" ${attr}></label>`;
  }
  const form=`<form id="agentConfig" class="stack">
    ${note(locked?'Estos parámetros se fijaron antes de iniciar la sesión.':'Son parámetros para practicar con dinero ficticio. Cada inicio crea un diario nuevo.','shield')}
    ${locked?`<div class="ai-stat-grid" id="riskSnapshot">
      ${metric('Exposición',pc(s.account.exposure/s.account.equity),'Tope al entrar '+num(c.exposure,1)+' %')}
      ${metric('Pérdida del día',pc(s.account.daily_loss),'Límite '+num(c.daily,2)+' %')}
      ${metric('Caída actual',pc(s.account.drawdown),'Límite '+num(c.drawdown,2)+' %')}
      ${metric('Posiciones',s.positions.length+' / '+c.positions,'Corte '+time(s.time)+' UTC')}
    </div>`:''}
    <div class="ai-form-top">${select('model','Motor',ai.setup.models)}${select('scenario','Escenario',aiScenarios)}${select('speed','Ritmo de simulación',aiSpeeds)}</div>
    ${aiGroups.map(([title,keys])=>`<h3>${title}</h3><div class="ai-form-fields">${keys.map(field).join('')}</div>`).join('')}
    <p class="small">100 pb equivalen al 1 %. El riesgo incluye costos al stop. Los límites de entrada se calculan sobre el capital virtual actualizado. Se suman todas las posiciones en la misma dirección para limitar la exposición correlacionada. El día cambia a medianoche UTC.</p>
    <p class="small">La primera apertura posible es la siguiente al cierre. La latencia agrega minutos completos. En la demo, el funding fijo es 1 pb cada 8 h. Solo se simulan órdenes de mercado, sin cola verificada.</p>
  </form>`;
  dialog('Configuración de la demostración',form,'ai-dialog',locked?btn('Entendido','close','','primary'):
    btn('Valores iniciales','agentDefaults','restart','ghost')+btn('Aplicar configuración','agentApply','check','primary'));
  $('#agentConfig').onsubmit=e=>{e.preventDefault();$('[data-do=agentApply]')?.click();};
};
actions.agentDefaults=()=>{
  for(const [key,value] of Object.entries(ai.setup.defaults)) $('#agentConfig').elements[key].value=value;
};
actions.agentApply=b=>pending(b,async()=>{
  const form=$('#agentConfig');
  if(!form.reportValidity()) return;
  const config=Object.fromEntries([...form.elements].map(el=>[el.name,['model','scenario'].includes(el.name)?el.value:Number(el.value)]));
  const preview=await api('agent_preview',{config,...aiSelection()});
  if(!form.isConnected) return;
  ai.draft=true;ai.config=config;ai.tab='panel';closeDialog();aiRender(preview,true);
});
actions.agentGuide=async()=>{
  const fit=await api('agent_validation');
  dialog('Cómo toma decisiones',`<div class="stack">
   <h3>Reglas de referencia</h3>
   <p>El canal de Donchian compara el último cierre con los extremos de las 20 velas anteriores. Si lo supera por arriba propone un largo. Por debajo propone un corto. Dentro del rango puede seguir esperando.</p>
   <h3>Regresión logística local</h3>
   <p>El modelo estima si el siguiente cierre de un minuto superará al actual. Utiliza las variaciones de uno y tres minutos. Una estimación de al menos 65 % propone un largo. Hasta 35 % propone un corto. No mide la probabilidad de ganar una operación.</p>
   <p>Se ajustó y recalibró en dos muestras sintéticas distintas. La tercera, también independiente, tiene ${num(fit.evaluated,0)} ejemplos. El error cuadrático medio (Brier) fue de ${num(fit.brier,4)}. Los pesos no cambian durante la sesión.</p>
   <table><thead><tr><th>Ejemplos</th><th>Subida estimada</th><th>Subida observada</th></tr></thead>
   <tbody>${fit.bins.map(b=>`<tr><td>${b.n}</td><td>${pc(b.forecast)}</td><td>${pc(b.observed)}</td></tr>`).join('')}</tbody></table>
   <p>Las filas agrupan estimaciones por intervalos de 20 puntos porcentuales. Una fila con pocos casos ofrece muy poca información.</p>
   <h3>El mismo control para ambos motores</h3>
   <p>Antes de operar se comprueban datos, costos, liquidez y límites. La orden se vuelve a comprobar en la apertura posterior. Si una vela toca el stop y el objetivo se aplica el stop.</p>
   ${note('Todas las muestras son ficticias. Este ensayo no demuestra una ventaja en mercados reales.','shield','warn')}
  </div>`,'wide',documentLink('quant-terminal-user-guide.md','Guía de uso')+btn('Entendido','close','','primary'));
};
