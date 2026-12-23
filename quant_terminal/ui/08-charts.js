/* Cada lienzo usa las dimensiones reales de su contenedor y la densidad de Windows. */
// WebView2 puede cambiar la densidad sin emitir resize ni change de resolución.
let density=window.devicePixelRatio;
function checkCanvasDensity(){
  if(!document.hidden && density!==window.devicePixelRatio) {
    density=window.devicePixelRatio;
    repaint?.();
  }
}
window.addEventListener('resize',checkCanvasDensity);
setInterval(checkCanvasDensity,500);

function surface(el) {
  const w = el.clientWidth, h = el.clientHeight, scale = window.devicePixelRatio || 1;
  if (!w || !h) return null;
  // Si la escala vuelve a la anterior entre dos comprobaciones, también hay que repintar.
  if (density !== scale) density = null;
  const ctx = el.getContext('2d');
  const width = Math.round(w*scale), height = Math.round(h*scale);
  if (el.width !== width || el.height !== height) { el.width=width; el.height=height; }
  ctx.setTransform(scale,0,0,scale,0,0);
  ctx.clearRect(0,0,w,h);
  ctx.lineJoin='round'; ctx.lineCap='round';
  const size = Math.round(parseFloat(cssFont()) * .82);
  ctx.font=`${size}px "Segoe UI", sans-serif`;
  ctx.textBaseline='middle';
  const palette = Object.fromEntries(['teal','buy','sell','blue','violet','amber','ink','muted','grid','raised','panel','bg','on-primary'].map(k=>[k,css(k)]));
  return {ctx,w,h,p:palette,size};
}
const cssFont = ()=>getComputedStyle(document.documentElement).fontSize;
function line(ctx,x,y,x1,y1,color,width=1,dash=[]) {
  ctx.beginPath(); ctx.setLineDash(dash); ctx.lineWidth=width; ctx.strokeStyle=color;
  ctx.moveTo(x,y); ctx.lineTo(x1,y1); ctx.stroke(); ctx.setLineDash([]);
}
function label(ctx,text,x,y,color,align='left') {
  ctx.textAlign=align; ctx.fillStyle=color; ctx.fillText(text,x,y);
}
function limits(values, pad=.08) {
  let low=Infinity, high=-Infinity;
  for(const n of values) if(isNum(n)) { low=Math.min(low,n); high=Math.max(high,n); }
  if (!isNum(low)) return null;
  const diff = high-low || Math.abs(high)*.05 || 1;
  const margin = (high===low?.6:pad)*diff;
  return [low-margin, high+margin];
}
function strokeData(ctx, rows, x, y, get, color, weight=1.65, step=false) {
  ctx.beginPath();
  ctx.strokeStyle=color;
  ctx.lineWidth=weight;
  let prev = null;
  rows.forEach((r,i)=>{
    const v=get(r);
    if(!isNum(v)) { prev=null; return; }
    if (prev==null || r.gap) ctx.moveTo(x(i),y(v));
    else {
      if (step) ctx.lineTo(x(i),y(prev));
      ctx.lineTo(x(i),y(v));
    }
    prev=v;
  });
  ctx.stroke();
}
function paintTag(ctx,text,x,y,bg,fg) {
  const w = ctx.measureText(text).width + 12;
  ctx.fillStyle=bg; ctx.beginPath(); ctx.roundRect(x,y-11,w,22,4); ctx.fill();
  label(ctx,text,x+6,y,fg);
  return w;
}
function bindCanvas(canvas,draw,options={}) {
  let frame, cursor, stopped=false;
  function paint() {
    if(!stopped && !frame) frame=requestAnimationFrame(()=>{
      frame=null;
      if (!canvas.isConnected) return;
      const box=surface(canvas);
      if (box) draw(box,cursor);
    });
  }
  const observer=new ResizeObserver(paint);
  observer.observe(canvas);
  if(options.hover!==false) {
    canvas.onpointermove=e=>{
      cursor={x:e.offsetX,y:e.offsetY};
      options.move?.(e);
      paint();
    };
    canvas.onpointerleave=()=>{cursor=null;options.leave?.();paint();};
  }
  paint();
  return {paint,clear:()=>{cursor=null;paint();},destroy(){
    stopped=true; observer.disconnect(); if(frame) cancelAnimationFrame(frame);
  }};
}
function spark(values) {
  const [lo,hi] = limits(values,.1);
  const path = values.map((v,i)=>`${i?'L':'M'}${(i*108/(values.length-1)).toFixed(2)} ${(31-(v-lo)/(hi-lo)*30).toFixed(2)}`).join('');
  return `<svg class="spark" aria-hidden="true" viewBox="0 0 108 32" preserveAspectRatio="none"><path d="${path}" vector-effect="non-scaling-stroke" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.4"/></svg>`;
}
function trend(canvas, rows, {get, format, color='teal', axis, onFocus, select, baseline, fixed, compare, marks=[]}={}) {
  let keyIndex;
  const bounds=()=>limits(compare?rows.map(get).concat(rows.map(compare)):rows.map(get),.12);
  let domain=bounds();
  const at=i=>clamp(i,0,rows.length-1);
  const index=x=>at(Math.round((x-13)/(canvas.clientWidth-right-13)*(rows.length-1)));
  let right=80;
  const chart=bindCanvas(canvas,({ctx,w,h,p,size},pos)=>{
    if (!domain || w<140 || h<60) return;
    const [lo,hi]=domain;
    right=Math.ceil(ctx.measureText(format(hi)).width+22);
    const t=14,b=h-size-18,l=13,r=w-right;
    const x=i=>l+(r-l)*i/(rows.length-1);
    const y=v=>b-(b-t)*(v-lo)/(hi-lo);
    const tickCount=clamp(Math.floor(h/55),2,6), timeCount=clamp(Math.floor((r-l)/105),2,7);
    for(let i=0;i<=tickCount;i++){
      const yy=t+(b-t)*i/tickCount;
      line(ctx,l,yy,r,yy,p.grid,1,[3,4]);
      label(ctx,format(hi-(hi-lo)*i/tickCount),w-4,yy,p.muted,'right');
    }
    let labelEnd=-Infinity;
    const end=rows.length-1;
    const finalStart=r-ctx.measureText(axis(rows[end],end)).width;
    for(let i=0;i<=timeCount;i++){
      const n=Math.round((rows.length-1)*i/timeCount);
      const text=axis(rows[n],n), length=ctx.measureText(text).width;
      const start=i===timeCount?finalStart:i?x(n)-length/2:l;
      if(start<labelEnd+8 || (i<timeCount && start+length+8>finalStart)) continue;
      label(ctx,text,start,h-size*.6,p.muted);
      labelEnd=start+length;
    }
    if (isNum(baseline) && baseline>=lo && baseline<=hi) line(ctx,l,y(baseline),r,y(baseline),p.muted,1,[5,5]);
    if(rows.every(row=>isNum(get(row)))) {
      const area=ctx.createLinearGradient(0,t,0,b);
      area.addColorStop(0,p[color]+'33'); area.addColorStop(1,p[color]+'01');
      ctx.fillStyle=area; ctx.beginPath(); ctx.moveTo(l,b);
      rows.forEach((row,i)=>ctx.lineTo(x(i),y(get(row))));
      ctx.lineTo(r,b); ctx.closePath(); ctx.fill();
    }
    if(compare) {
      ctx.setLineDash([5,4]);
      strokeData(ctx,rows,x,y,compare,p.blue,1.8);
      ctx.setLineDash([]);
    }
    for(const {i,text,tone,level} of marks) {
      line(ctx,x(i),t,x(i),b,p[tone],1,[4,4]);
      label(ctx,text,x(i)-4,t+level*(size+4),p[tone],'right');
    }
    strokeData(ctx,rows,x,y,get,p[color],2);
    const hovered=pos && pos.x<=r+5;
    const n=hovered?index(pos.x):keyIndex??fixed??rows.length-1;
    onFocus?.(rows[n],n,hovered||keyIndex!=null);
    const value=get(rows[n]);
    if (!isNum(value)) return;
    if(hovered || keyIndex!=null || fixed!=null) line(ctx,x(n),t,x(n),b,p.muted,1,[3,4]);
    ctx.fillStyle=p[color]; ctx.beginPath();ctx.arc(x(n),y(value),4.5,0,Math.PI*2);ctx.fill();
    ctx.strokeStyle=p.panel;ctx.lineWidth=1.6;ctx.stroke();
  });
  if(select) canvas.onclick=e=>select(index(e.offsetX));
  canvas.onkeydown=e=>{
    if(e.key==='ArrowRight'||e.key==='ArrowLeft') {
      e.preventDefault();
      keyIndex=at((keyIndex??fixed??rows.length-1)+(e.key==='ArrowRight'?1:-1));
      chart.clear();
    }
    if(e.key==='Enter' && select) {
      e.preventDefault(); // WebView2 enviaría la misma tecla al primer botón del diálogo recién abierto.
      select(keyIndex??fixed??rows.length-1);
    }
    if(e.key==='Escape') {keyIndex=null;chart.clear();}
  };
  canvas.onblur=()=>{keyIndex=null;chart.clear();};
  chart.update=next=>{
    rows=next;
    if(keyIndex!=null) keyIndex=at(keyIndex);
    domain=bounds();
    chart.paint();
  };
  return chart;
}
