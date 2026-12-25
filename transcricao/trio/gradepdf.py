"""Grade (MusicXML) -> PDF da grade inteira, todas as pautas alinhadas, com o mesmo desenho das partes (usa o partpdf.py).
Uso: gradepdf.py grade.musicxml "Título" saida.pdf [--subtitulo "..."] [--S 13.5: altura da pauta] [--grupos 2,5: pautas de cada colchete] [--rotulo Grade] [--banda "Banda Living"] [--titulo2 "segunda música"]
As pautas ficam na escrita de cada instrumento. Trechos em que todos descansam viram uma pausa longa só."""
import argparse,math,xml.etree.ElementTree as ET
import partpdf as P
from partpdf import O,tw,chars,TIMES,LL,DBL,TQ,WD,U
ABREV={'Flauta':'Fl.','Trompete':'Tpt.','Sax Alto':'S. Alto','Sax Tenor':'S. Ten.','Trombone':'Tbn.'}
def abrev(n):
    b,_,d=n.rpartition(' '); return f'{ABREV.get(b,b)} {d}' if d.isdigit() else ABREV.get(n,n)
def colunas(bs):
    """largura comum do compasso e a coluna de cada tempo: b.F e b.col em todas as pautas"""
    N=[b for b in bs if b.kind=='N']
    if not N:
        for b in bs: b.F=(0,4.3 if b.kind=='H' else 2.2)
        return
    T=sorted({e.on for b in N for e in b.ev}|{max(b.ev[-1].on+b.ev[-1].d for b in N)}); el=[.62*U if len(T)>2 else 0]*(len(T)-1); fx=[0]*(len(T)-1); ix={t:i for i,t in enumerate(T)}
    ini=.6+max((.28 if any(h.acc for h in b.ev[0].heads) else 0)+(P.apow(b.ev[0]) if b.ev[0].apo else 0) for b in N)
    for b in N:
        for j,e in enumerate(b.ev):
            n=b.ev[j+1] if j+1<len(b.ev) else None; w=(WD.get(round(e.d,6)) or WD.get(e.d) or 1)*U; i1=ix[n.on] if n else len(T)-1
            for i in range(ix[e.on],i1): el[i]=max(el[i],w*(T[i+1]-T[i])/e.d)
            fx[i1-1]=max(fx[i1-1],P.folga(e,n))
    col={}; a=ini; c=0
    for i,t in enumerate(T[:-1]): col[t]=(a,c); a+=fx[i]; c+=el[i]
    txt=max(sum(tw(x,.5)+.3 for _,x,below in b.texts if not below) for b in bs)
    for b in bs: b.F=(a,max(c+.12,txt-a)); b.col=col
def blocos(partes):
    """uma lista de blocos por parte, todas com a mesma divisão"""
    n=len(partes[0]); B=[[] for _ in partes]
    for i in range(n):
        ms=[p[i] for p in partes]; r=[len(m.ev)==1 and m.ev[0].rest and m.ev[0].full for m in ms]; ant=[b[-1] if b else None for b in B]
        solto=any(m.texts or m.box or m.sinal or m.dyn or m.hair or m.left or m.vs or m.key is not None or m.tm for m in ms)
        junta=i and all(r) and not solto and all(a.pausa and not a.right and not a.ve for a in ant)
        for b,m,q in zip(B,ms,r):
            if junta: a=b[-1]; a.n+=1; a.kind='H'; a.right=m.right; a.ve=m.ve; a.ms.append(m)
            else: b.append(O({**m,'kind':'R' if q else 'N','n':1,'ms':[m],'pausa':all(r)}))
    for bs in zip(*B):
        colunas(bs); kw=max([P.kwid(b.key) for b in bs if b.key is not None] or [0])
        for b in bs: b.kw=kw if b.key is not None else None
    return B
def armaduras(B,keys):
    """armadura de cada pauta em cada bloco"""
    ks=[]; k=list(keys)
    for bs in zip(*B): k=[b.key if b.key is not None else a for a,b in zip(k,bs)]; ks.append(k)
    return ks
def quebra(B,keys,S,X0s):
    """quebra de sistemas: larguras regulares, seção nova no começo do sistema, glissando inteiro"""
    A=B[0]; n=len(A); ks=armaduras(B,keys); E=[0]+[P.emenda(p,b) for p,b in zip(A,A[1:])]; D={0:(0,None)}
    for i in range(n):
        if i not in D: continue
        tot=(P.X1-X0s[i>0])/S; hend=max(P.cabeca(k,i==0,A[i].left=='repeat',A[i].tm)[1] for k in ks[i])
        for j in range(i+1,n+1):
            fim=.43 if j==n else .031+(DBL if A[j-1].right==LL else 0)+(TQ if A[j].tm else 0)+(.25+P.kwb(A[j])+.55 if A[j].key is not None else 0)
            f=(tot-hend-fim-sum(E[i+1:j])-sum(b.F[0] for b in A[i:j]))/sum(b.F[1] for b in A[i:j])
            if f<.88 and j>i+1: break
            c=1.2+(math.log(max(f,.3)/1.15)*4)**2
            if j<n:
                if any(b[j-1].kind=='N' and b[j-1].ev[-1].gl_start for b in B): continue
                c+=.4*any(b[j].kind=='N' and b[j].ev[0].sl_in for b in B)-(2.2 if A[j].box else 0)-(.25 if A[j-1].right else 0)
            elif f>1.8: c*=.4
            if j not in D or D[i][0]+c<D[j][0]: D[j]=(D[i][0]+c,i)
    q=[n]
    while q[-1]: q.append(D[q[-1]][1])
    q=q[::-1]; return list(zip(q,q[1:]))
def fazer(r,titulo,saida,S=13.5,sub=None,grupos=None,rotulo='Grade transposta',banda='',titulo2=None):
    nomes=[p.findtext('part-name') for p in r.iter('score-part')]; L=[P.ler(p) for p in r.findall('part')]; np=len(L); ana=r.find('part/measure').get('implicit')=='yes'; log=[]
    for ms,*_ in L[1:]:                             # nome da seção e andamento só na pauta de cima
        for m in ms: m.box=m.bpm=None
    grupos=grupos or [np]; assert sum(grupos)==np; dono=[g for g,q in enumerate(grupos) for _ in range(q)]
    B=blocos([l[0] for l in L]); keys=[l[2] for l in L]; ks=armaduras(B,keys)
    zn=10.5*S/13.5 if S<15 else 11.5; za=zn*.88; X0s=[17+max(tw(n,zn,TIMES) for n in nomes)+.95*S,17+max(tw(abrev(n),za,TIMES) for n in nomes)+.95*S]; Q=quebra(B,keys,S,X0s); n=len(B[0])
    def desenha(si,tops,hps):
        a,b=Q[si]; P.X0=X0s[si>0]; out=[]; sy=[]; novos=[]; cab=[P.cabeca(k,a==0,B[0][a].left=='repeat',B[0][a].tm) for k in ks[a]]; cab=(max(c[0] for c in cab),max(c[1] for c in cab))
        for i in range(np):
            s=P.Sis(S,tops[i],out,si); s.num=B[0][a].i+1-ana if a and not i else None; s.casa=False; s.hp=hps[i]; bb=B[i][a:b]; prox=B[i][b] if b<n else None
            P.sistema(s,bb,ks[a][i],L[i][1],L[i][3],a==0,b==n,prox,cab); P.ligaduras(s,bb,prox.ev[0] if prox is not None and prox.kind=='N' else None)
            if s.num: t=str(s.num); s.out+=chars(t,P.X0+.14*S,s.top-.8*S,.6*S); s.ink.append((P.X0+.14*S,P.X0+.14*S+tw(t,.6*S),s.top-1.3*S,s.top-.8*S,'num'))
            P.sinais(s,bb,b==n); novos.append(s.hp); sy.append(s)
        barras=sorted({(o[1],o[5]) for o in out if o[0]=='l' and o[1]==o[3] and abs(o[2]-sy[0].top)<.01 and abs(o[4]-sy[0].bot)<.01})
        for u,v,g,h in zip(sy,sy[1:],dono,dono[1:]):   # barras de compasso atravessam o grupo
            if g==h:
                for x,w in barras: out.append(('l',x,u.bot,x,v.top,w,si))
        out.append(('l',P.X0,sy[0].top,P.X0,sy[-1].bot,.0625*S,si)); k=0
        for q in grupos:
            if q>1:
                y0,y1=sy[k].top-.12*S,sy[k+q-1].bot+.12*S; x=P.X0-.32*S; out.append(('l',x,y0,x,y1,.17*S,si))
                for y,d in((y0,-1),(y1,1)): out.append(('path',[('m',(x-.085*S,y)),('c',(x+.1*S,y),(x+.28*S,y+d*.06*S),(x+.42*S,y+d*.22*S)),('c',(x+.24*S,y+d*.14*S),(x+.1*S,y+d*.13*S),(x-.085*S,y+d*.13*S)),('h',)],True,False,.1,0,0,si))
            k+=q
        for i,s in enumerate(sy): t,z=(nomes[i],zn) if a==0 else (abrev(nomes[i]),za); out+=chars(t,P.X0-.75*S-tw(t,z,TIMES),(s.top+s.bot)/2+.33*z,z,TIMES)
        return out,sy,novos
    # 1ª passada: distância entre as pautas de cada sistema
    hp=[[] for _ in L]; est=[]; med=[]
    for si in range(len(Q)):
        est.append(hp); _,sy,hp=desenha(si,[1000*i for i in range(np)],hp); gaps=[]
        for u,v in zip(sy,sy[1:]):
            need=max([(a[3]-u.top)-(c[2]-v.top)+.22*S for a in u.ink for c in v.ink if min(a[1],c[1])-max(a[0],c[0])>-.15*S] or [0])
            perto=max([v.top-c[2] for c in v.ink if c[4] in('.','-','>','^')]+[a[3]-u.bot for a in u.ink if a[4] in('.','-','>','^')]+[0]); need=max(need,S+2*perto+.1*S); k=len(gaps)      # articulação sempre mais perto da pauta dela
            gaps.append(max((2.25 if dono[k]==dono[k+1] else 2.5)*S,need))
        med.append((max([0]+[sy[0].top-k[2] for k in sy[0].ink]),gaps,max([S]+[k[3]-sy[-1].top for k in sy[-1].ink])))
    alt=[m[0]+sum(m[1])+m[2] for m in med]; SEP=.9*S; topo=lambda p:112 if p==0 else 34; BASE=812; m=len(Q)
    # páginas: o menor número, com sobras parecidas
    D={(0,0):(0,None)}
    for pg in range(m):
        for (i,p) in [k for k in D if k[1]==pg]:
            for j in range(i+1,m+1):
                sob=BASE-topo(pg)-sum(alt[i:j])-SEP*(j-i-1)
                if sob<0: break
                c=D[i,p][0]+((sob/100)**2 if j<m else .2*(sob/300)**2)+30
                if (j,p+1) not in D or c<D[j,p+1][0]: D[j,p+1]=(c,(i,p))
    fimk=min((k for k in D if k[0]==m),key=lambda k:D[k][0]); pg=[]
    while D[fimk][1]: pg.append((D[fimk][1][0],fimk[0])); fimk=D[fimk][1]
    pg=pg[::-1]; ops=[]
    for pi,(i,j) in enumerate(pg):
        sob=BASE-topo(pi)-sum(alt[i:j])-SEP*(j-i-1); ns=j-i; peso=(ns-1)*3+ns*(np-1); un=min(sob/peso,(.75 if np>3 else .55)*S); y=topo(pi); out=[]
        for si in range(i,j):
            y+=med[si][0]; tops=[y]
            for g in med[si][1]: tops.append(tops[-1]+g+un)
            o,sy,_=desenha(si,tops,est[si]); out+=o
            for u,v in zip(sy,sy[1:]):
                for a in u.ink:
                    for c in v.ink:
                        if min(a[1],c[1])-max(a[0],c[0])>0 and a[3]+.08*S>c[2]: log.append(('ENCOSTA',pi+1,si-i+1,a[4],c[4]))
            log.append((pi+1,si-i+1,f'c{B[0][Q[si][0]].i+1-ana}-{B[0][Q[si][1]-1].i+B[0][Q[si][1]-1].n-ana}',round(B[0][Q[si][0]].f,2))); y=tops[-1]+med[si][2]+SEP+3*un
        if pi==0:
            out+=P.cabecalho(titulo,titulo2,sub)+chars(rotulo,17.01,56.1,14.0,TIMES)
            if banda: out+=chars(banda,P.X1-tw(banda,16.0,TIMES),60,16.0,TIMES)
        else: t=str(pi+1); out+=chars(t,P.W/2-tw(t,12.1)/2,830,12.1)
        ops.append(out)
    P.write([O(W=P.W,H=P.H,S=S)]*len(ops),ops,saida,f'{titulo} - Grade','Grade',''); return log
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('titulo'); ap.add_argument('dst'); ap.add_argument('--subtitulo'); ap.add_argument('--S',type=float,default=13.5); ap.add_argument('--grupos',default=''); ap.add_argument('--rotulo',default='Grade transposta'); ap.add_argument('--banda',default=''); ap.add_argument('--titulo2',help='segunda música, embaixo da primeira')
    a=ap.parse_args()
    for l in fazer(ET.parse(a.src).getroot(),a.titulo,a.dst,a.S,a.subtitulo,[int(x) for x in a.grupos.split(',')] if a.grupos else None,a.rotulo,a.banda,a.titulo2): print('   ',*l)
