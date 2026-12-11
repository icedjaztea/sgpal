/* Direct room care, with persistent needs and accessible object hit targets. */
(()=>{
'use strict';
const defaults=()=>({affection:40,fullness:40,energy:75,sleeping:false,messes:[]});
let hooks,active=false,busy=false,loaded=false,care=defaults(),owner='',x=147,y=112,tx=x,ty=y,next=0,last=0,reaction=0,tick=0,pending=null,facingLeft=false,mode='idle',arrival=null;
const reduced=matchMedia('(prefers-reduced-motion: reduce)');let size=72;
const shell=document.getElementById('browser-shell');
const ui=document.createElement('section');ui.id='pal-care';ui.hidden=true;ui.setAttribute('aria-label','Pal needs');
ui.innerHTML='<div class="care-bars"><label>Tummy<meter id="pal-full" min="0" max="100"></meter></label><label>Happy<meter id="pal-love" min="0" max="100"></meter></label><label>Energy<meter id="pal-energy" min="0" max="100"></meter></label></div>';
shell.append(ui);
const objects=document.createElement('div');objects.id='room-care-objects';objects.hidden=true;shell.append(objects);
const edit=document.createElement('button');edit.id='room-edit';edit.textContent='Edit room';edit.onclick=()=>hooks.decorate();edit.hidden=true;shell.append(edit);
const message=document.createElement('div');message.id='care-feedback';message.setAttribute('role','status');message.hidden=true;shell.append(message);let messageTimer;
function feedback(text){message.textContent=text;message.hidden=false;clearTimeout(messageTimer);messageTimer=setTimeout(()=>message.hidden=true,2800)}
const icons={feed:['0000000000','0011111100','0111111110','1111111111','1111111111','0111111110','0011111100'],play:['0001111000','0011111100','0110011110','1110011111','1111111111','0111100110','0011100100','0001111000'],sleep:['0000000000','1110000000','1111111111','1111111111','1111111111','1000000001'],clean:['0000110000','0001111000','0011111100','0111111110','1111111111']};
function icon(button,type){const c=document.createElement('canvas');c.width=40;c.height=32;const p=c.getContext('2d'),r=(x,y,w,h,col)=>{p.fillStyle=col;p.fillRect(x,y,w,h)};
 if(type!=='clean'){c.className='care-prop';c.width=64;c.height=64;window.SGPalShopArt.draw(p,({feed:'bowl',sleep:'bed',play:'ball'})[type],0,0,64,64)}
 if(type==='clean'){p.fillStyle='#79513f';icons.clean.forEach((row,j)=>[...row].forEach((v,i)=>{if(v==='1')p.fillRect(i*4,j*4+6,4,4)}));r(12,18,3,3,'#fff2ce');r(25,18,3,3,'#fff2ce')}
 c.setAttribute('aria-hidden','true');button.append(c)}
function button(label,action,position,type){const b=document.createElement('button');b.type='button';b.className='room-object';b.setAttribute('aria-label',label);b.title=label;b.onclick=e=>{e.stopPropagation();action()};b.point=position;if(type)icon(b,type);objects.append(b);return b}
let petButton,targets=[];
function position(action){return hooks?.positions?.[action]||({feed:{x:40,y:172},play:{x:249,y:170},sleep:innerWidth>600?{x:210,y:164}:{x:174,y:195}})[action]}
function rebuild(){objects.replaceChildren();targets=[];
 const installed=Object.entries(hooks.room||{}).map(([key,id])=>{const item=hooks.items.find(i=>i.id===id);return {item,point:hooks.roomPosition(key)}}).filter(v=>v.item?.interaction&&v.point);
 for(const [action,label,fallback] of [['feed','Feed your pal',{x:40,y:172}],['play','Play with your pal',{x:249,y:170}],['sleep','Sleep or wake your pal',innerWidth>600?{x:210,y:164}:{x:174,y:195}]]){
  const placed=installed.find(v=>v.item.interaction===action),point=placed?{x:placed.point.x+12,y:placed.point.y+20}:hooks.preview?.action===action?{x:hooks.preview.x,y:hooks.preview.y}:position(action);
  const b=button(label,()=>approach(action,point),point,placed?null:action);b.classList.add('care-object');b.classList.toggle('care-moving',hooks.preview?.action===action);if(placed)b.classList.add('placed-object');if(action==='sleep')b.classList.add('bed-object');const caption=document.createElement('span');caption.className='object-label';caption.textContent=({feed:'Food',play:'Play',sleep:'Bed'})[action];b.append(caption);targets.push(b);
 }
 for(const mess of care.messes){const b=button('Clean up',()=>act('clean',mess.id),{x:mess.x,y:mess.y},'clean');targets.push(b)}
 petButton=button(care.sleeping?'Wake your pal':'Pet your pal',()=>act(care.sleeping?'sleep':'pet'),{x:x+size/2,y:y+size/2});petButton.classList.add('pet-target');
 petButton.hidden=!!hooks.editing;positionObjects();
}
function pointOnScreen(point){const c=document.getElementById('room-art'),r=c.getBoundingClientRect(),ratio=r.width/c.width,scale=Number(c.dataset.worldScale)*ratio;return {x:r.left+(Number(c.dataset.worldX)+point.x*Number(c.dataset.worldScale))*ratio,y:r.top+(Number(c.dataset.worldY)+point.y*Number(c.dataset.worldScale))*ratio,scale}}
function positionObjects(){if((!active&&!hooks?.editing)||!petButton)return;petButton.point={x:x+size/2,y:y+size/2};for(const b of [...targets,petButton]){const p=pointOnScreen(b.point);b.style.left=p.x+'px';b.style.top=p.y+'px';if(b===petButton){b.style.width=size*p.scale+'px';b.style.height=size*p.scale+'px'}}}
function update(){ui.querySelector('#pal-love').value=care.affection;ui.querySelector('#pal-full').value=care.fullness;ui.querySelector('#pal-energy').value=care.energy;for(const b of objects.children)b.disabled=busy||!loaded||hooks.editing;}
function bounds(){const c=document.getElementById('room-art');if(!hooks?.compact&&c.dataset.expanded==='true'){const r=c.getBoundingClientRect(),ratio=r.width/c.width,scale=Number(c.dataset.worldScale)*ratio,origin=r.top+Number(c.dataset.worldY)*ratio;return {bottom:Math.max(120,Math.min(290,(document.getElementById('game-nav').getBoundingClientRect().top-origin)/scale-size-20))}}return {bottom:120}}
function floorPoint(px,py){const yy=Math.max(96,Math.min(bounds().bottom,py)),depth=Math.min(33,yy-96);return {x:Math.max(86-depth*1.8,Math.min(190+depth*1.5,px)),y:yy}}
function walk(px,py){if(busy||!loaded)return;if(care.sleeping){feedback('Tap the bed to wake');return}arrival=null;reaction=0;const p=floorPoint(px-size/2,py-size*.85);tx=p.x;ty=p.y;mode='walk';next=performance.now()+Math.hypot(tx-x,ty-y)/30*1000+4500}
function approach(action,point){if(!active||busy||!loaded)return;if(action==='feed'&&care.fullness>75){feedback('Tummy full');return}if(care.sleeping&&action!=='sleep'){feedback('Tap the bed to wake');return}if(reduced.matches||action==='sleep'&&care.sleeping){act(action);return}reaction=0;const p=floorPoint(point.x-size/2,point.y-size*.85);tx=p.x;ty=p.y;mode='walk';arrival=action;next=performance.now()+30000}
async function act(action,mess_id){if(!active||busy||!loaded)return;busy=true;update();const request=pending||{action,operation_id:crypto.randomUUID(),...(mess_id?{mess_id}:{})},identity=owner;
 // Show a reaction immediately; only server responses change need meters.
 if(action!=='tick'){mode=({pet:'pet',feed:'eat',play:'play',sleep:'sleep',clean:'clean'})[action];reaction=performance.now()+4500;tx=x;ty=y;arrival=null;next=reaction+2500}
 try{const value=await hooks.api('care',request);if(identity!==owner)return;care=value;pending=null;if(request.action==='clean')feedback('All tidy');if(request.action==='sleep')mode=care.sleeping?'sleep':'idle';rebuild()}
 catch(e){if(identity===owner){pending=request.action==='tick'?null:request;feedback('Not saved — tap again to retry')}}finally{busy=false;update()}}
function tap(px,py){if(!active)return;const m=care.messes.find(v=>Math.abs(px-v.x)<16&&Math.abs(py-v.y)<16);if(m){act('clean',m.id);return}if(px>=x&&px<=x+size&&py>=y&&py<=y+size){act('pet');return}walk(px,py)}
document.querySelector('.room-stage').addEventListener('click',e=>{if(!active)return;const c=document.getElementById('room-art'),r=c.getBoundingClientRect(),ratio=c.width/r.width,scale=Number(c.dataset.worldScale);tap(((e.clientX-r.left)*ratio-Number(c.dataset.worldX))/scale,((e.clientY-r.top)*ratio-Number(c.dataset.worldY))/scale)});
function pixel(ctx,pattern,px,py,color,scale=2){ctx.fillStyle=color;pattern.forEach((row,j)=>[...row].forEach((v,i)=>{if(v==='1')ctx.fillRect(Math.round(px+i*scale),Math.round(py+j*scale),scale,scale)}))}
let layout='';
window.SGPalCare={sync(options){const nextSize=!options.compact&&innerWidth>600?54:72;if(nextSize!==size){const delta=size-nextSize;x+=delta/2;tx+=delta/2;y+=delta*.9;ty+=delta*.9;size=nextSize}hooks=options;active=options.active;ui.hidden=edit.hidden=!active||options.compact;objects.hidden=(!active&&!options.editing)||options.compact;if(!active)message.hidden=true;
 const key=JSON.stringify([options.room,options.positions,options.preview,options.editing,innerWidth>600]);
 if(owner!==options.owner){owner=options.owner;loaded=false;pending=null;care=defaults();x=tx=147;y=ty=112;arrival=null;layout='';const identity=owner;options.api('care').then(v=>{if(owner===identity){care=v;loaded=true;rebuild();update()}}).catch(()=>{if(owner===identity){loaded=true;feedback('Care unavailable — try again');update()}})}
 if(layout!==key||!petButton){layout=key;rebuild()}update();if(active&&loaded){try{if(!localStorage.getItem('sgpal-room-hint-v2')){feedback('Tap your pal ♡ · Bowl feeds · Ball plays');localStorage.setItem('sgpal-room-hint-v2','1')}}catch(_){}}},tap,act,position,
 draw(ctx,drawSprite){if(!active){drawSprite(147,96,size);return}const now=performance.now(),moving=Math.hypot(tx-x,ty-y)>1;
 const animation=care.sleeping?'sleep':now<reaction?mode:moving?'walk':mode==='window'?'window':'idle';if(moving)facingLeft=tx<x;
 ctx.fillStyle='#493f6230';ctx.fillRect(x+12,y+size*.9,size-20,4);drawSprite(Math.round(x),Math.round(y),size,{state:animation,time:now,left:facingLeft,reduced:reduced.matches});
 if(animation==='eat'){pixel(ctx,['101','010','101'],x+size*.75,y+size*.5,'#e6b365',2)}
 if(animation==='pet')pixel(ctx,['0110110','1111111','1111111','0111110','0011100','0001000'],x+25,y-13-(reduced.matches?0:now%900/150),'#d66d95',3);
 if(animation==='sleep'||care.energy<35||care.fullness<35||care.messes.length){ctx.fillStyle='#fff7e6';ctx.fillRect(x+size-15,y-12,30,22);ctx.fillStyle='#51436b';ctx.font='13px PalPixel';ctx.fillText(animation==='sleep'?'zz':care.energy<35?'z':care.fullness<35?'…':'!',x+size-12,y+4)}
 },inspect:()=>({x,y,tx,ty,mode,active,care})};
function frame(now){requestAnimationFrame(frame);if(now-last<65)return;const dt=Math.min(.08,(now-last)/1000);last=now;if(!active||document.hidden)return;
 const maxY=bounds().bottom;ty=Math.min(maxY,ty);y=Math.min(maxY,y);
 if(care.sleeping){tx=x;ty=y;arrival=null}
 else if(now>next&&!busy&&now>=reaction&&!arrival&&!reduced.matches){const need=care.fullness<35?'feed':care.energy<35?'sleep':null;if(need){const b=targets.find(v=>v.getAttribute('aria-label').startsWith(need==='feed'?'Feed':'Sleep'));if(b){const p=floorPoint(b.point.x-size/2,b.point.y-size*.65);tx=p.x;ty=p.y}}else{const p=floorPoint(30+Math.random()*210,96+Math.random()*(maxY-96));tx=p.x;ty=p.y}mode='walk';next=now+Math.hypot(tx-x,ty-y)/30*1000+5000+Math.random()*5000}
 const d=Math.hypot(tx-x,ty-y),step=30*dt;if(d>0){x+=(tx-x)/d*Math.min(step,d);y+=(ty-y)/d*Math.min(step,d)}if(d<1&&arrival&&!busy){const action=arrival;arrival=null;act(action)}
 if(now>tick&&!pending){tick=now+30000;act('tick')}hooks.paint();positionObjects();
}
requestAnimationFrame(frame);
})();
