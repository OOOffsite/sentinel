/** Optional shared UNH UI. No telemetry, credentials, proxy or control implementation. */
const ORIGIN='http://127.0.0.1:4788';
let attempt=null;
export function mountUnhOverlay(projectId){
 if(attempt)return attempt;
 if(typeof projectId!=='string'||!/^[a-z][a-z0-9-]{0,62}$/.test(projectId))return Promise.resolve(false);
 const initialApi=window.UHarness;
 if(initialApi!=null){
  // The shared API may already belong to another loader. Reuse it; never download over or destroy it.
  let ok=false;
  try{if(initialApi.version===1&&typeof initialApi.mount==='function'){initialApi.mount({projectId,baseUrl:ORIGIN});ok=true;}}catch{/* Preserve the pre-existing API and its UI on failure. */}
  document.documentElement.dataset.unhOverlay=ok?'available':'unavailable';
  document.documentElement.classList.toggle('sentinel-unh-mounted',ok);
  return attempt=Promise.resolve(ok);
 }
 attempt=new Promise(resolve=>{
  let settled=false,expired=false;
  const discard=()=>{try{if(window.UHarness!==initialApi)window.UHarness?.destroy?.();}catch{/* Optional shared UI cannot break the host. */}};
  const script=document.createElement('script');
  script.src=ORIGIN+'/overlay.js';script.async=true;script.referrerPolicy='no-referrer';
  script.dataset.project=projectId;script.dataset.baseUrl=ORIGIN;
  document.documentElement.dataset.unhOverlay='loading';
  const finish=ok=>{
   if(settled)return;settled=true;clearTimeout(timer);
   document.documentElement.dataset.unhOverlay=ok?'available':'unavailable';
   document.documentElement.classList.toggle('sentinel-unh-mounted',ok);resolve(ok);
  };
  const timer=setTimeout(()=>{expired=true;script.remove();finish(false);},6000);
  script.onerror=()=>finish(false);
  script.onload=()=>{
   // A removed dynamic script can finish late. Do not leave its auto-mounted UI over an unreserved footer.
   if(settled){if(expired)discard();return;}
   try{
    if(window.UHarness?.version!==1||typeof window.UHarness.mount!=='function'){discard();return finish(false);}
    window.UHarness.mount({projectId,baseUrl:ORIGIN});finish(true);
   }catch{discard();finish(false);}
  };
  document.head.append(script);
 });
 return attempt;
}
const marker=document.querySelector('script[data-sentinel-unh]');
if(marker)void mountUnhOverlay(marker.dataset.project);
