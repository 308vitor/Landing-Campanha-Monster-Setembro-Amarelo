"""tenor PDF -> primitives (cached as pickle): chars, lines, polys in pt, y down"""
import pdfplumber, pickle, glob, os, sys
from concurrent.futures import ProcessPoolExecutor
def work(f):
    out=[]
    with pdfplumber.open(f) as d:
        for p in d.pages:
            H=float(p.height)
            ch=[dict(t=c['text'],font=c['fontname'][7:],size=round(c['size'],2),x=c['matrix'][4],y=H-c['matrix'][5],x1=c['x1'],w=c['x1']-c['x0']) for c in p.chars]
            ln=[dict(x0=l['x0'],x1=l['x1'],y0=l['pts'][0][1],y1=l['pts'][1][1],px0=l['pts'][0][0],px1=l['pts'][1][0],w=l['linewidth']) for l in p.lines]
            po=[dict(kind=k,pts=[tuple(q) for q in o['pts']],path=o.get('path'),fill=o['fill'],stroke=o['stroke'],w=o['linewidth'],x0=o['x0'],x1=o['x1'],top=o['top'],bottom=o['bottom']) for k,L in(('rect',p.rects),('curve',p.curves)) for o in L]
            out.append(dict(W=float(p.width),H=H,chars=ch,lines=ln,polys=po,images=len(p.images)))
    s=os.path.basename(f)[:-4]; pickle.dump(out,open(f'drv/prim/{s}.pkl','wb')); return s,len(out)
if __name__=='__main__':
    os.makedirs('drv/prim',exist_ok=True)
    with ProcessPoolExecutor(4) as ex: print(len(list(ex.map(work,sorted(glob.glob('drv/pdf/*.pdf'))))))
