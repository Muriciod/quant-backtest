function heatmap(f) {
  const d=f.data, all=d.series;
  let first, rows, lo, hi, bitmap, width, height, tone, density, posToIndex;
  const map=$('#heatmap');
  function draw({ctx,w,h,p,size},cursor) {
    const start=clamp(f.index-Math.floor(f.span/2),0,all.length-f.span);
    const left=6,right=w-86,top=14,bottom=h-size-18;
    const x=i=>left+(i+.5)*(right-left)/f.span;
    const y=v=>bottom-(v-lo)*(bottom-top)/(hi-lo);
    const dx=(right-left)/f.span;
    const theme=p.panel+p.grid;
    posToIndex=x=>clamp(Math.floor((x-left)/dx),0,f.span-1);
    if(!bitmap || start!==first || w!==width || h!==height || tone!==theme || density!==devicePixelRatio) {
      first=start; width=w;height=h;tone=theme;density=devicePixelRatio;
      rows=all.slice(first,first+f.span);
      const limitsAt=[];
      let peak=0;
      for(const row of rows) if(row.heat?.length) {
        limitsAt.push(row.heat[0][0],row.heat.at(-1)[0]+d.step);
        for(const [,bid,ask] of row.heat) peak=Math.max(peak,bid+ask);
      }
      if (!limitsAt.length) { label(ctx,'Sin cobertura de precios',w/2,h/2,p.muted,'center');return; }
      for (const row of rows) if (isNum(row.mid)) limitsAt.push(row.mid);
      lo=Math.min(...limitsAt)-d.step;hi=Math.max(...limitsAt)+d.step;
      bitmap=document.createElement('canvas');
      bitmap.width=map.width;bitmap.height=map.height;
      const c=bitmap.getContext('2d');
      c.scale(density,density);
      c.font=ctx.font; c.textBaseline='middle';
      const dy=(bottom-top)*d.step/(hi-lo);
      for(let j=0;j<=5;j++) {
        const v=lo+(hi-lo)*j/5;
        line(c,left,y(v),right,y(v),p.grid,.8);
        label(c,price(v),w-5,y(v),p.muted,'right');
      }
      const times=clamp(Math.floor((right-left)/110),3,9);
      for(let j=0;j<=times;j++) {
        const i=Math.round((rows.length-1)*j/times);
        label(c,time(rows[i].t,true),x(i),h-size*.6,p.muted,j===0?'left':j===times?'right':'center');
      }
      const palette=[p.buy,p.sell];
      const max=Math.log1p(peak);
      rows.forEach((r,i)=>{
        const xx=x(i)-dx/2;
        if (!r.heat) {
          c.fillStyle=p.amber+'6f';
          c.fillRect(xx,top,Math.max(1,dx),bottom-top);
          return;
        }
        for(const [pr,buy,sell] of r.heat) {
          if (!buy && !sell) continue;
          const total=buy+sell, alpha=Math.log1p(total)/max;
          // Una celda puede contener órdenes a ambos lados. Dividir su altura en proporción.
          c.globalAlpha=.08+.92*alpha;
          const yy=y(pr);
          if(buy) {c.fillStyle=palette[0];c.fillRect(xx,yy-dy*buy/total,dx+.15,dy*buy/total+.08);}
          if(sell) {c.fillStyle=palette[1];c.fillRect(xx,yy-dy,dx+.15,dy*sell/total+.08);}
        }
        c.globalAlpha=1;
      });
      strokeData(c,rows,x,y,r=>r.mid,p.ink,1.35);
      $('#heatPeak').textContent='Máximo por celda · '+num(peak,3)+' '+f.asset;
    }
    ctx.drawImage(bitmap,0,0,w,h);
    const j=cursor?posToIndex(cursor.x):f.index-first;
    const row=rows[j];
    if(cursor) line(ctx,x(f.index-first),top,x(f.index-first),bottom,p.muted,1,[3,3]);
    line(ctx,x(j),top,x(j),bottom,p.ink,1.15);
    let text=time(row.t,true)+' UTC';
    if(cursor && cursor.y>=top && cursor.y<=bottom && row.heat) {
      const v=lo+(bottom-cursor.y)/(bottom-top)*(hi-lo);
      const cell=row.heat.find(a=>a[0]<=v && v<a[0]+d.step);
      line(ctx,left,cursor.y,right,cursor.y,p.muted,1,[3,3]);
      text+=cell?' · '+price(cell[0])+' USDT · Compra '+num(cell[1],3)+' · Venta '+num(cell[2],3):' · Sin celda observada';
    } else text+=row.heat?' · Medio '+price(row.mid)+' USDT':' · Sin mapa para este corte';
    $('#heatLabel').textContent=text;
  }
  const graph=bindCanvas(map,draw);
  map.onclick=e=>{if(posToIndex) flowMove(f,first+posToIndex(e.offsetX));};
  map.onkeydown=e=>{
    if(['ArrowLeft','ArrowRight'].includes(e.key)) {
      e.preventDefault();flowMove(f,f.index+(e.key==='ArrowRight'?1:-1));
    }
  };
  return graph;
}
function depthLevels(r,asset) {
  const dt=(r.depth||[null,null,null]);
  return `<div class="depth-grid"><small>Distancia</small><small>Compra · ${asset}</small><small>Venta · ${asset}</small>
   ${[5,10,25].map((bp,i)=>{
     const [bid,ask]=dt[i]||[null,null];
     return `<span>±${bp} pb</span><b class="positive">${num(bid,3)}</b><b class="negative">${num(ask,3)}</b>`;
   }).join('')}</div>`;
}
function bookDetails(f) {
  const r=f.data.series[f.index], asset=f.asset;
  const tagText=!r.bid?'Sin libro sincronizado':!r.heat?'Sin mapa en el corte':!isNum(r.obi)?'Cobertura parcial':'Con puntas y OBI';
  const stateClass=!r.bid||!r.heat||!isNum(r.obi)?'warn-text':'positive';
  return `<div class="between wrap"><h2>Libro visible</h2><span class="small ${stateClass}">${tagText}</span></div>
    <div class="form-grid">
      ${metric('Mejor compra',price(r.bid),'USDT','positive')}
      ${metric('Mejor venta',price(r.ask),'USDT','negative')}
      ${metric(term('Spread'),num(r.spread_bp,4),isNum(r.spread_bp)?'Puntos básicos':'Sin ambas puntas')}
      ${metric(term('OBI'),isNum(r.obi)?pc(r.obi,1):'—',isNum(r.obi)?'A 10 pb':'Sin ambos lados a 10 pb')}
    </div>
    ${depthLevels(r,asset)}
    ${!r.depth?.every(pair=>pair?.every(isNum))?'<small>— indica profundidad sin cobertura suficiente.</small>':''}
    <hr><h3>Operaciones ejecutadas · ${asset}</h3>
    <div class="form-grid">${metric(term('Delta'),signed(r.delta,3),'En un segundo')+metric(term('CVD'),signed(r.cvd,3),'Desde el inicio')}</div>
    ${advanced()?`<hr><small>Desfase de recepción · ${num(r.sync_ms,3)} ms<br>Recepción · ${r.local_us??'—'} µs<br>Mercado · ${r.exchange_us??'—'} µs<br>Interés abierto ausente en el piloto L2.</small>`:''}`;
}
function updateBook(f) {
  const r=f.data.series[f.index];
  $('#flowSeek').value=f.index;
  $('#flowStamp').textContent=time(r.t,true)+' UTC';
  $('#bookDetails').innerHTML=bookDetails(f);
  flowGraph?.clear();
}
function showBook(f) {
  flowGraph?.destroy();
  const d=f.data;
  $('#flowBody').innerHTML=`<div class="book-grid">
    <section class="panel inset stack map-panel">
      <div class="between wrap"><h2>Mapa de ${term('Liquidez','liquidez visible')}</h2>${tag('Histórico · L2')}</div>
      <div class="row wrap map-key"><span>Compra</span><span>Venta</span><span>Precio medio</span><span>Sin mapa</span></div>
      <span class="label" id="heatLabel"></span>
      <div class="canvas-wrap"><canvas tabindex="0" id="heatmap" aria-label="Mapa del libro por precio y segundo. Clic o flechas para cambiar de corte."></canvas></div>
      <div class="between wrap"><small id="heatPeak"></small><small>Celda de ${num(d.step,1)} USDT · escala logarítmica</small></div>
      ${flowSlider(f.index,d.series.length,'')}
    </section>
    <section class="panel inset stack" id="bookDetails"></section>
   </div>
   ${note('Más intensidad indica más cantidad visible. Las órdenes pueden retirarse. El mapa no identifica liquidaciones ni cancelaciones. Elegí un segundo para ver sus valores.')}
   ${advanced()?note('Tardis · Piloto 0.17.0 · Corte por recepción local · 600 segundos · Hasta ±25 pb dentro del rango reconstruido. El desfase de recepción y la sincronización de secuencias miden cosas distintas.'):''}`;
  bindFlowTime(f);
  flowGraph=heatmap(f);
  updateBook(f);
}
