/* Responsive presentation only. Actions are supplied by the shared game. */
(() => {
'use strict';
const $=id=>document.getElementById(id);
const node=(tag,text,cls)=>{const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el};
const brief=(value,max=24)=>{const words=String(value||'').trim().split(/\s+/);return words.length>max?words.slice(0,max).join(' ').replace(/[,:;]$/,'')+'…':words.join(' ')};
function explanation(card){
 const stack=node('div',undefined,'scan-cards');
 for(const [value,max] of [[card.summary,45],[card.singapore_context,30],[card.uncertainty,12]])if(value)stack.append(node('p',brief(value,max),'scan-summary'));
 return stack;
}
let scanPalFrame=0;
function scanPal(data,controls){
 const wrap=node('div',undefined,'scan-pal');
 const uncertain=data.screen==='live-uncertain'||data.result?.status==='insight';
 const bubble=node('p',uncertain?'Let’s look closer!':'Nice find!','scan-pal-bubble');
 const canvas=node('canvas',undefined,'scan-pal-sprite');canvas.width=160;canvas.height=176;
 canvas.setAttribute('role','img');canvas.setAttribute('aria-label',data.saved.name+(uncertain?' is curious':' is celebrating your find'));
 const sparks=node('span','✦  ♡  ✦','scan-pal-sparks');sparks.setAttribute('aria-hidden','true');
 wrap.append(bubble,canvas,sparks);
 const start=performance.now(),motion=matchMedia('(prefers-reduced-motion: reduce)');
 const draw=now=>{if(!canvas.isConnected)return;const elapsed=now-start,reduced=motion.matches||elapsed>4200;
 controls.paintScanPal(canvas,elapsed,reduced,uncertain);
 if(!reduced&&!document.hidden)scanPalFrame=requestAnimationFrame(draw);
 };
 scanPalFrame=requestAnimationFrame(draw);return wrap;
}
const picture=(species,cls='pal-portrait')=>{const im=node('img',undefined,cls);im.src='assets/'+species+'.png';im.alt=species+' Pal';return im};
const readable=text=>String(text).replace(/^[A-Z\s.,!?]+$/,s=>s.charAt(0)+s.slice(1).toLowerCase());
let previous='',signature='',actions;
function fitRoom(){
 const stage=document.querySelector('.room-stage'),art=document.querySelector('.room-art');
 document.documentElement.style.setProperty('--usable-height',(window.visualViewport?.height||innerHeight)+'px');
 const w=stage.clientWidth,h=stage.clientHeight;
 // Desktop fills the viewport; the expanded phone room keeps its existing fit.
 const canvas=$('room-art'),ratio=canvas.width/canvas.height;
 if(canvas.dataset.expanded==='true'){art.style.width=w+'px';art.style.top=h/2+'px';art.style.left=w/2+'px';return}
 if(w>600){art.style.width=Math.ceil(Math.max(w,h*ratio))+'px';art.style.top=h/2+'px';art.style.left=w/2+'px';return}
 const tray=$('pal-care'),top=Math.min(90,h*.18),bottom=h-110;
 const roomHeight=Math.max(100,bottom-top);
 art.style.width=Math.round(Math.min(w>=1000?w-370:w-24,roomHeight*ratio))+'px';
 art.style.top=Math.round(top+roomHeight/2)+'px';
 art.style.left=Math.round(w>=1000?(w+340)/2:w/2)+'px';
}
window.addEventListener('resize',fitRoom);
window.visualViewport?.addEventListener('resize',fitRoom);
const navItems=[['Home','04','⌂'],['Explore','explore','◎'],['Logs','07','▤'],['Shop','11','◇']];
function pixelIcon(id){
 const patterns={
 '04':['00011000','00111100','01111110','11111111','01111110','01100110','01100110','01111110'],
 '05':['00111100','11111111','11000011','10011001','10100101','10011001','11000011','11111111'],
 '07':['11101110','10011001','10111011','10011001','10111011','10011001','11111111','00011000'],
 '09':['01111110','11011011','10000001','10000101','10001001','10110001','10000001','11111111'],
 '11':['01111110','11111111','10101010','11111111','01000010','01011010','01011010','01111110'],
 '12':['00111100','00100100','11111111','10011001','11111111','10000001','10000001','11111111']};
 const span=node('span',undefined,'nav-icon'),svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 8 8');svg.setAttribute('aria-hidden','true');
 for(const [y,line] of patterns[id==='explore'?'05':id].entries())for(const [x,v] of [...line].entries())if(v==='1'){const r=document.createElementNS(svg.namespaceURI,'rect');for(const [k,value] of Object.entries({x,y,width:1,height:1,fill:'currentColor'}))r.setAttribute(k,value);svg.append(r)}span.append(svg);return span;
}
const activeSection=id=>['07','07next','08','08locked','live-entry','live-story','live-info','live-photo'].includes(id)?'07':['quests','09','live-quest','live-quest-answer','09done','09locked'].includes(id)?'quests':['11','11confirm','live-shop-preview','live-commerce-result'].includes(id)?'11':['04','12','13','live-placement'].includes(id)?'04':'explore';
function fullscreenState(){const b=$('fullscreen');b.hidden=!document.fullscreenEnabled&&!document.fullscreenElement;b.textContent=document.fullscreenElement?'Exit fullscreen':'Fullscreen';b.setAttribute('aria-label',b.textContent);b.dataset.active=String(!!document.fullscreenElement)}
$('fullscreen').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch(_){$('browser-status').textContent='Fullscreen unavailable. You can keep playing in this window.'}};
document.addEventListener('fullscreenchange',fullscreenState);fullscreenState();
$('panel-close').onclick=()=>{actions.back();restoreToolbar()};
let returnFocus=null;
function restoreToolbar(){(returnFocus?.isConnected?returnFocus:$('game-nav').querySelector('button'))?.focus()}
$('return-home').onclick=()=>{SGPal.live();restoreToolbar()};
$('quests-open').onclick=()=>{returnFocus=$('quests-open');actions.navigate('quests')};
$('settings-open').onclick=()=>{if($('rename-name'))$('rename-name').value=$('hud-name').textContent;$('settings-dialog').showModal()};
if($('rename-form'))$('rename-form').onsubmit=async e=>{e.preventDefault();const b=e.target.querySelector('button');b.disabled=true;try{await actions.rename($('rename-name').value);$('rename-message').textContent='Saved'}catch(error){$('rename-message').textContent=error.message}finally{b.disabled=false}};
$('settings-close').onclick=()=>$('settings-dialog').close();
$('settings-dialog').addEventListener('close',()=> $('settings-open').focus());
for(const id of ['account-dialog','friends-dialog'])$(id).addEventListener('close',()=> (document.body.classList.contains('kiosk')?$('screen'):$('settings-open')).focus());
for(const [id,screen] of [['pal-open','04pal'],['profile-open','14'],['game-settings-open','18'],['decorate-open','13'],['pocket-open','04menu']])$(id).onclick=()=>{$('settings-dialog').close();actions.navigate(screen)};
$('game-actions').addEventListener('focusin',e=>{for(const b of $('game-actions').children)b.classList.toggle('selected',b===e.target)});
$('account-open').addEventListener('click',()=> $('settings-dialog').close());
// Keyboard navigation is presentation-only; inputs retain normal cursor editing.
window.addEventListener('keydown',e=>{
 const modal=document.querySelector('dialog[open]');
 if((!document.body.classList.contains('browser-game')&&!modal)||document.body.classList.contains('design-gallery')||e.target.closest('input,textarea,select,[contenteditable="true"]'))return;
 if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Enter','Escape'].includes(e.key))return;
 if(e.key==='Escape'){
  e.preventDefault();e.stopImmediatePropagation();
  if(modal){if(modal.id==='friends-dialog')$('friends-close').click();else if(modal.id==='account-dialog')$('account-close').click();else modal.close()}
  else if(!$('visit-banner').hidden){SGPal.live();restoreToolbar()}
  else if(previous!=='04'){actions.back();if(previous==='04')restoreToolbar()}
  else $('settings-open').click();return;
 }
 if(['live-placement','live-shop-preview'].includes(previous)&&e.key.startsWith('Arrow')){e.preventDefault();e.stopImmediatePropagation();const d={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];actions.moveDecor(...d);return}
 const panel=$('game-panel'),inWindow=previous!=='04';
 const scope=modal|| (inWindow?panel:$('browser-shell'));
 const controls=[...scope.querySelectorAll('button:not(:disabled),summary,a[href],input')].filter(n=>n.getClientRects().length&&!n.closest('[hidden]')&&!(document.body.classList.contains('kiosk')&&n.tagName==='INPUT'));
 if(!controls.length)return;
 const at=controls.indexOf(document.activeElement);
 e.preventDefault();e.stopImmediatePropagation();
 if(e.key==='Enter'){if(!e.repeat)(at>=0?controls[at]:controls[0]).click();return}
 const step=['ArrowLeft','ArrowUp'].includes(e.key)?-1:1;
 const next=controls[(at<0?0:(at+step+controls.length)%controls.length)];next.focus();next.scrollIntoView({block:'nearest'});
},true);
let toastTimer;
window.SGPalBrowser={toast(text,place){let el=$('game-toast');if(!el){el=node('div',undefined,'game-toast');el.id='game-toast';el.setAttribute('role','status');$('browser-shell').append(el)}el.replaceChildren(node('span',text));if(place){const b=node('button','Place');b.onclick=()=>{el.hidden=true;place()};el.append(b)}el.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.hidden=true,6500)},render(data,controls){
 actions=controls;const {screen,saved,choices}=data;
 const changed=screen!==previous;
 const requestIndex=screen==='04'?choices.findIndex(c=>c.label==='Status'):-1;
 $('request-status').hidden=requestIndex<0;$('settings-open').dataset.pending=String(requestIndex>=0);
 $('request-status').onclick=()=>{$('settings-dialog').close();controls.activate(requestIndex)};
 $('hud-pet').src='assets/'+(saved.adopted?saved.species:data.candidate)+'.png';
 $('hud-name').textContent=saved.adopted?saved.name:'Meet your Pal';
 $('hud-level').textContent=saved.adopted?'Level '+(saved.level||1)+' · '+saved.species:'A friend for the road';
 $('hud-mobile-level').textContent='Level '+(saved.level||1);$('hud-xp').textContent=saved.xp;$('hud-coins').textContent=saved.coins;$('hud-progress').value=saved.xp%50;
 $('visit-banner').hidden=!data.visiting;
 $('visit-label').textContent=data.visiting?'Visiting '+data.visiting.name:'';
 $('game-nav').hidden=!saved.adopted;$('quests-open').hidden=!saved.adopted;$('quests-open').setAttribute('aria-pressed',String(activeSection(screen)==='quests'));
 if(!$('game-nav').children.length)for(const [label,id,icon] of navItems){const b=node('button');b.type='button';b.setAttribute('aria-label',label);b.dataset.destination=id;const caption=node('span',label,'nav-label');caption.dataset.short=({CultureDex:'Dex',Inventory:'Items'})[label]||label;b.append(pixelIcon(id),caption);b.onclick=()=>{returnFocus=b;actions.navigate(id)};$('game-nav').append(b)}
 for(const b of $('game-nav').children){if(b.dataset.destination===activeSection(screen))b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')}
 $('browser-shell').dataset.screen=screen;
 $('browser-shell').classList.toggle('at-home',screen==='04');
 $('browser-shell').classList.toggle('editing-room',['live-placement','live-shop-preview'].includes(screen));
 $('browser-shell').classList.toggle('onboarding',!saved.adopted);
 $('panel-close').hidden=['01','bto','04','live-working','live-placement','live-shop-preview','explore','11','09'].includes(screen);$('panel-close').textContent='←';$('panel-close').setAttribute('aria-label','Back');
 const celebrating=screen==='live-reward'&&(data.result?.reward?.xp||data.result?.reward?.coins)||screen==='live-commerce-result'&&['purchased','placed'].includes(data.result?.status);
 $('panel-kicker').textContent=celebrating?'A LITTLE MOMENT TO CELEBRATE':screen.startsWith('05')?'NOTICE SOMETHING LOCAL':screen==='11'?'LITTLE THINGS, LOVELY HOME':saved.adopted?'YOUR SINGAPORE STORY':'WELCOME, NEIGHBOUR';
 const titles={'07':'Logs','bto':'Choose your BTO','01':'Hello, Singapore.','02':'Choose your pal','02confirm':'Bring home?','03':'What shall we call you?','04':'Make yourself at home.','05':'What did you spot?','explore':'Explore','05photo':'Take a closer look.','11':'The Kopi Shop','12':'Room items','13':'Make it your own','live-placement':'Move item','live-shop-preview':'A little room preview','quests':'Quests','09':'More quests','live-candidate':'Does this look right?','live-quest-answer':'Did you complete this quest?','live-request-error':'Let’s try that again.','live-working':'One moment…'};
 if(screen==='live-reward')titles[screen]=data.result?.status==='duplicate'?'Already part of your story.':data.result?.kind==='complete'?'Quest complete!':'Discovery saved!';
 if(screen==='live-commerce-result')titles[screen]=({purchased:'A little joy for home.',placed:'Looking more like home.',owned:'Already yours.',insufficient:'A few more coins…'})[data.result?.status]||data.title;
 $('panel-title').textContent=['live-candidate','live-uncertain'].includes(screen)?data.result?.discovery?.title||data.result?.discovery_title||data.entry?.title||'Your local lens':titles[screen]||data.title;
 const key=JSON.stringify([data.busy,screen,data.decorPosition,data.shopDay,data.outing,data.lines,data.body,saved,data.name,data.item,data.shopItem,data.result,data.photo?.src,!!data.stream]);
 if(key!==signature){
  const copy=$('panel-copy'),media=$('panel-media');cancelAnimationFrame(scanPalFrame);copy.replaceChildren();media.replaceChildren();
  let body=data.body||[...new Set(data.lines)].map(readable).join(' ');
  if(screen==='01'){body='Meet a little companion. Discover everyday Singapore together, collect its stories, and make this BTO your own.';for(const species of ['merlion','otter','mynah'])media.append(picture(species,'welcome-pal'))}
  if(screen==='bto'){body='';const recover=node('button','Already have a Pal? Recover');recover.className='quiet';recover.onclick=()=>window.SGPalAccount.open(true);copy.append(recover);const grid=node('div',undefined,'bto-grid');for(const home of data.btoHomes){const b=node('button',undefined,'bto-choice');b.type='button';b.setAttribute('aria-label','Choose '+home.title+' BTO');b.setAttribute('aria-pressed',String(data.chosenBto===home.id));const im=node('img');im.src=home.image;im.alt=home.description;b.append(im,node('strong',home.title),node('span',home.description));b.onclick=()=>controls.chooseBto(home.id);grid.append(b)}copy.append(grid)}
  if(screen==='02'){body='';const recover=node('button','Already have a Pal? Recover');recover.className='quiet';recover.onclick=()=>{window.SGPalAccount.open(true);};copy.append(recover)}
  if(['02confirm','03'].includes(screen)){media.append(picture(data.candidate));body='';copy.append(node('h3',data.name));const rename=node('button','Another name');rename.onclick=controls.chooseName;copy.append(rename)}
  if(screen==='04'){body='Your next story is just around the corner. Notice something local, learn its story, and bring a little joy back home.';const note=node('div',undefined,'home-note');note.append(node('span','YOUR JOURNEY'),node('strong',(saved.discoveries.length+(saved.local_finds||[]).length)+' '+(saved.discoveries.length+(saved.local_finds||[]).length===1?'discovery':'discoveries')+' · '+(saved.completed||[]).length+' '+((saved.completed||[]).length===1?'quest':'quests')+' completed'));copy.append(note)}
  if(screen==='live-quest'&&data.entry){$('panel-title').textContent=data.entry.title;}
  if(screen==='09'){body='';const back=node('button','← Back');back.onclick=()=>controls.navigate('quests');copy.append(back);const list=node('div',undefined,'outing-list');for(const item of data.quests){const done=(saved.completed||[]).includes(item.id),b=node('button',(done?'✓ ':'')+item.title);b.onclick=()=>controls.openQuest(item);list.append(b)}copy.append(list)}
  if(screen==='explore'){
   body='';const camera=node('div',undefined,'explore-camera');camera.append(node('h3','What did you spot?'));
   for(const [label,index] of [['Take photo',0],['Upload',1]]){const b=node('button',label);b.onclick=()=>controls.activate(index);camera.append(b)}copy.append(camera);
  }
  if(screen==='quests'){
   body='';
   const outing=node('section',undefined,'daily-outing');outing.append(node('h3',"Today's quest"));if(data.outing){const done=(saved.completed||[]).includes(data.outing.id);outing.append(node('h3',data.outing.title),node('p',data.outing.quest));if(done)outing.append(node('p','Completed ✓'));else{outing.append(node('p','+10 coins · +25 XP'));const b=node('button','I did it');b.disabled=!!data.busy;b.onclick=()=>controls.completeQuest(data.outing);outing.append(b)}}else outing.append(node('p','All quests complete ♡'));const more=node('button','More quests');more.onclick=()=>controls.navigate('09');outing.append(more);copy.append(outing);
  }
  if(screen==='05')body='';
  if(screen==='05error')body=data.lines.map(readable).join(' ')+' Camera access needs permission and HTTPS or device-local localhost. Upload a saved photo instead.';
  if(screen==='05live'&&data.stream){const v=node('video');v.autoplay=true;v.muted=true;v.playsInline=true;v.srcObject=data.stream;v.play().catch(()=>{});media.append(v);body='Frame the cultural item and capture when you’re ready.'}
  if(['05photo','live-photo'].includes(screen)&&data.photo){const im=node('img');im.src=data.photo.src;im.alt=screen==='live-photo'?'Your saved cultural discovery':'Photo ready for recognition';media.append(im)}
  if(screen==='05photo'){const label=node('label','Ask about… (optional)','discovery-hint');const input=node('input');input.type='text';input.maxLength=240;input.value=data.hint||'';input.placeholder='e.g. the tree on the left';input.oninput=()=>controls.setHint(input.value);label.append(input);copy.append(label)}
  if(screen==='05photo')body='Analyse sends this photo to OpenAI.';
  if(['11confirm','live-commerce-result'].includes(screen)){const item=screen==='11'?data.shopItem:data.item;if(item){const art=node('canvas',undefined,'item-art');art.width=52;art.height=60;controls.paintItem(art,item.art);media.append(art);if(screen==='11'){const owned=saved.inventory.includes(item.id);body=item.description;copy.append(node('h3',item.title),node('p',item.price+' Kopi Coins','item-price'),node('p',owned?'Already yours. Find it in your inventory.':saved.coins<item.price?'You need '+(item.price-saved.coins)+' more coins.':'A little treat within reach.','ownership'))}}}
  if(screen==='11'){
   body='';
   const wallet=node('div',undefined,'shop-wallet');wallet.append(node('span','Your coins'),node('strong',saved.coins+' ◈'));copy.append(wallet);
   const tabs=node('div',undefined,'shop-tabs');tabs.setAttribute('aria-label','Shop categories');const grid=node('div',undefined,'shop-grid');let category='All';
   const draw=()=>{grid.replaceChildren();for(const item of data.offers.filter(i=>category==='All'||i.category===category)){
    const owned=saved.inventory.includes(item.id),short=Math.max(0,item.price-saved.coins),card=node('button',undefined,'shop-card');card.type='button';
    card.setAttribute('aria-label',item.title+', '+(owned?'owned, decorate':item.price+' Kopi Coins, '+(short?'need '+short+' more':'view item')));
    const art=node('canvas',undefined,'shop-art');art.width=52;art.height=60;art.setAttribute('aria-hidden','true');controls.paintItem(art,item.art);
    card.append(art,node('strong',item.title),node('span',owned?'Owned':(item.price===0?'Claim free':item.price+' ◈'),'shop-price'));card.dataset.owned=String(owned);card.onclick=()=>controls.selectShopItem(item);grid.append(card);
   }};
   for(const value of ['All',...new Set(data.offers.map(i=>i.category))]){const tab=node('button',value);tab.type='button';tab.setAttribute('aria-pressed',String(value===category));tab.onclick=()=>{category=value;for(const b of tabs.children)b.setAttribute('aria-pressed',String(b===tab));draw()};tabs.append(tab)}
   copy.append(node('p','2 free per category · New daily','shop-hint'),tabs,grid);draw();
  }
  if(screen==='11confirm'&&data.item){
   const item=data.item,short=Math.max(0,item.price-saved.coins);$('panel-title').textContent=item.title;body=item.description;
   const receipt=node('div',undefined,'shop-receipt');receipt.append(node('p',item.price+' ◈','item-price'));if(short)receipt.append(node('p','Need '+short+' more'));copy.append(receipt);
  }
  if(['live-placement','live-shop-preview'].includes(screen)){
   media.replaceChildren();body='';$('panel-title').textContent=data.item.title;
   const pad=node('div',undefined,'decoration-pad');pad.setAttribute('role','group');pad.setAttribute('aria-label','Move decoration');
   for(const [label,glyph,dx,dy,cell] of [['Up','↑',0,-1,'up'],['Left','←',-1,0,'left'],['Confirm position','✓',0,0,'confirm'],['Right','→',1,0,'right'],['Down','↓',0,1,'down']]){
    const button=node('button',glyph);button.type='button';button.className='decor-'+cell;button.setAttribute('aria-label',label);button.disabled=!!data.busy;
    button.onclick=()=>{if(cell==='confirm')controls.confirmDecor();else{controls.moveDecor(dx,dy);copy.querySelector('[aria-label="'+label+'"]').focus()}};
    button.onkeydown=e=>{const move={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];if(move){e.preventDefault();controls.moveDecor(...move);copy.querySelector('[aria-label="'+label+'"]').focus()}};pad.append(button);
   }copy.append(pad);
  }

  if(['12','13'].includes(screen)){
   body='';const grid=node('div',undefined,'shop-grid');
   for(const item of data.careItems){const card=node('button',undefined,'shop-card'),art=node('canvas',undefined,'shop-art');art.width=52;art.height=60;controls.paintItem(art,item.art);card.append(art,node('strong',item.title),node('span','Move','shop-status'));card.onclick=()=>controls.selectCare(item);grid.append(card)}
   for(const item of data.shop.filter(i=>saved.inventory.includes(i.id))){const card=node('button',undefined,'shop-card'),art=node('canvas',undefined,'shop-art');art.width=52;art.height=60;controls.paintItem(art,item.art);const placed=data.slots.find(s=>saved.room[s.id]===item.id);card.append(art,node('strong',item.title),node('span',placed?'At the '+placed.title.toLowerCase():Object.values(saved.room).includes(item.id)?'Placed at home':'Ready to decorate','shop-status'));card.onclick=()=>controls.selectShopItem(item);grid.append(card)}copy.append(grid);
  }
  if(screen==='live-quest-answer')body='Finished your quest?';
  if(screen==='live-reward'){const reward=data.result?.reward||{xp:0,coins:0};media.append(picture(saved.species));body=data.result.status==='duplicate'?'Already part of your story. No extra rewards were added.':data.result.kind==='complete'?'Quest complete — recorded as self-reported. Nicely done.':'A new Singapore story, saved to your logs.';const badge=node('div',undefined,'reward-badge');badge.append(node('strong','+'+reward.xp+' Culture XP'),node('span','+'+reward.coins+' Kopi Coins'));copy.append(badge)}
  if(['live-candidate','live-uncertain'].includes(screen)){
   const result=data.result||{},card=result.discovery;
   const scene=node('div',undefined,'scan-result-scene');scene.append(scanPal(data,controls));const url=result.photo_url||data.photo?.src;if(url){const im=node('img');im.src=url;im.alt='Your scanned photo';im.className='scan-result-photo';scene.append(im)}media.append(scene);
   $('panel-title').textContent=card?.title||result.discovery_title||data.entry?.title||'Your local lens';
   const cards=card?explanation(card,result.observation):node('div',undefined,'scan-cards');
   if(!card)cards.append(node('p',brief(result.observation||'Try a clearer photo.')));
   if(result.scan_reward?.coins)cards.append(node('p','+1 Kopi Coin for exploring.','scan-coin-inline'));
   if(result.status==='insight'&&!card?.uncertainty)cards.append(node('p','Not sure yet. Save a note?','scan-summary'));
   copy.append(cards);body='';
  }
  if(screen==='live-story'&&data.entry?.summary){$('panel-title').textContent=data.entry.title;copy.append(explanation(data.entry));body=''}
  if(screen==='live-reward'&&data.result?.local_find)body=data.result.status==='duplicate'?'You’ve already collected this find. Keep exploring!':data.result.discovery_title+' joins your local finds. Shiok!';
  if(screen==='07'){
   $('panel-title').textContent='Logs';body='';
   const entries=data.dex||[],filters=node('div',undefined,'dex-filters'),search=node('input'),category=node('select'),grid=node('div',undefined,'dex-grid');
   search.type='search';search.placeholder='Search logs';search.setAttribute('aria-label','Search logs');
   category.setAttribute('aria-label','Filter discovery category');
   for(const value of ['All categories',...new Set(entries.map(e=>e.category||e.track))]){const option=node('option',value);option.value=value;category.append(option)}
   const draw=()=>{grid.replaceChildren();const query=search.value.toLowerCase();const found=entries.filter(e=>(category.value==='All categories'||(e.category||e.track)===category.value)&&[e.title,e.summary,e.fact,e.singapore_context].join(' ').toLowerCase().includes(query));
    for(const entry of found){const card=node('button',undefined,'dex-card'),url=entry.record?.photo_url||saved.log?.[entry.id]?.photo_url;if(url){const im=node('img');im.src=url;im.alt='';im.loading='lazy';card.append(im)}card.append(node('strong',entry.title),node('span',(entry.category||entry.track)+(entry.confidence&&entry.confidence!=='high'?' · Uncertain note':'')));card.onclick=()=>controls.openDiscovery(entry);grid.append(card)}
    if(!found.length)grid.append(node('p',entries.length?'No discoveries match. Try another search or category.':'Take a photo to start.'));
   };search.oninput=draw;category.onchange=draw;filters.append(search,category);if(entries.length)copy.append(filters);copy.append(grid);draw();
  }

  if(screen==='help')body='Tap or click a choice to select it. Use Tab and Enter, or arrow keys to move through the game choices. Escape goes back. Compact mode also supports rotary turn and press.';
  copy.append(node('p',body,'story-copy'));
  if(screen==='live-working')copy.prepend(node('div','Saving / checking your request','loading-note'));
  signature=key;
 }
 const oldFocus=document.activeElement?.dataset.action;
 const actionBox=$('game-actions');actionBox.replaceChildren();
 if(screen==='02confirm'){const b=node('button','Bring home');b.disabled=!!data.busy;b.onclick=controls.adopt;actionBox.append(b)}
 choices.forEach((choice,i)=>{
  if(['bto','explore','quests','09'].includes(screen))return;
  if(screen==='02confirm')return;
  if(choice.label==='Back'&&!['live-placement','live-shop-preview'].includes(screen))return;
  if(screen==='02'&&['merlion','otter','mynah'].includes(choice.label)){const b=node('button');b.append(picture(choice.label,'choice-pal'),node('span',choice.label));b.onclick=()=>controls.choosePal(choice.label);actionBox.append(b);return;}
  if(screen==='11'&&!['Back'].includes(choice.label))return;
  if(['live-placement','live-shop-preview'].includes(screen)&&choice.label!=='Back')return;
  if(['12','13'].includes(screen)&&!['Shop','Back'].includes(choice.label))return;
  if(screen==='07'&&!['Scan','Back'].includes(choice.label))return;
  if(data.body&&['Read','Next'].includes(choice.label))return; // Browser text scrolls in full.
  const label=screen==='11confirm'&&choice.label==='Confirm'?(data.item.price===0?'Claim free item':'Buy for '+data.item.price+' coins'):screen==='11confirm'&&choice.label==='Preview'?'Try in my room':screen==='11confirm'&&choice.label==='Quests'?'Earn coins':screen==='live-placement'&&choice.label==='Next'?'Next spot':screen==='live-placement'&&choice.label==='Save'?'Place here':screen==='live-shop-preview'&&choice.label==='Next'?'Next spot':screen==='live-shop-preview'&&choice.label==='Choose'?'Back to item':screen==='live-candidate'&&choice.label==='Yes'?(data.result?.status==='insight'?'Save uncertain note':'Looks right — save it'):screen==='live-candidate'&&choice.label==='Correct'?'Not quite…':['live-placement','live-shop-preview'].includes(screen)&&choice.label==='Back'?'Cancel':screen==='01'&&choice.label==='Start'?'Play now':choice.label;const b=node('button',label);b.type='button';b.setAttribute('aria-label',label);b.dataset.action=String(i);b.disabled=!!choice.disabled;b.classList.toggle('selected',i===data.focus);b.classList.toggle('quiet',['Back','Home','Next','Prev','Retry'].includes(choice.label));
  if(screen==='02'&&['merlion','otter','mynah'].includes(choice.label)){b.prepend(picture(choice.label,'choice-pal'));b.classList.add('pet-choice')}
  b.onclick=()=>controls.activate(i);
  b.onkeydown=e=>{if(['ArrowLeft','ArrowUp','ArrowRight','ArrowDown'].includes(e.key)){e.preventDefault();const visible=[...actionBox.children].map(el=>Number(el.dataset.action)),at=visible.indexOf(i),step=['ArrowLeft','ArrowUp'].includes(e.key)?-1:1;controls.select(visible[(at+step+visible.length)%visible.length]);actionBox.querySelector('[data-action="'+visible[(at+step+visible.length)%visible.length]+'"]').focus()}else if(e.key==='Escape'){e.preventDefault();controls.back()}};
  actionBox.append(b);
 });
 actionBox.classList.toggle('pet-choices',screen==='02');
 $('browser-status').textContent=data.backend?'Autosave on · Manage access in Save & recover':'Browser-only preview · AI requires the server';
 if(changed){$('game-panel').scrollTop=0;document.querySelector('.game-workspace').scrollTop=0;requestAnimationFrame(()=>{if(screen==='04')restoreToolbar();else $('game-actions button:not(:disabled)')?.focus({preventScroll:true})});if(screen==='live-reward'){$('game-panel').classList.remove('reward-arrival');void $('game-panel').offsetWidth;$('game-panel').classList.add('reward-arrival')}}
 else if(oldFocus!==undefined)actionBox.querySelector('[data-action="'+oldFocus+'"]')?.focus({preventScroll:true});
 previous=screen;requestAnimationFrame(fitRoom);
}};
})();
