// The study is shareable via URL. No settings are persisted in the browser.
(() => {
 const root=document.documentElement;
 const base=new URL('../',document.currentScript.src);
 const options={schrift:['satoshi','space-grotesk','geist','manrope'],ton:['schiefer','hell']};
 const initial=new URL(location.href);
 for(const [name,values] of Object.entries(options)){
   const key=initial.searchParams.get(name);
   root.dataset[name]=values.includes(key)?key:values[0];
 }
 function apply(url){
   for(const [name,values] of Object.entries(options)){
     if(root.dataset[name]===values[0])url.searchParams.delete(name);
     else url.searchParams.set(name,root.dataset[name]);
   }
   return url;
 }
 document.addEventListener('DOMContentLoaded',()=>{
   const switches=document.querySelectorAll('a.s-lang');
   function syncLanguage(){
     for(const link of switches){
       const url=new URL(link.href);
       url.search=location.search;
       url.hash=location.hash;
       link.href=apply(url).href;
     }
   }
   window.addEventListener('hashchange',syncLanguage);
   for(const link of switches)link.addEventListener('click',syncLanguage);
   syncLanguage();
   const picker=document.querySelector('.s-font-choice');
   if(!picker)return;
   picker.hidden=false;
   function render(){
     document.querySelector('meta[name="theme-color"]').content=root.dataset.ton==='schiefer'?'#374254':'#f8f8f4';
     picker.querySelectorAll('button').forEach(btn=>btn.setAttribute('aria-pressed',String(btn.value===root.dataset[btn.name])));
     document.querySelectorAll('a[href]').forEach(link=>{
       if(link.getAttribute('href').startsWith('#'))return;
       const url=new URL(link.href);
       if(url.origin===base.origin && url.pathname.startsWith(base.pathname) && !url.pathname.includes('/assets/'))link.href=apply(url).href;
     });
   }
   picker.addEventListener('click',event=>{
     const btn=event.target.closest('button');
     if(!btn || btn.value===root.dataset[btn.name])return;
     root.dataset[btn.name]=btn.value;
     history.replaceState(history.state,'',apply(new URL(location.href)));
     render();
   });
   render();
 });
})();
