"""Grade (MusicXML) -> PDF de cada parte no formato da Banda Living, sem precisar de um PDF modelo.
Medidas (em alturas de pauta S), espaçamento e regras de gravação tirados das 41 partes prontas.
Uso: partpdf.py grade.musicxml "Título" pasta_saida [--partes 0,1,2] [--S 22]"""
import sys,os,re,math,argparse
import xml.etree.ElementTree as ET
AQUI=os.path.dirname(os.path.abspath(__file__)); SA=os.path.join(os.path.dirname(AQUI),'sax_alto')
_c=os.getcwd(); sys.path.insert(0,SA); os.chdir(SA)
from altopdf import G,write,RISE,ACCX,KSP,SHARPK,FLATK,FONT,sgn
from score import O
from reportlab.pdfbase import pdfmetrics
os.chdir(_c)
W,H=595.28,841.89; X0,X1=17.01,578.27
STEPS='CDEFGAB'; ACCT={'sharp':'#','flat':'b','natural':'n','double-sharp':'x','flat-flat':'B'}
HW={'œ':.336,'˙':.359,'w':.389}
WD={.125:.62,.25:.75,.5:1.0,.75:1.12,1.0:1.3,1.5:1.45,2.0:1.6,3.0:1.75,4.0:2.1}
U=.75; TEXTO='TTkJazzTextExtended'
def tw(t,size,font=TEXTO): f,k=FONT[font]; return pdfmetrics.stringWidth(t,f,size*k)
def chars(t,x,y,size,font=TEXTO):
    f,k=FONT[font]; o=[]
    for c in t: w=pdfmetrics.stringWidth(c,f,size*k); o.append(('text',O(t=c,font=font,size=size,x=x,y=y,x1=x+w,w=w),0,0,-1)); x+=w
    return o

# ------------------------------------------------------------------ leitura
def ler(part):
    ms=[]; div=1; clef='G'; key=0; tm=(4,4)
    for i,m in enumerate(part.findall('measure')):
        M=O(i=i,num=m.get('number'),ev=[],texts=[],left=None,right=None,newkey=None,newtime=None); t=0
        for e in m:
            if e.tag=='attributes':
                if e.findtext('divisions'): div=int(e.findtext('divisions'))
                if e.find('clef') is not None: clef=e.findtext('clef/sign')
                if e.find('key') is not None:
                    k=int(e.findtext('key/fifths'))
                    if i and k!=key: raise SystemExit('mudança de armadura ainda não suportada')
                    key=k
                if e.find('time') is not None: M.newtime=tm=(int(e.findtext('time/beats')),int(e.findtext('time/beat-type')))
                if i and e.find('time') is not None: raise SystemExit('mudança de fórmula ainda não suportada')
            elif e.tag=='direction':
                w=e.find('direction-type/words')
                if w is None: raise SystemExit(f'c{i+1}: indicação não suportada')
                M.texts.append((t/div,w.text,e.get('placement')=='below'))
            elif e.tag=='barline':
                if e.find('repeat') is not None or e.find('ending') is not None: raise SystemExit('ritornelo ainda não suportado')
                M[e.get('location','right')]=e.findtext('bar-style')
            elif e.tag=='backup': raise SystemExit(f'c{i+1}: segunda voz não suportada')
            elif e.tag=='note':
                for x in('grace','time-modification'):
                    if e.find(x) is not None: raise SystemExit(f'c{i+1}: {x} não suportado')
                if e.find('notations') is not None and any(c.tag!='tied' for c in e.find('notations')): raise SystemExit(f'c{i+1}: articulação não suportada')
                d=int(e.findtext('duration')); r=e.find('rest') is not None; h=None
                if not r:
                    p=e.find('pitch'); s=p.findtext('step'); k=(int(p.findtext('octave'))*7+STEPS.index(s))-(30 if clef=='G' else 18)
                    h=O(k=k,acc=ACCT.get(e.findtext('accidental')),ts=any(x.get('type')=='start' for x in e.findall('tie')),te=any(x.get('type')=='stop' for x in e.findall('tie')),step=s,alter=int(p.findtext('alter') or 0),oct=int(p.findtext('octave')))
                if e.find('chord') is not None: M.ev[-1].heads.append(h); continue
                M.ev.append(O(on=t/div,d=d/div,rest=r,type=e.findtext('type'),dots=len(e.findall('dot')),heads=[h] if h else [],beams={int(b.get('number')):b.text for b in e.findall('beam')},full=r and (e.find('rest').get('measure')=='yes' or len(m.findall('note'))==1)))
                t+=d
        for ev in M.ev: ev.heads.sort(key=lambda h:h.k)
        ms.append(M)
    return ms,clef,key,tm
def blocos(ms):
    """compassos de pausa seguidos viram uma pausa longa (corta em texto e em barra dupla)"""
    B=[]
    for m in ms:
        r=len(m.ev)==1 and m.ev[0].rest and m.ev[0].full
        if r and B and B[-1].kind in'HR' and not m.texts and not B[-1].right and not m.left: B[-1].n+=1; B[-1].kind='H'; B[-1].right=m.right; B[-1].ms.append(m); continue
        B.append(O(kind='R' if r else 'N',n=1,i=m.i,m=m,ms=[m],texts=m.texts,right=m.right,left=m.left,ev=m.ev))
    return B

# ------------------------------------------------------------------ larguras
def folga(e,n):
    """espaço extra antes da próxima nota: acidente dela ou bandeirola para cima desta"""
    a=.22 if any(h.acc for h in n.heads) else 0
    if e.heads and e.type in('16th','eighth') and not e.beams and e.heads[0].k+e.heads[-1].k<8: a+=.12 if n.rest else .16
    return a
def larg(b,S):
    """(fixo, elástico) em S"""
    if b.kind=='N':
        fx=.6+(.28 if any(h.acc for h in b.ev[0].heads) else 0); el=0
        for j,e in enumerate(b.ev):
            w=WD.get(e.d) or (1+.5*math.log2(max(e.d,.125)/.5)*.6)
            el+=w*U
            if j+1<len(b.ev): fx+=folga(e,b.ev[j+1])
        return fx,el+.12
    fx,el=(0,4.3) if b.kind=='H' else (0,2.2)
    for t,x,below in b.texts:
        if b.kind=='R' and not below: el=max(el,tw(x,.5*S)/S+.35)
    return fx,el
def cabeca(key,first):
    x=.188+1.088; n=abs(key); q='#' if key>0 else 'b'
    if n: x+=KSP[q]*(n-1); 
    if first: x+=(.55 if key>0 else .5 if key else -.06); return x,x+.4
    return x,x+(.2 if n else -.05)
def linhas(B,key,S,L1s,maxsys):
    """quebra de sistemas e de página: larguras perto das suas, virada de página em pausa"""
    n=len(B); F=[larg(b,S) for b in B]; tot=(X1-X0)/S
    def custo(i,j,first):
        av=tot-cabeca(key,first)[1]-.05*(j-i); fx=sum(f for f,_ in F[i:j]); el=sum(e for _,e in F[i:j]); f=(av-fx)/el
        if f<.93: return None
        c=(math.log(f/1.1)*4)**2+(2.5 if j-i==1 else 0)
        if j<n and B[j].texts: c-=.35                      # seção nova começa no sistema
        if j<n and B[j-1].right: c-=.25
        return c
    def pausa_antes(j):
        t=0
        for b in reversed(B[:j]):
            for e in reversed(b.ev if b.kind=='N' else [O(rest=True,d=4*b.n)]):
                if not e.rest: return t
                t+=e.d
        return t
    def virada(j):
        a=pausa_antes(j); return 0 if a>=8 else .4 if a>=4 else 2 if a>=2 else 5 if a>=1 else 14
    INF=1e9; best=None
    for L1 in L1s:
        D=[{} for _ in range(maxsys+1)]; D[0]={0:(0,None)}
        for l in range(maxsys):
            for i,(c0,_) in D[l].items():
                for j in range(i+1,min(n,i+9)+1):
                    c=custo(i,j,l==0)
                    if c is None: 
                        if j>i+1: break
                        continue
                    if l+1==L1 and j<n: c+=virada(j)
                    if j not in D[l+1] or c0+c<D[l+1][j][0]: D[l+1][j]=(c0+c,i)
        for l in range(1,maxsys+1):
            if n in D[l]:
                c=D[l][n][0]+(0 if l<=L1 else .25*abs((l-L1)-9))
                if best is None or c<best[0]:
                    cut=[n]; q=n
                    for a in range(l,0,-1): q=D[a][q][1]; cut.append(q)
                    best=(c,L1,cut[::-1])
    if not best: raise SystemExit('não coube')
    return best

# ------------------------------------------------------------------ gravação
class Sis:
    def __init__(s,S,top,out,i): s.S=S; s.top=top; s.bot=top+S; s.hs=S/8; s.out=out; s.i=i; s.ink=[]
    def Y(s,k): return s.bot-k*s.hs
    def g(s,t,x,y,z,note=True):
        s.out.append(('g',t,x,y,z,s.i)); b=G.box(t)
        if note: s.ink.append((x+b[0]*z,x+b[2]*z,y-b[3]*z,y-b[1]*z,t))
    def l(s,x0,y0,x1,y1,w,note=True):
        s.out.append(('l',x0,y0,x1,y1,w,s.i))
        if note: s.ink.append((min(x0,x1)-w/2,max(x0,x1)+w/2,min(y0,y1)-w/2,max(y0,y1)+w/2,'|'))
FLAG={.5:1,.75:1,.25:2,.375:2,.125:3}
def sistema(s,B,key,clef,tm,first,last):
    S=s.S; Y=s.Y; tot=(X1-X0)/S; hx,hend=cabeca(key,first)
    for i in range(5): s.l(X0,Y(2*i),X1,Y(2*i),.0156*S,False)
    s.g('&' if clef=='G' else '?',X0+.188*S,Y(2 if clef=='G' else 6),S)
    ks=[k-(0 if clef=='G' else 2) for k in (SHARPK if key>0 else FLATK)[:abs(key)]]; q='#' if key>0 else 'b'
    for j,k in enumerate(ks): s.g(q,X0+(1.276+j*KSP[q])*S,Y(k),S)
    if first:
        for v,y in((tm[0],.8),(tm[1],.2)): s.g(str(v),X0+hx*S,s.bot-y*S,S)
    F=[larg(b,S) for b in B]
    dbl=[.225 if b.right=='light-light' and j<len(B)-1 else 0 for j,b in enumerate(B)]; fim=.43 if last else .031+(.1625 if B[-1].right=='light-light' else 0)
    f=(tot-hend-fim-sum(dbl)-sum(a for a,_ in F))/sum(b for _,b in F)
    x=X0+hend*S
    for j,(b,(fx,el)) in enumerate(zip(B,F)):
        b.xl=x; w=(fx+el*f)*S; b.xr=x+w; x=b.xr+dbl[j]*S; b.f=f
        bar=lambda x,w=.0625: s.l(x,s.top,x,s.bot,w*S,False)
        if j==len(B)-1:
            if last: bar(X1-.3625*S); bar(X1-.1*S,.2)
            else:
                bar(X1-.031*S)
                if b.right=='light-light': bar(X1-(.031+.1625)*S)
        else:
            bar(b.xr)
            if b.right=='light-light': bar(b.xr+.1625*S)
        if b.kind=='H':
            a,c=b.xl+.53*S,b.xr-.48*S; y=s.bot-.5*S; s.l(a,y,c,y,.175*S)
            for q_ in(a,c): s.l(q_,y-.175*S,q_,y+.175*S,.075*S)
            d=str(b.n); g=[G.box(z) for z in d]; adv=.25; wd=adv*(len(d)-1)+g[-1][2]-g[0][0]; cx=(a+c)/2-(wd/2+g[0][0])*S
            for z,ch in enumerate(d): s.g(ch,cx+z*adv*S,s.bot-1.43*S,S)
        elif b.kind=='R': g=G.box('\uf0b7'); s.g('\uf0b7',(b.xl+b.xr)/2-(g[0]+g[2])/2*S,s.bot-.5*S,S)
        else: notas(s,b,f)
def notas(s,b,f):
    S=s.S; Y=s.Y; ev=b.ev; x=b.xl+.6*S+(.28*S if any(h.acc for h in ev[0].heads) else 0)
    for j,e in enumerate(ev):
        e.x=x; w=WD.get(e.d) or 1
        x+=w*U*f*S+(folga(e,ev[j+1])*S if j+1<len(ev) else 0)
    groups=[]; cur=None
    for e in ev:
        if e.rest:
            t={'quarter':'Œ','half':'Ó','eighth':'‰','16th':'\uf0c5','whole':'\uf0b7'}[e.type]; s.g(t,e.x,s.bot-.5*S,S)
            for d in range(e.dots): r=.05*S; s.out.append(('dot',e.x+(.38 if t=='‰' else .4 if t=='Œ' else .5)*S+r+d*.15*S,Y(5.2),r,s.i))
            continue
        z=e.beams.get(1)
        if z=='begin': cur=[e]; groups.append(cur)
        elif z in('continue','end'): cur.append(e)
        else: groups.append([e])
    for c in groups:
        ks=[h.k for e in c for h in e.heads]; up=(max(ks)+min(ks))<8; sg=1 if up else -1
        for e in c:
            e.up=up; e.head='w' if e.type=='whole' else '˙' if e.type=='half' else 'œ'; hw=HW[e.head]*S; sw=.05*S
            e.sx=e.x+(hw-sw/2 if up else sw/2); e.far=(max if up else min)(h.k for h in e.heads); e.near=(min if up else max)(h.k for h in e.heads)
        if c[0].type=='whole': pass
        elif len(c)==1:
            e=c[0]; fl=FLAG.get(e.d,0) if e.type in('eighth','16th') else 0
            L=7 if fl else (7 if (e.far in(7,9,11) if not up else e.far in(-1,1)) else 6.75); e.tip=e.far+sg*L
            if up and e.far<=-4: e.tip=4+(.5 if fl else 0)
            if not up and e.far>=12: e.tip=4-(.5 if fl else 0)
            if fl:
                t={(1,1):'j',(1,0):'J',(2,1):'r',(2,0):'R'}[fl,int(up)]; dy={'J':-.24,'j':.25,'R':-.2125,'r':.225}[t]; s.g(t,e.sx-.019*S,Y(e.tip)+dy*S,S)
        else:
            p,q=c[0],c[-1]; d=q.far-p.far; r=sgn(d)*RISE[min(abs(d),8)]; inner=[e.far for e in c]
            if len(c)>2 and (max(inner[1:-1])*sg>=max(sg*inner[0],sg*inner[-1]) if up else min(inner[1:-1])<=min(inner[0],inner[-1])) and d: r=0
            lx=q.sx-p.sx; ln=lambda x:r*(x-p.sx)/lx
            base=sg*max(max(sg*e.far+6.2,3.2 if up else -4.8)-sg*ln(e.sx) for e in c)
            T=lambda x:base+ln(x)
            for e in c: e.tip=T(e.sx)
            def beam(xa,xb,n):
                o=sg*(.1-.23*n)*8; i=o-sg*.156*8; P=[(xa,Y(T(xa)+o)),(xb,Y(T(xb)+o)),(xb,Y(T(xb)+i)),(xa,Y(T(xa)+i))]
                s.out.append(('poly',P,s.i)); s.ink.append((xa,xb,min(y for _,y in P),max(y for _,y in P),'='))
            hw=.025*S; beam(p.sx-hw,q.sx+hw,0)
            for n in(2,3):
                k=0
                while k<len(c):
                    z=c[k].beams.get(n)
                    if z=='begin':
                        m=k
                        while c[m].beams.get(n)!='end': m+=1
                        beam(c[k].sx-hw,c[m].sx+hw,n-1); k=m
                    elif z=='forward hook': beam(c[k].sx-hw,c[k].sx+.25*S,n-1)
                    elif z=='backward hook': beam(c[k].sx-.25*S,c[k].sx+hw,n-1)
                    k+=1
        for e in c:
            if e.type!='whole': s.l(e.sx,Y(e.near+sg*.45),e.sx,Y(e.tip),.05*S)
            led=set()
            for h in e.heads:
                s.g(e.head,e.x,Y(h.k),S)
                for j in list(range(-2,h.k-1,-2))+list(range(10,h.k+1,2)): led.add(j)
                if h.acc: s.g(h.acc,e.x-ACCX[h.acc]*S,Y(h.k),.95*S)
                for d in range(e.dots): r=.05*S; xx=e.x+HW[e.head]*S+(.1+.15*d)*S+(.13*S if up and len(c)==1 and e.type in('eighth','16th') else 0); s.out.append(('dot',xx+r,Y(h.k+(0 if h.k%2 else 1)),r,s.i)); s.ink.append((xx,xx+2*r,Y(h.k+1),Y(h.k),'.'))
            for j in led: s.l(e.x-.107*S,Y(j),e.x+(HW[e.head]+(.18 if e.head=='w' else .097))*S,Y(j),.0156*S)
def ligaduras(s,B,prox):
    """ligaduras de prolongamento; prox = primeiro evento do sistema seguinte"""
    S=s.S; E=[e for b in B if b.kind=='N' for e in b.ev]
    def arc(xa,xb,k,up):
        L=xb-xa; sg=1 if up else -1; y=s.Y(k+sg*1.7); h=min(max(.2*L,.134*S),.3*S)*sg; th=.045*S*sg
        a,b,c,d=(xa,y),(xa+.2*L,y-h),(xb-.2*L,y-h),(xb,y); s.out.append(('path',[('m',a),('c',b,c,d),('c',(c[0],c[1]+th),(b[0],b[1]+th),a),('h',)],True,True,.25,0,0,s.i)); s.ink.append((xa,xb,min(y,y-h*.75),max(y,y-h*.75),'~'))
    for j,e in enumerate(E):
        if e.rest: continue
        for h in e.heads:
            many=len(e.heads)>1; up=(h is e.heads[-1]) if many else not e.up
            if h.ts:
                n=E[j+1] if j+1<len(E) else None
                if n is None:
                    assert prox and any(q.k==h.k and q.te for q in prox.heads); arc(e.x+.16*S,X1-.12*S,h.k,up)
                else: assert any(q.k==h.k and q.te for q in n.heads),'ligadura solta'; arc(e.x+.16*S,n.x+.15*S,h.k,up)
            if h.te and j==0: arc(e.x-.5*S,e.x+.15*S,h.k,up)
def textos(s,B):
    """indicações .5S; sobem até ficarem livres das notas e dos números"""
    S=s.S; z=.5*S; done=[]; W_=[]
    for b in B:
        for on,t,below in b.texts:
            w=tw(t,z); x=b.xl+(.14*S if b.kind!='N' else .25*S)
            if below: x=max(b.ev[0].x,b.xr-w-.35*S) if b.kind=='N' else x
            x=min(x,X1-w-.05*S); y=(s.top-.3*S) if not below else s.bot+.75*S
            def hit(y):
                a=(x-.8,x+w+.8,y-.72*z-.1*S,y+.08*z+.1*S) if not below else (x-.8,x+w+.8,y-.72*z-.12*S,y+.1*z)
                return [k for k in s.ink+done if k[0]-(.35*S if k[4].isdigit() else 0)<a[1] and k[1]+(.35*S if k[4].isdigit() else 0)>a[0] and k[2]<a[3] and k[3]>a[2]]
            for _ in range(200):
                if not hit(y): break
                y+=(.5 if below else -.5)
            done.append((x,x+w,y-.72*z,y+.08*z,'txt')); s.out+=chars(t,x,y,z); W_.append((t,round(((s.top-y) if not below else (y-s.bot))/S,2)))
    s.ink+=done; return W_

def fazer(part,titulo,inst,saida,S=22,alto1=None):
    ms,clef,key,tm=ler(part); B=blocos(ms); c,L1,cut=linhas(B,key,S,(8,9),19)
    pags=[]; ops=[]; log=[]; n=len(cut)-1; y1=145.0 if L1==9 else 158.0; gap=3.58*S
    seqs=[(a,b) for a,b in zip(cut,cut[1:])]; pg=[seqs[:L1]]+([seqs[L1:]] if n>L1 else [])
    if len(pg)>1 and len(pg[1])>10: raise SystemExit('mais de 2 páginas')
    for pi,q in enumerate(pg):
        out=[]; top=y1 if pi==0 else 66.0; sy=[]
        for si,(a,b) in enumerate(q):
            s=Sis(S,top+si*gap,out,si); sy.append((s,B[a:b])); glob=si+(0 if pi==0 else L1)
            sistema(s,B[a:b],key,clef,tm,glob==0,b==len(B)); nx=next((e for c_ in B[b:b+1] if c_.kind=='N' for e in c_.ev),None); ligaduras(s,B[a:b],nx)
            log.append((pi+1,si+1,f'c{B[a].i+1}-{B[b-1].i+B[b-1].n}',round(B[a].f,2)))
            log[-1]+=(textos(s,B[a:b]),)
            if glob: s.out+=chars(str(B[a].i+1),X0+.14*S,s.top-.8*S,.55*S); s.ink.append((X0+.14*S,X0+.14*S+tw(str(B[a].i+1),.55*S),s.top-1.2*S,s.top-.8*S,'num'))
        for (u,_),(v,_) in zip(sy,sy[1:]):        # nada de um sistema pode encostar no outro
            for a in u.ink:
                for b_ in v.ink:
                    if min(a[1],b_[1])-max(a[0],b_[0])>0 and a[3]+.15*S>b_[2]: log.append(('ENCOSTA',pi+1,u.i+1,a[4],b_[4],round(a[3]-b_[2],1)))
        if pi==0:
            z=44.0
            while tw(titulo,z)>330: z-=.5
            out+=chars(titulo,W/2-tw(titulo,z)/2+1,73,z)+chars(inst,X0,56.1,16.0,'TimesNewRomanPSMT')
            t='Banda Living'; out+=chars(t,X1-tw(t,16.0,'TimesNewRomanPSMT'),60,16.0,'TimesNewRomanPSMT')
        else: t=str(pi+1); out+=chars(t,W/2-tw(t,12.1)/2,827,12.1)
        pags.append(O(W=W,H=H,S=S)); ops.append(out)
    write(pags,ops,saida,f'{titulo} - {inst}',inst); return log
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('titulo'); ap.add_argument('dst'); ap.add_argument('--partes',default=''); ap.add_argument('--S',type=float,default=22)
    a=ap.parse_args(); r=ET.parse(a.src).getroot(); nm={p.get('id'):p.findtext('part-name') for p in r.iter('score-part')}; os.makedirs(a.dst,exist_ok=True)
    for i,p in enumerate(r.findall('part')):
        if a.partes and str(i) not in a.partes.split(','): continue
        inst=nm[p.get('id')]; f=f'{a.dst}/{a.titulo} - {inst}.pdf'; print(f)
        for l in fazer(p,a.titulo,inst,f,a.S): print('   ',*l)
