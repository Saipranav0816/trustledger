"use strict";
(() => {
 const form=document.getElementById("ed-form");if(!form)return;
 const by=id=>document.getElementById("ed-"+id);
 const ref=by("reference"),relief=by("case"),amount=by("amount"),photo=by("photo"),preview=by("preview");
 function fill(){const r=ref.selectedOptions[0];if(!r)return;by("disaster").value=r.dataset.disaster;by("district").value=r.dataset.district;}
 function gap(){const n=Number(relief.selectedOptions[0]?.dataset.gap);if(Number.isFinite(n)&&n>0){amount.max=String(n);by("gap").textContent="Remaining funding gap: ₹"+n.toLocaleString("en-IN")+". Release is subject to live eligibility.";}}
 ref.addEventListener("change",fill);relief.addEventListener("change",gap);fill();gap();
 let url=null;
 photo.addEventListener("change",()=>{if(url){URL.revokeObjectURL(url);url=null;}preview.hidden=true;preview.removeAttribute("src");const f=photo.files[0];photo.setCustomValidity(f&&f.size>4*1024*1024?"Photo exceeds 4 MB.":"");if(f&&f.size<=4*1024*1024&&["image/jpeg","image/png","image/webp"].includes(f.type)){url=URL.createObjectURL(f);preview.src=url;preview.hidden=false;}});
})();
