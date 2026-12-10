/* Code-driven poses and expressions over image-generated masters. */
(()=>{
'use strict';
window.SGPalAnimation={draw(ctx,image,species,x,y,size,pose){
 const {state='idle',time=0,left=false,reduced=false}=pose||{},t=time/1000;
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
 ctx.drawImage(image,-size/2,-size*.905,size,size);ctx.restore();
},clear(){}};
})();
