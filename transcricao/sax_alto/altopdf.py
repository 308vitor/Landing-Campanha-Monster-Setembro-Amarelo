"""Sax Tenor PDF (Notion, vector) + its score (MusicXML) -> Sax Alto PDF with the same layout.
Every bar line, rest, text, number and page turn stays where the arranger put it; only the notes, the
key signatures and what hangs on them (stems, beams, ledger lines, articulations, slurs) are engraved
again, with the rules measured in the tenor parts.
Usage: altopdf.py slug [slug ...]   (inputs in drv/, output in out/)"""
import sys,os,math,collections,copy,json
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import score,alto,ortografia
from glyphs import Glyphs
from score import O
G=Glyphs('../fonts/medidas_referencia.json','../fonts/LivingNota.ttf','../fonts/LivingTexto.ttf')
FLIPART={'^':'v','¨':'Ë','˘':'ﬂ',"'":'tsb','\uf042':'¸'}; FLIPART.update({v:k for k,v in list(FLIPART.items())})
ACCX={'#':.3,'n':.25,'b':.25,'x':.28,'B':.42}; SYM={-2:'B',-1:'b',0:'n',1:'#',2:'x'}
RISE=[0,.5,1,1.9,2.4,2.9,3,3.4,3.4]
KSP={'#':.3,'b':.25,'n':.227}
sgn=lambda v:(v>0)-(v<0)

# ---------------------------------------------------------------- pairing PDF <-> XML
def pair(name,pages,part,warn):
    ev=collections.defaultdict(list); keys=[]; mi=-1; lm=None
    for m,n,f,beat,d,on in alto.walk(part):
        if m is not lm: mi+=1; lm=m
        P=alto.pitch(n)
        if P: ev[mi].append((round(on,4),n.find('grace') is None,P[2]*7+alto.STEPS.index(P[0])-30,n))
    f=0
    for m in part.findall('measure'):
        if m.find('attributes/key/fifths') is not None: f=int(m.findtext('attributes/key/fifths'))
        keys.append(f)
    i=0
    for p in pages:
        for s in p.systems:
            for m in s.meas:
                m.i=i
                if m.groups:
                    xs=any(g.heads[0].t=='¿' for g in m.groups)
                    slots=[]
                    for on,main,k,n in ev[i]:
                        if alto.isx(n): continue
                        key=(on,main)
                        if main and slots and slots[-1][0]==key or any(z[0]==key and main for z in slots): [z for z in slots if z[0]==key][0][1].append((k,n))
                        else: slots.append((key,[(k,n)]))
                    slots.sort(key=lambda z:z[0])
                    for g in m.groups:
                        if g.heads[0].t=='¿': continue
                        for z in slots:
                            left=list(z[1]); got=[]
                            for h in g.heads:
                                q=[y for y in left if y[0]==h.k]
                                if not q: break
                                got.append((h,q[0][1])); left.remove(q[0])
                            else:
                                for h,n in got: h.n=n
                                z[1][:]=left; g.on=z[0]; break
                        else: warn.append(f'c{i+1}: grupo sem par {[h.k for h in g.heads]}')
                    if any(z[1] for z in slots): warn.append(f'c{i+1}: sobram notas no XML')
                i+=m.count
    if i!=len(keys): warn.append(f'compassos PDF {i} XML {len(keys)}')
    return keys

# ---------------------------------------------------------------- horizontal map
def kw(f,cancel=0):
    if f: return KSP['#' if f>0 else 'b']*(abs(f)-1)
    return KSP['n']*(abs(cancel)-1) if cancel else None
def after(f,kind,cancel=0):      # distance from the last key symbol (or the clef) to the next item
    a={'time':.55,'bar':.65}.get(kind,.8) if (f>0 or (not f and cancel)) else {'time':.5,'bar':.6}.get(kind,.75)
    return a
def clusters(s):
    ks=sorted(s.key,key=lambda c:c.x); out=[]
    for c in ks:
        if out and c.x-out[-1][-1].x<.36*s.S: out[-1].append(c)
        else: out.append([c])
    # '#####nnnnn' written together
    res=[]
    for c in out:
        part=[[c[0]]]
        for a in c[1:]:
            if a.t==part[-1][-1].t: part[-1].append(a)
            else: part.append([a])
        res+=part
    return res
def xmap(s,keys,warn):
    """list of nodes (x tenor, x alto) and the new key signatures"""
    S=s.S; cl=clusters(s); start=[c for c in cl if c[0].x<s.clef.x+1.2*S]; mid=[c for c in cl if c not in start]
    f0=keys[s.meas[0].i]; n0=len(start[0])*(1 if start[0][0].t=='#' else -1) if start else 0
    if start and start[0][0].t=='n': n0=0
    if n0!=f0: warn.append(f'pág {s.page+1} sist {s.i+1}: armadura PDF {n0} XML {f0}')
    f0=n0; g0=alto.alto_key(f0)
    items=[(g.x-(.3*S if g.hasacc else 0),'n') for g in s.groups]+[(r.x,'r') for r in s.rests]+[(h.x0,'h') for h in s.hbar]+[(c.x,'time') for c in s.time]+[(b[0],'bar') for b in s.barx if b[0]>s.clef.x+S]
    if s.repdots: items+=[(o.x0,'bar') for o in s.repdots]
    base=s.clef.x; xk=base+1.088*S
    nxt=min(items)
    def startx(f,kind): return 1.088+kw(f)+after(f,kind) if f else {'time':1.03,'bar':1.12}.get(kind,1.28)
    d0=(startx(g0,nxt[1])-startx(f0,nxt[1]))*S
    # keep a comfortable gap but do not waste the room that the tenor had to spare
    spare=(nxt[0]-base)/S-startx(f0,nxt[1])
    if d0>0 and spare>.25: d0-=min(d0,(spare-.25)*S*.6)
    x0k=start[0][-1].x+.12*S if start else base+.8*S
    ins=[(x0k,min(x0k+.1*S,nxt[0]-.001),d0)]; newkeys=[('start',xk,g0,0)]
    prev=f0; clef_end=nxt[0]
    for c in mid:
        a=c[0]; n=len(c); f=n if a.t=='#' else -n if a.t=='b' else 0
        g_old,g=alto.alto_key(prev),alto.alto_key(f)
        wt=KSP[a.t]*(n-1)+{'#':.55,'b':.5,'n':.48}[a.t]
        wa=(kw(g)+(.55 if g>0 else .5)) if g else (kw(0,g_old)+.48 if g_old else 0)
        nx=[i for i in items if i[0]>c[-1].x+.05*S]; e=min(nx)[0] if nx else s.x1
        ins.append((a.x,min(e,c[-1].x+.45*S),(wa-wt)*S)); newkeys.append(('mid',a.x,g,g_old)); prev=f
    # rigid pieces keep their width (+ change), the rest is stretched evenly
    rigid=0; delta=sum(d for *_,d in ins)
    x0=s.x0; el=[]   # elastic pieces
    pos=ins[0][1]
    for a,b,d in ins[1:]: el.append((pos,a)); pos=b
    if pos<s.x1-.01: el.append((pos,s.x1))
    E=sum(b-a for a,b in el); k=(E-delta)/E if E>0 else 1
    nodes=[(x0-1000,x0-1000),(ins[0][0],ins[0][0]),(ins[0][1],ins[0][1]+ins[0][2])]
    cur=nodes[-1][1]; pos=ins[0][1]
    for a,b,d in ins[1:]:
        cur+=(a-pos)*k; nodes.append((a,cur)); cur+=(b-a)+d; nodes.append((b,cur)); pos=b
    if pos<s.x1-.01: nodes.append((s.x1,cur+(s.x1-pos)*k))
    nodes.append((s.x1+1000,s.x1+1000)); s.nodes=nodes; s.newkeys=newkeys; s.scale=k; s.f_end=prev; s.f_start=f0
def fx(s,x):
    N=s.nodes
    for (a,b),(c,d) in zip(N,N[1:]):
        if x<=c: return b+(x-a)*(d-b)/(c-a) if c>a else d
    return x

# ---------------------------------------------------------------- engraving rules
def rule_art(t,above,k):
    if t in '.-':
        off=0 if t=='.' else -.4
        if above: c=k+2 if k>=8 else (k+2 if k%2 else k+3)
        else: c=k-2 if k<=0 else (k-2 if k%2 else k-3)
        return c+off
    A={'>':(8.4,1.4),'^':(8.8,1.8),'¨':(9.6,2.6),'˘':(9.1,2.1),'\uf042':(9.4,2.4),"'":(9.2,2.2),'\ued02':(9.5,2.5)}
    B={'>':(-2.4,3.4),'v':(-3.2,4.2),'¸':(-3.4,4.4),'Ë':(-3.8,4.8),'ﬂ':(-3.1,4.1),'tsb':(-.9,1.9)}
    if above and t in A: return max(A[t][0],k+A[t][1])
    if not above and t in B: return min(B[t][0],k-B[t][1])
    return k+2 if above else k-3
class Page: pass
def comps(s):
    seen=set(); out=[]
    for g in s.groups:
        st=g.stem
        if not st: out.append([g]); continue
        if id(st) in seen: continue
        c=[];todo=[st]
        while todo:
            z=todo.pop()
            if id(z) in seen: continue
            seen.add(id(z)); c.append(z)
            for b in z.beams: todo+=b.stems
        q=sorted([h for h in s.groups if h.stem and any(h.stem is z for z in c)],key=lambda h:h.x); out.append(q)
    return out
def engrave(s,info,out,warn):
    S=s.S; hs=s.sp/2; Y=lambda k:s.bot-k*hs; K=lambda y:(s.bot-y)/hs
    ink=s.ink=[]          # boxes of note material (x0,x1,top,bottom)
    cur=[None]
    def glyph(t,x,y,size,note=True):
        out.append(('g',t,x,y,size,s.i)); b=G.box(t)
        if note: ink.append((x+b[0]*size,x+b[2]*size,y-b[3]*size,y-b[1]*size,t,cur[0]))
    def line(x0,y0,x1,y1,w,note=True):
        out.append(('l',x0,y0,x1,y1,w,s.i))
        if note: ink.append((min(x0,x1)-w/2,max(x0,x1)+w/2,min(y0,y1)-w/2,max(y0,y1)+w/2,'|',cur[0]))
    for m in s.meas:
        tv=any(g.twov for g in m.groups)
        cu=any(g.heads[0].t=='¿' for g in m.groups)      # cue notes below: the real voice keeps its stems up
        tv=tv or (cu and any(g.stem and g.stem.up and not g.stem.small and g.heads[0].t!='¿' and g.heads[0].k>=8 and g.heads[-1].k>=8 for g in m.groups))
        for g in m.groups: g.tv=tv
    allc=comps(s)
    for c in allc:
        cue=c[0].heads[0].t=='¿'
        # new steps
        for g in c:
            g.dx=fx(s,g.x)-g.x
            for h in g.heads:
                if cue: h.nk=h.k; h.nacc=h.acc.t if h.acc else None; continue
                i=info[id(h.n)]; h.nk=h.k+i['ds']; h.i=i
                show=i['need'] or bool(h.acc); i['show']=show; h.nacc=SYM[i['alter']] if show else None
                if show and not h.acc: warn.append(f'c{next((m.i for m in s.meas if g in m.groups),0)+1}: acidente novo {h.nacc}')
        st0=c[0].stem
        if not st0: continue
        ks=[h.nk for g in c for h in g.heads]; kt=[h.k for g in c for h in g.heads]
        rule=lambda v:(max(v)+min(v))<8
        up_t=st0.up; small=st0.small
        if cue or c[0].tv or (small and (any(g.stem.slash for g in c) or up_t!=rule(kt))): up=up_t
        else: up=rule(ks)
        sg=1 if up else -1; sgt=1 if up_t else -1
        for g in c:
            st=g.stem; h=g.heads[0]; xs=[z.x for z in g.heads]
            if up==up_t: g.nx=st.x+g.dx
            else: g.nx=(max(xs) if False else h.x)+g.dx+(h.w-st.w/2 if up else st.w/2)
            g.tt=K(st.y0 if up_t else st.y1)                # tenor tip (steps)
            g.far=max(z.nk for z in g.heads) if up else min(z.nk for z in g.heads)
            g.near=min(z.nk for z in g.heads) if up else max(z.nk for z in g.heads)
            g.fart=max(z.k for z in g.heads) if up_t else min(z.k for z in g.heads)
            g.up=up
        a,b=c[0],c[-1]
        Tt=lambda x:a.tt+(b.tt-a.tt)*((x-a.stem.x)/(b.stem.x-a.stem.x) if b.stem.x-a.stem.x>.01 else 0)
        beams=[]; [beams.append(z) for g in c for z in g.stem.beams if not any(z is w for w in beams)]
        if not beams:
            L=abs(a.tt-a.fart)
            if cue: a.nt=a.tt
            elif small: a.nt=a.far+sg*L
            else:
                if a.stem.flags: L=7
                else: L=7 if (a.far in(7,9,11) if not up else a.far in(-1,1)) else 6.75
                a.nt=a.far+sg*L
                if up and a.far<=-4: a.nt=4+(.5 if a.stem.flags else 0)
                if not up and a.far>=12: a.nt=4-(.5 if a.stem.flags else 0)
                if a.far==12 and not up: a.nt=4
        else:
            ext=6.2
            if small: ext=min(6.2,min(sgt*(g.tt-g.fart) for g in c))
            d=b.far-a.far; r=sgn(d)*RISE[min(abs(d),8)] if len(c)>1 else 0
            if cue: r=b.tt-a.tt
            if abs(b.tt-a.tt)<.05 and b.fart!=a.fart and up==up_t: r=0        # flat on purpose
            lx=(b.nx-a.nx) or 1
            line_=lambda x:r*(x-a.nx)/lx
            need=[]
            for g in c:
                t=sg*g.far+ext
                if not small: t=max(t,3.2 if up else -4.8)
                need.append(t-sg*line_(g.nx))
            base=sg*max(need)
            if cue: base=a.tt
            Ta=lambda x:base+line_(x)
            for g in c: g.nt=Ta(g.nx)
            c[0].Tt,c[0].Ta=Tt,Ta
            for z in beams:
                def near(x):
                    q=min(c,key=lambda g:abs(g.stem.x-x)); return q if abs(q.stem.x-x)<.06*S else None
                ql,qr=near(z.xl),near(z.xr)
                xl=ql.nx+(z.xl-ql.stem.x) if ql else qr.nx+(z.xl-qr.stem.x)
                xr=qr.nx+(z.xr-qr.stem.x) if qr else ql.nx+(z.xr-ql.stem.x)
                def edge(x,xn):
                    y0,y1=(z.ylt,z.ylb) if x==z.xl else (z.yrt,z.yrb); v=[Ta(xn)+sg*sgt*(K(y)-Tt(x)) for y in(y0,y1)]
                    return max(v),min(v)
                tl,bl=edge(z.xl,xl); tr,br=edge(z.xr,xr)
                pts=[(xl,Y(tl)),(xr,Y(tr)),(xr,Y(br)),(xl,Y(bl))]; out.append(('poly',pts,s.i))
                ink.append((xl,xr,min(p[1] for p in pts),max(p[1] for p in pts),'='))
        for g in c:
            cur[0]=id(g); st=g.stem; w=st.w; off=(.45 if not small else .32); y1=Y(g.near+sg*(-0)+sg*off) if not cue else None
            if cue: line(st.x+g.dx,st.y0,st.x+g.dx,st.y1,w)
            else: line(g.nx,y1,g.nx,Y(g.nt),w)
            for f in st.flags:
                t=f.t
                if up!=up_t: t={'J':'j','j':'J','R':'r','r':'R'}[t]
                q=f.size/S; sm=q<.85
                dy={'J':-.24,'j':.25,'R':-.2125,'r':.225}[t] if not sm else {'J':-.15,'j':.175,'r':.175,'R':-.15}[t]
                if cue: glyph(f.t,f.x+g.dx,f.y,f.size)
                else: glyph(t,g.nx-.019*S,Y(g.nt)+dy*S,f.size)
            for l in st.slash:
                if up==up_t:
                    dy=Y(g.nt)-(st.y0 if up_t else st.y1); line(l.px0+g.nx-st.x,(l.y0 if l.x0==l.px0 else l.y0)+dy,l.px1+g.nx-st.x,l.y1+dy,l.w)
    for g in s.groups:
        cur[0]=id(g)
        cue=g.heads[0].t=='¿'
        if not g.stem: g.up=None; g.near=g.heads[0].nk; g.far=g.heads[-1].nk
        led=set()
        for h in g.heads:
            q=h.s/S; x=h.x+g.dx; y=Y(h.nk)
            glyph(h.t,x,y,h.s)
            if not cue or h.nk<=-2 or h.nk>=10:
                r=.069 if q<.85 else .107; r2=.06 if q<.85 else (.18 if h.t=='w' else .097)
                for j in list(range(-2,h.nk-1,-2))+list(range(10,h.nk+1,2)): led.add((j,round(x-r*S,2),round(x+h.w+r2*S,2)))
            if h.nacc:
                sz=h.acc.size if h.acc else h.s*.95; q2=sz/(.95*S)
                extra=(h.x-h.acc.x)-ACCX[h.acc.t]*S*q2 if h.acc else 0
                glyph(h.nacc,x-ACCX[h.nacc]*S*q2-max(0,extra),y,sz)
            for d in h.dots:
                k0=round(K((d.top+d.bottom)/2)-h.k); r=(d.bottom-d.top)/2
                dn=0 if h.nk%2 else (k0 if k0 else 1)
                xx=x+(d.x0-h.x)+(.13*S if (g.up and g.stem and g.stem.flags and not g.stem.up) else 0)
                out.append(('dot',xx+r,Y(h.nk+dn),r,s.i)); ink.append((xx,xx+2*r,Y(h.nk+dn)-r,Y(h.nk+dn)+r,'.',id(g)))
        w=s.staff[0].w
        for j in sorted(set(j for j,*_ in led)):
            q=[z for z in led if z[0]==j]; line(min(z[1] for z in q),Y(j),max(z[2] for z in q),Y(j),w)
        # articulations
        g.art={'a':[], 'b':[]}      # new outer edges in steps
        top,bot=max(h.nk for h in g.heads),min(h.nk for h in g.heads); topt,bott=max(h.k for h in g.heads),min(h.k for h in g.heads)
        for a in sorted(g.get('arts') or [],key=lambda a:abs(K(a.y)-(topt+bott)/2)):
            ab_t=K(a.y)+(G.box(a.t)[1]+G.box(a.t)[3])/2*a.size/hs>(topt+bott)/2
            t=a.t; std=(g.stem is None) or (ab_t!=g.stem.up) or a.t in('U','\ued02')
            if cue: glyph(t,a.x+g.dx,a.y,a.size); continue
            if g.stem is None:  # whole notes: the side follows the virtual stem
                sidt=(topt+bott)>=8; ab=((top+bot)>=8) if ab_t==sidt and t not in('U','\ued02') else ab_t
            elif t in('U','\ued02'): ab=ab_t
            elif std: ab=not g.up
            else: ab=ab_t
            if ab!=ab_t: t=FLIPART.get(t,t)
            on_t=(g.stem is not None and ab_t==g.stem.up)        # on the stem side
            on_a=(g.stem is not None and ab==g.up)
            if on_t: dev=K(a.y)-g.tt
            else: dev=K(a.y)-rule_art(a.t,ab_t,topt if ab_t else bott)
            if t=='U': k=K(a.y) if on_t or True else 0; k=max(k,(g.nt if on_a else top)+3) if ab else k
            elif on_a and on_t: k=g.nt+dev
            elif on_a: k=g.nt+(1.5 if ab else -3.4)
            else:
                k=rule_art(t,ab,top if ab else bot)
                if not on_t and abs(dev)>.3 and abs(dev)<8: k+=dev if ab==ab_t else (-dev if dev*(1 if ab_t else -1)>0 else 0)
            glyph(t,a.x+g.dx,Y(k),a.size); b=G.box(t)
            g.art['a' if ab else 'b'].append(k+(b[3] if ab else b[1])*a.size/hs)
        for c in g.get('sides') or []:
            h=min(g.heads,key=lambda h:abs(h.y-c.y)); glyph(c.t,c.x+g.dx,c.y+(Y(h.nk)-Y(h.k) if not cue else 0),c.size)
    cur[0]=None
    slurs(s,out,ink,warn); tuplets(s,out,ink,allc,warn)
    for l in s.glis:
        def end(x):
            q=min(s.groups,key=lambda g:min(abs(g.x-x),abs(g.x+.34*S-x))); return q
        (xa,ya),(xb,yb)=((l.px0,l.y0),(l.px1,l.y1))
        A,B=end(xa),end(xb); da=Y(A.heads[-1].nk)-Y(A.heads[-1].k); db=Y(B.heads[-1].nk)-Y(B.heads[-1].k)
        line(xa+A.dx,ya+da,xb+B.dx,yb+db,l.w)
STEEP=[]
def slurs(s,out,ink,warn):
    S=s.S; hs=s.sp/2; Y=lambda k:s.bot-k*hs; K=lambda y:(s.bot-y)/hs
    fills=[o for o in s.slurs if o.fill]; strokes=[o for o in s.slurs if not o.fill]
    if not s.groups:
        for o in s.slurs: out.append(('path',o.path,o.fill,o.stroke,o.w,0,0,s.i))
        return
    ntop=lambda g:max(h.nk for h in g.heads); nbot=lambda g:min(h.nk for h in g.heads)
    for o in fills:
        st=min(strokes,key=lambda z:sum(abs(a[0]-b[0])+abs(a[1]-b[1]) for a,b in zip(z.pts,o.pts))) if strokes else None
        w=st.w if st else .25
        P=[tuple(p) for seg in o.path for p in seg[1:]]; tie=w<.3
        rev=P[0][0]>P[3][0]
        if rev: P=[P[3],P[2],P[1],P[0]]+([P[5],P[4],P[3]] if len(P)>=7 else [])
        x0,y0=P[0]; x1,y1=P[3]; L=x1-x0
        v=lambda p:(p[1]-(y0+(y1-y0)*((p[0]-x0)/L if L else 0)))
        up_t=v(P[1])+v(P[2])<0; sg_t=1 if up_t else -1
        def hit_tie(x,y,first):
            q=[]
            for g in s.groups:
                for h in g.heads:
                    off=x-h.x
                    if abs(K(y)-(h.k+sg_t*1.7))<.5 and (-.25*S<off<1.1*S if first else -.12*S<off<.5*S): q.append((abs(off-.16*S),g,h))
            return min(q,key=lambda z:z[0])[1:] if q else (None,None)
        def hit(x,first):
            q=[(abs(x-(g.x+.17*S)),i) for i,g in enumerate(s.groups)]; d,i=min(q); return s.groups[i] if d<.6*S else None
        if tie:
            ga,ha=hit_tie(x0,y0,True); gb,hb=hit_tie(x1,y1,False)
            if not ga and not gb:
                ga=hit(x0,True); gb=hit(x1,False); ha=ga.heads[0] if ga else None; hb=gb.heads[0] if gb else None
        else: ga,gb=hit(x0,True),hit(x1,False)
        ends=[g for g in(ga,gb) if g]
        same=(not tie and ga and gb and ga is not gb and len(ga.heads)==len(gb.heads)==1 and ga.heads[0].nk==gb.heads[0].nk and not [g for g in s.groups if ga.x<g.x<gb.x])
        if not ends: warn.append(f'pág {s.page+1} sist {s.i+1}: ligadura sem nota x={x0:.0f}'); out.append(('path',o.path,True,False,w,0,0,s.i)); continue
        xa=x0+(ga.dx if ga else fx(s,x0)-x0); xb=x1+(gb.dx if gb else fx(s,x1)-x1)
        vup=lambda g:g.up if g.up is not None else (ntop(g)+nbot(g))<8
        vupt=lambda g:g.stem.up if g.stem else (g.heads[0].k+g.heads[-1].k)<8
        inside=[g for g in s.groups if x0-.3*S<g.x+.17*S<x1+.3*S and g.heads[0].t!='¿'] or ends
        if ends[0].tv or ends[0].heads[0].t=='¿': up=up_t
        elif tie:
            if any(len(g.heads)>1 for g in ends): up=up_t
            else:
                u={not vup(g) for g in ends}; up=True if len(u)>1 else u.pop()
        elif same:
            u={not vup(g) for g in ends}; up=True if len(u)>1 else u.pop()
        else:
            up=not all(vup(g) for g in inside)
            if up_t!=(not all(vupt(g) for g in inside)): up=up_t
        sg=1 if up else -1
        if tie:
            ka=(ha.nk if ha else None); kb=(hb.nk if hb else None)
            if ka is None: ka=kb
            if kb is None: kb=ka
            if ga and gb and ka!=kb: warn.append(f'pág {s.page+1} sist {s.i+1}: ligadura de prolongamento entre alturas diferentes')
            ka+=sg*1.7; kb+=sg*1.7
        else:
            def ref(g,y):
                """same anchor as in the tenor (head, articulation or stem tip), on the new side"""
                kt=(max if up_t else min)(h.k for h in g.heads); C={'h':kt+sg_t*2.1}
                et=[(K(a.y)+(G.box(a.t)[3 if up_t else 1])*a.size/hs) for a in g.get('arts') or [] if (K(a.y)+(G.box(a.t)[1]+G.box(a.t)[3])/2*a.size/hs>(g.heads[0].k+g.heads[-1].k)/2)==up_t]
                if et: C['a']=(max if up_t else min)(et)+sg_t*1.24
                if g.stem and g.stem.up==up_t: C['s']=g.tt+sg_t
                m=min(C,key=lambda q:abs(C[q]-K(y))); dev=(K(y)-C[m])*sg_t; dev=0 if abs(dev)>2.5 or abs(dev)<.25 else dev
                e=g.art['a' if up else 'b']; n=ntop(g) if up else nbot(g); N={'h':n+sg*2.1}
                if e: N['a']=(max(e) if up else min(e))+sg*1.24
                if g.stem and g.up==up: N['s']=g.nt+sg*1.0
                if m not in N: m,dev=('h' if 's' not in N else 's',0) if m=='a' or 's' in N or 'a' not in N else (('a',0) if 'h' not in C or m!='h' else ('h',0))
                if m=='h' and 's' in N and not(g.stem and g.stem.up==up_t): m,dev='s',0
                return N[m]+sg*dev
            ka=ref(ga,y0) if ga else None; kb=ref(gb,y1) if gb else None
            if same: ka=kb=ga.heads[0].nk+sg*2.1
            dk=(K(y1)-K(y0))*(1 if up==up_t else -1)
            if ka is None: ka=kb-dk
            if kb is None: kb=ka+dk
            if ga and ga.up is not None and ga.up==up and vupt(ga)!=up_t: xa+=.15*S
            lim=max(1.5,abs(y1-y0)/L if L else 0)*(xb-xa)/hs
            if ga and gb and abs(kb-ka)>lim:      # too steep: the inner end moves outwards, as Notion does
                STEEP.append((s.page+1,s.i+1,round(xa),round(abs(kb-ka)*hs/(xb-xa),2),round(abs(y1-y0)/L,2)))
                if sg*(kb-ka)>0: ka=kb-sg*lim
                else: kb=ka-sg*lim
        na,nb=Y(ka),Y(kb); LL=xb-xa; f=1.0
        def pt(p,f): u=(p[0]-x0)/L if L else 0; return (xa+u*LL,na+u*(nb-na)-sg*abs(v(p))*f*(1 if v(p)*-sg_t>=-.01 else -1))
        obst=[]
        for g in inside:
            if g in ends: continue
            e=g.art['a' if up else 'b']; n=(ntop(g) if up else nbot(g))+sg*1.2; c=[n]+[q+sg*.3 for q in e]
            if g.stem and g.up==up: c.append(g.nt+sg*.4)
            obst.append((g.x+g.dx+.17*S,(max(c) if up else min(c))))
        for it in range(40):
            C=[pt(p,f) for p in P[:4]]
            def at(x):
                lo,hi=0,1
                for _ in range(22):
                    t=(lo+hi)/2; X=(1-t)**3*C[0][0]+3*(1-t)**2*t*C[1][0]+3*(1-t)*t*t*C[2][0]+t**3*C[3][0]
                    if X<x: lo=t
                    else: hi=t
                t=lo; return (1-t)**3*C[0][1]+3*(1-t)**2*t*C[1][1]+3*(1-t)*t*t*C[2][1]+t**3*C[3][1]
            if all(sg*(K(at(x))-k)>=0 for x,k in obst if xa<x<xb): break
            if it<14: f*=1.09
            else: na-=sg*.5*hs; nb-=sg*.5*hs
        pts=[pt(p,f if i in(1,2) else f) for i,p in enumerate(P)]
        # inner curve keeps the thickness of the original
        if len(P)>=7:
            pts[4]=(pts[2][0],pts[2][1]+sg*abs(P[4][1]-P[2][1])); pts[5]=(pts[1][0],pts[1][1]+sg*abs(P[5][1]-P[1][1]))
            path=[('m',pts[0]),('c',pts[1],pts[2],pts[3]),('c',pts[4],pts[5],pts[0]),('h',)]
        else: path=[('m',pts[0]),('c',pts[1],pts[2],pts[3])]
        out.append(('path',path,True,True,w,0,0,s.i))
        ys=[at(xa+LL*i/6) for i in range(1,6)]
        for i in range(6):
            yy=sorted([at(max(xa,min(xb,xa+LL*(i+j)/6))) for j in(.02,.5,.98)]); ink.append((xa+LL*i/6,xa+LL*(i+1)/6,yy[0],yy[-1],'~'))
def tuplets(s,out,ink,allc,warn):
    S=s.S; hs=s.sp/2; Y=lambda k:s.bot-k*hs; K=lambda y:(s.bot-y)/hs
    br=[o for o in s.boxes if ''.join(q[0] for q in o.path)=='mll' and .04*S<(o.w or 0)<.06*S and o.bottom-o.top<.36*S]
    for c in s.tupd:
        xc=(c.x+c.x1)/2; yc=c.y-.4*c.size
        L=[o for o in br if 0<xc-o.x1<1.2*S and abs((o.top+o.bottom)/2-yc)<.6*S]; R=[o for o in br if 0<o.x0-xc<1.2*S and abs((o.top+o.bottom)/2-yc)<.6*S]
        if L and R:
            l,r=max(L,key=lambda o:o.x1),min(R,key=lambda o:o.x0); gs=[g for g in s.groups if g.stem and l.x0-.12*S<=g.stem.x and l.x0-.45*S<=g.x and g.x+.17*S<=r.x1+.12*S]
        else:
            l=r=None; q=[c_ for c_ in allc if c_[0].stem and c_[0].x-.2*S<=xc<=c_[-1].x+.6*S]; gs=min(q,key=lambda c_:abs((c_[0].x+c_[-1].x+.34*S)/2-xc)) if q else []
        if not gs: warn.append(f'pág {s.page+1} sist {s.i+1}: quiáltera sem grupo x={xc:.0f}'); out.append(('text',c,0,0,s.i)); continue
        if gs[0].heads[0].t=='¿': 
            dx=fx(s,xc)-xc; out.append(('text',c,dx,0,s.i)); [out.append(('path',o.path,o.fill,o.stroke,o.w,dx,0,s.i)) for o in(l,r) if o]; continue
        a,b=gs[0],gs[-1]; f=lambda x,p,q,x0,x1:p+(q-p)*((x-x0)/(x1-x0) if x1-x0>.01 else 0)
        Tt=lambda x:f(x,a.tt,b.tt,a.stem.x,b.stem.x); Ta=lambda x:f(x,a.nt,b.nt,a.nx,b.nx)
        sgt=1 if a.stem.up else -1; sg=1 if a.up else -1
        dx=(fx(s,xc)-xc)+((a.nx-a.stem.x-a.dx)+(b.nx-b.stem.x-b.dx))/2*(.5 if not l else 1)
        side=sgn(K(yc)-(sum(h.k for g in gs for h in g.heads)/sum(len(g.heads) for g in gs)))
        if side!=sgt:   # written on the note side: same distance to the outermost note
            e=lambda key:(max if side>0 else min)(getattr(h,key) for g in gs for h in g.heads); d=e('nk')-e('k'); mv=lambda x,y:Y(K(y)+d)
        else:
            extra=0
            if l:       # clear every stem of the group
                extra=max(0,max(sg*(g.nt-Ta(g.nx)) for g in gs)-max(sgt*(g.tt-Tt(g.stem.x)) for g in gs))
            mv=lambda x,y:Y(Ta(x+dx)+sg*(sgt*(K(y)-Tt(x))+extra))
        nyc=mv(xc,yc); out.append(('text',c,dx,nyc-yc,s.i)); ink.append((c.x+dx,c.x1+dx,nyc-.4*c.size,nyc+.4*c.size,'3'))
        for o in(l,r):
            if not o: continue
            o.used=True; P=[tuple(p) for seg in o.path for p in seg[1:]]; Q=[(x+dx,mv(x,y)) for x,y in P]
            if a.up!=a.stem.up or True:
                out.append(('path',[('m',Q[0]),('l',Q[1]),('l',Q[2])],False,True,o.w,0,0,s.i)); ink.append((min(q[0] for q in Q),max(q[0] for q in Q),min(q[1] for q in Q),max(q[1] for q in Q),'['))

# ---------------------------------------------------------------- everything that is not a note
SHARPK=[8,5,9,6,3,7,4]; FLATK=[4,7,3,6,2,5,1]
def runs_of(txt):
    R=[]
    for c in txt:
        r=R[-1] if R else None
        if r and r.font==c.font and abs(r.size-c.size)<.02 and abs(r.y-c.y)<.1 and -.25*c.size<c.x-r.x1<.7*c.size: r.chars.append(c); r.x1=max(r.x1,c.x1)
        else: R.append(O(font=c.font,size=c.size,y=c.y,x0=c.x,x1=c.x1,chars=[c],sys=c.sys))
    for r in R:
        r.t=''.join(c.t for c in r.chars)
        while r.chars and r.chars[-1].t==' ' and len(r.chars)>1: r.chars.pop()
        r.x1=max(c.x1 for c in r.chars)
    return R
import re
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as RLFont
L='/usr/share/fonts/truetype/liberation/'
for n,p in dict(N='../fonts/LivingNota.ttf',T='../fonts/LivingTexto.ttf',Serif=L+'LiberationSerif-Regular.ttf',SerifI=L+'LiberationSerif-Italic.ttf',Sans=L+'LiberationSans-Regular.ttf',Bask='../fonts/LibreBaskerville.ttf').items():
    pdfmetrics.registerFont(RLFont(n,p))
FONT={'TTkJazzTextExtended':('T',.9655),'TimesNewRomanPSMT':('Serif',1),'TimesNewRomanPS-ItalicMT':('SerifI',1),'Helvetica':('Sans',1),'Baskerville':('Bask',.86)}
def rename(r):
    m=re.search(r'(sax\s*)(tenor)',r.t,re.I)
    if not m: return
    new='Alto' if m.group(2)[0]=='T' else 'alto'
    if m.group(2).isupper() and r.font!='TTkJazzTextExtended': new='ALTO'
    a,b=m.start(2),m.end(2); font,k=FONT[r.font]; ch=r.chars; b=min(b,len(ch)); x=ch[a].x; o=[]
    for t in new:
        w=pdfmetrics.stringWidth(t,font,r.size*k); o.append(O(t=t,font=r.font,size=r.size,x=x,x1=x+w,y=r.y,w=w)); x+=w
    d=x-(ch[b-1].x1); tail=[O(**{**c,'x':c.x+d,'x1':c.x1+d}) for c in ch[b:]]
    r.chars=ch[:a]+o+tail; r.x1=max(c.x1 for c in r.chars); r.t=''.join(c.t for c in r.chars); r.renamed=True
def corrige(r,s,head):
    new=ortografia.certo(r.t); old=r.t
    if new==old: return
    a=0
    while old[a:a+1]==new[a:a+1]!='': a+=1
    z=0
    while z<min(len(old),len(new))-a and old[-1-z]==new[-1-z]: z+=1
    font,k=FONT[r.font]; ch=r.chars; b=len(old)-z; x=ch[a].x; o=[]
    for t in new[a:len(new)-z]:
        w=pdfmetrics.stringWidth(t,font,r.size*k); o.append(O(t=t,font=r.font,size=r.size,x=x,x1=x+w,y=r.y,w=w)); x+=w
    d=x-(ch[b].x if b<len(ch) else ch[-1].x1); c0=-d/2 if head else 0; x1=r.x1
    r.chars=[O(**{**c,'x':c.x+e,'x1':c.x1+e}) for L,e in((ch[:a],c0),(o,c0),(ch[b:],d+c0)) for c in L]
    r.x0+=c0; r.x1=max(c.x1 for c in r.chars); r.t=new
    if not head:                                          # the frame of a section name follows its right edge
        for q in s.boxes:
            if ''.join(p[0] for p in q.path)=='mlllh' and q.x0<=r.x0+1 and x1<=q.x1+1 and q.top-3<=r.y-.3*r.size<=q.bottom:
                m=(q.x0+q.x1)/2; q.path=[(p[0],)+tuple((X+(d if X>m else 0),Y) for X,Y in p[1:]) for p in q.path]; q.x1+=d
def moved(op,dy):
    if not dy: return op
    k=op[0]
    if k=='g': return op[:3]+(op[3]+dy,)+op[4:]
    if k=='l': return ('l',op[1],op[2]+dy,op[3],op[4]+dy)+op[5:]
    if k=='poly': return ('poly',[(x,y+dy) for x,y in op[1]],op[2])
    if k=='path': return op[:6]+(op[6]+dy,)+op[7:]
    if k=='dot': return op[:2]+(op[2]+dy,)+op[3:]
    if k=='text': return op[:3]+(op[3]+dy,)+op[4:]
def tenor_ink(s):
    B=[]
    for g in s.groups:
        for c in g.heads+[h.acc for h in g.heads if h.acc]+list(g.get('arts') or [])+(g.stem.flags if g.stem else []):
            b=G.box(c.t); z=c.s or c.size; B.append((c.x+b[0]*z,c.x+b[2]*z,c.y-b[3]*z,c.y-b[1]*z))
        if g.stem: B.append((g.stem.x-.5,g.stem.x+.5,g.stem.y0,g.stem.y1))
    for z in s.beams: B.append((z.xl,z.xr,min(z.ylt,z.yrt),max(z.ylb,z.yrb)))
    for o in s.slurs: B.append((o.x0,o.x1,o.top,o.bottom))
    for l in s.ledg: B.append((l.x0,l.x1,l.y0,l.y0))
    return B+(s.head_t or [])
def page_ops(pg,keys,info,warn):
    out=[]; S=pg.S; R=runs_of(pg.txt)
    for r in R: rename(r); s=pg.systems[r.sys]; corrige(r,s,r.y<pg.systems[0].top-3.6*S)
    for s in pg.systems: s.tupd=[]; s.itms=[]
    free=[]
    for r in R:
        s=pg.systems[r.sys]
        if len(r.chars)==1 and r.t.strip().isdigit() and .43<r.size/s.S<.47 and s.top-2.2*S<r.y<s.bot+2.5*S:
            c=r.chars[0]; c.dx=0; s.tupd.append(c)
        else: free.append(r)
    for s in pg.systems:
        for o in list(s.boxes):
            if ''.join(q[0] for q in o.path)=='mlllh':
                t=[r for r in free if o.x0-2<r.x0 and r.x1<o.x1+4 and o.top-3<r.y-.3*r.size<o.bottom+3]
                if t and t[0].sys!=pg.systems.index(s): s.boxes.remove(o); pg.systems[t[0].sys].boxes.append(o)
    for s in pg.systems:
        xmap(s,keys,warn); engrave(s,info,out,warn)
        sh=lambda x:fx(s,x)-x; w=s.staff[0].w
        for i in range(5): out.append(('l',s.x0,s.bot-i*s.sp,s.x1,s.bot-i*s.sp,w,s.i))
        out.append(('g','&',s.clef.x,s.clef.y,s.clef.size,s.i))
        for kind,x,g,old in s.newkeys:
            x=x if kind=='start' else fx(s,x)
            if g: seq=[('#' if g>0 else 'b',k) for k in (SHARPK if g>0 else FLATK)[:abs(g)]]
            elif kind=='mid': seq=[('n',k) for k in (SHARPK if old>0 else FLATK)[:abs(old)]]
            else: seq=[]
            for j,(t,k) in enumerate(seq): out.append(('g',t,x+j*KSP[t]*S,s.bot-k*s.sp/2,s.S,s.i))
        for cl in s.barx:
            d=fx(s,cl[-1])-cl[-1]
            for l in s.bars:
                if any(abs(l.x0-x)<.01 for x in cl): out.append(('l',l.x0+d,l.y0,l.x1+d,l.y1,l.w,s.i))
            for o in s.repdots:
                if min(abs(o.x0-x) for x in cl)<.6*S and not o.done: o.done=True; r=(o.x1-o.x0)/2; out.append(('dot',o.x0+r+d,(o.top+o.bottom)/2,r,s.i))
        def hx(x):      # the multi-rest starts after a key signature written over it
            v=fx(s,x)
            for kind,kx,g,old in s.newkeys:
                if kind!='start' and g:
                    e=fx(s,kx)+abs(g)*KSP['#' if g>0 else 'b']*S+.55*S
                    if fx(s,kx)<v<e: v=e
            return v
        for l in s.hbar: out.append(('l',hx(l.x0),l.y0,fx(s,l.x1),l.y1,l.w,s.i))
        for l in s.caps: out.append(('l',hx(l.x0),l.y0,hx(l.x0),l.y1,l.w,s.i))
        for m in s.meas:
            if m.hbar:
                d=[c for c in s.digits if m.xl<=c.x<=m.xr and c.size>=S*.99]
                for c in d: c.dx=sh((m.hbar[0].x0+m.hbar[0].x1)/2)
        for c in s.digits: out.append(('g',c.t,c.x+(c.dx if c.dx is not None else sh(c.x)),c.y,c.size,s.i))
        for c in s.time: out.append(('g',c.t,c.x+sh(min(z.x for z in s.time if abs(z.x-c.x)<S)),c.y,c.size,s.i))
        solid=[k for k in s.ink if k[4] not in '~=3[' ]
        for c in s.rests:
            d=sh(c.x+(.25*S if c.t=='\uf0b7' else 0)); b=G.box(c.t)
            bx=lambda d:(c.x+d+b[0]*c.size,c.x+d+b[2]*c.size,c.y-b[3]*c.size,c.y-b[1]*c.size); B=bx(d)
            if c.t!='\uf0b7':
                hit=[k for k in solid if k[2]<B[3] and k[3]>B[2]]
                L=max([k[1] for k in hit if k[0]<B[0] and k[1]>B[0]-.12*S]+[-1e9])+.12*S-B[0]
                if L>0:
                    right=[k[0] for k in solid if k[0]>B[1]-.05*S]+[fx(s,q.x)+G.box(q.t)[0]*q.size for q in s.rests if q.x>c.x+1]+[fx(s,q[0]) for q in s.barx if q[0]>c.x]
                    room=(min(right)-B[1]) if right else 0; d+=max(0,min(L,room*.55)); B=bx(d)
            out.append(('g',c.t,c.x+d,c.y,c.size,s.i)); c.dx=d; c.box=B
        for o,c in s.restdots: r=(o.x1-o.x0)/2; out.append(('dot',o.x0+r+c.dx,(o.top+o.bottom)/2,r,s.i))
        for k,c in s.others:
            if k=='mus': out.append(('g',c.t,c.x+sh(c.x),c.y,c.size,s.i))
            else: d=0 if c.y0>s.bot+4*S else sh((c.x0+c.x1)/2); out.append(('l',c.px0+d,c.y0 if c.px0==c.x0 else c.y0,c.px1+d,c.y1,c.w,s.i))
        # movable items
        I=s.itms
        for c in s.keep:
            b=G.box(c.t); d=sh(c.x); I.append(O(kind='dyn' if c.t in 'FfPpƒßÍ' else 'sym',ops=[('g',c.t,c.x+d,c.y,c.size,s.i)],tb=(c.x+b[0]*c.size,c.x+b[2]*c.size,c.y-b[3]*c.size,c.y-b[1]*c.size),d=d))
        for o in s.boxes:
            if o.used: continue
            ops=''.join(q[0] for q in o.path)
            if ops=='mlllh':
                d=sh(o.x0); I.append(O(kind='box',ops=[('path',o.path,o.fill,o.stroke,o.w,d,0,s.i)],tb=(o.x0,o.x1,o.top,o.bottom),d=d))
            else:
                P=[(q[0],)+tuple((fx(s,p[0]),p[1]) for p in q[1:]) for q in o.path]
                kind='end' if (o.w or 0)>.04*S else 'hair'
                I.append(O(kind=kind,ops=[('path',P,o.fill,o.stroke,o.w,0,0,s.i)],tb=(o.x0,o.x1,o.top,o.bottom),d=sh(o.x0)))
    for r in free:
        s=pg.systems[r.sys]; near=s.top-3.6*S<r.y<s.bot+3.4*S and r.y<pg.H-30
        dash=r.t.count('-')+r.t.count('_')>=5
        if r.renamed and not near or not near or (r.x1-r.x0>.62*(s.x1-s.x0) and not dash): out+=[('text',c,0,0,-1) for c in r.chars]; continue
        yb=(r.y-.62*r.size,r.y+.08*r.size)
        host=next((i for i in s.itms if i.kind in('box','end') and i.tb[0]-1<=r.x0+1 and r.x0<i.tb[1] and i.tb[2]-3<=(yb[0]+yb[1])/2<=i.tb[3]+(3 if i.kind=='end' else 0) and (i.kind=='box' or r.x0-i.tb[0]<2.2*S)),None)
        a=r.x1 if 'reg' in r.t.lower()[:5] else r.x0 if r.x1-r.x0>1.4*S else (r.x0+r.x1)/2; d=host.d if host else 0 if dash else fx(s,a)-a
        ops=[('text',c,d,0,s.i) for c in r.chars]
        if host: host.ops+=ops; host.tb=(min(host.tb[0],r.x0),max(host.tb[1],r.x1),min(host.tb[2],yb[0]),max(host.tb[3],yb[1]))
        else: s.itms.append(O(kind='text',ops=ops,tb=(r.x0,r.x1,*yb),d=d,t=r.t,y=r.y,dash=dash))
    for s in pg.systems:      # symbols inside boxes travel with them
        for i in [i for i in s.itms if i.kind=='sym']:
            h=next((b for b in s.itms if b.kind=='box' and b.tb[0]<=i.tb[0]+2 and i.tb[1]<=b.tb[1]+2 and b.tb[2]-2<=i.tb[2] and i.tb[3]<=b.tb[3]+2),None)
            if h: h.ops+=[('g',o[1],o[2]-i.d+h.d,o[3],o[4],o[5]) for o in i.ops]; s.itms.remove(i)
    for s in pg.systems:
        b=G.box('&'); z=s.clef.size; s.head_t=[(s.clef.x+b[0]*z,s.clef.x+b[2]*z,s.clef.y-b[3]*z,s.clef.y-b[1]*z)]; s.ink.append(s.head_t[0]+('&',))
        for c in s.key: b=G.box(c.t); s.head_t.append((c.x+b[0]*c.size,c.x+b[2]*c.size,c.y-b[3]*c.size,c.y-b[1]*c.size))
        for kind,x,g,old in s.newkeys:
            x=x if kind=='start' else fx(s,x)
            for j,k in enumerate((SHARPK if g>0 else FLATK)[:abs(g)]):
                t='#' if g>0 else 'b'; b=G.box(t); X=x+j*KSP[t]*S; Y=s.bot-k*s.sp/2; s.ink.append((X+b[0]*S,X+b[2]*S,Y-b[3]*S,Y-b[1]*S,'k'))
    settle(pg,out,warn); touches(pg,warn)
    return out
def settle(pg,out,warn):
    """push dynamics/texts away from the re-engraved notes, never closer than in the tenor part"""
    S=pg.S; sy=pg.systems
    for s in sy:
        it=tenor_ink(s)
        for i in s.itms:
            i.x0,i.x1=i.tb[0]+i.d,i.tb[1]+i.d; i.y0,i.y1=i.tb[2],i.tb[3]; mid=(i.y0+i.y1)/2; i.mv=0
            i.zone=1 if mid>s.bot else -1 if mid<s.top else 0
    for si,s in enumerate(sy):
        it=tenor_ink(s); newink=[k[:4] for k in s.ink]
        def need(i,ink,x0,x1,mv=0):
            q=[k for k in ink if k[0]<x1+.6 and k[1]>x0-.6]
            PAD=(.2 if i.kind=='text' and i.zone<0 else .07)*S
            if i.zone>0: return max([k[3] for k in q]+[-1e9])+PAD-(i.y0+mv)
            return -(min([k[2] for k in q]+[1e9])-PAD-(i.y1+mv))
        done=[]
        items=sorted([i for i in s.itms if i.zone],key=lambda i:(i.zone,(i.y0 if i.zone>0 else -i.y1)))
        def links(i): return [j for j in items if j is not i and i.t and j.t and (i.dash or j.dash) and abs(i.y-j.y)<.5*S]+[j for j in items if j is not i and j.zone==i.zone and {i.kind,j.kind}<={'dyn','hair'} and abs((i.y0+i.y1)-(j.y0+j.y1))<.7*S and min(abs(i.x0-j.x1),abs(j.x0-i.x1))<1.1*S]
        for i in items:
            tn=need(i,it,i.tb[0],i.tb[1]); nn=need(i,newink,i.x0,i.x1)
            i.mv=max(0,nn if tn<=0 or (i.kind=='box' and nn<.6*S) else nn-tn)
        for _ in range(4):
            for i in items:
                for j in links(i): i.mv=j.mv=max(i.mv,j.mv)
        # keep the stacking order between items
        for a in range(len(items)):
            for b in range(a+1,len(items)):
                i,j=items[a],items[b]
                if i.zone!=j.zone or i.x0>j.x1+.5 or j.x0>i.x1+.5 or not i.mv: continue
                g=(j.y0-i.y1) if i.zone>0 else (i.y0-j.y1)
                if g>-.15*S: j.mv=max(j.mv,i.mv-max(0,g-(.3 if 'box' in(i.kind,j.kind) else .05)*S))
        # room towards the neighbour staff
        o=sy[si+1] if si+1<len(sy) else None; u=sy[si-1] if si else None
        for i in items:
            if not i.mv: continue
            if i.zone>0 and o: lim=min([k[2] for k in [q[:4] for q in o.ink]+[(j.x0,j.x1,j.y0,j.y1) for j in o.itms if j.zone<0]+[(o.x0,o.x1,o.top,o.bot)] if k[0]<i.x1 and k[1]>i.x0]+[1e9])-1-i.y1
            elif i.zone<0 and u: lim=i.y0-1-max([k[3] for k in [q[:4] for q in u.ink]+[(j.x0,j.x1,j.y0+j.mv,j.y1+j.mv) for j in u.itms if j.zone>0]+[(u.x0,u.x1,u.top,u.bot)] if k[0]<i.x1 and k[1]>i.x0]+[-1e9])
            else: lim=99
            if i.mv>max(lim,0)+.3: warn.append(f'pág {s.page+1} sist {s.i+1}: pouco espaço p/ {i.kind} {(i.t or "")[:20]!r} (precisa {i.mv:.1f}, cabe {lim:.1f})'); i.mv=max(0,min(i.mv,lim))
        for i in s.itms: out+=[moved(op,i.zone*i.mv) for op in i.ops]; i.y0+=i.zone*i.mv; i.y1+=i.zone*i.mv
    # final check of overlaps
    for si,s in enumerate(sy):
        for o in sy:
            for i in o.itms:
                for k in s.ink:
                    ox=min(i.x1,k[1])-max(i.x0,k[0]); oy=min(i.y1,k[3])-max(i.y0,k[2])
                    if ox>.8 and oy>1.2 and i.zone:
                        # same clash already in the tenor?
                        t=any(min(i.tb[1],q[1])-max(i.tb[0],q[0])>.8 and min(i.tb[3],q[3])-max(i.tb[2],q[2])>1.2 for q in tenor_ink(s))
                        if not t: warn.append(f'pág {s.page+1} sist {o.i+1}: {i.kind} {(i.t or "")[:20]!r} encosta em {k[4]} (x={i.x0:.0f}, {oy:.1f}pt)'); break
        for c in s.rests:
            for k in s.ink:
                if min(c.box[1],k[1])-max(c.box[0],k[0])>.8 and min(c.box[3],k[3])-max(c.box[2],k[2])>1.5 and k[4] not in '~': warn.append(f'pág {s.page+1} sist {s.i+1}: pausa encosta em {k[4]} x={c.x:.0f}'); break
def touches(pg,warn):
    S=pg.S
    for s in pg.systems:
        q=[k for k in s.ink if len(k)>5]; q.sort()
        bars=[(fx(s,x)-.2,fx(s,x)+.2,s.top,s.bot,'barra',-1) for c in s.barx for x in c]
        for i,a in enumerate(q):
            for b in q[i+1:]+bars:
                if b[5]!=-1 and b[0]>a[1]: break
                if a[5]==b[5]: continue
                ox=min(a[1],b[1])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[2],b[2])
                if ox>.05*S and oy>.08*S and not(a[4]=='|' and b[4]=='|') and not (b[5]==-1 and ox<.05*S):
                    warn.append(f'pág {s.page+1} sist {s.i+1}: {a[4]} toca {b[4]} x={a[0]:.0f} ({ox:.1f}x{oy:.1f})')
def write(pages,ops,path,title,inst='Sax Alto',autor='Banda Living'):
    from reportlab.pdfgen import canvas
    cv=canvas.Canvas(path,pagesize=(pages[0].W,pages[0].H)); cv.setTitle(title); cv.setAuthor(autor); cv.setSubject(inst)
    for pg,P in zip(pages,ops):
        H=pg.H; cv.setPageSize((pg.W,H)); cv.setStrokeColorRGB(0,0,0); cv.setFillColorRGB(0,0,0); cv.setLineCap(0); lw=None
        for o in sorted(P,key=lambda o:0 if o[0]=='l' else 1):
            if o[0]=='l':
                cv.setLineWidth(o[5]); cv.line(o[1],H-o[2],o[3],H-o[4])
            elif o[0]=='poly' or o[0]=='path':
                p=cv.beginPath(); dx=dy=0
                if o[0]=='poly': seq=[('m',o[1][0])]+[('l',q) for q in o[1][1:]]+[('h',)]; fill,stroke=1,0
                else: seq=o[1]; fill,stroke=int(bool(o[2])),int(bool(o[3])); dx,dy=o[5],o[6]; cv.setLineWidth(o[4] or .25)
                f=lambda q:(q[0]+dx,H-q[1]-dy)
                for q in seq:
                    if q[0]=='m': p.moveTo(*f(q[1]))
                    elif q[0]=='l': p.lineTo(*f(q[1]))
                    elif q[0]=='c': p.curveTo(*f(q[1]),*f(q[2]),*f(q[3]))
                    elif q[0]=='h': p.close()
                cv.drawPath(p,fill=fill,stroke=stroke)
            elif o[0]=='dot': cv.circle(o[1],H-o[2],o[3],stroke=0,fill=1)
        t=cv.beginText()
        for o in P:
            if o[0]=='g':
                F,c,sx,sy,dx,dy=G.fit(o[1]); z=o[4]; t.setFont(F,z); t.setTextTransform(sx,0,0,sy,o[2]+dx*z,H-o[3]+dy*z); t.textOut(chr(c))
            elif o[0]=='text':
                c=o[1]
                if c.t==' ': continue
                if c.font=='TTkTempo':
                    F,k,sx,sy,dx,dy=G.fit_tempo(c.t); z=c.size
                    if c.t!='D': dx+=(sx-sy)*.0; 
                    t.setFont(F,z); t.setTextTransform(sx,0,0,sy,c.x+o[2]+dx*z,H-c.y-o[3]+dy*z); t.textOut(chr(k)); continue
                F,k=FONT[c.font]; t.setFont(F,c.size*k); t.setTextTransform(1,0,0,1,c.x+o[2],H-c.y-o[3]); t.textOut(c.t)
        cv.drawText(t); cv.showPage()
    cv.save()
def build(name,outdir='out'):
    warn=[]; pages=score.parse(name); root,dt,names,parts,te,al=alto.load(f'drv/xml/{name}.musicxml'); ortografia.no_xml(root)
    for p in pages:
        for s in p.systems:
            if s.unk: warn.append(f'pág {s.page+1} sist {s.i+1}: não classificado {s.unk[0][0]}')
    info,rep,n=alto.plan(parts[te],parts.get(al),alto.approved(name)); keys=pair(name,pages,parts[te],warn)
    ops=[page_ops(p,keys,info,warn) for p in pages]
    title=ortografia.certo(TITLES[name]); os.makedirs(outdir,exist_ok=True); base=f"{outdir}/{title.replace('/',' - ')} - Sax Alto"
    write(pages,ops,base+'.pdf',f'{title} - Sax Alto'); alto.apply(parts[te],info); alto.finish(root,dt,te,base+'.musicxml')
    return base,warn,rep
IDX=json.load(open('drv/index.json')) if os.path.exists('drv/index.json') else {}
class _T(dict):
    def __missing__(s,k):
        if k not in IDX: s[k]=k.replace('_',' ').title(); return s[k]
        t=IDX[k]['pdf'] if isinstance(IDX[k],dict) else IDX[k][0]
        t=re.sub(r'\.pdf$','',t if isinstance(t,str) else t.get('title',t.get('name','')),flags=re.I); s[k]=re.sub(r'\s*[-–]\s*(sax\s*tenor|sax).*$','',t,flags=re.I).strip(); return s[k]
TITLES=_T()
if __name__=='__main__':
    for n in sys.argv[1:]:
        b,w,r=build(n); print(f'{n} -> {b}.pdf | 8va {r}'); [print('    ',x) for x in dict.fromkeys(w)]
