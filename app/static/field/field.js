"use strict";
const $=id=>document.getElementById(id), form=$("need");
let db,owner=null,busy=false,serverSession=false;
function request(req){return new Promise((resolve,reject)=>{req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);});}
function openDB(){return new Promise((resolve,reject)=>{let r=indexedDB.open("tl-field-intake",1);r.onupgradeneeded=()=>{r.result.createObjectStore("drafts",{keyPath:"id"});r.result.createObjectStore("meta");};r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});}
function store(name,mode,fn){return new Promise((resolve,reject)=>{let t=db.transaction(name,mode),r=fn(t.objectStore(name));t.oncomplete=()=>resolve(r.result);t.onerror=()=>reject(t.error);t.onabort=()=>reject(t.error||new Error("Storage aborted"));});}
const getMeta=()=>store("meta","readonly",s=>s.get("owner"));
const setMeta=v=>store("meta","readwrite",s=>s.put(v,"owner"));
const all=()=>store("drafts","readonly",s=>s.getAll());
const put=d=>store("drafts","readwrite",s=>s.put(d));
const del=id=>store("drafts","readwrite",s=>s.delete(id));
const status=t=>$("status").textContent=t;
async function session(){
 const r=await fetch("/api/offline/session",{cache:"no-store",credentials:"same-origin",redirect:"manual"});
 if(r.status!==200)throw new Error("Sign in as the original coordinator");
 const j=await r.json();if(!j.owner_id)throw new Error("Session unavailable");return j.owner_id;
}
async function show(){
 const drafts=(await all()).filter(d=>d.owner===owner);$("queue").replaceChildren();
 for(const d of drafts){const li=document.createElement("li");li.textContent=d.id.slice(0,8)+" · "+(d.error||"Saved offline / pending sync");$("queue").append(li);}
 $("queue-status").textContent=drafts.length+" pending draft(s)";
}
async function refreshOwner(){
 serverSession=false;
 try{
   const id=await session();const old=await getMeta();
   if(old&&old!==id&&(await all()).length){owner=null;form.hidden=true;status("Another account owns stored drafts. Sign in as that account; drafts are not shown or synced.");return false;}
   owner=id;await setMeta(id);serverSession=true;form.hidden=false;status("Online session ready. Save locally first, then synchronize.");return true;
 }catch(e){
   if(!navigator.onLine){owner=await getMeta();form.hidden=!owner;status(owner?"Offline — using previously prepared device.":"Prepare this device while online before registering needs.");}
   else{owner=null;form.hidden=true;status("Online session unavailable. Sign in via the online portal, or reconnect.");}
   return false;
 }
}
async function synchronize(){
 if(busy)return;busy=true;$("sync").disabled=true;
 try{
   if(!await refreshOwner()||!serverSession){await show();return;}
   const drafts=(await all()).filter(d=>d.owner===owner);
   for(const d of drafts){
     const f=new FormData();f.append("owner_id",d.owner);f.append("draft_id",d.id);f.append("need_json",JSON.stringify(d.need));if(d.photo)f.append("photo",d.photo,d.photo.name||"intake.jpg");
     try{
       const r=await fetch("/api/offline/sync",{method:"POST",body:f,credentials:"same-origin",redirect:"manual",cache:"no-store"});
       if(r.status!==200){d.error="Needs review / retry (HTTP "+r.status+")";await put(d);if(r.status===0||r.status===401||r.status===403)break;continue;}
       const j=await r.json();if(!j.code)throw new Error("Unconfirmed");
       await del(d.id);status("Synced "+j.code+" — "+j.state);
     }catch(e){d.error="Connection interrupted; retained for retry";await put(d);break;}
   }
   await show();
 }finally{busy=false;$("sync").disabled=false;}
}
form.addEventListener("submit",async e=>{
 e.preventDefault();if(!owner||!form.reportValidity())return;
 const fd=new FormData(form),photo=fd.get("photo");
 if(photo&&photo.size>4*1024*1024){status("Photo exceeds 4 MB.");return;}
 const names=fd.getAll("item_name"),qtys=fd.getAll("qty"),costs=fd.getAll("cost");
 const need={title:fd.get("title"),description:fd.get("description"),beneficiary:{name:fd.get("ben_name"),phone:fd.get("ben_phone"),village:fd.get("ben_village")},
   items:names.map((n,i)=>({name:n,qty:Number(qtys[i]),unit_cost:Number(costs[i])})),lat:Number(fd.get("lat")),lng:Number(fd.get("lng"))};
 try{await put({id:crypto.randomUUID(),owner,need,photo:photo&&photo.size?photo:null,created:new Date().toISOString()});form.reset();
   while($("items").children.length>1)$("items").lastElementChild.remove();status("Saved locally. Not yet submitted.");await show();
 }catch(e){status("Unable to save draft: check storage capacity. The form was not cleared.");}
});
$("add").onclick=()=>{if($("items").children.length>=30)return;const clone=$("items").firstElementChild.cloneNode(true);clone.querySelectorAll("input").forEach(i=>i.value=i.name==="qty"?"1":"");$("items").append(clone);};
$("gps").onclick=()=>{if(!navigator.geolocation){status("Location unavailable; enter verified coordinates.");return;}navigator.geolocation.getCurrentPosition(p=>{form.elements.lat.value=p.coords.latitude;form.elements.lng.value=p.coords.longitude;status("Device location recorded.");},()=>status("Location unavailable; enter verified coordinates."),{timeout:12000,enableHighAccuracy:true});};
$("sync").onclick=()=>synchronize().catch(()=>status("Sync error; drafts retained."));
$("clear").onclick=async()=>{if(!owner||busy)return;if(confirm("Permanently discard all pending drafts for this device account?")){for(const d of await all())if(d.owner===owner)await del(d.id);await show();}};
window.addEventListener("online",()=>synchronize().catch(()=>status("Sync unavailable; drafts retained.")));
window.addEventListener("offline",()=>status("Offline — new drafts stay on this device."));
(async()=>{try{db=await openDB();if("serviceWorker" in navigator){await navigator.serviceWorker.register("./sw.js");await navigator.serviceWorker.ready;}else{status("Service workers unsupported. Offline reload unavailable.");}await refreshOwner();await show();}catch(e){status("Offline preparation failed; do not rely on this device for field drafts.");form.hidden=true;}})();
