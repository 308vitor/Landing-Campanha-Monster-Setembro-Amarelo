"""Confere o PDF (parte ou grade completa) contra o MusicXML, sem usar o código que desenhou. Serve para piano (duas pautas, acordes cheios),
bateria (duas vozes, cabeças em x, notas-fantasma, chimbal aberto) e grade da banda inteira.
Em cada compasso: cabeças (altura e forma), acidentes, pausas, pontos, bandeirolas e barras de cada haste, articulações, parênteses,
apojaturas, ligaduras (ponta a ponta), dinâmica, cifras, números de compasso, e se o mesmo tempo cai na mesma coluna em todas as pautas.
Uso: confere_banda.py arquivo.musicxml arquivo.pdf"""
import sys,collections,pdfplumber
import xml.etree.ElementTree as ET
from fractions import Fraction as Fr
C=collections.Counter; ST='CDEFGAB'
CAB={'whole':0xE0A2,'half':0xE0A3}; PRETA,XIS,ARO=0xE0A4,0xE0A9,0xE0B3; HD={0xE0A2,0xE0A3,PRETA,XIS,ARO}
AC={'sharp':0xE262,'flat':0xE260,'natural':0xE261,'double-sharp':0xE263,'flat-flat':0xE264}; ACS=set(AC.values())
PAUSA={'whole':0xE4E3,'half':0xE4E4,'quarter':0xE4E5,'eighth':0xE4E6,'16th':0xE4E7}; PAUSAS=set(PAUSA.values())
ART={'staccato':(0xE4A2,0xE4A3),'accent':(0xE4A0,0xE4A1),'tenuto':(0xE4A4,0xE4A5),'strong-accent':(0xE4AC,0xE4AD),'harmonic':(0xE614,),'falloff':(0xE5D7,0xE5D9),'doit':(0xE5D4,),'fermata':(0xE4C0,),'trill-mark':(0xE566,)}
DIN={'sf':0xE536,'sfz':0xE539,'mf':0xE52D,'mp':0xE52C,'f':0xE522,'p':0xE520,'ff':0xE52F,'fp':0xE534,'pp':0xE52B}
BAND={0xE240:1,0xE241:1,0xE242:2,0xE243:2}; NB={'eighth':1,'16th':2,'32nd':3}
ARTS={c for v in ART.values() for c in v}; ABAIXO=set(DIN.values()); ACIMA={0xE614,0xE566,0xE4C0}
erros=[]; feito=C()
def erro(*a): erros.append(' '.join(map(str,a)))
# ---------------------------------------------------------------- MusicXML
def ler(r):
    """pautas: nome e, por compasso, notas, pausas, apojaturas, sinais, cifras"""
    P=[]; info=[]
    for sp,part in zip(r.iter('score-part'),r.findall('part')):
        n=int(part.findtext('.//staves') or 1); clef={}; div=1; tm=(4,4); oit=C(); base=len(P); P+=[dict(nome=sp.findtext('part-name')+(f' (pauta {j+1})' if n>1 else ''),comp=[],dinac=False) for j in range(n)]; aberta=[0]*n
        for mi,m in enumerate(part.findall('measure')):
            t=0; cs=[dict(notas=[],pausas=[],apo=[],sinais=C(),cif=[],din=C(),slur=0,gapo=0,vem=aberta[j]) for j in range(n)]; vz={}      # vem: ligaduras de expressão que já vêm abertas do compasso anterior
            for j in range(n): P[base+j]['comp'].append(cs[j])
            for e in m:
                p=int(e.findtext('staff') or 1)-1
                if e.tag=='attributes':
                    div=int(e.findtext('divisions') or div)
                    for c in e.findall('clef'): clef[int(c.get('number') or 1)-1]=c.findtext('sign')
                    if e.find('time') is not None: tm=(int(e.findtext('time/beats')),int(e.findtext('time/beat-type')))
                elif e.tag=='backup': t-=int(e.findtext('duration'))
                elif e.tag=='harmony':
                    al=lambda v:{-1:'b',1:'#'}.get(int(v or 0),''); s=e.findtext('root/root-step')+al(e.findtext('root/root-alter'))+(e.find('kind').get('text') or '')
                    if e.find('bass') is not None: s+='/'+e.findtext('bass/bass-step')+al(e.findtext('bass/bass-alter'))
                    cs[p]['cif'].append((Fr(t,div),s.replace('♯','#').replace('♭','b')))
                elif e.tag=='direction':
                    for d in e.iter('dynamics'): cs[p]['din'][d[0].tag]+=1; P[base+p]['dinac']|=e.get('placement')=='above'
                    o=e.find('direction-type/octave-shift')
                    if o is not None: oit[p]=-7 if o.get('type')=='down' else 0
                elif e.tag=='note':
                    g=e.find('grace') is not None; d=0 if g else int(e.findtext('duration')); ac=e.find('chord') is not None; on=Fr(t,div); v=e.findtext('voice')
                    if ac: on=ult
                    ult=on; vz.setdefault(p,[]); vz[p]+=[v]*(v not in vz[p]); c=cs[p]; ty=e.findtext('type')
                    if e.find('rest') is not None: c['pausas'].append(dict(on=on,d=Fr(d,div),ty=ty,cheia=e.find('rest').get('measure')=='yes' or Fr(d,div)==Fr(tm[0]*4,tm[1]),pts=len(e.findall('dot')),v=v)); c['sinais']['fermata']+=sum(1 for _ in e.iter('fermata'))
                    else:
                        q=e.find('pitch'); u=e.find('unpitched'); s,o=(q.findtext('step'),q.findtext('octave')) if u is None else (u.findtext('display-step'),u.findtext('display-octave'))
                        k=int(o)*7+ST.index(s)-(18 if clef[p]=='F' else 30)+oit[p]; h=e.find('notehead')
                        z=dict(on=on,d=Fr(d,div),ty=ty,k=k,acc=e.findtext('accidental'),x={'x':XIS,'circle-x':ARO}.get(h.text) if h is not None else None,par=h is not None and h.get('parentheses')=='yes',pts=len(e.findall('dot')),v=v,ac=ac,
                               ini=any(x.get('type')=='start' for x in e.findall('tie')),fim=any(x.get('type')=='stop' for x in e.findall('tie')),barras=[b.text for b in e.findall('beam')],mi=mi)
                        if g: c['gapo']+=not c['apo'] or not apo_; c['apo'].append(z)
                        else: c['notas'].append(z)
                        apo_=g
                        for a in ART: c['sinais'][a]+=sum(1 for _ in e.iter(a))
                        q=[x.get('type') for x in e.iter('slur')]; c['slur']+=0 if g else q.count('start'); aberta[p]+=q.count('start')-q.count('stop')
                    if not ac: t+=d
            for j in range(n):
                c=cs[j]; c['vozes']=vz.get(j,[]); c['R']=not c['notas'] and len(c['pausas'])==1 and c['pausas'][0]['cheia']
                if len(c['vozes'])>1:                       # pausa igual nas duas vozes sai uma vez só
                    a={(q['on'],q['d']) for q in c['pausas'] if q['v']==c['vozes'][0]}; c['pausas']=[q for q in c['pausas'] if q['v']==c['vozes'][0] or (q['on'],q['d']) not in a]
    return P,r.find('part/measure').get('implicit')=='yes'
# ---------------------------------------------------------------- PDF
def pautas(pg):
    L=sorted({(round(l['top'],2),round(l['x0'],1)) for l in pg.lines if l['x1']-l['x0']>300 and abs(l['top']-l['bottom'])<.01 and l['linewidth']<.6}); o=[]
    ys=[y for y,_ in L]; assert len(ys)%5==0,('linhas de pauta',len(ys))
    for i in range(0,len(ys),5): o.append((ys[i],ys[i+4],L[i][1]))
    return o
def main():
    r=ET.parse(sys.argv[1]).getroot(); P,ana=ler(r); np=len(P); nc=len(P[0]['comp']); feito_c=0; abertas=[{} for _ in P]
    with pdfplumber.open(sys.argv[2]) as d:
        for pi,pg in enumerate(d.pages,1):
            H=float(pg.height); T=pautas(pg); assert len(T)%np==0,(len(T),np); S=T[0][1]-T[0][0]; hs=S/8
            G=[dict(c=ord(c['text'][0]),x=c['matrix'][4],y=H-c['matrix'][5],z=c['size'],u=0) for c in pg.chars if 0xE000<=ord(c['text'][0])<0xF000]
            V=[(l['x0'],min(l['top'],l['bottom']),max(l['top'],l['bottom']),l['linewidth']) for l in pg.lines if abs(l['x1']-l['x0'])<.01]
            GR=[(l['x0'],l['x1'],l['top']) for l in pg.lines if abs(l['top']-l['bottom'])<.01 and l['linewidth']>.15*S and l['x1']-l['x0']>S]
            BL=[]; ARC=[]; PT=[]
            for c in pg.curves+pg.rects:
                w,h=c['width'],c['height']; cam=c.get('path') or []
                if c.get('fill') and not c.get('stroke') and len(cam) and all(q[0] in('m','l','h') for q in cam) and w>.1*S: BL.append(dict(x0=c['x0'],x1=c['x1'],p=[q[1] for q in cam if len(q)>1]))
                elif c.get('fill') and c.get('stroke') and len(cam)==4 and [q[0] for q in cam]==['m','c','c','h']: ARC.append(dict(a=cam[0][1],b=cam[1][3],u=0))
                elif c.get('fill') and abs(w-h)<.1 and .07*S<w<.14*S: PT.append(dict(x=(c['x0']+c['x1'])/2,y=(c['top']+c['bottom'])/2,z=w,u=0))
            inv=lambda y:y      # pdfplumber já devolve os caminhos com y para baixo
            CB=[g for g in G if g['c'] in HD|PAUSAS and g['z']>=.7*S]
            for g in G:
                g['yr']=g['y']
                if g['c'] in ARTS: g['yr']=min([h for h in CB if abs(h['x']-g['x'])<.75*S],key=lambda h:abs(h['y']-g['y']),default=g)['y']
            for si in range(0,len(T),np):
                sis=T[si:si+np]; top0,bot0,x0=sis[0]
                bx=sorted({round(x,1) for x,a,b,w in V if abs(a-top0)<.3 and abs(b-bot0)<.3 and .055*S<w and x>x0+1.2*S}); ed=[]
                for b in bx:
                    if not ed or b-ed[-1]>.5*S: ed.append(b)
                nd=sorted([q for q in pg.chars if ord(q['text'][0])<0xE000 and q['text'].isdigit() and x0<=q['x0']<x0+1.4*S and top0-1.6*S<H-q['matrix'][5]<top0-.5*S],key=lambda q:q['x0']); num=''.join(q['text'] for q in nd if abs(q['size']-nd[0]['size'])<.05)      # o número da caixa da seção (A2) tem outro tamanho
                if feito_c and num!=str(feito_c+(0 if ana else 1)): erro(f'pág {pi}: número de compasso {num!r}, esperado {feito_c+(0 if ana else 1)}')
                y0=sis[0][0]-3.2*S if si==0 else (T[si-1][1]+sis[0][0])/2; y1=(sis[-1][1]+T[si+np][0])/2 if si+np<len(T) else sis[-1][1]+3.2*S
                # apojatura fica à esquerda da nota; o cabeçalho (clave, armadura, fórmula) vai até o primeiro tempo
                prev=x0; ini=feito_c; cif_x=[]; ant=T[si-1][1] if si else 0; pro=T[si+np][0] if si+np<len(T) else 1e9
                d0,d1=sis[0][1],pro                    # onde fica a dinâmica do sistema; na parte cantada ela vai em cima da pauta
                if P[0]['dinac']: d0,d1=(ant,sis[0][0]) if np==1 else ((ant+top0)/2 if si else 0,(sis[-1][1]+pro)/2)
                for b in ed:
                    dentro=[g for g in G if prev<g['x']<b and (y0<g['yr']<y1 if g['c'] not in ABAIXO|(ACIMA-ARTS) else d0<g['y']<d1 if g['c'] in ABAIXO else ant<g['y']<sis[-1][0])]
                    h=[z for z in GR if prev<(z[0]+z[1])/2<b and abs(z[2]-(top0+bot0)/2)<1]
                    if h:
                        n=int(''.join(str(g['c']-0xE080) for g in sorted(dentro,key=lambda g:g['x']) if 0xE080<=g['c']<=0xE089 and g['y']<top0))
                        for q in range(n):
                            if not all(p['comp'][feito_c+q]['R'] for p in P): erro(f'c{feito_c+q+(not ana)}: pausa longa em cima de compasso com notas')
                        feito_c+=n; feito['pausa longa']+=n; prev=b; continue
                    if not any(g['c'] in HD|PAUSAS for g in dentro): continue      # começo de ritornelo
                    compasso(P,feito_c,feito_c+(not ana),sis,dentro,prev,b,S,hs,V,BL,PT,feito_c==ini,y0,y1,[g for g in G if g['c'] in BAND]); feito_c+=1; prev=b
                ligaduras(P,ini,feito_c,ARC,y0,y1,S,hs,ana,nc)
                for a in ARC:
                    if y0<a['a'][1]<y1 and not a['u']: erro(f'pág {pi}: ligadura que não existe no XML em x={a["a"][0]:.0f} (c{ini+(not ana)}-{feito_c-1+(not ana)})')
                # cifras do sistema, na ordem
                for p in range(np):
                    quer=[s for c in P[p]['comp'][ini:feito_c] for _,s in c['cif']]
                    if not quer: continue
                    ta=sis[p][0]; ac=sis[p-1][1] if p else ant
                    ch=sorted([q for q in pg.chars if ord(q['text'][0])<0xE000 and ac<H-q['matrix'][5]<ta and q['fontname'].split('+')[-1].startswith(('LiberationSerif-Bold','DejaVuSans'))],key=lambda q:q['x0'])
                    tem=''.join(q['text'] for q in ch).replace('♯','#').replace('♭','b')
                    if tem!=''.join(quer): erro(f'{P[p]["nome"]}: cifras do sistema c{ini+(not ana)}: {tem} | {"".join(quer)}')
                    feito['cifras']+=len(quer)
    if feito_c!=nc: erro('compassos no PDF',feito_c,'no XML',nc)
    print(', '.join(f'{v} {k}' for k,v in sorted(feito.items(),key=lambda q:-q[1])))
    for e in erros[:40]: print('  ERRO',e)
    print(f'{nc} compassos, {np} pautas: {"TUDO IGUAL" if not erros else str(len(erros))+" diferenças"}'); sys.exit(bool(erros))
def compasso(P,i,num,sis,dentro,xa,xb,S,hs,V,BL,PT,primeiro,y0,y1,BD):
    """casa os símbolos de um compasso com as notas; em cada pauta, a altura só vale se cair em linha ou espaço dela"""
    K=lambda p,y:(sis[p][1]-y)/hs; col={}; usados=[]
    def onde(p,k): return sis[p][1]-k*hs
    small=[g for g in dentro if g['z']<.7*S]; G=[g for g in dentro if g['z']>=.7*S]
    def acha(codigos,p,k,lista=None,tol=.1): return sorted([g for g in (lista or G) if not g['u'] and g['c'] in codigos and abs(K(p,g['y'])-k)<tol],key=lambda g:g['x'])
    # cabeças: em cada pauta, altura e forma; o i-ésimo na ordem de x é o i-ésimo na ordem do tempo
    quer=collections.defaultdict(list)
    for p,q in enumerate(P):
        for n in q['comp'][i]['notas']: quer[p,n['k'],n['x'] or CAB.get(n['ty'],PRETA)].append(n)
    dono=collections.defaultdict(list)
    for (p,k,c),ns in quer.items():
        for g in acha({c},p,k): dono[id(g)].append((p,k,c))
    for (p,k,c),ns in sorted(quer.items(),key=lambda z:len(z[1])):
        cand=acha({c},p,k); ns.sort(key=lambda n:n['on'])
        if len(cand)>len(ns):                              # símbolo que também serve para a pauta vizinha
            so=[g for g in cand if len(dono[id(g)])==1]; cand=sorted(so+[g for g in cand if g not in so][:len(ns)-len(so)],key=lambda g:g['x'])
        if len(cand)!=len(ns): erro(f'c{num} {P[p]["nome"]}: altura {k} aparece {len(cand)}x, esperado {len(ns)}'); continue
        for g,n in zip(cand,ns): g['u']=1; n['g']=g; col.setdefault(n['on'],[]).append((g['x'],n,p)); feito['notas']+=1
    for g in G:
        if g['c'] in HD and not g['u']: erro(f'c{num}: cabeça sobrando em x={g["x"]:.0f} y={g["y"]:.0f}')
    # colunas: mesmo tempo, mesmo x (menos a segunda, que vai para o outro lado da haste, e o x encostado na haste)
    ref={}
    for on in sorted(col):
        xs=sorted(x for x,_,_ in col[on]); m=xs[len(xs)//2]; ref[on]=m
        if xs[-1]-xs[0]>.75*S: erro(f'c{num}: tempo {float(on)+1:g} desalinhado {xs[-1]-xs[0]:.1f}')
    os=sorted(ref)
    if any(ref[a]>=ref[b] for a,b in zip(os,os[1:])): erro(f'c{num}: ordem das notas trocada')
    feito['tempos alinhados']+=len(os)
    # pausas
    for p,q in enumerate(P):
        c=q['comp'][i]; meio=lambda g:-6.2<K(p,g['y'])<12.2 and min(range(len(P)),key=lambda j:abs((sis[j][0]+sis[j][1])/2-g['y']))==p
        tem=C(g['c'] for g in G if g['c'] in PAUSAS and meio(g)); w=C(PAUSA['whole'] if z['cheia'] else PAUSA[z['ty']] for z in c['pausas'])
        if tem!=w: erro(f'c{num} {q["nome"]}: pausas {dict(tem)} esperado {dict(w)}')
        feito['pausas']+=sum(w.values())
        for t in PAUSAS:
            gs=sorted([g for g in G if g['c']==t and meio(g)],key=lambda g:g['x']); zs=sorted([z for z in c['pausas'] if not z['cheia'] and PAUSA[z['ty']]==t],key=lambda z:z['on'])
            if len(gs)==len(zs):
                for g,z in zip(gs,zs):
                    if z['on'] in ref and abs(g['x']-ref[z['on']])>.5*S: erro(f'c{num} {q["nome"]}: pausa fora da coluna')
                    if any((o<z['on'])!=(x<g['x']) for o,x in ref.items() if o!=z['on']): erro(f'c{num} {q["nome"]}: pausa fora de ordem')
    # acidentes, pontos, parênteses, hastes
    for p,q in enumerate(P):
        c=q['comp'][i]; npts=0
        for n in c['notas']:
            g=n.get('g')
            if not g: continue
            if n['acc']:
                a=[z for z in G if z['c']==AC[n['acc']] and not z['u'] and abs(z['y']-g['y'])<.1*hs*2 and .15*S<g['x']-z['x']<1.75*S]
                if a: max(a,key=lambda z:z['x'])['u']=1; feito['acidentes']+=1
                else: erro(f'c{num} {q["nome"]}: falta acidente em {n["k"]}')
            if n['par']:
                a=[z for z in G if not z['u'] and abs(z['y']-g['y'])<.2 and (z['c']==0xE0F5 and -.2*S<z['x']-g['x']<0 or z['c']==0xE0F6 and .3*S<z['x']-g['x']<.45*S)]
                if len(a)==2: a[0]['u']=a[1]['u']=1; feito['notas-fantasma']+=1
                else: erro(f'c{num} {q["nome"]}: parênteses {len(a)}')
        # pontos de aumento: um por nota (a não ser em bloco de três vizinhas), sempre em espaço
        for on,v in {(n['on'],n['v']) for n in c['notas'] if n['pts']}:
            ns=[n for n in c['notas'] if n['on']==on and n['v']==v and 'g' in n]; usado=set(); slots=[]
            for n in sorted(ns,key=lambda n:n['k']%2==0):
                s=next((z for z in((n['k'],) if n['k']%2 else (n['k']+1,n['k']-1)) if z not in usado),None); usado.add(s); slots+=[s]*(s is not None)
            for s in slots:
                a=[z for z in PT if not z['u'] and abs(z['y']-onde(p,s))<.15*hs+.05 and .2*S<z['x']-ref[on]<1.2*S]
                if len(a)<ns[0]['pts']: erro(f'c{num} {q["nome"]}: falta ponto no tempo {float(on)+1:g}')
                for z in sorted(a,key=lambda z:z['x'])[:ns[0]['pts']]: z['u']=1; feito['pontos']+=1
        # hastes: tamanho, lado e número de barras ou bandeirolas
        for on,v in {(n['on'],n['v']) for n in c['notas'] if n['ty']!='whole'}:
            ns=[n for n in c['notas'] if n['on']==on and n['v']==v and 'g' in n]
            if not ns: continue
            ks=[n['k'] for n in ns]; x=min(n['g']['x'] for n in ns); larg=.36*S; hst=[z for z in V if .04*S<z[3]<.056*S and any(abs(z[0]-x-q*S)<.022*S for q in(.025,.268,.291,.311,.334)) and z[1]<onde(p,max(ks))+1.6*hs and z[2]>onde(p,min(ks))-1.6*hs and z[2]-z[1]>2.4*hs]
            if len(c['vozes'])>1: up=v==c['vozes'][0]; hst=[z for z in hst if (z[1]<onde(p,max(ks))-2*hs)==up]
            if not hst: erro(f'c{num} {q["nome"]}: nota sem haste no tempo {float(on)+1:g}'); continue
            z=min(hst,key=lambda z:abs((z[1]+z[2])/2-onde(p,(max(ks)+min(ks))/2))); up=onde(p,max(ks))-z[1]>z[2]-onde(p,min(ks)); ponta=z[1] if up else z[2]; feito['hastes']+=1
            quer_=NB.get(ns[0]['ty'],0); fl=[g for g in BD if g['c'] in BAND and abs(g['x']-z[0])<.08*S and abs(g['y']-ponta)<.6*S and (g['c'] in(0xE240,0xE242))==up]
            def y_em(b,x):
                pts=b['p']; xs=[q[0] for q in pts]; a,c_=min(xs),max(xs)
                e=[q[1] for q in pts if abs(q[0]-a)<.01]; f=[q[1] for q in pts if abs(q[0]-c_)<.01]; t=(x-a)/(c_-a); return sum(e)/len(e)*(1-t)+sum(f)/len(f)*t
            bl=[b for b in BL if b['x0']-.02*S<=z[0]<=b['x1']+.02*S and -1.4*hs<((y_em(b,z[0])-ponta)*(1 if up else -1))<5.2*hs]
            tem=BAND[fl[0]['c']] if fl else len(bl)
            if fl and ns[0]['barras']: erro(f'c{num} {q["nome"]}: bandeirola em nota com barra')
            if tem!=quer_: erro(f'c{num} {q["nome"]}: tempo {float(on)+1:g} com {tem} barras, esperado {quer_}')
            for g in fl: g['u']=1
            feito['barras e bandeirolas']+=quer_
        # apojaturas
        for n in c['apo']:
            a=[g for g in small if g['c']==PRETA and not g['u'] and abs(K(p,g['y'])-n['k'])<.1]
            if not a: erro(f'c{num} {q["nome"]}: falta apojatura {n["k"]}'); continue
            a[0]['u']=1; feito['apojaturas']+=1
            if n['acc'] and not any(g['c']==AC[n['acc']] and abs(g['y']-a[0]['y'])<.2 and 0<a[0]['x']-g['x']<.4*S for g in small): erro(f'c{num} {q["nome"]}: apojatura sem acidente')
    resta=sum(1 for z in PT if not z['u'] and xa<z['x']<xb and y0<z['y']<y1); w=sum(z['pts'] for q in P for z in q['comp'][i]['pausas']); feito['pontos']+=w
    if resta!=w: erro(f'c{num}: {resta-w:+d} pontos a mais ou a menos')
    # acidente que sobra: só armadura do começo do sistema
    prim=min(ref.values()) if ref else xb
    for g in G:
        if g['c'] in ACS and not g['u'] and not(primeiro and g['x']<xa+3.6*S): erro(f'c{num}: acidente sobrando em x={g["x"]:.0f} y={g["y"]:.0f}')
    # articulações e dinâmica: soma do sistema neste compasso
    for a,cods in ART.items():
        w=sum(q['comp'][i]['sinais'][a] for q in P); t=sum(1 for g in dentro if g['c'] in cods); feito['articulações e efeitos']+=w
        if t!=w: erro(f'c{num}: {a} {t}, esperado {w}')
    w=C(); [w.update({DIN[k]:v for k,v in q['comp'][i]['din'].items()}) for q in P]; t=C(g['c'] for g in dentro if g['c'] in DIN.values()); feito['dinâmicas']+=sum(w.values())
    if t!=w: erro(f'c{num}: dinâmica {dict(t)} esperado {dict(w)}')
def ligaduras(P,a,b,ARC,y0,y1,S,hs,ana,nc):
    """cada ligadura de prolongamento sai da nota certa e chega na nota certa (ou na borda do sistema)"""
    A=[z for z in ARC if y0<z['a'][1]<y1]
    for p,q in enumerate(P):
        seq=[n for c in q['comp'][a:b] for n in c['notas'] if 'g' in n]; nx=0
        pega=[]; de={}                             # ligaduras que saem: casamento de cada nota com um arco (acorde cheio tem arcos colados)
        def casa(i,vi):
            for z in sorted(pega[i][1],key=lambda z:abs(abs(z['a'][1]-pega[i][0]['g']['y'])-1.7*hs)):
                if id(z) in vi: continue
                vi.add(id(z))
                if id(z) not in de or casa(de[id(z)][0],vi): de[id(z)]=(i,z); return True
            return False
        for n in seq:
            if n['ini']:
                m=next((z for z in seq if z['k']==n['k'] and z['v']==n['v'] and z['fim'] and (z['mi'],z['on'])>(n['mi'],n['on'])),None); y=n['g']['y']
                c=[z for z in A if not z['u'] and n['g']['x']-.05*S<z['a'][0]<n['g']['x']+(1.25 if n['pts'] else .95)*S and .2*hs<abs(z['a'][1]-y)<2.1*hs and (m is None or (m['g']['x']-.95*S<z['b'][0]<m['g']['x']+.45*S and abs(z['b'][1]-m['g']['y'])<2.1*hs)) and (m is not None or z['b'][0]>560)]
                pega.append((n,c))
        for i,(n,_) in enumerate(pega):
            if casa(i,set()): feito['ligaduras']+=1
            else: erro(f'c{n["mi"]+(not ana)} {q["nome"]}: ligadura da nota {n["k"]} não achada')
        for _,z in de.values(): z['u']=1
        for n in seq:
            if n['fim'] and not any(z['k']==n['k'] and z['v']==n['v'] and z['ini'] and (z['mi'],z['on'])<(n['mi'],n['on']) for z in seq):
                if n['mi']!=a or n['on']!=0: erro(f'c{n["mi"]+(not ana)} {q["nome"]}: ligadura chega na nota {n["k"]} sem ter saído'); continue
                c=[z for z in A if not z['u'] and n['g']['x']-1.5*S<z['a'][0]<n['g']['x'] and abs(z['b'][1]-n['g']['y'])<2.1*hs and z['b'][0]<n['g']['x']+.3*S]
                if c: c[0]['u']=1; feito['ligaduras que continuam']+=1
                else: erro(f'c{n["mi"]+(not ana)} {q["nome"]}: falta a volta da ligadura {n["k"]}')
        # expressão e apojatura: só a conta
    resta=[z for z in A if not z['u']]; w=sum(c['slur'] for q in P for c in q['comp'][a:b])+sum(c['gapo'] for q in P for c in q['comp'][a:b]); feito['ligaduras de expressão e de apojatura']+=w
    if len(resta)==w+sum(q['comp'][a]['vem'] for q in P):     # ligadura de expressão que atravessa a quebra aparece nos dois sistemas
        for z in resta: z['u']=1
if __name__=='__main__': main()
