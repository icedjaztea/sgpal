/* Code-driven poses and expressions over image-generated masters. */
(()=>{
'use strict';
const faces={"merlion": {"eyes": [[0.6187867030201343, 0.32241418484340045, 0.07833036213646533, 0.09038118708053691], [0.7874982522371364, 0.2905655760626398, 0.05250716582774049, 0.07833036213646533]], "skin": "#ffefbf", "mouth": [0.7117502097315436, 0.39730145413870244, 0.13772371364653244, 0.08005190855704698]}, "otter": {"eyes": [[0.5769531250000001, 0.2634708516081872, 0.06480263157894738, 0.074703033625731], [0.7857616045321638, 0.22656935307017542, 0.04140168128654971, 0.06120248538011696]], "skin": "#fce1ac", "mouth": [0.6534562317251462, 0.30937271564327484, 0.18000730994152048, 0.11610471491228071]}, "mynah": {"eyes": [[0.5142335732398567, 0.2486342109188544, 0.09458438991646778, 0.11386858591885442]], "skin": "#ffcd19", "mouth": null}};
const sheets=new Map();
function face(image,species,expression){
 const key=species+':'+expression;if(sheets.has(key))return sheets.get(key);
 const c=document.createElement('canvas');c.width=c.height=128;const p=c.getContext('2d');p.imageSmoothingEnabled=false;p.drawImage(image,0,0,128,128);
 const f=faces[species];
 if(['blink','happy','chew'].includes(expression))for(const [ex,ey,ew,eh] of f.eyes){
  const x=Math.floor(ex*128),y=Math.floor(ey*128),w=Math.ceil(ew*128),h=Math.ceil(eh*128);
  p.fillStyle=f.skin;p.fillRect(x,y,w,h);p.fillStyle='#07152e';
  const mid=y+Math.floor(h*.55);p.fillRect(x+1,mid,w-2,2);
  if(expression==='happy'){p.fillRect(x,mid+2,2,2);p.fillRect(x+w-2,mid+2,2,2);p.fillStyle='#dc9b8f';p.fillRect(x-2,y+h+1,w,2)}
 }
 if(expression==='chew'&&f.mouth){const [ex,ey,ew,eh]=f.mouth,x=Math.floor(ex*128),y=Math.floor(ey*128),w=Math.ceil(ew*128),h=Math.ceil(eh*128);p.fillStyle=f.skin;p.fillRect(x,y,w,h);p.fillStyle='#07152e';p.fillRect(x+Math.floor(w*.3),y+Math.floor(h*.65),Math.ceil(w*.4),2)}
 sheets.set(key,c);return c;
}
window.SGPalAnimation={draw(ctx,image,species,x,y,size,pose){
 const {state='idle',time=0,left=false,reduced=false}=pose||{},t=time/1000;
 const blink=t%4.6>4.35,chew=Math.floor(t*5)%2===0;
 const expression=state==='sleep'?'blink':state==='pet'?'happy':state==='eat'&&chew?'chew':blink?'blink':'open';
 let sx=1,sy=1,angle=0,lift=0;
 if(!reduced){
  if(state==='walk'){lift=Math.abs(Math.sin(t*9))*2;angle=Math.sin(t*9)*.055;sx=1+Math.sin(t*18)*.025;sy=1-Math.sin(t*18)*.025}
  else if(state==='pet'){angle=Math.sin(t*4)*.07;sy=.96; sx=1.035}
  else if(state==='eat'){angle=.055;sy=1-Math.abs(Math.sin(t*10))*.055;sx=1.02}
  else if(state==='play'){lift=Math.abs(Math.sin(t*5))*4;angle=Math.sin(t*5)*.09}
  else if(state==='sleep'){sy=.78;sx=1.1;angle=-.12}
  else if(state==='window'){angle=-.07+Math.sin(t*1.5)*.02}
  else {sy=1+Math.sin(t*2)*.018;sx=1-Math.sin(t*2)*.009}
 }
 ctx.save();ctx.translate(Math.round(x+size/2),Math.round(y+size*.905-lift));ctx.rotate(angle);ctx.scale(left?-sx:sx,sy);ctx.imageSmoothingEnabled=false;
 ctx.drawImage(face(image,species,expression),-size/2,-size*.905,size,size);ctx.restore();
},clear(){sheets.clear()}};
})();
