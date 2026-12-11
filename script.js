document.addEventListener('DOMContentLoaded',()=>{document.querySelectorAll('img').forEach(img=>{img.decoding='async';});const dateEl=document.querySelector('[data-bangkok-date]');if(dateEl){const formatter=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Bangkok',day:'2-digit',month:'long',year:'numeric'});const updateBangkokDate=()=>{dateEl.textContent=formatter.format(new Date()).toUpperCase();};updateBangkokDate();setInterval(updateBangkokDate,60*1000);}const toggle=document.querySelector('[data-nav-toggle]');const nav=document.querySelector('[data-primary-nav]');if(toggle&&nav){toggle.addEventListener('click',()=>{const open=nav.classList.toggle('open');toggle.setAttribute('aria-expanded',String(open));});}document.querySelectorAll('[data-filter-input]').forEach(input=>{const target=input.dataset.filterInput;const list=document.querySelector(target);if(!list)return;input.addEventListener('input',()=>{const q=input.value.trim().toLowerCase();list.querySelectorAll('[data-filter-item],.place-card,.feed-card,.feature-card').forEach(item=>{item.hidden=!item.textContent.toLowerCase().includes(q);});});});});
document.addEventListener('DOMContentLoaded',()=>{const masthead=document.querySelector('.masthead');const isHome=location.pathname==='/'||location.pathname==='/index.html';if(masthead&&!isHome&&!document.querySelector('[data-site-back]')){const back=document.createElement('a');back.className='site-back';back.href='/';back.setAttribute('data-site-back','');back.innerHTML='<span aria-hidden="true">←</span> Back';back.addEventListener('click',event=>{try{const previous=new URL(document.referrer);if(previous.origin===location.origin&&history.length>1){event.preventDefault();history.back();}}catch(e){}});masthead.insertAdjacentElement('afterend',back);}});
document.addEventListener('DOMContentLoaded',()=>{
 const dialog=document.createElement('dialog');dialog.className='photo-lightbox';dialog.setAttribute('aria-label','Image viewer');
 dialog.innerHTML='<button class="photo-lightbox-close" type="button" aria-label="Close image viewer">×</button><img alt=""><p class="photo-lightbox-caption"></p>';
 document.body.appendChild(dialog);
 const preview=dialog.querySelector('img'),caption=dialog.querySelector('.photo-lightbox-caption');
 const close=()=>{if(dialog.open)dialog.close();};
 dialog.querySelector('.photo-lightbox-close').addEventListener('click',close);
 dialog.addEventListener('click',e=>{if(e.target===dialog)close();});
 dialog.addEventListener('close',()=>{preview.removeAttribute('src');});
 document.addEventListener('click',e=>{
  const link=e.target.closest('a[data-lightbox]');if(!link)return;
  e.preventDefault();const img=link.querySelector('img');if(!img)return;
  preview.src=link.href;preview.alt=img.alt||'Expanded shop photograph';caption.textContent=img.alt||'';
  if(typeof dialog.showModal==='function')dialog.showModal();else window.open(link.href,'_blank','noopener');
 });
 document.addEventListener('keydown',e=>{if(e.key==='Escape')close();});
});
