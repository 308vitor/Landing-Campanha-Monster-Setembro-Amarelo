"""Grade (MusicXML) -> PDF de cada parte no formato da Banda Living, sem precisar de um PDF modelo.
Medidas (em alturas de pauta S), espaçamento e regras de gravação tirados das 41 partes prontas.
Uso: partpdf.py grade.musicxml "Título" pasta_saida [--subtitulo "MÚSICA - MÚSICA"] [--arquivo "Nome do arquivo"]
     [--partes 0,1,2] [--S 22] [--abre .12: quanto cada linha pode se afastar para encher a página, em alturas de pauta] [--abre_fim 0: idem, na última]
     [--banda "Banda Living": nome no alto, à direita; --banda "" tira]
Compasso inicial implicit="yes" é anacruse: fica sem número e o 1 é o primeiro compasso inteiro.
Parte com duas pautas (piano) sai com as duas mãos juntas, chave e barras inteiras; clave de percussão (bateria) usa as mãos com haste para cima e os pés para baixo."""
import sys,os,re,math,argparse
import xml.etree.ElementTree as ET
AQUI=os.path.dirname(os.path.abspath(__file__)); SA=os.path.join(os.path.dirname(AQUI),'sax_alto')
_c=os.getcwd(); sys.path.insert(0,SA); os.chdir(SA)
from glyphs import MAP
MAP.update({'tr':0xE566,'~tr':0xEAA4,'queda':0xE5D9,'pp':0xE52B})      # trinado, linha ondulada, queda longa e pianíssimo
MAP.update({'xis':0xE0A9,'xaro':0xE0B3,'(n':0xE0F5,')n':0xE0F6,'aberto':0xE614})      # cabeça em x, x no círculo (aro da caixa), parênteses da nota-fantasma e chimbal aberto
from altopdf import G,write,RISE,ACCX,KSP,SHARPK,FLATK,FONT,sgn,rule_art
from score import O
from reportlab.pdfbase import pdfmetrics
os.chdir(_c)
W,H=595.28,841.89; X0,X1=17.01,578.27
STEPS='CDEFGAB'; ACCT={'sharp':'#','flat':'b','natural':'n','double-sharp':'x','flat-flat':'B'}
HW={'œ':.336,'˙':.359,'w':.389,'xis':.293,'xaro':.316}
WD={round(1/12,6):.56,.125:.62,round(1/6,6):.7,.25:.75,round(1/3,6):.86,.375:.88,.5:1.0,2/3:1.1,.75:1.12,1.0:1.3,1.5:1.45,2.0:1.6,3.0:1.75,4.0:2.1}
CIF=1.                                             # tamanho das cifras (a tela de vídeo usa maior que o papel)
U=.75; AR=0.      # AR: respiro a mais, em espaços da pauta, onde vizinhos ficam apertados (só nas telas de vídeo)
TEXTO='TTkJazzTextExtended'; TIMES='TimesNewRomanPSMT'
def tw(t,size,font=TEXTO): f,k=FONT[font]; return pdfmetrics.stringWidth(t,f,size*k)
def chars(t,x,y,size,font=TEXTO):
    f,k=FONT[font]; o=[]
    for c in t: w=pdfmetrics.stringWidth(c,f,size*k); o.append(('text',O(t=c,font=font,size=size,x=x,y=y,x1=x+w,w=w),0,0,-1)); x+=w
    return o

# cifras: serifa em negrito, com bemol e sustenido da DejaVu (só carrega se a folha tiver cifra)
CIFRA={'Cifra':'/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf','CifraAc':'/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'}
def cifra(e):
    if 'Cifra' not in FONT:
        from reportlab.pdfbase.ttfonts import TTFont
        for n,p in CIFRA.items(): pdfmetrics.registerFont(TTFont(n,p)); FONT[n]=(n,1)
    al=lambda v:{-1:'♭',1:'♯'}.get(int(v or 0),''); t=e.findtext('root/root-step')+al(e.findtext('root/root-alter'))+(e.find('kind').get('text') or '')
    t+=''.join('(%s%s)'%(al(d.findtext('degree-alter')),d.findtext('degree-value')) for d in e.findall('degree'))
    t=t[0]+re.sub(r'#(?=\d)','♯',re.sub(r'b(?=\d)','♭',t[1:]))      # alterações escritas dentro da cifra: G7(9,♯11,13)
    return t+('/'+e.findtext('bass/bass-step')+al(e.findtext('bass/bass-alter')) if e.find('bass') is not None else '')
def cifw(t,z): return sum(tw(c,z*(.95 if c in'♭♯' else 1),'CifraAc' if c in'♭♯' else 'Cifra') for c in t)

# ------------------------------------------------------------------ leitura
ARTS={'staccato':'.','accent':'>','tenuto':'-','strong-accent':'^'}
def ler(part,pauta=None):
    """pauta: 1 ou 2 numa parte com duas pautas (piano). A segunda voz da mesma pauta (os pés, na bateria) vai para M.ev2"""
    ms=[]; div=1; clef='G'; key=0; tm=tm0=(4,4); key0=None; wedge=None; oit=0; minha=lambda e: pauta is None or int(e.findtext('staff') or 1)==pauta
    for i,m in enumerate(part.findall('measure')):
        M=O(i=i,num=m.get('number'),ev=[],ev2=[],texts=[],box=None,sinal=None,dyn=[],hair=[],cif=[],bpm=None,left=None,right=None,vs=None,ve=None,key=None,tm=None); t=0; apo=[]; vozes=[]; minhas=[n for n in m.findall('note') if minha(n)]
        def nao(q): raise SystemExit(f'c{i+1}: {q} ainda não suportado')
        for e in m:
            if e.tag=='attributes':
                if e.findtext('divisions'): div=int(e.findtext('divisions'))
                for q in e.findall('clef'):
                    if pauta is None or int(q.get('number') or 1)==pauta: clef={'percussion':'P'}.get(q.findtext('sign'),q.findtext('sign'))
                if e.find('key') is not None:
                    k=int(e.findtext('key/fifths'))
                    if i and k!=key: M.key=k
                    if not k and i: nao('armadura sem acidentes')
                    key=k; key0=k if key0 is None else key0
                if e.find('time') is not None:
                    q=(int(e.findtext('time/beats')),int(e.findtext('time/beat-type')))
                    if i and q!=tm: M.tm=q
                    tm=q; tm0=q if i==0 else tm0
            elif e.tag in('direction','harmony') and not minha(e): pass
            elif e.tag=='direction':
                for d in e.find('direction-type'):
                    if d.tag=='words': M.texts.append((t/div,d.text,e.get('placement')=='below'))
                    elif d.tag=='rehearsal': M.box=d.text
                    elif d.tag in('segno','coda'): M.sinal=d.tag
                    elif d.tag=='dynamics': M.dyn.append((t/div,d[0].tag,e.get('placement')=='above'))
                    elif d.tag=='wedge':
                        if d.get('type')=='stop': wedge.b=(i,t/div); wedge=None
                        else: wedge=O(t=d.get('type'),a=(i,t/div),ac=e.get('placement')=='above'); M.hair.append(wedge)
                    elif d.tag=='metronome': M.bpm=(d.findtext('beat-unit'),d.find('beat-unit-dot') is not None,d.findtext('per-minute'))
                    elif d.tag=='octave-shift' and d.get('type') in('down','stop') and d.get('size','8')=='8': oit=-7 if d.get('type')=='down' else 0
                    else: nao(d.tag)
            elif e.tag=='barline':
                lo=e.get('location','right'); M[lo]=e.findtext('bar-style') or M[lo]
                if e.find('repeat') is not None: M[lo]='repeat'
                v=e.find('ending')
                if v is not None: M.vs,M.ve=(v.get('number'),M.ve) if v.get('type')=='start' else (M.vs,v.get('type'))
            elif e.tag=='harmony': M.cif.append(((t+int(e.findtext('offset') or 0))/div,cifra(e)))
            elif e.tag=='backup': t-=int(e.findtext('duration'))
            elif e.tag=='note':
                g=e.find('grace') is not None
                d=0 if g else int(e.findtext('duration')); r=e.find('rest') is not None; h=None; no=e.find('notations')
                if not minha(e): t+=0 if e.find('chord') is not None else d; continue
                v=e.findtext('voice'); vozes+=[v]*(v not in vozes); lista=M.ev if v==vozes[0] else M.ev2
                if len(vozes)>2: nao('terceira voz na mesma pauta')
                if not r:
                    p=e.find('pitch'); u=e.find('unpitched'); s=p.findtext('step') if u is None else u.findtext('display-step'); k=(int(p.findtext('octave') if u is None else u.findtext('display-octave'))*7+STEPS.index(s))-(18 if clef=='F' else 30)+oit
                    h=O(k=k,al=int(p.findtext('alter') or 0) if u is None else 0,acc=ACCT.get(e.findtext('accidental')),ts=any(x.get('type')=='start' for x in e.findall('tie')),te=any(x.get('type')=='stop' for x in e.findall('tie'))); c=e.find('notehead')
                    if c is not None: h.x={'x':'xis','circle-x':'xaro'}.get(c.text); h.par=c.get('parentheses')=='yes'
                if g:
                    if e.find('chord') is not None: nao('apojatura com mais de uma nota')
                    h.liga=any(q.get('type')=='start' for q in e.findall('notations/slur')); apo.append(h); continue
                if e.find('chord') is not None:
                    lista[-1].heads.append(h); lista[-1].aberto=lista[-1].aberto or e.find('notations/technical/harmonic') is not None; continue
                E=O(on=t/div,d=d/div,rest=r,type=e.findtext('type'),dots=len(e.findall('dot')),heads=[h] if h else [],beams={int(b.get('number')):b.text for b in e.findall('beam')},arts=[],
                    full=r and (e.find('rest').get('measure')=='yes' or len(minhas)==1))
                tmod=e.find('time-modification')
                if tmod is not None: E.tup=int(tmod.findtext('actual-notes'))
                for c in (no if no is not None else []):
                    if c.tag=='slur': E['slur_'+c.get('type')]=True
                    elif c.tag=='fermata': E.fermata=True
                    elif c.tag=='tuplet': E['tup_'+c.get('type')]=True
                    elif c.tag=='articulations':
                        for a in c:
                            if a.tag in ARTS: E.arts.append(ARTS[a.tag])
                            elif a.tag in('falloff','doit','scoop'): E[a.tag]=a.get('line-length') or True
                            else: nao(a.tag)
                    elif c.tag=='ornaments':
                        for a in c:
                            if a.tag=='trill-mark': E.trill=True
                            elif a.tag=='accidental-mark' and a.text in ACCT: E.trac=ACCT[a.text]      # acidente da nota de cima do trinado
                            elif a.tag!='wavy-line': nao(a.tag)
                    elif c.tag=='technical':
                        for a in c:
                            if a.tag=='harmonic': E.aberto=True            # chimbal aberto: bolinha em cima
                            else: nao(a.tag)
                    elif c.tag in('glissando','slide'): E['gl_'+c.get('type')]=True
                    elif c.tag!='tied': nao(c.tag)
                if apo:
                    if E.slur_stop and any(h.liga for h in apo): E.slur_stop=None      # a ligadura da apojatura já sai no desenho dela
                    E.apo,apo=apo,[]
                E.oit=bool(oit)
                lista.append(E); t+=d
        for ev in M.ev+M.ev2: ev.heads.sort(key=lambda h:h.k)
        M.dur=tm[0]*4/tm[1]; ms.append(M)
    for z in('ev','ev2'):
        tr=False                                   # o trinado continua nas notas ligadas
        for e in (e for M in ms for e in M[z]): e.trc=tr and any(h.te for h in e.heads); tr=(e.trill or e.trc) and any(h.ts for h in e.heads)
        lg=False                                   # ligadura de expressão aberta antes desta nota (para a quebra de sistema)
        for e in (e for M in ms for e in M[z]): e.sl_in=lg; lg=bool(e.slur_start) or lg and not e.slur_stop
    return ms,clef,key0,tm0
vazio=lambda m: len(m.ev)==1 and m.ev[0].rest and m.ev[0].full and not m.ev2      # compasso inteiro de pausa
def blocos(ms):
    """compassos de pausa seguidos viram uma pausa longa (corta em texto, barra dupla, casa e ritornelo)"""
    B=[]; key=None
    for m in ms:
        r=vazio(m); solto=m.ev[0].fermata or m.texts or m.box or m.sinal or m.dyn or m.hair or m.left or m.vs or m.key is not None or m.tm
        if r and B and B[-1].kind in'HR' and not solto and not B[-1].right and not B[-1].ve: q=B[-1]; q.n+=1; q.kind='H'; q.right=m.right; q.ve=m.ve; q.ms.append(m); continue
        B.append(O({**m,'kind':'R' if r else 'N','n':1,'ms':[m]}))
    livres(B); return B
def livres(B):
    """b.txl: o compasso seguinte não tem texto nem caixa, então um texto comprido pode passar da barra em vez de alargar o compasso"""
    for b,q in zip(B,B[1:]): b.txl=not(q.texts or q.box or q.sinal)

# ------------------------------------------------------------------ larguras
def apow(e):
    """largura das apojaturas antes da nota"""
    return sum(.36+(.22 if h.acc else 0) for h in e.apo)+.12
def segundas(e,up):
    """notas vizinhas (intervalo de segunda) ficam em lados opostos da haste: h.lado -1 à esquerda, 1 à direita, 0 no lugar"""
    ant=None
    for h in (e.heads if up else e.heads[::-1]):
        h.lado=(1 if up else -1) if ant and abs(ant.k-h.k)==1 and not ant.lado else 0; ant=h
def colac(e):
    """coluna de cada acidente do acorde: de cima para baixo, a primeira em que não encosta em outro (precisa de uma sétima ou mais)"""
    cs=[]
    for h in reversed(e.heads):
        if not h.acc: continue
        c=next((c for c,q in enumerate(cs) if all(abs(z-h.k)>=6 for z in q)),len(cs))
        if c==len(cs): cs.append([])
        cs[c].append(h.k); h.ca=c
    return len(cs)
def esq(e):
    """largura à esquerda da nota além de uma coluna de acidentes: mais colunas, nota deslocada pela haste para baixo, parêntese"""
    if len(e.heads)<2: return .1 if e.heads and e.heads[0].par else 0
    return (.27*max(0,colac(e)-1) if len(e.heads)>2 else 0)+(.3 if any(h.lado==-1 for h in e.heads) else 0)
def folga(e,n):
    """espaço extra antes da próxima nota: acidente dela, bandeirola para cima, queda"""
    a=.22+AR*.6 if n and any(h.acc for h in n.heads) else 0
    if n: a+=esq(n)
    if any(h.lado==1 for h in e.heads): a+=.26
    if len(e.heads)==1 and e.heads[0].par: a+=.08
    if e.heads and n and e.type in('16th','eighth') and not e.beams and e.heads[0].k+e.heads[-1].k<8: a+=(.12 if n.rest else .16)+AR
    if n and n.apo: a+=apow(n)
    if n and n.scoop: a+=.3
    if e.falloff and e.dots: a+=.2
    if e.falloff and n and n.rest and e.d<.3: a+=.4
    if e.doit: a+=.3
    if e.falloff=='long': a+=.55
    if e.gl_start: a+=.45
    return a
def larg(b,S):
    """(fixo, elástico) em S"""
    if b.F: return b.F                             # na grade a largura vem pronta, igual em todas as pautas
    fim=.4 if b.right=='repeat' else 0
    if b.kind=='N':
        fx=.6+(.28 if any(h.acc for h in b.ev[0].heads) else 0)+esq(b.ev[0])+(apow(b.ev[0]) if b.ev[0].apo else 0)+fim; el=0
        for j,e in enumerate(b.ev):
            el+=(WD.get(round(e.d,6)) or WD.get(e.d) or 1)*U; fx+=folga(e,b.ev[j+1] if j+1<len(b.ev) else None)
        mt=0 if b.txl else sum(tw(x,.5*S)/S+.3 for _,x,below in b.texts if not below); el=max(el,mt-fx)
        if b.cif: el=max(el,sum(cifw(x,.55*S)/S+.3 for _,x in b.cif)-fx)
        return fx,el+.12
    el=4.3 if b.kind=='H' else 2.2
    for t,x,below in b.texts:
        if b.kind=='R' and not below: el=max(el,tw(x,.5*S)/S+.35)
    if b.vs and b.kind=='R': el=max(el,2.4)
    return fim,el
def colunas(bs,S=None,esc=None):
    """várias pautas (ou vozes) juntas: largura comum do compasso e a coluna de cada tempo, b.F e b.col em todas; esc = tamanho de cada pauta em relação à maior"""
    esc=esc or [1]*len(bs); N=[b for b in bs if b.kind=='N']
    if not N:
        for b in bs: b.F=(0,4.3 if b.kind=='H' else 2.2)
        return
    V=[(v,r) for b,r in zip(bs,esc) if b.kind=='N' for v in(b.ev,b.ev2) if v]
    T=sorted({e.on for v,_ in V for e in v}|{max(v[-1].on+v[-1].d for v,_ in V)}); el=[.62*U*min(esc+[1]) if len(T)>2 else 0]*(len(T)-1); fx=[0]*(len(T)-1); ix={t:i for i,t in enumerate(T)}
    ini=.6+max(r*((.28 if any(h.acc for h in v[0].heads) else 0)+esq(v[0])+(apow(v[0]) if v[0].apo else 0)) for v,r in V)
    for v,r in V:
        for j,e in enumerate(v):
            n=v[j+1] if j+1<len(v) else None; w=(WD.get(round(e.d,6)) or WD.get(e.d) or 1)*U*r; i1=ix[n.on] if n else len(T)-1
            for i in range(ix[e.on],i1): el[i]=max(el[i],w*(T[i+1]-T[i])/e.d)
            fx[i1-1]=max(fx[i1-1],r*folga(e,n))
    col={}; a=ini; c=0
    for i,t in enumerate(T[:-1]): col[t]=(a,c); a+=fx[i]; c+=el[i]
    txt=max(0 if b.txl else r*sum(tw(x,.5)+.3 for _,x,below in b.texts if not below) for b,r in zip(bs,esc)); fim=.4 if S and bs[0].right=='repeat' else 0
    for b,r in zip(bs,esc):
        if S and b.cif: txt=max(txt,r*CIF*sum(cifw(x,.55*S)/S+.24 for _,x in b.cif)-.5)
    for b in bs: b.F=(a+fim,max(c+.12,txt-a)); b.col=col
def juntos(partes,S=None,esc=None,abre=()):
    """uma lista de blocos por pauta, todas com a mesma divisão; compasso em que todas descansam entra na pausa longa, menos os de abre (os que começam linha nas quebras à mão)"""
    n=len(partes[0]); B=[[] for _ in partes]
    for i in range(n):
        ms=[p[i] for p in partes]; r=[vazio(m) for m in ms]; ant=[b[-1] if b else None for b in B]
        solto=any(m.ev and m.ev[0].fermata or m.texts or m.box or m.sinal or m.dyn or m.hair or m.left or m.vs or m.key is not None or m.tm for m in ms)
        junta=i and all(r) and not solto and i+1 not in abre and all(a.pausa and not a.right and not a.ve for a in ant)
        for b,m,q in zip(B,ms,r):
            if junta: a=b[-1]; a.n+=1; a.kind='H'; a.right=m.right; a.ve=m.ve; a.ms.append(m)
            else: b.append(O({**m,'kind':'R' if q else 'N','n':1,'ms':[m],'pausa':all(r)}))
    for b in B: livres(b)
    for bs in zip(*B):
        colunas(bs,S,esc); kw=[kwid(b.key) for b in bs if b.key is not None]
        for b in bs: b.kw=max(kw) if kw else None      # a pauta que não muda (bateria) também guarda o espaço, senão as barras dela saem do lugar
    return B
def lados(ms,clef):
    """sentido das hastes decidido antes de medir as larguras: e.lado True/False quando há duas vozes (ou bateria), e as segundas de cada acorde"""
    for m in ms:
        duas=bool(m.ev2) or clef=='P'
        for v,up in((m.ev,True),(m.ev2,False)):
            for g in grupos_(v):
                q=up if duas else sentido(g)
                for e in g: e.lado=q if duas else None; segundas(e,q)
def grupos_(ev):
    """notas agrupadas por barra (colcheias ligadas)"""
    G_=[]; cur=None
    for e in ev:
        if e.rest: continue
        z=e.beams.get(1)
        if z=='begin': cur=[e]; G_.append(cur)
        elif z in('continue','end'): cur.append(e)
        else: G_.append([e])
    return G_
def sentido(c): ks=[h.k for e in c for h in e.heads]; return (max(ks)+min(ks))<8
def kwid(k): return KSP['#' if k>0 else 'b']*(abs(k)-1)
def cabeca(key,first,rs=False,tq=None):
    assert not(rs and tq and not first),'ritornelo junto com mudança de fórmula no começo do sistema'
    x=.188+1.088+(kwid(key) if key else 0)
    if rs and not first: return x,x+.65+.231+.23
    if first or tq: x+=(.55 if key>0 else .5 if key else -.06); return x,x+.4
    return x,x+(.2 if key else -.05)
def troca(b): return b.key is not None or b.kw is not None      # compasso em que esta pauta, ou outra da grade, muda de armadura
def kwb(b): return b.kw if b.kw is not None else kwid(b.key)      # grade: a armadura nova ocupa a mesma largura em todas as pautas
DINS={'sf','ß','F','P','f','p','ƒ','Í','pp'}        # letras de dinâmica
DBL=.1625; LL='light-light'; TQ=.6                 # espaço da nova fórmula de compasso
def emenda(p,b):
    """espaço entre a barra de p e o começo da música em b, no meio do sistema"""
    g=.231+.23 if b.left=='repeat' else .1 if p.right=='repeat' else DBL if p.right==LL else 0
    if troca(b): g+=.25+kwb(b)+.2
    return g+(TQ if b.tm else 0)
def linhas(B,key0,S,L1s,nmax,outras=()):
    """quebra de sistemas e de páginas: larguras perto das suas, virada de página em pausa (outras = blocos das outras pautas da mesma parte)"""
    n=len(B); F=[larg(b,S) for b in B]; tot=(X1-X0)/S; ks=[]; k=key0
    for b in B: k=b.key if b.key is not None else k; ks.append(k)
    vol=[0]*(n+1); ab=False                       # casas que atravessam a quebra
    for j,b in enumerate(B):
        if ab and not b.vs: vol[j]=1
        ab=(ab or bool(b.vs)) and not b.ve
    dentro=[0]*(n+1); ini=None; seg=next((j for j,b in enumerate(B) if b.sinal=='segno'),None)
    for j,b in enumerate(B):
        if b.left=='repeat': ini=j
        if b.right=='repeat':
            for q in range((ini if ini is not None else 0)+1,j+1): dentro[q]+=4
            ini=None
        if seg is not None and any(re.match(r'D\.\s?S',t) for _,t,_ in b.texts):
            for q in range(seg+1,j+1): dentro[q]+=3
    E=[0]+[emenda(p,b) for p,b in zip(B,B[1:])]
    def custo(i,j,first):
        fim=.43 if j==n else .031+(DBL if B[j-1].right==LL else 0)+(.1 if B[j-1].right=='repeat' else 0)
        if j<n and B[j].key is not None: fim+=.25+kwid(B[j].key)+.55
        if j<n and B[j].tm: fim+=TQ
        av=tot-cabeca(ks[i],first,B[i].left=='repeat',B[i].tm)[1]-fim-sum(E[i+1:j]); f=(av-sum(a for a,_ in F[i:j]))/sum(b for _,b in F[i:j])
        if f<.92: return None
        c=(math.log(f/1.1)*4)**2+(2.5 if j-i==1 else 0)
        if j<n:
            b=B[j]
            if any(b_[j-1].kind=='N' and b_[j-1].ev[-1].gl_start for b_ in(B,*outras)): c+=40     # glissando não atravessa a quebra
            if b.kind=='N' and b.ev[0].sl_in: c+=.6  # ligadura cortada: só se compensar
            if b.texts: c-=.35                      # seção nova começa no sistema
            if B[j-1].right: c-=.25
            if b.box or b.sinal=='coda': c-=2.5
            if b.left=='repeat' or b.sinal: c-=.4
            c+=vol[j]*1.2
        return c
    def silencio(B,j,v='ev'):
        a=0
        for b in reversed(B[:j]):
            for e in reversed(b[v] or [O(rest=True,d=b.dur)] if b.kind=='N' else [O(rest=True,d=sum(m.dur for m in b.ms))]):
                if not e.rest:
                    if not outras: break
                    a+=e.d                       # duas pautas: acorde parado também serve (o pedal segura e uma mão vira a página)
                    if e.heads and all(h.te for h in e.heads): continue
                    break
                a+=e.d
            else: continue
            break
        return a
    def virada(j):
        a=min([silencio(b,j,v) for b in(B,*outras) for v in('ev','ev2')])
        return dentro[j]+(0 if a>=8 else .4 if a>=4 else 2 if a>=2 else 5 if a>=1 else 14)
    best=None
    for L1 in L1s:
        D={(0,0,0):(0,None)}                      # (compasso, página, linha na página)
        for i in range(n):
            for st in sorted(q for q in D if q[0]==i):
                _,pg,ln=st; c0=D[st][0]; cap=L1 if pg==0 else nmax; mn=L1 if pg==0 else nmax-2
                for j in range(i+1,min(n,i+9)+1):
                    c=custo(i,j,i==0)
                    if c is None:
                        if j>i+1: break
                        continue
                    q=[((j,pg,ln+1),0)] if ln+1<cap or j==n else []
                    if j<n and ln+1>=mn: q.append(((j,pg+1,0),virada(j)+.3*(cap-ln-1)))
                    for s2,x in q:
                        if s2 not in D or c0+c+x<D[s2][0]: D[s2]=(c0+c+x,st)
        for st,(c,_) in D.items():
            if st[0]!=n: continue
            c+=.6*st[1]+(.25*abs(st[2]-9) if st[1]==1 else 0)
            if best is None or c<best[0]:
                q=st; P=[]
                while q: P.append(q); q=D[q][1]
                P=P[::-1]; seq=[]
                for a,b in zip(P,P[1:]):
                    if a[1]>=len(seq): seq.append([])
                    seq[a[1]].append((a[0],b[0]))
                best=(c,seq)
    if not best: raise SystemExit('não coube')
    return best,ks

def a_mao(txt,B,key0):
    """quebras escolhidas à mão: o compasso que abre cada sistema, com / entre as páginas ("1,4,8/52,56")"""
    ks=[]; k=key0; onde={b.i+1:j for j,b in enumerate(B)}
    for b in B: k=b.key if b.key is not None else k; ks.append(k)
    pgs=[[int(x) for x in p.split(',')] for p in txt.split('/')]; todos=[x for p in pgs for x in p]; ruim=[x for x in todos if x not in onde]
    if ruim or todos!=sorted(set(todos)) or todos[0]!=min(onde): raise SystemExit(f'--linhas: compasso que não abre bloco ou fora de ordem {ruim or todos}')
    fim=dict(zip(todos,[onde[x] for x in todos[1:]]+[len(B)])); return (0,[[(onde[x],fim[x]) for x in p] for p in pgs]),ks

# ------------------------------------------------------------------ gravação
class Sis:
    def __init__(s,S,top,out,i,Z=None): s.S=S; s.Z=Z or S; s.top=top; s.bot=top+S; s.hs=S/8; s.out=out; s.i=i; s.ink=[]; s.oit_prox=False
    def Y(s,k): return s.bot-k*s.hs
    def g(s,t,x,y,z,note=True):
        s.out.append(('g',t,x,y,z,s.i)); b=G.box(t)
        if note: s.ink.append((x+b[0]*z,x+b[2]*z,y-b[3]*z,y-b[1]*z,t))
    def l(s,x0,y0,x1,y1,w,note=True):
        s.out.append(('l',x0,y0,x1,y1,w,s.i))
        if note: s.ink.append((min(x0,x1)-w/2,max(x0,x1)+w/2,min(y0,y1)-w/2,max(y0,y1)+w/2,'|'))
    def path(s,P,w,name,fill=False):
        s.out.append(('path',P,fill,True,w,0,0,s.i)); q=[p for c in P for p in c[1:]]; s.ink.append((min(p[0] for p in q),max(p[0] for p in q),min(p[1] for p in q),max(p[1] for p in q),name))
FLAG={.5:1,.75:1,.25:2,.375:2,.125:3}
def armadura(s,key,x,clef):
    ks=[k-(2 if clef=='F' else 0) for k in (SHARPK if key>0 else FLATK)[:abs(key)]]; q='#' if key>0 else 'b'
    for j,k in enumerate(ks): s.g(q,x+j*KSP[q]*s.S,s.Y(k),s.S)
def sistema(s,B,key,clef,tm,first,last,prox=None,cab=None):
    S=s.S; Z=s.Z; Y=s.Y; tot=(X1-X0)/Z; rs0=B[0].left=='repeat'; hx,hend=cab or cabeca(key,first,rs0,B[0].tm)      # Z: na grade com pautas de dois tamanhos, os compassos têm a mesma largura em todas
    for i in range(5): s.l(X0,Y(2*i),X1,Y(2*i),.0156*S,False)
    if clef=='P':                                 # clave de percussão: duas barras grossas entre a 2ª e a 4ª linhas
        for q in(.42,.62): s.l(X0+q*S,Y(6),X0+q*S,Y(2),.105*S)
    else: s.g('&' if clef=='G' else '?',X0+.188*S,Y(2 if clef=='G' else 6),S)
    if key: armadura(s,key,X0+1.276*S,clef)
    def formula(q,x):
        for v,y in((q[0],.8),(q[1],.2)): s.g(str(v),x,s.bot-y*S,S)
    if first or B[0].tm: formula(tm if first else B[0].tm,X0+hx*S)
    bar=lambda x,w=.0625: s.l(x,s.top,x,s.bot,w*S,False)
    def pontos(x):
        for k in(5,3): r=.0625*S; s.out.append(('dot',x+r,Y(k),r,s.i))
    def abre(x): bar(x,.2); bar(x+.231*S); pontos(x+.35*S)
    F=[larg(b,S) for b in B]; E=[0]+[emenda(p,b) for p,b in zip(B,B[1:])]
    nk=prox.key if prox is not None else None; mk=prox is not None and troca(prox); ult=B[-1].right
    fim=.43 if last else .031+(DBL if ult==LL else 0)+(.1 if ult=='repeat' else 0)
    if mk: fim+=.25+kwb(prox)+.55
    nt=prox.tm if prox is not None else None
    if nt: fim+=TQ
    f=(tot-hend-fim-sum(E)-sum(a for a,_ in F))/sum(b for _,b in F)
    if rs0: abre(X0+(hx+.65)*S)
    x=X0+hend*Z
    for j,(b,(fx,el)) in enumerate(zip(B,F)):
        if j:
            p=B[j-1]; xb=p.xr
            if b.left=='repeat': abre(xb)
            elif p.right=='repeat': pass
            else:
                bar(xb)
                if p.right==LL: bar(xb+DBL*S)
            x=xb+E[j]*Z; b.xb=xb
            if b.key is not None: armadura(s,b.key,x-(kwb(b)+.2+(TQ if b.tm else 0))*S,clef)
            if b.tm: formula(b.tm,x-.4*S)
        else: b.xb=X0+(hx+.25)*Z if not first else x-.1*Z
        b.xl=x; b.xr=x+(fx+el*f)*Z; b.f=f
        if b.right=='repeat': bar(b.xr-.0*S,.2); bar(b.xr-.231*S); pontos(b.xr-.475*S)
        xr=b.xr-(.45*S if b.right=='repeat' else 0)
        if j==len(B)-1:
            if last: bar(X1-.3625*Z,.0625*Z/S); bar(X1-.1*Z,.2*Z/S); b.xr=X1-.1*Z
            elif b.right!='repeat':
                bar(b.xr)
                if b.right==LL: bar(b.xr+DBL*S)
            if nk is not None: armadura(s,nk,b.xr+((DBL if ult==LL else 0)+.25)*S,clef)
            if nt: formula(nt,b.xr+((DBL if ult==LL else 0)+(.25+kwb(prox)+.55 if mk else 0)+.2)*S)
        if b.kind=='H':
            a,c=b.xl+.53*S,xr-.48*S; y=s.bot-.5*S; s.l(a,y,c,y,.175*S)
            for q_ in(a,c): s.l(q_,y-.175*S,q_,y+.175*S,.075*S)
            d=str(b.n); g=[G.box(z) for z in d]; adv=.25; wd=adv*(len(d)-1)+g[-1][2]-g[0][0]; cx=(a+c)/2-(wd/2+g[0][0])*S
            for z,ch in enumerate(d): s.g(ch,cx+z*adv*S,s.bot-1.43*S,S)
        elif b.kind=='R': g=G.box('\uf0b7'); s.g('\uf0b7',(b.xl+xr)/2-(g[0]+g[2])/2*S,s.bot-.5*S,S); b.ev and b.ev[0].fermata and s.g('U',(b.xl+xr)/2-(G.box('U')[0]+G.box('U')[2])/2*S,s.Y(9.5),S)
        else: notas(s,b,f)
def notas(s,b,f):
    S=s.S; Y=s.Y; ev=b.ev; x=b.xl+.6*S+(.28*S if any(h.acc for h in ev[0].heads) else 0)+esq(ev[0])*S+(apow(ev[0])*S if ev[0].apo else 0)
    for j,e in enumerate(ev):
        e.x=x; w=WD.get(round(e.d,6)) or WD.get(e.d) or 1
        x+=w*U*f*S+(folga(e,ev[j+1])*S if j+1<len(ev) else 0)
    if b.col:                                      # grade: a mesma coluna para o mesmo tempo em todas as pautas
        for e in ev+b.ev2: e.x=b.xl+(b.col[e.on][0]+b.col[e.on][1]*f)*s.Z+.168*(s.Z-S)      # pauta menor: cabeça no meio da coluna
    voz(s,ev,b.ev2,3)
    if b.ev2: voz(s,b.ev2,ev,-4)
def voz(s,ev,outra,desl):
    """uma voz da pauta; com outra voz junto, a pausa sobe ou desce (desl), e a pausa igual nas duas sai uma vez só, no meio"""
    S=s.S; Y=s.Y; junto={(e.on,e.d) for e in outra if e.rest}
    for e in ev:
        if e.rest:
            igual=(e.on,e.d) in junto; dk=0 if not outra or igual else desl
            if igual and desl<0: continue
            t={'quarter':'Œ','half':'Ó','eighth':'‰','16th':'\uf0c5','whole':'\uf0b7'}[e.type]
            if dk:
                g=G.box(t); passo=1; sb=1 if dk>0 else -1; ks=[h.k for o in outra if not o.rest and o.x-.3*S<e.x+g[2]*S and o.x+.5*S>e.x+g[0]*S for h in o.heads]
                if e.type in('half','whole'): dk+=sb; passo=2                     # a de mínima e a de semibreve ficam sempre em cima de uma linha
                while ks and (s.bot-.5*S-dk*s.hs-g[1]*S>Y(max(ks))-1.5*s.hs if sb>0 else s.bot-.5*S-dk*s.hs-g[3]*S<Y(min(ks))+1.5*s.hs): dk+=passo*sb
                if e.type in('half','whole') and abs(dk)>4: s.l(e.x-.12*S,s.bot-.5*S-dk*s.hs,e.x+(g[2]+.12)*S,s.bot-.5*S-dk*s.hs,.0156*S)
            s.g(t,e.x,s.bot-.5*S-dk*s.hs,S)
            if e.fermata: s.g('U',e.x-.05*S,Y(9.5),S)
            for d in range(e.dots): r=.05*S; s.out.append(('dot',e.x+(.38 if t=='‰' else .4 if t=='Œ' else .5)*S+r+d*.15*S,Y(5.2+dk),r,s.i))
    for c in grupos_(ev):
        forca=c[0].lado is not None; up=c[0].lado if forca else sentido(c); sg=1 if up else -1
        fora=lambda e: forca and (e.far>=6 if up else e.far<=2)      # haste que já sai da pauta: um pouco mais curta
        for e in c:
            e.up=up; e.head='w' if e.type=='whole' else '˙' if e.type=='half' else ('xaro' if all(h.x=='xaro' for h in e.heads) else 'xis') if all(h.x for h in e.heads) else 'œ'; hw=HW[e.head]*S; sw=.05*S
            e.sx=e.x+(hw-sw/2 if up else sw/2); e.far=(max if up else min)(h.k for h in e.heads); e.near=(min if up else max)(h.k for h in e.heads)
        if c[0].type=='whole': pass
        elif len(c)==1:
            e=c[0]; fl=(FLAG.get(e.d) or {'eighth':1,'16th':2}[e.type]) if e.type in('eighth','16th') else 0
            L=7 if fl else (7 if (e.far in(7,9,11) if not up else e.far in(-1,1)) else 6.75); L=min(L,6.4 if fl else 5.8) if fora(e) else L; e.tip=e.far+sg*L
            if up and e.far<=-4: e.tip=4+(.5 if fl else 0)
            if not up and e.far>=12: e.tip=4-(.5 if fl else 0)
            if fl:
                t={(1,1):'j',(1,0):'J',(2,1):'r',(2,0):'R'}[fl,int(up)]; dy={'J':-.24,'j':.25,'R':-.2125,'r':.225}[t]; s.g(t,e.sx-.019*S,Y(e.tip)+dy*S,S)
        else:
            p,q=c[0],c[-1]; d=q.far-p.far; r=sgn(d)*RISE[min(abs(d),8)]; inner=[e.far for e in c]
            if len(c)>2 and (max(inner[1:-1])*sg>=max(sg*inner[0],sg*inner[-1]) if up else min(inner[1:-1])<=min(inner[0],inner[-1])) and d: r=0
            if forca: r=0
            lx=q.sx-p.sx; ln=lambda x:r*(x-p.sx)/lx
            base=sg*max(max(sg*e.far+(5.3 if fora(e) else 6.2)+(1.6 if any(z.beams.get(3) for z in c) else 0),3.2 if up else -4.8)-sg*ln(e.sx) for e in c)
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
            if e.apo: apojatura(s,e)
            segundas(e,up); colac(e); w0=HW[e.head]; dir_=any(h.lado==1 for h in e.heads); esq_=.3*any(h.lado==-1 for h in e.heads)
            if e.type!='whole': s.l(e.sx,Y(e.near+sg*(1.3 if next(h for h in e.heads if h.k==e.near).x=='xis' else .45)),e.sx,Y(e.tip),.05*S)
            led=set(); led2=set(); usado=set()
            for h in sorted(e.heads,key=lambda h:h.k%2==0):       # ponto de aumento sempre em espaço, um para cada nota
                h.pt=next((q for q in((h.k,) if h.k%2 else (h.k+1,h.k-1)) if q not in usado),None); usado.add(h.pt)
            for h in e.heads:
                h.xh=e.x+h.lado*(w0-.05)*S+((w0-HW[h.x])*S if h.x and up and e.head!=h.x else 0)
                s.g(h.x or e.head,h.xh,Y(h.k),S)
                if h.par: s.g('(n',h.xh-.13*S,Y(h.k),.8*S); s.g(')n',h.xh+(HW[h.x] if h.x else w0)*S+.05*S,Y(h.k),.8*S)
                for j in list(range(-2,h.k-1,-2))+list(range(10,h.k+1,2)): (led2 if h.lado else led).add(j)
                if h.acc: s.g(h.acc,e.x-(ACCX[h.acc]+.27*h.ca+esq_+(.12 if h.par else 0))*S,Y(h.k),.95*S)      # acidentes a uma sexta ou menos: o de baixo vai para a esquerda
                for d in range(e.dots if h.pt is not None else 0): r=.05*S; xx=e.x+HW[e.head]*S+(.1+.15*d)*S+(.13*S if up and len(c)==1 and e.type in('eighth','16th') else 0)+(.28*S if dir_ else 0)+(.16*S if h.par else 0); s.out.append(('dot',xx+r,Y(h.pt),r,s.i)); s.ink.append((xx,xx+2*r,Y(h.k+1),Y(h.k),'.'))
            for q,dx in((led,0),(led2,(w0-.05)*S*(1 if dir_ else -1))):
                for j in q: s.l(e.x+dx-.107*S,Y(j),e.x+dx+(HW[e.head]+(.18 if e.head=='w' else .097))*S,Y(j),.0156*S)
            hi,lo=e.heads[-1].k,e.heads[0].k; e.a_top=hi
            ref=hi if not up else lo
            if forca:                                     # duas vozes: sinais sempre do lado da haste, para não cair na outra voz
                k=e.far+sg*.9 if e.type=='whole' else e.tip+sg*(.9 if len(c)>1 else .5)      # semibreve não tem haste
                for a in (['o'] if e.aberto else [])+sorted(e.arts,key='.->^'.index):
                    hh={'o':2.0,'.':1.1,'-':.9,'>':2.0,'^':2.7}[a]; y=k+sg*.5 if up else k-.5-hh; k+=sg*(.5+hh)
                    s.g({'o':'aberto'}.get(a,a),e.x+{'o':w0/2-.1,'.':.08}.get(a,w0/2-.2)*S,Y(y+(.52 if a in'.-' else 0)),S)
                e.a_top=max(hi,k)
            else: assert not e.aberto,'chimbal aberto só na bateria'
            for a in [] if forca else sorted(e.arts,key='.->^'.index):
                if a=='^': k=max(8.8,e.a_top+1.8 if not up or e.type=='whole' else e.tip+.8); s.g(a,e.x-.02*S,Y(k),S); e.a_top=k+2.7; continue      # sempre em cima
                k=rule_art(a,not up,ref); s.g(a,e.x+(.08 if a=='.' else -.03)*S,Y(k),S); ref=k-.7 if not up else k+.64
                if not up: e.a_top=k+.5
            if e.fermata: s.g('U',e.x-.05*S,min(Y(max(9.5,hi+5.8)),Y(e.tip)-.12*S+G.box('U')[1]*S if e.up and e.type!='whole' else 1e9),S)
            if e.falloff: s.g('queda' if e.falloff=='long' else 'é',e.x+(.388+(.2 if e.dots else 0))*S,Y(hi)+.088*S,S)
            if e.scoop:                                   # curva curta que chega na nota por baixo
                xa,xb=e.x-(.5+(ACCX[e.heads[-1].acc]+.02 if e.heads[-1].acc else 0))*S,e.x-(.06+(ACCX[e.heads[-1].acc]+.02 if e.heads[-1].acc else 0))*S; ya,yb=Y(hi)+.4*S,Y(hi)+.03*S
                s.out.append(('path',[('m',(xa,ya)),('c',(xa+.02*S,ya-.2*S),(xb-.22*S,yb),(xb,yb))],False,True,.06*S,0,0,s.i)); s.ink.append((xa,xb,yb,ya,'scoop'))
            if e.doit: s.g('⁄',e.x+.53*S,Y(hi)-.062*S,S)
    # quiálteras: número e colchetes do lado da haste
    q=[]
    for e in ev:
        if e.tup_start: q=[e]
        elif q: q.append(e)
        if e.tup_stop:
            n=[z for z in q if not z.rest]; up=n[0].up; hs=[max(z.tip,z.a_top-.6) if z.lado else z.tip for z in n]; z=.45*S; xa,xb=q[0].x,q[-1].x+.34*S; xc=(xa+xb)/2-tw(str(e.tup),z)/2
            y=Y(max(hs))-.2*S if up else Y(min(hs))+.51*S; s.out+=chars(str(e.tup),xc,y,z); s.ink.append((xc,xc+tw(str(e.tup),z),y-.75*z,y,'3'))
            if not n[0].beams or len(n)<len(q):
                yl,yh=(y-.14*S,y-.33*S) if not up else (y-.33*S,y-.14*S)
                for a,b_ in((xa,xc-.06*S),(xb,xc+tw(str(e.tup),z)+.08*S)): s.path([('m',(a,yh)),('l',(a,yl)),('l',(b_,yl))],.047*S,'[')
            q=[]
def apojatura(s,e):
    """notas pequenas com haste para cima, corte e ligadura até a nota principal"""
    S=s.S; Y=s.Y; z=.62*S; x=e.x-(ACCX['#']+.02 if any(h.acc for h in e.heads) else 0)*S-esq(e)*S-apow(e)*S
    for h in e.apo:
        if h.acc: x+=.22*S; s.g(h.acc,x-.2*S,Y(h.k),.6*S)
        s.g('œ',x,Y(h.k),z); h.xh=x; h.zh=z; sx=x+HW['œ']*z-.02*S; tip=max(h.k+4.6,3.4)
        s.l(sx,Y(h.k+.3),sx,Y(tip),.035*S); s.g('j',sx-.012*S,Y(tip)+.25*z,z); s.l(x+.03*S,Y(tip-2.9),x+.42*S,Y(tip-.9),.03*S)
        for j in list(range(-2,h.k-1,-2))+list(range(10,h.k+1,2)): s.l(x-.07*S,Y(j),x+(HW['œ']*.62+.07)*S,Y(j),.0156*S)
        x0=x; k0=h.k; x+=.36*S
    k=e.heads[0].k; a=(x0+.1*S,Y(k0-1.3)); d=(e.x+.1*S,Y(k-1.5)); y=max(a[1],d[1])+.12*S; q=.03*S
    if e.up: d=(e.x+.05*S,Y(k-1.3))
    s.out.append(('path',[('m',a),('c',(a[0]+.08*S,y),(d[0]-.08*S,y),d),('c',(d[0]-.08*S,y+q),(a[0]+.08*S,y+q),a),('h',)],True,True,.2,0,0,s.i))
def ligaduras(s,B,prox,prox2=None):
    """ligaduras de prolongamento e de expressão; prox = primeiro evento do sistema seguinte (prox2: na segunda voz)"""
    for v,nx in(('ev',prox),('ev2',prox2)): ligas(s,[e for b in B if b.kind=='N' for e in b[v]],nx)
def ligas(s,E,prox):
    S=s.S
    def arc(xa,xb,k,up,kb=None,c=1.7,w=.25,hh=None,t=.2):
        L=xb-xa; sg=1 if up else -1; ya=s.Y(k+sg*c); yb=s.Y((k if kb is None else kb)+sg*c); h=(hh or min(max(.2*L,.134*S),.3*S))*sg; th=.045*S*sg if hh is None else .031*S*sg
        a,b,q,d=(xa,ya),(xa+t*L,ya+(yb-ya)*t-h),(xb-t*L,yb-(yb-ya)*t-h),(xb,yb); s.out.append(('path',[('m',a),('c',b,q,d),('c',(q[0],q[1]+th),(b[0],b[1]+th),a),('h',)],True,True,w,0,0,s.i))
        ys=[ya,yb,(ya+yb)/2-h*.75]; s.ink.append((xa,xb,min(ys),max(ys),'~'))
    def exp(q,xa,xb,ini=True,fim=True):
        """ligadura de expressão sobre as notas q: passa por cima de cabeças e hastes, em vez de cortar"""
        up=not all(z.up for z in q); sg=1 if up else -1; ka,kb=(z.heads[-1 if up else 0].k for z in(q[0],q[-1])); h=max(.2,.09*(xb-xa)/S)*S; haste=lambda z:up and z.up and z.type!='whole'
        if ini and haste(q[0]): ka=q[0].tip-.8; xa=q[0].sx
        if fim and haste(q[-1]): kb=q[-1].tip-.8; xb=q[-1].sx
        ob=[(z.sx,s.Y(z.tip)) if haste(z) else (z.x+.17*S,s.Y(z.heads[-1 if up else 0].k+sg)) for z in q[ini:len(q)-fim]]; ya,yb=s.Y(ka+sg*2.1),s.Y(kb+sg*2.1); L=xb-xa
        def livre(h):
            for u in range(1,40):
                u/=40; v=1-u; x=v**3*xa+3*v*v*u*(xa+.2*L)+3*v*u*u*(xb-.2*L)+u**3*xb; y=v**3*ya+3*v*v*u*(ya+.2*(yb-ya)-sg*h)+3*v*u*u*(yb-.2*(yb-ya)-sg*h)+u**3*yb
                if any(abs(x-ox)<=L/40+.02*S and (oy-y)*sg<.09*S for ox,oy in ob): return False
            return True
        while not livre(h) and h<2.2*S: h+=.05*S
        arc(xa,xb,ka,up,kb,2.1,.55,h)
    sl=None
    for j,e in enumerate(E):
        if e.rest: continue
        for h in e.heads:
            many=len(e.heads)>1; up=(h is e.heads[-1]) if many else not e.up
            if many and (len(e.heads)>2 or any(q.lado for q in e.heads)) and (h.ts or h.te):      # acorde cheio: metade de cima para cima, metade de baixo para baixo, da borda de uma cabeça à outra
                nh=len(e.heads); i=e.heads.index(h); up=2*i>=nh if 2*i+1!=nh else h.k>=4; fora=i==(nh-1 if up else 0)
                def borda(z,k,d):
                    """limite direito (d=1) ou esquerdo (d=-1) do que está ao lado da altura k no acorde z"""
                    p=[q.xh+(HW[z.head]*S if d>0 else 0) for q in z.heads if abs(q.k-k)<2]+([] if d>0 else [z.x-(ACCX[q.acc]+.27*q.ca+.3*any(u.lado==-1 for u in z.heads))*S for q in z.heads if q.acc and abs(q.k-k)<3])
                    p+=[z.x+(HW[z.head]+.1+.15*z.dots+(.28 if any(u.lado==1 for u in z.heads) else 0))*S] if d>0 and z.dots else []
                    return max(p)+.04*S if d>0 else min(p)-.04*S
                n=E[j+1] if j+1<len(E) else None; q=next((q for q in n.heads if q.k==h.k and q.te),None) if n is not None else None; c_,hh=(1.7,None) if fora else (.35,.15*S)
                if h.ts:
                    assert (n is not None and q) or (n is None and prox and any(q.k==h.k and q.te for q in prox.heads)),'ligadura solta'
                    xa=h.xh+.16*S if fora else borda(e,h.k,1); xb=X1-.12*S if n is None else q.xh+.15*S if fora else borda(n,h.k,-1); arc(xa,max(xb,xa+.2*S),h.k,up,c=c_,hh=hh)
                if h.te and j==0: xb=h.xh+.15*S if fora else borda(e,h.k,-1); arc(xb-(.6 if fora else .42)*S,xb,h.k,up,c=c_,hh=hh)
                continue
            if h.ts:
                n=E[j+1] if j+1<len(E) else None
                if n is None:
                    assert prox and any(q.k==h.k and q.te for q in prox.heads); arc(e.x+.16*S,X1-.12*S,h.k,up)
                else: assert any(q.k==h.k and q.te for q in n.heads),'ligadura solta'; arc(e.x+.16*S,n.x+.15*S,h.k,up)
            if h.te and j==0: arc(e.x-.5*S,e.x+.15*S,h.k,up)
        if e.gl_start:                            # glissando: reta da nota até a próxima
            n=E[j+1] if j+1<len(E) else None; assert n is not None and not n.rest,'glissando sem nota de chegada no mesmo sistema'
            a,b=e.heads[-1],n.heads[-1]; d=sgn(b.k-a.k) or sgn(b.al-a.al); q={0:-.6,1:-.3,2:0}.get(abs(b.k-a.k),.5);      # notas vizinhas: a reta passa um pouco das duas, para dar para ver a inclinação
            xa=e.x+(HW[e.head]+.1+.15*e.dots)*S; xb=n.x-(.1+(ACCX[b.acc]+.02 if b.acc else 0)+(apow(n) if n.apo else 0))*S; ya,yb=s.Y(a.k+q*d),s.Y(b.k-q*d)
            s.l(xa,ya,xb,yb,.06*S,False)
            for q in range(5): s.ink.append((xa+(xb-xa)*q/5,xa+(xb-xa)*(q+1)/5,*sorted((ya+(yb-ya)*q/5,ya+(yb-ya)*(q+1)/5)),'gl'))
        if e.slur_stop:                           # sl None: a ligadura veio do sistema anterior
            q=[z for z in E[sl or 0:j+1] if not z.rest]; exp(q,q[0].x+.17*S if sl is not None else E[0].x-.75*S,e.x+.17*S,ini=sl is not None); sl=None
        if e.slur_start: sl=j
    if sl is not None:                            # e esta continua no próximo
        q=[z for z in E[sl:] if not z.rest]; xa=q[0].x+.17*S; exp(q,xa,max(X1-.12*S,xa+.5*S),fim=False)
def bate(s,x0,x1,y0,y1,L=()):
    f=lambda k:.35*s.S if k[4].isdigit() else 0
    return any(k[0]-f(k)<x1 and k[1]+f(k)>x0 and k[2]<y1 and k[3]>y0 for k in s.ink)
def sinais(s,B,ultimo):
    """casas, dinâmica, segno, coda, textos e nome da música: sobem (ou descem) até ficarem livres"""
    S=s.S; pos={}
    for b in B:                                   # compasso, tempo -> x
        for q,m in enumerate(b.ms): pos[m.i]=b
    def xem(i,on,fim=False):
        b=pos[i]
        if b.kind=='N':
            for e in b.ev:
                if e.on>=on-1e-6: return e.x
        return b.xr if on or b.kind!='N' else b.xl
    # trinado: tr e linha ondulada até o fim da nota (ou das notas ligadas a ela)
    E=[(b,e) for b in B if b.kind=='N' for e in b.ev]; j=0
    while j<len(E):
        b,e=E[j]; j+=1
        if not(e.trill or e.trc): continue
        x0=e.x-.05*S; tr=e.trill; ac=e.trac if tr else None
        while j<len(E) and E[j][1].trc: b=E[j][0]; j+=1
        x1=E[j][1].x-.3*S if j<len(E) and E[j][0] is b else b.xr-.15*S; y=s.top-.25*S; xw=x0+(.47*S if tr else 0)+(.2*S if ac else 0); w=.519*S
        while bate(s,x0,x1,y-(.6 if ac else .45)*S-.06*S,y+.08*S): y-=.5
        if tr: s.g('tr',x0,y,S,False)
        if ac: s.g(ac,x0+.48*S,y-.3*S,.6*S,False)
        for q in range(max(1,int((x1-xw)/w+.15))): s.g('~tr',xw+q*w,y-.02*S,S,False)
        s.ink.append((x0,x1,y-.45*S,y,'tr'))
    # oitava acima: 8va e tracejado, com gancho no fim quando não continua no próximo sistema
    q=[e for _,e in E]; j=0
    while j<len(q):
        if not q[j].oit: j+=1; continue
        i=j
        while j<len(q) and q[j].oit: j+=1
        f=j
        while q[f-1].rest: f-=1
        z=.5*S; x0=q[i].x-.1*S; x1=q[f-1].x+(HW[q[f-1].head]+.12)*S; w=tw('8va',z); y=s.top-.3*S; segue=j==len(q) and s.oit_prox
        if segue: x1=X1-.05*S
        while bate(s,x0,x1,y-.75*z-.05*S,y+.12*S): y-=.5
        s.out+=chars('8va',x0,y,z); yl=y-.3*z; x=x0+w+.12*S
        while x<x1-.02*S: s.l(x,yl,min(x+.2*S,x1),yl,.045*S,False); x+=.34*S
        if not segue: s.l(x1,yl-.02*S,x1,yl+.3*S,.045*S,False)
        s.ink.append((x0,x1,y-.75*z,y+.05*S,'8va'))
    # crescendo que vem do sistema anterior
    hh=.1875*S; meio=lambda xa,xb,y,a,b: (s.path([('m',(xa,y-hh*a)),('l',(xb,y-hh*b))],.5,'<'),s.path([('m',(xa,y+hh*a)),('l',(xb,y+hh*b))],.5,'<'))
    def alt(xa,xb,ac):                            # altura livre do sinal: embaixo da pauta, ou em cima (parte cantada)
        y=s.top-.41*S if ac else s.bot+.41*S
        while bate(s,xa,xb,*((y-hh,y+hh+.1*S) if ac else (y-hh-.1*S,y+hh))): y+=-.5 if ac else .5
        return y
    prox=(B[-1].ms[-1].i+1,0); pend=[]            # sinal que acaba na 1ª nota do próximo sistema fecha no fim deste
    for h in s.hp:
        xa=B[0].xl; dentro=h.b[0] in pos or h.b==prox; xb=X1-.1*S if not dentro or h.b==prox else xem(*h.b)-.25*S if pos[h.b[0]].kind=='N' and h.b[1]<pos[h.b[0]].dur else pos[h.b[0]].xr-.15*S; y=alt(xa,xb,h.ac)
        a,b=(.5,1) if h.t=='crescendo' else (.5,0); meio(xa,xb,y,a,b if dentro else a)
        if not dentro: pend.append(h)
    # dinâmica: embaixo; na parte cantada em cima, porque embaixo vai a letra. O sinal de crescendo fica entre as letras, na mesma linha
    onde={}
    for b in B:
        base=0
        for on,d,ac in b.dyn:
            t={'sf':'sf','sfz':'ß','mf':'F','mp':'P','f':'f','p':'p','ff':'ƒ','fp':'Í','pp':'pp'}[d]; g=G.box(t); x=xem(b.i,on)-.1*S; y=s.top+(g[1]-.25)*S if ac else s.bot+.78*S
            while bate(s,x+g[0]*S,x+g[2]*S,y-(g[3]+.08*(not ac))*S,y-(g[1]-.08*ac)*S): y+=-.5 if ac else .5
            s.g(t,x,y,S); onde[b.i,on]=(x+g[0]*S,x+g[2]*S,y-(g[1]+g[3])/2*S)
    for b in B:
        for h in b.hair:
            if h.b[0] not in pos and h.b!=prox:   # continua no próximo sistema
                xa=xem(*h.a); xb=X1-.1*S; y=alt(xa,xb,h.ac)
                meio(xa,xb,y,*((0,.5) if h.t=='crescendo' else (1,.5))); pend.append(h); continue
            xa=xem(*h.a); xb=X1-.1*S if h.b==prox else xem(*h.b)-.25*S if pos[h.b[0]].kind=='N' and h.b[1]<pos[h.b[0]].dur else pos[h.b[0]].xr-.15*S; hh=.1875*S
            if h.b!=prox and h.b[1]>=pos[h.b[0]].dur: xb=max([e.x for e in pos[h.b[0]].ev if e.rest and e.x>xa] or [xb])-.25*S
            da,db=onde.get(h.a),onde.get(h.b); xc,xd=da[1]+.18*S if da else xa,min(xb,db[0]-.18*S) if db else xb
            if (da or db) and xd-xc>=.9*S:
                xa,xb,y=xc,xd,max(q[2] for q in(da,db) if q)
                while bate(s,xa,xb,y-hh-.1*S,y+hh): y+=-.5 if h.ac else .5
            else: y=alt(xa,xb,h.ac)
            s.path([('m',(xb,y-hh)),('l',(xa,y)),('l',(xb,y+hh))] if h.t=='crescendo' else [('m',(xa,y-hh)),('l',(xb,y)),('l',(xa,y+hh))],.5,'<')
    s.hp=pend
    # casas de repetição
    a=s.casa; ab=None
    for j,b in enumerate(B):
        if b.vs: ab=(b.xb+.03*S,b.vs,True)
        elif j==0 and a: ab=(b.xb+.03*S,None,False)
        if ab and (b.ve or j==len(B)-1):
            xa,n,_=ab; xb=b.xr-(.231*S if b.right=='repeat' else 0); fecha=b.ve=='stop'
            y=s.top-.4375*S
            while bate(s,xa,xb+.05*S,y-.5625*S,y+.02*S): y-=.0625*S
            P=([('m',(xa,y)),('l',(xa,y-.5625*S))] if n else [('m',(xa,y-.5625*S))])+[('l',(xb,y-.5625*S))]+([('l',(xb,y))] if fecha else [])
            s.out.append(('path',P,False,True,.05*S,0,0,s.i)); s.ink.append((xa,xb,y-.6*S,y-.52*S,'casa'))
            if n: t=n.replace(', ','.')+'.'; s.out+=chars(t,xa+.094*S,y,.55*S); s.ink.append((xa,xa+.094*S+tw(t,.55*S),y-.55*S,y,'casan'))
            if fecha: s.ink.append((xb-.03*S,xb+.03*S,y-.6*S,y,'casaf'))
            if b.ve: ab=None
    s.aberta=bool(ab)
    # segno e coda
    for b in B:
        if b.sinal:
            t,k={'segno':('%',1.9),'coda':('ﬁ',2.067)}[b.sinal]; g=G.box(t); x=(b.xb+.075*S) if b is not B[0] else b.xl-.55*S; y=s.bot-k*S; w=1.14*S+(tw('Coda',.6*S,'Helvetica') if b.sinal=='coda' else 0)
            while bate(s,x+g[0]*S,x+w,y-g[3]*S,y-g[1]*S+.06*S): y-=.5
            s.g(t,x,y,S)
            if b.sinal=='coda': s.out+=chars('Coda',x+1.14*S,y-.075*S,.6*S,'Helvetica'); s.ink.append((x+1.14*S,x+w,y-.6*S,y,'Coda'))
    # textos
    z=.5*S; W_=[]
    for b in B:
        for on,t,below in b.texts:
            w=tw(t,z); x=b.xl+(.14*S if b.kind!='N' else .25*S)
            dir_=re.match(r'(To Coda|D\.\s?[SC]\.)',t)
            if below: x=max(b.ev[0].x,b.xr-w-.35*S) if b.kind=='N' else x
            elif dir_: x=b.xr-w
            elif b.sinal and on==0: x=b.xb+(1.2 if b.sinal=='segno' else 3.2)*S
            elif on and b.kind=='N': x=xem(b.i,on)-.1*S                    # no meio do compasso: em cima da nota
            if b.col and not below and not b.txl: x=min(x,b.xr-w-.15*S)  # grade: não cruza a barra
            x=min(x,X1-w-.05*S); y=(s.top-.3*S) if not below else s.bot+.75*S
            for _ in range(300):
                if not bate(s,x-.8,x+w+.8,y-.72*z-(.1 if not below else .12)*S,y+(.08*z+.1*S if not below else .1*z)): break
                y+=(.5 if below else -.5)
            s.ink.append((x,x+w,y-.72*z,y+.08*z,'txt')); s.out+=chars(t,x,y,z); W_.append((t,round(((s.top-y) if not below else (y-s.bot))/S,2)))
    # cifras, todas na mesma altura dentro do sistema
    z=.55*S*CIF; C=[]; y=s.top-.42*S
    for b in B:
        for on,t in b.cif:
            p=[(e.on,e.x) for e in b.ev]+[(b.ev[-1].on+b.ev[-1].d,b.xr)] if b.kind=='N' else [(0,b.xl+.2*S),(b.dur,b.xr)]; p+=[(o,b.xl+(u+v*b.f)*s.Z) for o,(u,v) in (b.col or {}).items()]; x=next((v for o,v in p if abs(o-on)<1e-6),None)
            if x is None: a,c=max(q for q in p if q[0]<on),min(q for q in p if q[0]>on); x=a[1]+(c[1]-a[1])*(on-a[0])/(c[0]-a[0])
            C.append([x,cifw(t,z),t])
    for a,c in zip(C,C[1:]): c[0]=max(c[0],a[0]+a[1]+.22*S)
    lim=X1                                        # a última não passa da margem; se preciso, empurra as anteriores
    for c in reversed(C): c[0]=min(c[0],lim-c[1]); lim=c[0]-.22*S
    if C and C[0][0]<X0: W_.append(('CIFRA FORA',round(X0-C[0][0],1)))
    while any(bate(s,x-.2*S,x+w+.2*S,y-.75*z-.06*S,y+.22*z+.08*S) for x,w,_ in C): y-=.5
    for x,w,t in C:
        s.ink.append((x,x+w,y-.75*z,y+.2*z,'cifra'))
        for c in t: f,q=('CifraAc',.95*z) if c in'♭♯' else ('Cifra',z); s.out+=chars(c,x,y,q,f); x+=tw(c,q,f)
    if C: W_.append(('cifras',round((s.top-y)/S,2)))
    # andamento
    for b in B:
        if b.bpm:
            z=.62*S; x=X0+.2*S; y=s.top-.8*S; k=FONT[TEXTO]; t=f'= {b.bpm[2]}'; w=.5*S+tw(t,.5*S,TIMES)
            if s.num and b is B[0]: x=max(k[1] for k in s.ink if k[4]=='num')+.3*S      # ao lado do número do compasso
            while bate(s,x,x+w,y-.95*S,y+.1*S): y-=.5
            assert b.bpm[0]=='quarter' and not b.bpm[1],'andamento só em semínima'; s.g('œ',x,y-.08*S,z); sx=x+HW['œ']*z-.02*S; s.l(sx,y-.1*S,sx,y-.62*S,.035*S); s.out+=chars(t,x+.4*S,y,.5*S,TIMES); s.ink.append((x,x+w,y-.7*S,y+.02*S,'bpm'))
    # nome da música na caixa
    for b in B:
        if b.box:
            z2=14*S/22; w=tw(b.box,z2)+2.4*S/22; x=b.xl+.15*S if b is not B[0] or not s.num else b.xl-1.5*S; y1=s.top-.71*S; h=16*S/22
            if s.num and b is B[0]: x=max([x,X0+.14*S+tw(str(s.num),.55*S)+.35*S]+[k[1]+.35*S for k in s.ink if k[4]=='bpm'])
            while bate(s,x-.1*S,x+w+.1*S,y1-h,y1+.12*S): y1-=.5
            s.path([('m',(x,y1-h)),('l',(x+w,y1-h)),('l',(x+w,y1)),('l',(x,y1)),('h',)],1.0,'caixa'); s.out+=chars(b.box,x+1.5*S/22,y1-2.5*S/22,z2); W_.append((f'[{b.box}]',round((s.top-y1)/S,2)))
    return W_

def cabecalho(titulo,titulo2,sub):
    """título no meio; com duas músicas, um nome embaixo do outro, do mesmo tamanho"""
    if titulo2:
        z=35.0
        while max(tw(t,z) for t in(titulo,titulo2))>330: z-=.5
        return [c for t,y in((titulo,62),(titulo2,62+.98*z)) for c in chars(t,W/2-tw(t,z)/2+1,y,z)]
    z=44.0
    while tw(titulo,z)>330: z-=.5
    return chars(titulo,W/2-tw(titulo,z)/2+1,73,z)+(chars(sub,W/2-tw(sub,14,TIMES)/2,97.5,14,TIMES) if sub else [])
def barras(out,sy,liga,si):
    """barras de compasso que atravessam de uma pauta para a outra (liga[i]: a pauta i liga com a i+1)"""
    S=sy[0].S; xs=sorted({(o[1],o[5]) for o in out if o[0]=='l' and o[1]==o[3] and abs(o[2]-sy[0].top)<.01 and abs(o[4]-sy[0].bot)<.01})
    for u,v,g in zip(sy,sy[1:],liga):
        if g:
            for x,w in xs: out.append(('l',x,u.bot,x,v.top,w*min(u.S,v.S)/S,si))
def chave(out,x,y0,y1,S,si):
    """chave do piano, da altura das duas pautas; x = lado direito dela"""
    h=(y1-y0)/2; ym=(y0+y1)/2; w=.42*S; t=.13*S
    def meia(d):
        e=ym+d*h; f=lambda a,b:(x-w*a,ym+d*h*b)
        return [('c',f(.62,.07),f(.42,.22),f(.42,.45)),('c',f(.42,.68),f(.62,.86),f(0,1))],[('c',f(.95,.88),(x-w*.42-t,ym+d*h*.70),(x-w*.42-t,ym+d*h*.45)),('c',(x-w*.42-t,ym+d*h*.24),f(.72,.1),f(1,0))]
    for d in(-1,1):
        a,b=meia(d); out.append(('path',[('m',(x-w,ym))]+a+b+[('h',)],True,False,.1,0,0,si))
def fazer(part,titulo,inst,saida,S=22,sub=None,abre=.12,banda='Banda Living',L1=(8,9),nmax=10,titulo2=None,abre_fim=0,mao=None):
    ana=part.find('measure').get('implicit')=='yes'; np=2 if part.find('.//staves') is not None and part.findtext('.//staves')=='2' else 1
    L=[ler(part,p+1 if np>1 else None) for p in range(np)]; ms,clef,key,tm=L[0]
    for l in L: lados(l[0],l[1])
    if np>1:
        for m in L[1][0]: m.box=m.bpm=m.vs=m.ve=m.sinal=None      # nome da seção, casas e andamento só na pauta de cima
        Bs=juntos([l[0] for l in L],S)
    else:
        Bs=[blocos(ms)]
        if any(m.ev2 for m in ms):
            for b in Bs[0]: colunas([b],S)
    B=Bs[0]; (c,seqs),ks=a_mao(mao,B,key) if mao else linhas(B,key,S,L1,nmax,Bs[1:])
    n=len(B); log=[]; ops=[]; pags=[]; GAP=(3.58 if np==1 else 2.7)*S; casa=False; hps=[[] for _ in L]
    for pi,q in enumerate(seqs):
        def desenha(tops,dentro,casa,hps):
            """dentro: distância entre as duas pautas de cada sistema"""
            out=[]; sy=[]; tx=[]
            for si,(a,b) in enumerate(q):
                par=[]; novos=[]
                for pp in range(np):
                    s=Sis(S,tops[si]+(dentro[si] if pp else 0),out,si); s.num=B[a].i+1-ana if a and not pp else None; s.casa=casa if not pp else False; s.hp=hps[pp]; bb=Bs[pp][a:b]; prox=Bs[pp][b] if b<n else None
                    key_=ks[a]
                    sistema(s,bb,key_,L[pp][1],tm,a==0,b==n,prox); nx=next((e for e in prox.ev),None) if prox is not None and prox.kind=='N' else None; ligaduras(s,bb,nx,prox.ev2[0] if prox is not None and prox.kind=='N' and prox.ev2 else None); s.oit_prox=nx is not None and bool(nx.oit)
                    if a and not pp: t=str(s.num); s.out+=chars(t,X0+.14*S,s.top-.8*S,.55*S); s.ink.append((X0+.14*S,X0+.14*S+tw(t,.55*S),s.top-1.25*S,s.top-.8*S,'num'))
                    t_=sinais(s,bb,b==n); novos.append(s.hp); par.append(s)
                    if not pp: tx.append(t_); casa=s.aberta
                hps=novos; sy.append(par)
                if np>1:
                    lin=[o for o in out if o[0]=='l' and o[6]==si]; k=len(lin); barras(lin,par,[True],si); out+=lin[k:]
                    out.append(('l',X0,par[0].top,X0,par[1].bot,.0625*S,si)); chave(out,X0-.09*S,par[0].top,par[1].bot,S,si)
            return out,sy,tx,casa,hps
        def falta(u,v,m): return max([0]+[(a[3]-u.top)-(b_[2]-v.top)+m*S for a in u.ink for b_ in v.ink if min(a[1],b_[1])-max(a[0],b_[0])>-.1*S]+[S+v.top-b_[2]+m*S for b_ in v.ink]+[a[3]-u.top+(m+.55*(a[4] in DINS))*S for a in u.ink])      # as linhas da pauta também contam; a dinâmica fica mais perto da pauta dela que da de baixo
        # 1ª passada: quanto cada sistema precisa de distância do anterior
        _,sy,_,_,_=desenha([2000*i for i in range(len(q))],[1000]*len(q),casa,hps)
        dentro=[max(2.45*S,falta(p_[0],p_[1],.22)) if np>1 else 0 for p_ in sy]; gaps=[max(GAP,falta(u[-1],v[0],.2)) for u,v in zip(sy,sy[1:])]
        for u,v,k in zip(sy,sy[1:],range(len(gaps))):
            if np>1: gaps[k]=max(gaps[k],max(falta(a,b_,.2)-(dentro[k] if a is u[0] else 0)-(dentro[k+1] if b_ is v[1] else 0) for a in u for b_ in v))
        sy=[p_[0] for p_ in sy]; alto=max([0]+[sy[0].top-k[2] for k in sy[0].ink])
        y0=(118+max(alto,.9*S) if sub or titulo2 else 112+max(alto,1.35*S)) if pi==0 else 46+max(alto,.9*S)
        if pi==0 and not sub and not titulo2 and len(q)<=8 and np==1: y0=max(y0,158)
        sobra=806-S-1.0*S-(y0+sum(gaps)) if np==1 else 806-S-1.0*S-(y0+sum(gaps)+sum(dentro))
        if sobra<0:                               # aperta só o que tem folga
            fl=[g-max((3.2 if np==1 else 2.3)*S,0) for g in gaps]; gaps=[g+sobra*max(0,f)/(sum(max(0,z) for z in fl) or 1) for g,f in zip(gaps,fl)]; log.append(('APERTOU',pi+1,round(sobra,1)))
        elif gaps and sobra>.05*S*len(gaps) and (a:=abre if pi<len(seqs)-1 else abre_fim):
            if np>1: x_=min(.35*a*S,.3*sobra/len(q)); dentro=[d+x_ for d in dentro]; sobra-=x_*len(q)
            gaps=[g+min(a*S,sobra/len(gaps)) for g in gaps]
        tops=[y0]
        for g,d in zip(gaps,dentro): tops.append(tops[-1]+(d if np>1 else 0)+g)
        out,sy,tx,casa,hps=desenha(tops,dentro,casa,hps)
        for si,(a,b) in enumerate(q): log.append((pi+1,si+1,f'c{B[a].i+1-ana}-{B[b-1].i+B[b-1].n-ana}',round(B[a].f,2),tx[si]))
        sy=[s for p_ in sy for s in p_]
        for u,v in zip(sy,sy[1:]):
            for a in u.ink:
                for b_ in v.ink:
                    if min(a[1],b_[1])-max(a[0],b_[0])>0 and a[3]+.08*S>b_[2]: log.append(('ENCOSTA',pi+1,u.i+1,a[4],b_[4],round(a[3]-b_[2],1)))
        if pi==0:
            out+=cabecalho(titulo,titulo2,sub)+chars(inst,X0,56.1,16.0,TIMES)
            if banda: out+=chars(banda,X1-tw(banda,16.0,TIMES),60,16.0,TIMES)
        else: t=str(pi+1); out+=chars(t,W/2-tw(t,12.1)/2,827,12.1)
        pags.append(O(W=W,H=H,S=S)); ops.append(out)
    write(pags,ops,saida,f'{titulo} - {inst}',inst,banda); return log
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('titulo'); ap.add_argument('dst'); ap.add_argument('--subtitulo'); ap.add_argument('--titulo2',help='segunda música, embaixo da primeira'); ap.add_argument('--arquivo'); ap.add_argument('--partes',default=''); ap.add_argument('--S',type=float,default=22); ap.add_argument('--abre',type=float,default=.12); ap.add_argument('--abre_fim',type=float,default=0,help='o mesmo que --abre, para a última página'); ap.add_argument('--banda',default='Banda Living'); ap.add_argument('--L1',default='8,9',help='sistemas na primeira página (escolhe o melhor da lista)'); ap.add_argument('--nmax',type=int,default=10,help='máximo de sistemas nas outras páginas'); ap.add_argument('--linhas',help='quebras à mão: compasso que abre cada sistema, com / entre as páginas (1,4,8/52,56)')
    a=ap.parse_args(); r=ET.parse(a.src).getroot(); nm={p.get('id'):p.findtext('part-name') for p in r.iter('score-part')}; os.makedirs(a.dst,exist_ok=True)
    for i,p in enumerate(r.findall('part')):
        if a.partes and str(i) not in a.partes.split(','): continue
        inst=nm[p.get('id')]; f=f'{a.dst}/{a.arquivo or a.titulo} - {inst}.pdf'; print(f)
        for l in fazer(p,a.titulo,inst,f,a.S,a.subtitulo,a.abre,a.banda,[int(x) for x in a.L1.split(',')],a.nmax,a.titulo2,a.abre_fim,a.linhas): print('   ',*l)
