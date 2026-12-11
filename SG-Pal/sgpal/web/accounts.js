/* Recovery keys stay in form memory or a user-requested download, never URLs/storage. */
(()=>{
'use strict';
const $=id=>document.getElementById(id),dialog=$('account-dialog');
let session=null,busy=false,continueRestore=false,saveStatus='Connecting…';
if(location.hash)history.replaceState(null,'',location.pathname+location.search);
const channel=typeof BroadcastChannel==='function'?new BroadcastChannel('sgpal-auth'):null;
function clearAndReload(broadcast=true){
 try{for(const key of Object.keys(localStorage))if(key.startsWith('sgpal-pending'))localStorage.removeItem(key);
 if(broadcast){channel?.postMessage('changed');localStorage.setItem('sgpal-auth-change',String(Date.now()))}}catch(_){}
 document.body.style.visibility='hidden';location.replace(location.pathname+location.search);
}
channel?.addEventListener('message',()=>clearAndReload(false));
window.addEventListener('storage',e=>{if(e.key==='sgpal-auth-change')clearAndReload(false)});
window.addEventListener('pageshow',e=>{if(e.persisted)clearAndReload(false)});
function page(id='recovery-home'){
 for(const name of ['recovery-home','recovery-issued','guest-warning','replace-warning','restore-form'])$(name).hidden=name!==id;
 $('account-message').textContent='';
}
function clearPrivate(){
 $('recovery-code').textContent='';$('recovery-input').value='';$('recovery-file').value='';
 for(const detail of dialog.querySelectorAll('details'))detail.open=false;
 continueRestore=false;page();
}
function close(){if(busy)return;if(!$('recovery-issued').hidden){$('account-message').textContent='Keep your key first, then tap Done.';return}dialog.close()}
$('account-close').onclick=close;dialog.addEventListener('cancel',e=>{e.preventDefault();close()});dialog.addEventListener('close',clearPrivate);
function display(){
 $('account-open').textContent='Save & recover';
 $('account-label').textContent=session?.recovery_enabled?'Recovery key enabled':'Recovery key not set up';
 $('account-heading').textContent='Save & recover';
 $('account-description').textContent=session?.recovery_enabled?'Your progress saves automatically. Keep your recovery key to return on another device.':'Your progress saves automatically here. Protect it with a recovery key before changing devices or clearing your browser.';
 $('account-save-status').textContent=saveStatus;
 $('save-pal').hidden=!!session?.recovery_enabled;
 $('recovery-manage').hidden=!session?.recovery_enabled;
 $('sign-out-section').hidden=!session?.recovery_enabled;
}
async function boot(){
 const r=await fetch('/api/auth/session',{cache:'no-store',signal:AbortSignal.timeout(20000)});if(!r.ok)throw Error('Could not check your save. Try again.');session=await r.json();display();return session;
}
function headers(){return session?{'X-SGPal-CSRF':session.csrf,'X-SGPal-Owner':session.owner_id}:{}}
async function post(path,body={}){
 const r=await fetch('/api/auth/'+path,{method:'POST',signal:AbortSignal.timeout(20000),headers:{'Content-Type':'application/json',...headers()},body:JSON.stringify(body)});
 let value;try{value=await r.json()}catch(_){}
 if(!r.ok)throw Error(typeof value?.detail==='string'?value.detail:'Could not finish. Please retry.');return value;
}
async function run(fn){if(busy)return;busy=true;for(const b of dialog.querySelectorAll('button'))b.disabled=true;$('account-message').textContent='One moment…';try{await fn()}catch(e){$('account-message').textContent=e.name==='TimeoutError'?'Connection timed out. Stay here and retry.':e.message||'Connection failed. Try again.'}finally{busy=false;for(const b of dialog.querySelectorAll('button'))b.disabled=false}}
async function issue(replace=false){
 const out=await post(replace?'recovery/replace':'recovery/save',replace?{confirmed:true}:{});
 // Render the only copy before any follow-up network call can fail.
 page('recovery-issued');$('recovery-code').textContent=out.code;
 session={...session,signed_in:true,recovery_enabled:true};display();$('download-recovery').focus();
}
function open(){page();display();if(!dialog.open)dialog.showModal();run(async()=>{await boot();$('account-message').textContent=''})}
$('account-open').onclick=open;
$('save-pal').onclick=()=>run(()=>issue());$('guest-save').onclick=()=>run(()=>issue());
$('copy-recovery').onclick=()=>run(async()=>{try{await navigator.clipboard.writeText($('recovery-code').textContent);$('account-message').textContent='Copied. Paste it somewhere you can find later.'}catch(_){$('account-message').textContent='Open Show code and copy it manually.'}});
$('download-recovery').onclick=()=>{
 const code=$('recovery-code').textContent;if(!code)return;
 const data={format:'sgpal-recovery-v1',site:location.origin,code};
 const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
 const link=document.createElement('a');link.href=url;link.download='SGPal-recovery-key.json';document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);
 $('account-message').textContent='Download started. Keep the file in Files or iCloud Drive.';
};
$('recovery-kept').onclick=()=>run(async()=>{
 const restoreNext=continueRestore;await boot();$('recovery-code').textContent='';continueRestore=false;
 if(restoreNext){page('restore-form');$('recovery-input').focus()}else{page();dialog.close()}
});
$('restore-open').onclick=()=>run(async()=>{
 await boot();if(session.unsaved_progress){continueRestore=true;page('guest-warning');$('guest-save').focus();return}
 page('restore-form');$('import-recovery').focus();
});
$('guest-cancel').onclick=()=>{continueRestore=false;page()};
$('restore-cancel').onclick=()=>{$('recovery-input').value='';$('recovery-file').value='';page()};
$('replace-open').onclick=()=>page('replace-warning');$('replace-cancel').onclick=()=>page();
$('replace-confirm').onclick=()=>run(()=>issue(true));
$('import-recovery').onclick=()=>$('recovery-file').click();
$('recovery-file').onchange=()=>run(async()=>{
 const file=$('recovery-file').files[0];if(!file)return;
 try{if(file.size>4096)throw Error('Choose a SGPal recovery key file.');
 const raw=(await file.text()).trim();let code=raw;
 if(raw.startsWith('{')){let value;try{value=JSON.parse(raw)}catch(_){throw Error('This key file could not be read.')}
 if(value.format!=='sgpal-recovery-v1'||typeof value.code!=='string')throw Error('Choose a SGPal recovery key file.');
 if(value.site&&value.site!==location.origin)throw Error('This key belongs to a different SGPal site.');code=value.code}
 let compact=code.replace(/[\s-]/g,'');if([11,19,67].includes(compact.length))compact=compact.replace(/^SGP/i,'');
 if(!/^(?:[a-f0-9]{64}|[0-9A-HJKMNP-TV-ZILO]{8}(?:[0-9A-HJKMNP-TV-ZILO]{8})?)$/i.test(compact))throw Error('This file does not contain a valid SGPal key.');
 $('recovery-input').value=code;$('account-message').textContent='Key ready. Tap Recover my Pal.';
 }finally{$('recovery-file').value=''}
});
$('restore-form').onsubmit=e=>{e.preventDefault();run(async()=>{const code=$('recovery-input').value.trim();await post('recovery/restore',{code});$('recovery-input').value='';clearAndReload()})};
$('sign-out').onclick=()=>run(async()=>{await post('logout');clearAndReload()});
$('refresh-progress').onclick=()=>window.dispatchEvent(new Event('sgpal:refresh'));
window.addEventListener('sgpal:save-status',e=>{saveStatus=e.detail;const failed=/failed|not confirmed|unavailable/i.test(saveStatus);for(const id of ['save-status','account-save-status']){$(id).textContent=saveStatus;$(id).classList.toggle('save-unconfirmed',failed)}});
window.SGPalAccount={boot,headers,open,changed:()=>clearAndReload(false),get session(){return session}};
})();
