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
 const cover=document.querySelector('.cover');
 if(cover){
  const frames=[...cover.querySelectorAll('.cover-frame')];
  const picks=[...cover.querySelectorAll('.cover-select button')];
  const play=cover.querySelector('.cover-pause');
  const reduce=matchMedia('(prefers-reduced-motion: reduce)');
  let active=0,paused=reduce.matches,onScreen=true,drag=null,suppress=false,timer;
  function schedule(){
   clearTimeout(timer);
   play.setAttribute('aria-label',paused ? (en?'Resume slideshow':'Diashow starten') : (en?'Pause slideshow':'Diashow pausieren'));
   if(paused||document.hidden||!onScreen||drag||cover.querySelector(':focus-visible'))return;
   timer=setTimeout(()=>select(active+1),active===frames.length-1?4375:3500);
  }
  function select(target){
   active=(target+frames.length)%frames.length;
   cover.dataset.slide=String(active+1);
   frames.forEach((frame,i)=>{
    frame.setAttribute('aria-hidden',String(i!==active));
    picks[i].setAttribute('aria-pressed',String(i===active));
   });
   schedule();
  }
  picks.forEach((pick,i)=>pick.addEventListener('click',()=>select(i)));
  play.addEventListener('click',e=>{
   if(!suppress||!e.detail)paused=!paused;
   schedule();
  });
  play.addEventListener('pointerdown',e=>{
   if(e.button!==0||!e.isPrimary)return;
   suppress=false;
   drag={x:e.clientX,y:e.clientY,id:e.pointerId};
   play.setPointerCapture(e.pointerId);
   schedule();
  });
  play.addEventListener('pointerup',e=>{
   if(e.pointerId!==drag?.id)return;
   const dx=drag.x-e.clientX,dy=drag.y-e.clientY;
   drag=null;
   suppress=Math.hypot(dx,dy)>12;
   if(Math.abs(dx)>35&&Math.abs(dx)>Math.abs(dy))select(active+Math.sign(dx));
   else schedule();
  });
  play.addEventListener('lostpointercapture',()=>{drag=null;schedule()});
  cover.addEventListener('keydown',e=>{
   if(['ArrowLeft','ArrowRight'].includes(e.key)){
    e.preventDefault();
    select(active+(e.key==='ArrowRight'?1:-1));
    picks[active].focus({preventScroll:true});
   }
  });
  cover.addEventListener('focusin',schedule);
  cover.addEventListener('focusout',()=>queueMicrotask(schedule));
  reduce.addEventListener('change',()=>{paused=reduce.matches;schedule()});
  document.addEventListener('visibilitychange',schedule);
  new IntersectionObserver(([entry])=>{onScreen=entry.isIntersecting;schedule()}).observe(cover);
  const glass=()=>header.classList.toggle('over-cover',scrollY<36);
  window.addEventListener('scroll',glass,{passive:true});
  glass();
  schedule();
 }
 function showStudy(){
  const card=document.getElementById(location.hash.slice(1));
  if(card?.matches('details.s-study'))card.open=true;
 }
 showStudy();
 window.addEventListener('hashchange',showStudy);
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
