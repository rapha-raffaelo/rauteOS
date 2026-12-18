(()=>{
 const en=document.documentElement?.lang==='en';
 const openLabel=en?'Open menu':'Menü öffnen', closeLabel=en?'Close menu':'Menü schließen';
 const header=document.querySelector('.s-nav'),button=document.querySelector('.s-menu'),nav=document.querySelector('#main-nav');
 const close=()=>{header.classList.remove('is-open');button.setAttribute('aria-expanded','false');button.setAttribute('aria-label',openLabel);};
 button.addEventListener('click',()=>{const open=header.classList.toggle('is-open');button.setAttribute('aria-expanded',String(open));button.setAttribute('aria-label',open?closeLabel:openLabel);});
 nav.addEventListener('click',e=>{if(e.target.closest('a'))close();});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&header.classList.contains('is-open')){close();button.focus();}});
 document.addEventListener('click',e=>{if(!header.contains(e.target))close();});
 matchMedia('(min-width:1101px)').addEventListener('change',e=>{if(e.matches)close();});
 document.addEventListener('visibilitychange',()=>document.documentElement.classList.toggle('is-background',document.hidden));
 const rail=document.querySelector('.s-spectrum-rail');
 if(rail){
  const cards=[...rail.querySelectorAll('[data-spectrum-card]')];
  const spread=matchMedia('(hover: hover) and (pointer: fine) and (min-width: 1101px)');
  let hovered=null,focused=null;
  const show=card=>{
   const active=spread.matches?card:null;
   rail.classList.toggle('is-browsing',Boolean(active));
   cards.forEach(item=>item.classList.toggle('is-active',item===active));
  };
  const dismiss=()=>{hovered=null;focused=null;show(null);};
  cards.forEach(card=>{
   card.addEventListener('pointerenter',event=>{
    if(event.pointerType==='touch')return;
    hovered=card;show(focused||hovered);
   });
   card.addEventListener('focus',()=>{focused=card;show(focused);});
   card.addEventListener('click',dismiss);
  });
  rail.addEventListener('pointerleave',()=>{hovered=null;show(focused);});
  rail.addEventListener('focusout',event=>{
   focused=rail.contains(event.relatedTarget)?event.relatedTarget?.closest('[data-spectrum-card]'):null;
   show(focused||hovered);
  });
  document.addEventListener('keydown',event=>{if(event.key==='Escape')dismiss();});
  document.addEventListener('click',event=>{if(!rail.contains(event.target))dismiss();});
  document.addEventListener('visibilitychange',()=>{if(document.hidden)dismiss();});
  spread.addEventListener('change',dismiss);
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
