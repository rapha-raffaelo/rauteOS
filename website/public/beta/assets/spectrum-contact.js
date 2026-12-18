/* Native FormSubmit POST: the provider confirms activation, delivery or failure.
   This page never invents a local successful-send state. */
(()=>{
 const en=document.documentElement?.lang==='en';
 const form=document.querySelector('[data-contact-form]');
 if(!form)return;
 const button=form.querySelector('button[type="submit"]');
 const status=form.querySelector('.s-form-status');
 const fields=[...form.querySelectorAll('[required]')];
 const initialLabel=button.textContent;
 let leaving=false;
 const reset=()=>{
  leaving=false;button.disabled=!form.dataset.endpoint;
  button.textContent=initialLabel;form.removeAttribute('aria-busy');
  if(form.dataset.endpoint){status.textContent='';status.removeAttribute('data-state');}
 };
 fields.forEach(field=>field.addEventListener('input',()=>field.setCustomValidity('')));
 form.addEventListener('submit',event=>{
  if(!form.dataset.endpoint||leaving){event.preventDefault();return;}
  const empty=fields.find(field=>!field.value.trim());
  if(empty){
   event.preventDefault();empty.setCustomValidity(en?'Please fill in this field.':'Bitte füllen Sie dieses Feld aus.');
   empty.reportValidity();empty.focus();return;
  }
  if(!form.reportValidity()){event.preventDefault();return;}
  leaving=true;button.disabled=true;button.textContent=en?'Sending …':'Wird übermittelt …';
  form.setAttribute('aria-busy','true');
  status.textContent=en?'Your enquiry is being sent via FormSubmit.':'Ihre Anfrage wird an FormSubmit übergeben.';
 });
 window.addEventListener('pageshow',reset);
 reset();
})();
