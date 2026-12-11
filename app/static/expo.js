/* Accessible mobile navigation, isolated from all transaction handlers. */
(function(){
 const toggle=document.getElementById('tl-menu-toggle'), panel=document.getElementById('more'), close=document.getElementById('tl-menu-close');
 if(!toggle||!panel||!close)return;
 const focusables=()=>Array.from(panel.querySelectorAll('a[href],button:not([disabled])'));
 function set(open,restore=true){panel.classList.toggle('open',open);panel.setAttribute('aria-hidden',String(!open));toggle.setAttribute('aria-expanded',String(open));if(open)close.focus();else if(restore)toggle.focus()}
 toggle.addEventListener('click',()=>set(true));close.addEventListener('click',()=>set(false));panel.addEventListener('click',e=>{if(e.target===panel)set(false)});
 document.addEventListener('keydown',e=>{if(!panel.classList.contains('open'))return;if(e.key==='Escape'){e.preventDefault();set(false)}if(e.key==='Tab'){const f=focusables(),first=f[0],last=f[f.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}}});
 const desktop=window.matchMedia('(min-width:900px)');if(desktop.addEventListener)desktop.addEventListener('change',e=>{if(e.matches)set(false,false)});
})();
