"""primitives of a Notion part PDF -> structured systems (staves, measures, note groups ...)"""
import pickle, collections, math, sys, glob, os
HEADS='œ˙w¿'; FLAGS='JjRr'; ACC='#bn'
ART={'>','^','v','-',"'",'¸','˘','ﬂ','¨','Ë','\uf042','\ued02'}
SIDE={'é','\uf0ca','⁄'}
RESTS='‰\uf0c5ŒÓ\uf0b7'
def near(a,b,t): return abs(a-b)<=t
class O(dict):
    __getattr__=dict.get
    def __setattr__(s,k,v): s[k]=v
def load(name): return pickle.load(open(f'drv/prim/{name}.pkl','rb'))
def parse(name):
    pages=[]
    for pi,p in enumerate(load(name)):
        mus=[O(c) for c in p['chars'] if c['font'] in('TTkJazz','TTkJazzAdd','TTkStava')]
        txt=[O(c) for c in p['chars'] if c['font'] not in('TTkJazz','TTkJazzAdd','TTkStava')]
        clefs=sorted([c for c in mus if c.t=='&'],key=lambda c:c.y)
        S=collections.Counter(c.size for c in clefs).most_common(1)[0][0]; sp=S/4
        syss=[]
        for c in clefs:
            if syss and abs(syss[-1].bot-(c.y+sp))<S: print(name,pi,'clave no meio',c.x,c.y); syss[-1].others.append(('mus',c)); continue
            syss.append(O(page=pi,i=len(syss),bot=c.y+sp,top=c.y-3*sp,S=S,sp=sp,clef=c,lines=[],mus=[],polys=[],txt=[],others=[]))
        def sysof(y):
            return min(syss,key=lambda s:0 if s.top<=y<=s.bot else min(abs(y-s.top),abs(y-s.bot)))
        for c in mus:
            if c.t!='&': sysof(c.y).mus.append(c)
        for l in p['lines']: l=O(l); sysof((l.y0+l.y1)/2).lines.append(l)
        for o in p['polys']: o=O(o); o.y=(o.top+o.bottom)/2; sysof(o.y).polys.append(o)
        for c in txt: c.sys=sysof(c.y).i
        pages.append(O(W=p['W'],H=p['H'],S=S,sp=sp,systems=syss,txt=txt))
    for pg in pages:
        for s in pg.systems: struct(s,name)
    return pages
def struct(s,name):
    S,sp=s.S,s.sp
    k_=lambda y:(s.bot-y)/(sp/2)
    stems=[];bars=[];staff=[];ledg=[];hbar=[];caps=[];glis=[];slash=[];unk=[]
    for l in s.lines:
        r=l.w/S; v=near(l.x0,l.x1,.01); h=near(l.y0,l.y1,.01)
        if v:
            full=near(min(l.y0,l.y1),s.top,.06) and near(max(l.y0,l.y1),s.bot,.06)
            if full and r>.056: bars.append(l)
            elif near(r,.075,.002): caps.append(l)
            elif near(r,.05,.002) or near(r,.0375,.002): stems.append(O(x=l.x0,y0=min(l.y0,l.y1),y1=max(l.y0,l.y1),w=l.w,small=r<.045,heads=[],flags=[],beams=[],slash=[]))
            else: unk.append(('V',r,l))
        elif h:
            if near(r,.175,.002): hbar.append(l)
            elif r<.02:
                if any(near(l.y0,s.bot-i*sp,.06) for i in range(5)): staff.append(l)
                else: ledg.append(l)
            else: unk.append(('H',r,l))
        else:
            if near(r,.0375,.002): slash.append(l)
            elif near(l.w,.31,.02): glis.append(l)
            else: s.others.append(('line',l))
    s.staff=staff; s.ledg=ledg; s.hbar=hbar; s.caps=caps; s.glis=glis; s.x0=min(l.x0 for l in staff); s.x1=max(l.x1 for l in staff)
    # heads
    heads=[O(x=c.x,y=c.y,t=c.t,s=c.size,k=round(k_(c.y)),kerr=abs(k_(c.y)-round(k_(c.y))),acc=None,dots=[],stem=None,w=c.w) for c in s.mus if c.t in HEADS]
    for h in heads:
        best=None
        for st in stems:
            dn=abs(st.x-(h.x+st.w/2)); up=abs(st.x-(h.x+h.w-st.w/2)); d=min(dn,up)
            tol=.2*S if h.t=='¿' else .12*S
            if d<(2.2 if h.t=='¿' else .9) and st.y0-tol<=h.y<=st.y1+tol:
                if best is None or d<best[0]: best=(d,st)
        if best and h.t!='w': h.stem=best[1]; best[1].heads.append(h)
    # superimposed voices sharing the same stem -> chord
    for st in list(stems):
        if st.heads: continue
        o=[z for z in stems if z is not st and z.heads and abs(z.x-st.x)<.6 and z.y0-.3*S<st.y1 and st.y0<z.y1+.3*S]
        if o: o[0].y0=min(o[0].y0,st.y0); o[0].y1=max(o[0].y1,st.y1); stems.remove(st)
    for h in heads:
        if h.stem is None and h.t in 'œ˙¿':
            o=[z for z in stems if z.heads and abs(z.heads[0].x-h.x)<.6 and z.y0-1.2*S<h.y<z.y1+1.2*S]
            if o: h.stem=o[0]; o[0].heads.append(h)
    for st in stems:
        if not st.heads: unk.append(('haste sem cabeça',st)); continue
        ys=[h.y for h in st.heads]; st.up=(sum(ys)/len(ys))>(st.y0+st.y1)/2; st.small=st.heads[0].s<.85*S and st.heads[0].t!='¿'
    groups=[O(stem=st,heads=sorted(st.heads,key=lambda h:-h.y),x=min(h.x for h in st.heads)) for st in stems if st.heads]
    loose=sorted([h for h in heads if h.stem is None],key=lambda h:h.x)
    while loose:
        g=[loose.pop(0)]
        while loose and loose[0].x-g[0].x<.45*S and any(True for _ in [0]): g.append(loose.pop(0))
        groups.append(O(stem=None,heads=sorted(g,key=lambda h:-h.y),x=min(h.x for h in g)))
        if any(h.t not in 'w' for h in g): unk.append(('cabeça sem haste',g[0]))
    groups.sort(key=lambda g:g.x)
    # merge groups on the same x with different stems = two voices
    for a,b in zip(groups,groups[1:]):
        if abs(a.x-b.x)<.1*S: a.twov=b.twov=True
    s.groups=groups
    # flags, accidentals, dots, articulations, rests, digits
    s.flags=[];s.key=[];s.rests=[];s.digits=[];s.time=[];arts=[];s.keep=[];sides=[]
    pend=[]
    for c in s.mus:
        t=c.t
        if t in HEADS: continue
        if t in FLAGS:
            q=[st for st in stems if st.heads and abs(st.x-(c.x+.02*S))<.06*S and st.y0-.8*S<c.y<st.y1+.8*S]
            if q: q.sort(key=lambda st:abs(st.x-c.x)); q[0].flags.append(c)
            else: unk.append(('bandeirola',c))
        elif t in ACC:
            q=[(h.x-c.x,h,g) for g in groups for h in g.heads if abs(h.y-c.y)<.03*S and 0<h.x-c.x<1.1*S]
            if q and c.size<S*.99:
                q.sort(key=lambda z:z[0]); h=q[0][1]; h.acc=c; q[0][2].hasacc=True
            elif c.size>=S*.99: s.key.append(c)
            else: unk.append(('acidente',c))
        elif t=='.': pend.append(c)
        elif t in RESTS: s.rests.append(c)
        elif t.isdigit(): (s.time if s.top-.05*S<c.y<s.bot+.05*S else s.digits).append(c)
        elif t in ART or t=='U': arts.append(c)
        elif t in SIDE: sides.append(c)
        else: s.keep.append(c)
    for c in pend:
        cx=c.x+.088*c.size
        above=sorted([(abs(cx-(g.x+.168*S)),i) for i,g in enumerate(groups)])
        if above and above[0][0]<.3*S: arts.append(c)
        else: s.keep.append(c); unk.append(('ponto',c))
    for c in arts:
        cx=c.x+c.w/2
        q=[(abs(cx-(g.x+g.heads[0].w/2)),i) for i,g in enumerate(groups)]
        if q and min(q)[0]<.3*S: g=groups[min(q)[1]]; g.setdefault('arts',[]).append(c)
        else:
            s.keep.append(c)
            if c.t!='U': unk.append(('artic',c,min(q)[0] if q else None))
    for c in sides:
        q=[(abs((g.x+.17*S)-(c.x+(.5*S if c.t=='\uf0ca' else -.3*S))),i) for i,g in enumerate(groups)]
        if q: groups[min(q)[1]].setdefault('sides',[]).append(c)
        else: unk.append(('lado',c))
    for l in slash:
        q=[(abs(st.x-(l.x0+l.x1)/2),i) for i,st in enumerate(stems)]; stems[min(q)[1]].slash.append(l)
    # polys
    s.beams=[];s.slurs=[];s.boxes=[];circ=[];s.repdots=[];s.restdots=[]
    for o in s.polys:
        ops=''.join(q[0] for q in o.path)
        if o.fill and ops=='mlllh' and not o.stroke:
            P=o.pts[:4]; xl=min(q[0] for q in P); xr=max(q[0] for q in P)
            yl=[q[1] for q in P if near(q[0],xl,.02)]; yr=[q[1] for q in P if near(q[0],xr,.02)]
            b=O(xl=xl,xr=xr,ylt=min(yl),ylb=max(yl),yrt=min(yr),yrb=max(yr)); b.stems=[]
            for st in stems:
                if not st.heads: continue
                if xl-.03*S<=st.x<=xr+.03*S:
                    f=(st.x-xl)/(xr-xl) if xr>xl else 0; yt=b.ylt+f*(b.yrt-b.ylt); yb=b.ylb+f*(b.yrb-b.ylb)
                    if st.y0-.03*S<=yb and yt<=st.y1+.03*S: b.stems.append(st)
            if b.stems:
                s.beams.append(b)
                for st in b.stems: st.beams.append(b)
            else: unk.append(('viga solta',b))
        elif ops in('mcch','mcc'): s.slurs.append(o)
        elif ops=='mlcccch': circ.append(o)
        else: s.boxes.append(o)
    s.bars=sorted(bars,key=lambda l:l.x0); s.stems=stems; s.unk=unk
    xs=[]
    for b in s.bars:
        if xs and b.x0-xs[-1][-1]<.36*S: xs[-1].append(b.x0)
        else: xs.append([b.x0])
    s.barx=xs
    for o in circ:
        x=o.x0; k=k_(o.y)
        if any(-.45*S<x-b<.6*S for c in xs for b in c) and (abs(k-3)<.2 or abs(k-5)<.2) and o.x1-o.x0>.11*S: s.repdots.append(o); continue
        q=[(x-(h.x+h.w),h) for g in groups for h in g.heads if 0<x-(h.x+h.w)+.05*S<.75*S and abs(k-h.k)<1.6]
        if q: h=min(q,key=lambda z:(round(z[0]/S,1),abs(k-z[1].k)))[1]; h.dots.append(o); continue
        r=[z for z in s.rests if 0<x-z.x<1.1*S]
        if r: s.restdots.append((o,max(r,key=lambda z:z.x))); continue
        unk.append(('circulo',O(x=x,y=o.y,t='o'))); s.boxes.append(o)
    edges=[]; prev=s.x0
    for c in xs:
        if c[0]-prev>.5*S or prev!=s.x0:
            edges.append((prev,c[0]))
        prev=c[-1]
    s.tail=(prev,s.x1) if s.x1-prev>.3*S else None
    s.meas=[O(xl=a,xr=b) for a,b in edges if b-a>.5*S]
    for m in s.meas:
        inn=lambda x:m.xl-.02*S<=x<=m.xr+.02*S
        m.groups=[g for g in groups if inn(g.x)]
        m.rests=[c for c in s.rests if inn(c.x)]
        m.hbar=[l for l in s.hbar if inn(l.x0)]
        d=sorted([c for c in s.digits if m.hbar and inn(c.x) and c.size>=S*.99],key=lambda c:c.x)
        m.count=int(''.join(c.t for c in d)) if m.hbar and d else 1
        m.empty=not(m.groups or m.rests or m.hbar)
        if m.hbar and not d: unk.append(('pausa longa sem número',m.xl))
    if s.meas and s.meas[0].empty and len(s.meas)>1: s.head_end=s.meas[0].xr; s.meas=s.meas[1:]
    for m in s.meas:
        if m.empty: s.unk.append(('compasso vazio',m.xl))
if __name__=='__main__':
    names=sys.argv[1:] or [os.path.basename(f)[:-4] for f in sorted(glob.glob('drv/prim/*.pkl'))]
    for n in names:
        P=parse(n); u=[(p_i+1,s.i,x) for p_i,p in enumerate(P) for s in p.systems for x in s.unk]
        tot=sum(m.count for p in P for s in p.systems for m in s.meas)
        print(n,'compassos',tot,'pendências',len(u))
        for a,b,x in u[:6]: print('    ',a,b,str({k:v for k,v in x[1].items() if k in('x','y','t','size','xl','xr','x0','y0','y1')} if isinstance(x[1],dict) else x[1:])[:150],x[0],({k:round(v,2) for k,v in x[2].items() if isinstance(v,float)} if len(x)>2 and isinstance(x[2],dict) else x[2:]))
