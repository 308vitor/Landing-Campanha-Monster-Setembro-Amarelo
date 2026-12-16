"""crop2.py page.png prefix y_top_lines... : recorta sistemas a partir da linha superior da pauta, em 3 partes, ampliado 2x com guias (clave de Sol)."""
import sys
from PIL import Image, ImageDraw, ImageFont
page, prefix = sys.argv[1], sys.argv[2]
tops=[int(v) for v in sys.argv[3:]]
im=Image.open(page).convert('RGB'); W,H=im.size
NAMES='CDEFGAB'
def name(step):  # step 0 = F5 top line, +1 = down
    idx=NAMES.index('F')+5*7 - step  # diatonic index
    return NAMES[idx%7]+str(idx//7)
try: font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',16)
except: font=None
for i,t in enumerate(tops):
    y0,y1=t-150,t+80+150
    n=3; seg=(W-0)//n
    for k in range(n):
        x0=max(0,k*seg-60); x1=min(W,(k+1)*seg+60)
        c=im.crop((x0,y0,x1,y1)).resize(((x1-x0)*2,(y1-y0)*2))
        d=ImageDraw.Draw(c)
        for s in range(-12,21):
            y=(t-y0+s*10)*2
            if 0<y<c.size[1]:
                col=(220,0,0) if s%2==0 else (0,110,220)
                for x in range(0,c.size[0],8): d.point((x,y),fill=col)
                d.text((2,y-9),name(s),fill=col,font=font); d.text((c.size[0]-40,y-9),name(s),fill=col,font=font)
        c.save(f'{prefix}_s{i:02d}{"abc"[k]}.png')
