const banner=document.querySelector('header small');
const controls=document.querySelector('main');
controls.inert=true;
let session, follow=true;
const renderCut=select;
select=(i,move=true)=>{
 renderCut(i,move);
 if(rows[pos].cvd==null){
  $('readout').textContent='Δ — · CVD —';
  $('flow').textContent='Flujo sin continuidad';
 }
};
$('asset').replaceChildren();
$('reset').textContent='En vivo';
function show(){
 const s=$('asset').value;
 if(!s||!data[s].length)return;
 controls.inert=false;
 rows=data[s];unit=s.slice(0,-4);step=widths[s];
 span=Math.min(rows.length,+$('span').value);
 $('cursor').max=rows.length-1;
 start=rows.length-span; draw(); select(rows.length-1);
}
$('asset').onchange=$('reset').onclick=()=>{follow=true;show()};
for(const id of ['chart','prev','next','cursor']){
 $(id).addEventListener('pointerdown',()=>follow=false)
}
function update(v){
 if(session!==v.session){
  session=v.session;
  $('asset').replaceChildren();
  for(const s of Object.keys(v.assets)){
   data[s]=[];$('asset').add(new Option(s,s))
  }
  follow=true
 }
 const s=$('asset').value,a=v.assets[s],r=v.rows[s];
 const active=v.running&&Math.abs(Date.now()-v.updated_us/1000)<5000;
 const status=active?'Capturando':v.running?'Sin actualización':'Detenido · '+v.reason;
 const sync=active&&a.synchronized?'Sincronizado':'Sin sincronización activa';
 banner.textContent=[status,sync,follow?'':'Vista pausada','OI '+fmt(r?.oi),fmt(a.messages_s,1)+' msg/s',
  new Date(v.updated_us/1000).toISOString().slice(0,19)+' UTC',
  Math.abs(v.clock?.offset_ms)>100?'Revisar reloj local':''].filter(Boolean).join('  ·  ');
 if(!follow||!r||data[s].at(-1)?.cut===r.cut)return;
 for(const [symbol,row] of Object.entries(v.rows)){
  if(!row)continue;
  const buffer=data[symbol],last=buffer.at(-1);
  if(last&&row.cut-last.cut!==1000000)buffer.length=0;
  buffer.push(row);
  if(buffer.length>600)buffer.shift()
 }
 show()
}
async function poll(){
 try{
  const res=await fetch('/state',{cache:'no-store'});
  if(!res.ok)throw Error();
  update(await res.json())
 }catch{banner.textContent='Sin conexión con el recopilador local'}
 setTimeout(poll,400)
}
poll();
