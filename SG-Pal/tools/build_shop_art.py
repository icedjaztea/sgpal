"""Package generated props into a crisp, alpha-tested runtime atlas."""
from PIL import Image
import colorsys, json
import numpy as np
from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=Image.open(root/'art/shop-redesign/pixel-v2/generated.png').convert('RGBA')
names=['plant','cup','tile','orchid','cloud','books','star','lantern','bed','bowl','ball','cactus','fern','clock']
editions={'rose':(0.96,.32),'mint':(.43,.28),'lavender':(.75,.25),'sky':(.56,.30),'peach':(.06,.40),'lemon':(.14,.45),'midnight':(.63,.24)}
# Find transparent gutters near the planned cell divisions; generated layout is approximate.
alpha=np.asarray(source)[:,:,3]>190
def gutters(axis):
 counts=alpha.sum(axis=axis);n=len(counts);edges=[0]
 for i in (1,2,3):
  lo=int(n*(i/4-.04));hi=int(n*(i/4+.04));clear=np.flatnonzero(counts[lo:hi]==0)+lo
  assert len(clear), 'No transparent atlas gutter'
  edges.append(int(clear[len(clear)//2]))
 return edges+[n]
xs,ys=gutters(0),gutters(1)
frames={}
for i,name in enumerate(names):
 cell=source.crop((xs[i%4],ys[i//4],xs[i%4+1],ys[i//4+1]))
 a=cell.getchannel('A').point(lambda v:255 if v>=190 else 0);cell.putalpha(a)
 box=cell.getbbox();assert box and box[0]>0 and box[1]>0 and box[2]<cell.width and box[3]<cell.height,(name,box)
 cell=cell.crop(box);cell.thumbnail((26,26),Image.Resampling.BOX)
 cell.putalpha(cell.getchannel('A').point(lambda v:255 if v>=160 else 0))
 # Use a true coarse logical grid and a small palette, then integer-upscale only.
 cell=cell.quantize(colors=12,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE).convert('RGBA')
 cell=cell.resize((cell.width*2,cell.height*2),Image.Resampling.NEAREST)
 frames[name]=cell
 if i<8:
  for edition,(hue,sat) in editions.items():
   tinted=cell.copy();pixels=[]
   for r,g,b,a in cell.get_flattened_data():
    hh,ss,v=colorsys.rgb_to_hsv(r/255,g/255,b/255)
    # Accent colours only: retain dark outlines, cream highlights and brown wood.
    accent=a and v>.43 and ss>.17 and (hh>.19 or (hh<.19 and v>.66 and ss>.45))
    if accent:
     rr,gg,bb=colorsys.hsv_to_rgb(hue,min(.62,ss*.45+sat*.55),v*(.78 if edition=='midnight' else 1))
     r,g,b=round(rr*255),round(gg*255),round(bb*255)
    pixels.append((r,g,b,a))
   tinted.putdata(pixels);frames[name+':'+edition]=tinted
atlas=Image.new('RGBA',(512,576));manifest={}
for i,(name,im) in enumerate(frames.items()):
 x=i%8*64;y=i//8*64;atlas.paste(im,(x+((64-im.width)//4)*2,y+58-im.height));manifest[name]=[x,y,64,64]
out=root/'sgpal/web/assets/shop';out.mkdir(exist_ok=True)
atlas.save(out/'props.png');(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
assert len(frames)==70
print('Packaged 70 sprites; transparent margins and alpha verified')
