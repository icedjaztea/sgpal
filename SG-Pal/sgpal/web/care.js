/* Companion simulation: room coordinates shared with the native renderer. */
(() => {
'use strict';
let hooks, active=false, busy=false, loaded=false, care={affection:40,fullness:40,messes:[]}, owner='', x=147,y=112,tx=x,ty=y, mode='Feeling cosy', next=0, last=0, reaction=0, tick=0, pending=null, facingLeft=false;
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const ui=document.createElement('section');ui.id='pal-care';ui.hidden=true;ui.setAttribute('aria-label','Care for your Pal');
ui.innerHTML='<div class="care-bars"><label>Love <meter id="pal-love" min="0" max="100"></meter><span id="pal-hearts"></span></label><label>Tummy <meter id="pal-full" min="0" max="100"></meter></label></div><p id="pal-mood" role="status"></p><div class="care-actions"><button type="button" data-care="pet">Pet ♡</button><button type="button" data-care="feed">Feed</button><button type="button" data-care="clean">Clean up</button><button type="button" data-care="play">Play</button></div><small>Tap your pal to pet · Tap the floor to walk</small>';
document.getElementById('browser-shell').append(ui);
const mood=ui.querySelector('#pal-mood');
function update(){ui.querySelector('#pal-love').value=care.affection;ui.querySelector('#pal-full').value=care.fullness;ui.querySelector('#pal-hearts').textContent='♥'.repeat(Math.ceil(care.affection/20))+'♡'.repeat(5-Math.ceil(care.affection/20));for(const b of ui.querySelectorAll('button'))b.disabled=busy||!loaded||(b.dataset.care==='feed'&&care.fullness>75)||(b.dataset.care==='clean'&&!care.messes.length);ui.querySelector('[data-care="feed"]').textContent=care.fullness>75?'Tummy full':'Feed';ui.querySelector('[data-care="clean"]').textContent='Clean up'+(care.messes.length?' ('+care.messes.length+')':'');}
async function act(action,mess_id){
 if(!active||busy||!loaded)return;if(action==='play'&&!pending){mode='Playing with a ball';tx=x;ty=y;reaction=0;next=performance.now()+9000;mood.textContent=mode;return}busy=true;update();const request=pending||{action,operation_id:crypto.randomUUID(),...(mess_id?{mess_id}:{})};const identity=owner;
 try{const value=await hooks.api('care',request);if(identity!==owner)return;care=value;pending=null;
 if(request.action!=='tick'){mode=request.action==='pet'?'Loved! Thank you ♡':request.action==='feed'?'Nom nom… lovely snack!':'All tidy. Thank you!';reaction=performance.now()+3500;tx=x;ty=y;next=reaction+3000;mood.textContent=mode;}
 }catch(e){if(identity===owner){pending=request.action==='tick'?null:request;mood.textContent='Couldn’t save. Tap an action to retry.';}}
 finally{busy=false;update();}
}
ui.querySelectorAll('button').forEach(b=>b.onclick=()=>act(b.dataset.care));
function bounds(){
 if(hooks?.compact)return {left:65,right:240,bottom:130};
 const r=document.getElementById('room-art').getBoundingClientRect(),scale=320/r.width;
 return {left:Math.max(65,-r.left*scale+4),right:Math.min(240,(innerWidth-r.left)*scale-60),bottom:Math.max(103,Math.min(130,24+(ui.getBoundingClientRect().top-r.top)*scale-56))};
}
function walk(px,py){reaction=0;const b=bounds();tx=Math.max(b.left,Math.min(b.right,px-28));ty=Math.max(101,Math.min(b.bottom,py-48));mode='Coming over!';next=performance.now()+12000;mood.textContent=mode;}
function tap(px,py){if(!active)return;const mess=care.messes.find(m=>Math.abs(px-m.x)<13&&Math.abs(py-m.y)<12);if(mess){act('clean',mess.id);return}if(px>=x&&px<=x+56&&py>=y&&py<=y+56){act('pet');return}walk(px,py);}
document.querySelector('.room-stage').addEventListener('click',e=>{if(!active)return;const r=document.getElementById('room-art').getBoundingClientRect();tap((e.clientX-r.left)*320/r.width,24+(e.clientY-r.top)*320/r.width)});
function pixel(ctx,pattern,px,py,color,scale=1){ctx.fillStyle=color;pattern.forEach((row,j)=>[...row].forEach((v,i)=>{if(v==='1')ctx.fillRect(Math.round(px+i*scale),Math.round(py+j*scale),scale,scale)}))}
window.SGPalCare={sync(options){hooks=options;active=options.active;ui.hidden=!active||options.compact;
 if(owner!==options.owner){owner=options.owner;loaded=false;pending=null;care={affection:40,fullness:40,messes:[]};x=tx=147;y=ty=112;const identity=owner;options.api('care').then(v=>{if(owner===identity){care=v;loaded=true;update()}}).catch(()=>{if(owner===identity){loaded=true;update();mood.textContent='Care unavailable. Tap an action to retry.'}})}
 update();},tap,act,
 draw(ctx,drawSprite){
 if(!active){drawSprite(147,112,56);return}
 for(const m of care.messes)pixel(ctx,['00011000','00111100','01111110','11111111','11011011'],m.x-8,m.y-6,'#79513f',2);
 const moving=Math.abs(tx-x)+Math.abs(ty-y)>1,now=performance.now();
 const animation=now<reaction&&mode.startsWith('Loved')?'pet':now<reaction&&mode.startsWith('Nom')?'eat':moving?'walk':mode==='Playing with a ball'?'play':mode==='Watching the world outside'?'window':'idle';
 if(moving&&Math.abs(tx-x)>.3)facingLeft=tx<x;else if(animation==='window')facingLeft=false;
 ctx.fillStyle='#493f6230';ctx.fillRect(Math.round(x+12),Math.round(y+51),32,4);
 drawSprite(Math.round(x),Math.round(y),56,{state:animation,time:now,left:facingLeft,reduced:reduced.matches});
 if(animation==='play'){ctx.fillStyle='#c689b7';ctx.fillRect(Math.round(x+(facingLeft?3:53)+(reduced.matches?0:Math.sin(now/230)*5)),y+47,8,8);ctx.fillStyle='#fff0bc';ctx.fillRect(Math.round(x+(facingLeft?5:55)+(reduced.matches?0:Math.sin(now/230)*5)),y+48,3,3)}
 if(now<reaction&&mode.startsWith('Nom')){ctx.fillStyle='#b782aa';ctx.fillRect(x+31,y+45,15,7);ctx.fillStyle='#e5b86d';ctx.fillRect(x+32,y+43,13,3)}
 if(now<reaction&&mode.startsWith('Loved'))pixel(ctx,['0110110','1111111','1111111','0111110','0011100','0001000'],x+22,y-7-(reduced.matches?0:(now%900)/180),'#d66d95',2);
 },inspect:()=>({x,y,tx,ty,mode,active,care})};
function frame(now){requestAnimationFrame(frame);const dt=Math.min(.08,(now-last)/1000);if(now-last<60)return;last=now;
 if(!active||document.hidden)return;
 const boundsNow=bounds();tx=Math.max(boundsNow.left,Math.min(boundsNow.right,tx));x=Math.max(boundsNow.left,Math.min(boundsNow.right,x));ty=Math.min(boundsNow.bottom,ty);y=Math.min(boundsNow.bottom,y);
 if(now>next&&!reduced.matches){const choice=Math.floor(Math.random()*3);mode=['Taking a little stroll','Playing with a ball','Watching the world outside'][choice];tx=choice===2?195:95+Math.random()*110;ty=choice===2?101:107+Math.random()*18;tx=Math.max(boundsNow.left,Math.min(boundsNow.right,tx));ty=Math.min(boundsNow.bottom,ty);next=now+9000+Math.random()*7000;mood.textContent=mode;}
 const d=Math.hypot(tx-x,ty-y),step=24*dt;if(d>0){x+=((tx-x)/d)*Math.min(step,d);y+=((ty-y)/d)*Math.min(step,d)}
 if(now>tick&&!pending){tick=now+15000;act('tick')}
 hooks.paint();
}
requestAnimationFrame(frame);
})();
