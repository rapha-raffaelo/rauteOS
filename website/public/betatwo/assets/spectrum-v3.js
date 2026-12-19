(()=>{
 const en=document.documentElement?.lang==='en';
 const openLabel=en?'Open menu':'Menü öffnen', closeLabel=en?'Close menu':'Menü schließen';
 const header=document.querySelector('.s-nav'),button=document.querySelector('.s-menu'),nav=document.querySelector('#main-nav');
 const close=()=>{header.classList.remove('is-open');button.setAttribute('aria-expanded','false');button.setAttribute('aria-label',openLabel);};
 button.addEventListener('click',()=>{const open=header.classList.toggle('is-open');button.setAttribute('aria-expanded',String(open));button.setAttribute('aria-label',open?closeLabel:openLabel);});
 // Keep Tab order consistent with the small-screen menu trigger.
 const compact=matchMedia('(max-width:1100px)');
 function placeMenu(){
  close();
  if(compact.matches)button.after(nav);
  else header.querySelector('.s-logo').after(nav);
 }
 placeMenu();
 compact.addEventListener('change',placeMenu);
 header.addEventListener('focusout',e=>{
  if(e.relatedTarget && !header.contains(e.relatedTarget))close();
 });
 nav.addEventListener('click',e=>{if(e.target.closest('a'))close();});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&header.classList.contains('is-open')){close();button.focus();}});
 document.addEventListener('click',e=>{if(!header.contains(e.target))close();});

 document.addEventListener('visibilitychange',()=>document.documentElement.classList.toggle('is-background',document.hidden));
 const hero=document.querySelector('.s-hero');
 if(hero){
  const faces=[...hero.querySelectorAll('.s-face')];
  const stage=hero.querySelector('.s-stage');
  const buttons=[...hero.querySelectorAll('.s-preview')];
  const labels=buttons.map(b=>b.querySelector('.s-spine span').textContent);
  const marks=buttons.map(b=>b.querySelector('svg'));
  const playback=stage.querySelector('.s-card-action');
  const status=hero.querySelector('[aria-live]');
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const wrap=i=>(i+faces.length)%faces.length;
  const clamp=n=>Math.max(0,Math.min(1,n));
  const smooth=n=>clamp(n)**2*(3-2*clamp(n));
  // Scrub the print with the same fraction as the moving cards.
  const print=hero.querySelector('.rk-wave');
  const slideEnd=.42;
  const interval=3500;
  let current=0,paused=reduced.matches,visible=true,timer,drag,motion,animating=false,keyboard=false;
  playback.hidden=false;
  hero.setAttribute('aria-roledescription',en?'carousel':'Karussell');
  const pauseLabel=playback.getAttribute('aria-label');
  const line=hero.querySelector('.rk-progress');
  let meter;
  function schedule(){
   clearTimeout(timer);
   meter?.cancel();
   hero.classList.toggle('rk-paused',paused);
   playback.dataset.feedback=paused ? (en?'Paused':'Pausiert') : '';
   playback.dataset.hint=paused ? (en?'Resume':'Fortsetzen') : (en?'Pause':'Pause');

   playback.setAttribute('aria-label',paused?(en?'Start slideshow':'Automatischen Wechsel starten'):pauseLabel);
   if(!paused && visible && !document.hidden && !keyboard && !drag){
    // The next interval starts as the incoming card begins to move.
    const card=motion?.commit ? motion.incoming : faces[current];
    const delay=card.querySelector('.s-tagline') ? interval*1.25 : interval;
    if(!reduced.matches)meter=line?.animate([{transform:'scaleX(0)'},{transform:'scaleX(1)'}],{duration:delay,fill:'forwards'});
    timer=setTimeout(()=>{
     // A throttled frame may still be finishing when the timer fires.
     if(animating)schedule();
     else change(1,false);
    },delay);
   }
  }
  function prepare(step){
   const next=wrap(current+step);
   const incoming=faces[next];
   incoming.hidden=false;
   incoming.setAttribute('aria-hidden','true');
   const headline=incoming.querySelector('h1');
   // The opening headline has no inline plus, so give it a temporary one.
   const plus=incoming.querySelector('svg') || marks[0].cloneNode(true);
   if(headline)incoming.append(plus);
   const face=incoming.getBoundingClientRect(), mark=plus.getBoundingClientRect();
   motion={step,next,incoming,progress:0,
           plus,headline,tagline:incoming.querySelector('.s-tagline'),words:[...incoming.querySelectorAll('b')],
           dx:face.left+face.width/2-mark.left-mark.width/2,
           dy:face.top+face.height/2-mark.top-mark.height/2,
           zoom:Math.min(face.width*.43,face.height*.5)/mark.width};
   paint(0);
  }
  function paint(p){
   const {next,plus,words,headline,dx,dy,zoom}=motion;
   motion.progress=p;
   const sign=Math.sign(next-current);
   const slide=clamp(p/slideEnd);
   // Only the two changing cards share the extra space. All five stay in order.
   buttons[current].style.setProperty('--share',1-slide);
   buttons[next].style.setProperty('--share',slide);
   const position=current+(next-current)*slide;
   hero.style.setProperty('--index',position);
   if(print)print.style.transform='translateX('+(-5*position)+'%)';
   // Fade across intervening strips on a direct jump or a restart from the last card.
   if(Math.abs(next-current)>1)stage.style.opacity=smooth((Math.abs(slide-.5)-.36)/.14);
   faces[current].style.opacity=1-smooth(slide*3);
   const angle=sign*360*smooth(slide);
   for(const mark of marks) mark.style.transform='rotate('+angle+'deg)';
   // Grow once at centre, turn, then settle into the measured gap between words.
   const grow=smooth((p-.28)/.24);
   const spin=sign*360*smooth((p-.5)/.32);
   const dock=smooth((p-.64)/.22);
   const reveal=smooth((p-.8)/.2);
   const size=grow*(zoom*(1-dock)+(headline?0:dock));
   plus.style.transform=`translate(${dx*(1-dock)}px,${dy*(1-dock)}px) rotate(${spin}deg) scale(${size})`;
   if(headline)headline.style.opacity=reveal;
   if(motion.tagline)motion.tagline.style.opacity=reveal;
   words.forEach((word,i)=>word.style.transform='translateX('+((i?-1:1)*103*(1-reveal))+'%)');
  }
  function finish(commit){
   const {next,incoming,words,plus,headline}=motion;
   if(motion.tagline)motion.tagline.style.removeProperty('opacity');
   if(headline){
    headline.style.removeProperty('opacity');
    plus.remove();
   }
   for(const node of [...marks,...words,plus])node.style.removeProperty('transform');
   faces[current].style.removeProperty('opacity');
   for(const i of [current,next])buttons[i].style.removeProperty('--share');
   incoming.removeAttribute('aria-hidden');
   if(commit){
    faces[current].hidden=true;
    buttons[current].inert=false;
    if(document.activeElement===buttons[next] && buttons[next].matches(':focus-visible')){
     playback.focus({preventScroll:true});
    }
    buttons[next].inert=true;
    current=next;
    if(motion.manual)status.textContent=labels[current];
   }else incoming.hidden=true;
   hero.style.setProperty('--index',current);
   if(print)print.style.transform='translateX('+(-5*current)+'%)';
   stage.style.removeProperty('opacity');
   motion=null;
   animating=false;
  }
  function settle(commit,manual){
   const from=motion.progress,to=commit?1:0;
   const duration=commit?1250*(1-from):320*Math.sqrt(from/slideEnd);
   motion.manual=manual;
   motion.commit=commit;
   animating=true;
   const start=performance.now();
   function frame(now){
    if(reduced.matches || now-start>=duration || document.hidden){finish(commit);return;}
    const t=clamp((now-start)/duration);
    const progress=from+(to-from)*t;
    // Ease the travelling card separately so a long swipe still plays the full logo sequence.
    if(commit && progress<slideEnd){
     const u=(progress-from)/(slideEnd-from);
     paint(from+(slideEnd-from)*(from===0?smooth(u):1-(1-u)**2));
    }else paint(commit?progress:from*(1-smooth(t)));
    requestAnimationFrame(frame);
   }
   frame(start);
   schedule();
  }
  function change(step,manual=true){
   if(!step || motion || drag)return;
   prepare(step);
   settle(true,manual);
  }
  buttons.forEach((b,i)=>b.addEventListener('click',()=>change(i-current)));
  function togglePlayback(){paused=!paused;keyboard=false;schedule();}
  playback.addEventListener('click',togglePlayback);
  hero.addEventListener('keydown',event=>{
   if(event.key==='ArrowRight'||event.key==='ArrowLeft'){
    event.preventDefault();
    change(event.key==='ArrowRight'?1:-1);
   }
  });
  hero.addEventListener('focusin',event=>{keyboard=event.target.matches(':focus-visible');schedule();});
  hero.addEventListener('focusout',()=>{keyboard=false;schedule();});
  let ignoreClick=false,transitionPress;
  hero.addEventListener('pointerdown',event=>{
   if(!event.isPrimary || event.button!==0)return;
   ignoreClick=false;
   // A swipe begun during the logo reveal must never become a pause click.
   transitionPress=animating ? {id:event.pointerId,x:event.clientX,y:event.clientY} : null;
   if(animating)return;
   drag={id:event.pointerId,x:event.clientX,y:event.clientY,time:event.timeStamp};
   keyboard=false;
   schedule();
  });
  hero.addEventListener('pointermove',event=>{
   if(!drag || event.pointerId!==drag.id)return;
   const dx=drag.x-event.clientX,dy=drag.y-event.clientY;
   if(!motion){
    if(Math.max(Math.abs(dx),Math.abs(dy))<7)return;
    if(Math.abs(dy)>Math.abs(dx)){drag=null;schedule();return;}
    hero.setPointerCapture(drag.id);
    hero.classList.add('is-dragging');
    ignoreClick=true;
    prepare(Math.sign(dx));
   }
   const width=faces[current].offsetWidth;
   drag.distance=dx*motion.step;
   if(!reduced.matches)paint(slideEnd*clamp(drag.distance/width));
  });
  function release(event){
   if(transitionPress && event.pointerId===transitionPress.id && event.type!=='lostpointercapture'){
    ignoreClick=Math.hypot(event.clientX-transitionPress.x,event.clientY-transitionPress.y)>=7;
    transitionPress=null;
   }
   if(!drag || event.pointerId!==drag.id)return;
   // Touch transfers implicit capture from the original child to the carousel.
   if(event.type==='lostpointercapture' && event.target!==hero)return;
   const {distance,time}=drag;
   drag=null;
   hero.classList.remove('is-dragging');
   if(!motion){schedule();return;}
   const flick=distance>24 && distance/(event.timeStamp-time)>.45;
   settle(event.type==='pointerup' && (flick || distance>Math.min(95,faces[current].offsetWidth*.18)),true);
  }
  for(const type of ['pointerup','pointercancel','lostpointercapture'])window.addEventListener(type,release);
  function cancelDrag(){
   transitionPress=null;
   if(!drag)return;
   ignoreClick=true;
   drag=null;
   hero.classList.remove('is-dragging');
   if(motion)finish(false);
   schedule();
  }
  window.addEventListener('blur',cancelDrag);
  hero.addEventListener('click',event=>{
   if(ignoreClick && event.detail){event.preventDefault();event.stopPropagation();ignoreClick=false;}
  },true);
  reduced.addEventListener('change',()=>{if(reduced.matches)paused=true;schedule();});
  document.addEventListener('visibilitychange',()=>{
   if(document.hidden)cancelDrag();
   schedule();
  });
  if('IntersectionObserver' in window){
   new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;schedule();},{threshold:0}).observe(hero);
  }
  schedule();
 }
 const profiles=[...document.querySelectorAll('.s-profile')];
 if(profiles.length){
  function showProfile(active){
   profiles.forEach(profile=>{
    const open=profile===active;
    profile.classList.toggle('is-open',open);
    profile.querySelector('button').setAttribute('aria-expanded',String(open));
    profile.querySelector('.s-profile-bio').setAttribute('aria-hidden',String(!open));
   });
  }
  profiles.forEach(profile=>{
   const trigger=profile.querySelector('button');
   const dismiss=()=>{if(profile.classList.contains('is-open'))showProfile(null);};
   profile.addEventListener('pointerenter',event=>{
    if(event.pointerType==='mouse')showProfile(profile);
   });
   profile.addEventListener('pointerleave',event=>{
    if(event.pointerType==='mouse')dismiss();
   });
   trigger.addEventListener('click',()=>showProfile(profile.classList.contains('is-open')?null:profile));
   trigger.addEventListener('blur',dismiss);
  });
  document.addEventListener('pointerdown',event=>{
   if(!profiles.some(profile=>profile.contains(event.target)))showProfile(null);
  });
  document.addEventListener('keydown',event=>{if(event.key==='Escape')showProfile(null);});
 }
 const filters=[...document.querySelectorAll('[data-insight-filter]')];
 const entries=[...document.querySelectorAll('[data-insight-category]')];
 if(filters.length){
  const status=document.querySelector('.s-filter-status'),empty=document.querySelector('.s-insight-empty');
  const applyFilter=category=>{
   let count=0;
   entries.forEach(entry=>{const visible=category==='Alle'||entry.dataset.insightCategory===category;entry.hidden=!visible;if(visible&&!entry.hasAttribute('data-insight-supporting'))count++;});
   filters.forEach(filter=>filter.setAttribute('aria-pressed',String(filter.dataset.insightFilter===category)));
   if(status)status.textContent=en?(count===1?'1 insight':`${count} insights`):count===1?'1 Einblick':`${count} Einblicke`;
   if(empty)empty.hidden=count!==0;
  };
  filters.forEach(filter=>filter.addEventListener('click',()=>applyFilter(filter.dataset.insightFilter)));
  applyFilter('Alle');
 }
 document.querySelectorAll('[data-share-link]').forEach(link=>{
  const url=link.dataset.shareUrl||location.href.split('#')[0];
  const title=link.dataset.shareTitle||document.title;
  link.href=link.dataset.shareLink==='linkedin'
   ?`https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(url)}`
   :`mailto:?subject=${encodeURIComponent(title)}&body=${encodeURIComponent(url)}`;
 });
 document.querySelectorAll('[data-copy-link]').forEach(button=>{
  button.addEventListener('click',async()=>{
   const status=button.closest('.s-article-footer')?.querySelector('[data-copy-status]');
   const url=button.dataset.copyLink||location.href.split('#')[0];
   try{await navigator.clipboard.writeText(url);if(status)status.textContent=en?'Link copied.':'Link kopiert.';}
   catch{if(status)status.textContent=en?`Please copy this link – ${url}`:`Bitte diesen Link kopieren: ${url}`;}
  });
 });
})();

document.querySelectorAll('.s-person-links a[href^="mailto:"]').forEach(link=>{
 link.addEventListener('click',()=>{link.nextElementSibling.hidden=false;});
});
