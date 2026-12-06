/* raute+kopf beta — shared behaviour: language, menu, pointer glow, entrance, morph. */
(function(){
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const root=document.documentElement;
let lang='de';

/* language: both languages live in the page as data-l spans */
const listeners=[];
function setLang(l){
  lang=l;root.lang=l;
  const t=document.querySelector('meta[name="title-'+l+'"]');if(t)document.title=t.content;
  document.querySelectorAll('[data-lang]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.lang===l)));
  listeners.forEach(f=>f(l));
  try{localStorage.setItem('rk-lang',l)}catch(e){}
}
document.querySelectorAll('[data-lang]').forEach(b=>b.addEventListener('click',()=>setLang(b.dataset.lang)));

/* menu */
const burger=document.querySelector('.burger'),nav=document.getElementById('nav');
if(burger&&nav){
  burger.addEventListener('click',()=>{const o=nav.classList.toggle('open');burger.setAttribute('aria-expanded',String(o))});
  nav.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>{nav.classList.remove('open');burger.setAttribute('aria-expanded','false')}));
}

/* cookie note */
const co=document.getElementById('cookie-open'),cd=document.getElementById('cookies');
if(co&&cd)co.addEventListener('click',()=>cd.showModal());

/* entrance */
const rises=document.querySelectorAll('.rise');
if('IntersectionObserver' in window&&!reduce){
  const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}}),{rootMargin:'0px 0px -6% 0px'});
  rises.forEach(el=>io.observe(el));
}else rises.forEach(el=>el.classList.add('in'));

/* plus field: small asymmetric pluses from the logo. Near the pointer they grow
   and take the accent colour. Without a pointer a slow wave passes. */
const fields=[...document.querySelectorAll('.glow')];
if(fields.length){
  const hover=matchMedia('(hover:hover)').matches;
  const items=fields.map(el=>{const c=document.createElement('canvas');c.className='plusfield';c.setAttribute('aria-hidden','true');const g=document.createElement('div');g.className='plusglow';g.setAttribute('aria-hidden','true');g.appendChild(document.createElement('i'));el.prepend(c);el.prepend(g);return {el,c,g,vis:false,px:-9999,py:-9999,ax:-9999,ay:-9999}});
  const io=new IntersectionObserver(es=>es.forEach(e=>{const it=items.find(i=>i.el===e.target);if(it)it.vis=e.isIntersecting}));
  items.forEach(it=>io.observe(it.el));
  if(hover)addEventListener('pointermove',e=>{for(const it of items){const r=it.el.getBoundingClientRect();it.px=e.clientX-r.left;it.py=e.clientY-r.top}},{passive:true});
  // logo plus, centred: vertical bar x -58..23, y -123.5..123.5; horizontal bar x -134..134, y -38.5..38.5 (of 268 wide)
  function plus(ctx,x,y,s,rot){const k=s/268;ctx.save();ctx.translate(x,y);if(rot)ctx.rotate(rot);ctx.fillRect(-58*k,-123.5*k,81*k,247*k);ctx.fillRect(-134*k,-38.5*k,268*k,77*k);ctx.restore()}
  function draw(it,now){
    const r=it.el.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2),w=r.width,h=r.height;if(!w||!h)return;
    if(it.c.width!==Math.round(w*d)||it.c.height!==Math.round(h*d)){it.c.width=Math.round(w*d);it.c.height=Math.round(h*d)}
    const ctx=it.c.getContext('2d');ctx.setTransform(d,0,0,d,0,0);ctx.clearRect(0,0,w,h);
    let tx=it.px,ty=it.py;
    if(!hover||tx<-999){const s=now/1000;tx=w*(.5+.38*Math.sin(s*.21));ty=h*(.45+.3*Math.cos(s*.16))}
    if(it.ax<-999){it.ax=tx;it.ay=ty}
    it.ax+=(tx-it.ax)*.12;it.ay+=(ty-it.ay)*.12;
    it.g.style.transform=`translate(${(it.ax-it.g.offsetWidth/2).toFixed(1)}px,${(it.ay-it.g.offsetHeight/2).toFixed(1)}px)`;
    const gap=w<600?26:32,R=w<600?80:110;
    const holes=[...it.el.querySelectorAll('[data-nofield]')].map(n=>{const b=n.getBoundingClientRect();return {x0:b.left-r.left+b.width*.08,x1:b.right-r.left-b.width*.08,y0:b.top-r.top+b.height*.06,y1:b.bottom-r.top-b.height*.06}});
    for(let y=gap/2;y<h;y+=gap)for(let x=gap/2;x<w;x+=gap){
      if(holes.length&&holes.some(h=>x>h.x0&&x<h.x1&&y>h.y0&&y<h.y1))continue;
      const dx=x-it.ax,dy=y-it.ay,inf=reduce?0:Math.exp(-(dx*dx+dy*dy)/(R*R));
      const s=5+6*inf;
      const a=.32+.68*inf;
      if(inf>.06){const u=x/w,c1=u<.5?[143,108,255]:[31,191,143],c2=u<.5?[31,191,143]:[226,178,0],k2=u<.5?u*2:(u-.5)*2;
        const col=c1.map((v,i)=>Math.round(v+(c2[i]-v)*k2));ctx.fillStyle=`rgba(${col[0]},${col[1]},${col[2]},${a})`}else ctx.fillStyle='rgba(29,29,31,.11)';
      plus(ctx,x,y,s,0);
    }
  }
  (function loop(now){for(const it of items)if(it.vis)draw(it,now);if(!reduce)requestAnimationFrame(loop)})(performance.now());
  if(reduce)setTimeout(()=>items.forEach(it=>draw(it,0)),50);
}

/* Lucas' morph: every dot of the ring travels into the asymmetric raute+kopf plus. Only on click. */
const cv=document.getElementById('morph-canvas');
if(cv){
  const box=document.getElementById('morph');
  let mode=0,parts=[],W=0,H=0,blend=0,from=0,to=0,t0=0,visible=false,last=0;
  const clamp=v=>Math.max(0,Math.min(1,v)),smooth=t=>{t=clamp(t);return t*t*(3-2*t)},hash=i=>Math.abs((Math.sin(i*127.1+78.233)*43758.5453)%1);
  const inPlus=(x,y,s)=>(Math.abs(x+17.5*s)<=40.5*s&&Math.abs(y)<=123.5*s)||(Math.abs(x)<=134*s&&Math.abs(y)<=38.5*s);
  const ang=p=>(Math.atan2(p.y,p.x)+6.2832)%6.2832;
  const polar=(a,b)=>ang(a)-ang(b)||Math.hypot(a.x,a.y)-Math.hypot(b.x,b.y);
  function prepare(w,h){
    W=w;H=h;const m=Math.min(w,h),sp=Math.max(6,m/66),R=m*.27,spread=m*.085,s=m*.0024;let ring=[],plus=[];
    for(let y=-m*.46;y<=m*.46;y+=sp)for(let x=-m*.46;x<=m*.46;x+=sp){const off=Math.hypot(x,y)-R;if(Math.abs(off)<spread)ring.push({x,y,l:Math.exp(-.72*Math.pow(off/(m*.045),2))})}
    for(let y=-m*.46;y<=m*.46;y+=sp*.82)for(let x=-m*.46;x<=m*.46;x+=sp*.82)if(inPlus(x,y,s))plus.push({x,y,l:.9});
    ring.sort(polar);plus.sort(polar);const n=Math.min(ring.length,plus.length);parts=[];
    for(let i=0;i<n;i++){const a=ring[Math.floor((i+.5)*ring.length/n)],b=plus[Math.floor((i+.5)*plus.length/n)];parts.push({sx:a.x,sy:a.y,tx:b.x,ty:b.y,sa:a.l,ta:b.l,seed:hash(i),ph:(i*1.618)%6.283,blue:Math.sin(i*12.9898+78.233)>.985})}
  }
  function draw(now){
    const r=cv.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2),w=r.width,h=r.height;if(!w||!h)return;
    if(cv.width!==Math.round(w*d)||cv.height!==Math.round(h*d)){cv.width=Math.round(w*d);cv.height=Math.round(h*d)}
    const c=cv.getContext('2d');c.setTransform(d,0,0,d,0,0);c.clearRect(0,0,w,h);
    if(Math.abs(w-W)>.5||Math.abs(h-H)>.5)prepare(w,h);
    if(from!==to){const t=clamp((now-t0)/1600);blend=from+(to-from)*smooth(t);if(t>=1){from=to;blend=to}}
    const k=smooth(blend),m=Math.min(w,h),cx=w/2,cy=h/2,tm=reduce?0:now*.001;
    for(const p of parts){
      const md=p.seed*.14,loc=k===0?0:k===1?1:smooth(clamp((k-md)/(1-md)));
      const x=cx+p.sx+(p.tx-p.sx)*loc+(reduce?0:Math.sin(tm+p.ph)*.5)*(1-loc);
      const y=cy+p.sy+(p.ty-p.sy)*loc+(reduce?0:Math.cos(tm*.8+p.ph)*.5)*(1-loc);
      const lum=p.sa*(1-loc)+p.ta*loc,a=clamp(.12+.82*lum),rad=Math.max(.5,Math.min(3.1,m/68*.36))*(.62+.38*lum);
      c.beginPath();c.arc(x,y,rad,0,6.2832);c.fillStyle=p.blue?`rgba(143,108,255,${a})`:`rgba(29,29,31,${a})`;c.fill();
    }
  }
  /* hover (or focus) turns the ring into the plus; leaving turns it back; a tap toggles on touch */
  function go(m){if(m===mode)return;from=blend;mode=m;to=m;t0=performance.now();if(reduce){blend=m;from=to=m;draw(t0)}}
  box.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')go(1)});
  box.addEventListener('pointerleave',e=>{if(e.pointerType==='mouse')go(0)});
  box.addEventListener('click',e=>{if(e.pointerType!=='mouse')go(1-mode)});
  box.addEventListener('focus',()=>go(1));box.addEventListener('blur',()=>go(0));
  new IntersectionObserver(es=>{visible=es[0].isIntersecting;if(visible)draw(performance.now())}).observe(cv);
  addEventListener('resize',()=>draw(performance.now()));
  if(!reduce)(function tick(now){if(visible&&now-last>33){draw(now);last=now}requestAnimationFrame(tick)})(0);
}

/* process card: steps appear one after another when the card comes into view */
document.querySelectorAll('[data-proc]').forEach(card=>{
  const items=[...card.querySelectorAll('li')];
  if(reduce||!('IntersectionObserver' in window)){items.forEach(li=>li.classList.add('on'));return}
  const io=new IntersectionObserver(es=>{if(es[0].isIntersecting){io.disconnect();items.forEach((li,i)=>setTimeout(()=>li.classList.add('on'),350+i*650))}},{threshold:.4});
  io.observe(card);
});

let saved=null;try{saved=localStorage.getItem('rk-lang')}catch(e){}
setLang(saved==='en'?'en':'de');
})();
