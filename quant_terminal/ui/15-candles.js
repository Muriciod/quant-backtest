// El gráfico recorre únicamente las barras recibidas. En replay la última es el corte causal.
function candleChart(canvas, cfg) {
  let drag, focused, geometry;
  let {bars} = cfg.data;
  let max = bars.length;
  let width = clamp(cfg.count || 80,Math.min(8,max),max);
  const placement = Math.round(width*.50);
  let edge = cfg.causal ? max : clamp(cfg.data.index+placement,width,max);
  function position(last) {
    edge = clamp(Math.round(last),width,max);
    focused = null;
    graph.clear();
  }
  function zoom(factor, at=1) {
    const initial=width;
    width=clamp(Math.round(initial*factor),Math.min(max,8),max);
    position(edge+(width-initial)*(1-at));
    cfg.zoomed?.(width);
  }
  function draw({ctx,w,h,p,size},cursor) {
    if (w<240 || h<150) return;
    const rows = bars.slice(edge-width, edge);
    const layers = cfg.layers.filter(k=>bars.some(row=>isNum(row[k])));
    const overlay = layers.filter(k=>k==='ema'||k==='vwap');
    const panes = layers.filter(k=>!overlay.includes(k));
    const levels = (cfg.levels||[]).filter(v=>v.start<=rows.at(-1).t+cfg.data.step_ms && v.end>=rows[0].t);
    const range = limits([...rows.flatMap(r=>[r.l,r.h,...overlay.map(k=>r[k])]),...levels.map(v=>v.price)]);
    const rightWidth = Math.max(83,ctx.measureText(price(range[1])).width+17);
    const l = 9, r=w-rightWidth, top=14, b=h-size-16;
    const paneHeight=Math.min(Math.max(59,Math.round(h*.19)),(b-top)*.56/Math.max(1,panes.length));
    const floor=b-panes.length*paneHeight;
    const bottom=floor-10;
    const unit=(r-l)/width, rectWidth=clamp(unit*.68,1,21);
    const x=i=>l+unit*(i+.5);
    const index=i=>clamp(Math.floor((i-l)/unit),0,width-1);
    const y=v=>bottom-(bottom-top)*(v-range[0])/(range[1]-range[0]);
    const n=cursor?index(cursor.x):clamp((focused??(cfg.causal?max-1:cfg.data.index))-(edge-width),0,width-1);
    const current=rows[n];
    const last=rows.at(-1), closeY=y(last.c);
    const pointer=cursor && cursor.y>=top && cursor.y<=bottom;
    const showTime=cursor || focused!=null || (!cfg.causal && current.t!==last.t);
    const stamp=day(current.t,false)+' · '+time(current.t);
    const stampWidth=ctx.measureText(stamp).width+12;
    const stampLeft=clamp(x(n)-stampWidth/2,0,w-stampWidth);
    geometry={unit,index,x,width,left:l,right:r};
    const horTicks=clamp(Math.floor((bottom-top)/54),2,10);
    const timeTicks=Math.min(width,clamp(Math.floor((r-l)/115),2,12));
    for (let i=0;i<=horTicks;i++) {
      const v=range[1]-(range[1]-range[0])*i/horTicks;
      line(ctx,l,y(v),r,y(v),p.grid,.8,[2,3]);
      // Reservar el espacio de las etiquetas móviles en el eje.
      if(Math.abs(y(v)-closeY)>21 && (!pointer || Math.abs(y(v)-cursor.y)>21))
        label(ctx,price(v),w-6,y(v),p.muted,'right');
    }
    for (let i=0;i<timeTicks;i++) {
      const k=Math.round((width-1)*(i+.5)/timeTicks),bar=rows[k];
      line(ctx,x(k),top,x(k),b,p.grid,.75,[2,5]);
      const text=cfg.data.step_ms>=86400000?day(bar.t,false):width*cfg.data.step_ms<86400000?time(bar.t):day(bar.t,false)+' '+time(bar.t);
      const half=ctx.measureText(text).width/2;
      const center=clamp(x(k),half+1,r-half);
      if(!showTime || center+half+4<stampLeft || center-half-4>stampLeft+stampWidth)
        label(ctx,text,center,h-size*.65,p.muted,'center');
    }
    line(ctx,r,0,r,b,p.grid);
    line(ctx,0,b,w,b,p.grid);
    rows.forEach((bar,i)=>{
      const cx=Math.round(x(i))+.5;
      const fill=bar.c>=bar.o?p.buy:p.sell;
      if(bar.gap) {
        line(ctx,cx-unit/2,top,cx-unit/2,b,p.amber,1.3,[5,5]);
        label(ctx,'Hueco',clamp(cx+3,5,r-46),top,p.amber);
      }
      line(ctx,cx,y(bar.h),cx,y(bar.l),fill,1);
      ctx.fillStyle=fill;
      ctx.fillRect(cx-rectWidth/2,y(Math.max(bar.c,bar.o)),rectWidth,Math.max(1,Math.abs(y(bar.c)-y(bar.o))));
    });
    for(const k of overlay) strokeData(ctx,rows,x,y,row=>row[k],k==='ema'?p.amber:p.blue,1.55);
    for(const level of levels) {
      const left=clamp((level.start-rows[0].t)/cfg.data.step_ms,0,width);
      const right=clamp((level.end-rows[0].t)/cfg.data.step_ms,0,width);
      line(ctx,x(left-.5),y(level.price),x(right-.5),y(level.price),p[level.color],1.4,[5,4]);
    }
    for(const mark of cfg.markers||[]) {
      const k=Math.floor((mark.time-rows[0].t-(mark.action==='EXIT'?1:0))/cfg.data.step_ms);
      if(k<0 || k>=width) continue;
      const cx=x(k), exit=mark.action==='EXIT';
      const d=mark.action==='ENTER_SHORT'?-1:1;
      // Una posición puede abrirse y cerrarse en la misma vela. La punta señala la entrada.
      const cy=exit?y(mark.price):clamp(y(mark.price)+d*13,top+10,bottom-7);
      ctx.beginPath();
      if(exit) {
        ctx.moveTo(cx,cy-7); ctx.lineTo(cx+7,cy); ctx.lineTo(cx,cy+7); ctx.lineTo(cx-7,cy);
      } else {
        ctx.moveTo(cx,cy-d*9); ctx.lineTo(cx+7,cy+d*5); ctx.lineTo(cx-7,cy+d*5);
      }
      ctx.closePath(); ctx.setLineDash([]);
      ctx.fillStyle=exit?p.amber:p.blue;ctx.fill();
      ctx.lineWidth=1.5;ctx.strokeStyle=p.panel;ctx.stroke();
    }
    const tint=last.c>=last.o?p.buy:p.sell;
    line(ctx,x(rows.length-1),closeY,r,closeY,tint,1,[2,3]);
    if(!pointer || Math.abs(cursor.y-closeY)>24)
      paintTag(ctx,price(last.c),r+3,closeY,tint,p['on-primary']);
    panes.forEach((k,i)=>{
      const a=floor+i*paneHeight, z=a+paneHeight;
      const fmt=v=>k==='funding'?pc(v,4):num(v,k==='oi'?0:2,true);
      const color=({oi:p.violet,cvd:p.blue,funding:p.amber})[k]||p.muted;
      line(ctx,0,a,w,a,p.grid);
      const values=rows.map(row=>row[k]);
      const columns=['v','funding','delta'].includes(k);
      if (values.some(isNum)) {
        const [lo,hi]=limits(columns?[0,...values]:values,.05);
        const py=v=>z-4-(z-a-23)*(v-lo)/(hi-lo);
        if(columns) {
          const zero=py(0);
          if (k!=='v') line(ctx,l,zero,r,zero,p.grid);
          rows.forEach((bar,j)=>{
            if(!isNum(bar[k])) return;
            const plus=k==='v'?bar.c>=bar.o:bar[k]>=0;
            ctx.fillStyle=(plus?p.buy:p.sell)+(k==='v'?'99':'cc');
            ctx.fillRect(x(j)-rectWidth/2, Math.min(zero,py(bar[k])),rectWidth,Math.max(1,Math.abs(zero-py(bar[k]))));
          });
        } else {
          strokeData(ctx,rows,x,py,row=>row[k],color,1.4);
          if(k==='oi') for(let j=0;j<rows.length;j++) if(isNum(rows[j][k])) {
            ctx.fillStyle=color;ctx.fillRect(x(j)-1,py(rows[j][k])-1,2,2);
          }
        }
        label(ctx,fmt(Math.max(...values.filter(isNum))),w-6,a+13,p.muted,'right');
      } else label(ctx,'Sin observaciones en la ventana',w/2,(a+z)/2,p.muted,'center');
      label(ctx,layerNames[k]+'   '+fmt(current[k]),10,a+12,color);
    });
    if(showTime) {
      line(ctx,x(n),top,x(n),b,p.muted,1,[3,3]);
      if (pointer) {
        const v=range[0]+(bottom-cursor.y)/(bottom-top)*(range[1]-range[0]);
        line(ctx,l,cursor.y,r,cursor.y,p.muted,1,[3,3]);
        paintTag(ctx,price(v),r+3,cursor.y,p.raised,p.ink);
      }
      paintTag(ctx,stamp,stampLeft,h-12,p.raised,p.ink);
    }
    cfg.inspect(current,edge-width+n,edge-width,edge-1);
  }
  const graph=bindCanvas(canvas,draw,{move:e=>{
    if (drag && geometry) position(drag.edge+(drag.x-e.offsetX)/geometry.unit);
  }});
  canvas.onwheel=e=>{
    e.preventDefault();
    if(!geometry) return;
    zoom(e.deltaY<0?.8:1.25,clamp((e.offsetX-geometry.left)/(geometry.right-geometry.left),0,1));
  };
  canvas.onpointerdown=e=>{
    if (e.button!==0) return;
    drag={x:e.offsetX,edge};
    canvas.setPointerCapture(e.pointerId);
    canvas.classList.add('drag');
  };
  canvas.onpointercancel=canvas.onpointerup=e=>{
    if (drag && Math.abs(drag.x-e.offsetX)<4 && geometry && !cfg.causal) {
      focused=edge-width+geometry.index(e.offsetX);
      cfg.pick?.(bars[focused]);
    }
    drag=null; canvas.classList.remove('drag'); graph.clear();
  };
  canvas.onkeydown=e=>{
    if (e.key==='+' || e.key==='=') zoom(.8);
    else if(e.key==='-') zoom(1.25);
    else if(e.key==='ArrowLeft' || e.key==='ArrowRight') {
      const step=e.key==='ArrowLeft'?-1:1;
      focused=clamp((focused??clamp(cfg.data.index,edge-width,edge-1))+step,0,max-1);
      if (focused<edge-width) edge=focused+width;
      if (focused>=edge) edge=focused+1;
      graph.clear();
    } else if(e.key==='Enter' && focused!=null && !cfg.causal) cfg.pick?.(bars[focused]);
    else return;
    e.preventDefault();
  };
  function update(next) {
    const pinned=edge===max, last=bars[edge-1]?.t, selected=bars[focused]?.t;
    Object.assign(cfg,next);
    bars=cfg.data.bars;
    max=bars.length;
    width=clamp(width,Math.min(8,max),max);
    edge=pinned?max:clamp(bars.findIndex(row=>row.t===last)+1,width,max);
    focused=selected==null?null:bars.findIndex(row=>row.t===selected);
    if(focused<0) focused=null;
    graph.paint();
  }
  return {...graph,update,zoom,shift:direction=>position(edge+direction*Math.ceil(width/2)), count:()=>width,
          fit:()=>{width=max;position(max);cfg.zoomed?.(max);}};
}
