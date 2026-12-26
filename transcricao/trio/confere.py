"""Lê o PDF pronto e compara com a grade: alturas, acidentes, pausas, compassos, números, armaduras, pontos, articulações,
ritornelos, casas, segno/coda, dinâmica e ligaduras. Uso: confere.py grade.musicxml pasta "Título" """
import sys,re,collections,pdfplumber
import xml.etree.ElementTree as ET
src,pasta,tit=sys.argv[1:4]; GRADE='--grade' in sys.argv; r=ET.parse(src).getroot(); nm={p.get('id'):p.findtext('part-name') for p in r.iter('score-part')}
ST='CDEFGAB'; RT={0xE4E3:'whole',0xE4E4:'half',0xE4E5:'quarter',0xE4E6:'eighth',0xE4E7:'16th'}; HD={0xE0A2,0xE0A3,0xE0A4}; AC={0xE262:'sharp',0xE260:'flat',0xE261:'natural',0xE263:'double-sharp',0xE264:'flat-flat'}
MK={0xE4A2:'stac',0xE4A3:'stac',0xE4A0:'acc',0xE4A1:'acc',0xE4A4:'ten',0xE4A5:'ten',0xE4C0:'ferm',0xE5D4:'doit',0xE5D7:'fall',0xE5D9:'fall',0xE4AC:'marc',0xE4AD:'marc',0xE566:'trin',0xE047:'segno',0xE048:'coda',0xE536:'sf',0xE539:'sfz'}
def paginas(d,idx,np):
    """páginas do PDF; na grade (--grade), só as pautas da parte idx, ampliadas para a pauta das partes (22)"""
    if not GRADE: yield from d.pages; return
    from types import SimpleNamespace as NS
    for pg in d.pages:
        H=float(pg.height); cl=sorted([c for c in pg.chars if ord(c['text'][0]) in(0xE050,0xE062)],key=lambda c:H-c['matrix'][5]); assert len(cl)%np==0
        L=sorted(round(l['top'],2) for l in pg.lines if l['x1']-l['x0']>400); assert len(L)==5*len(cl),(len(L),len(cl)); T=[(L[i],L[i+4]) for i in range(0,len(L),5)]; S=T[0][1]-T[0][0]; k=22/S
        dele=lambda a,b:min(range(len(T)),key=lambda i:max(T[i][0]-b,a-T[i][1],0))%np==idx      # pauta mais próxima
        def z(o,**m): o=dict(o); o.update({q:o[q]*k for q in('x0','x1','top','bottom','width','height','size','linewidth') if isinstance(o.get(q),(int,float))}); o.update(m); return o
        ch=[z(c,matrix=(*c['matrix'][:4],c['matrix'][4]*k,c['matrix'][5]*k)) for c in pg.chars if dele(H-c['matrix'][5],H-c['matrix'][5])]
        yield NS(height=H*k,chars=ch,lines=[z(l) for l in pg.lines if dele(l['top'],l['bottom'])],curves=[z(c) for c in pg.curves if dele(c['top'],c['bottom'])])
ARC=[0,0]; NP=len(nm)
KS={'sharp':[8,5,9,6,3,7,4],'flat':[4,7,3,6,2,5,1]}; bad=0
for idx,part in enumerate(r.findall('part')):
    inst=nm[part.get('id')]; clef=part.findtext('measure/attributes/clef/sign'); base=30 if clef=='G' else 18; key0=int(part.findtext('measure/attributes/key/fifths'))
    X=[]; Z=[]; AP=[]; AL=[]; kc={}; lig=0; EX=[]; ab=False; oit=0; OIT=0; OITP=0       # EX[i]: há ligadura de expressão aberta ao entrar no compasso i
    for mi,m in enumerate(part.findall('measure')):
        cur=[]; z=collections.Counter(); Z.append(z); EX.append(ab)
        for e in m.iter('slur'): ab=e.get('type')=='start'
        if mi and m.find('attributes/key') is not None: kc[mi]=int(m.findtext('attributes/key/fifths'))
        for q,t in(('staccato','stac'),('accent','acc'),('tenuto','ten'),('fermata','ferm'),('doit','doit'),('falloff','fall'),('segno','segno'),('coda','coda'),('sf','sf'),('sfz','sfz'),('strong-accent','marc'),('trill-mark','trin'),('accidental-mark','ac.trin')): z[t]=sum(1 for _ in m.iter(q))
        z['pontos']=sum(len(e.findall('dot')) for e in m.findall('note')); z['rit']=sum(1 for _ in m.iter('repeat')); z['casa']=sum(1 for e in m.iter('ending') if e.get('type')=='start')
        z['quialt']=sum(1 for e in m.iter('tuplet') if e.get('type')=='start'); z['caixa']=sum(1 for _ in m.iter('rehearsal'))
        lig+=sum(1 for e in m.iter('tie') if e.get('type')=='start')+sum(1 for e in m.iter('slur') if e.get('type')=='start')
        AP.append([])
        for e in m:
            if e.find('direction-type/octave-shift') is not None: oit=-7 if e.find('direction-type/octave-shift').get('type')=='down' else 0; OIT+=oit<0
            if e.tag!='note': continue
            if e.find('grace') is not None: p=e.find('pitch'); AP[-1].append((int(p.findtext('octave'))*7+ST.index(p.findtext('step'))-base+oit,e.findtext('accidental'))); lig+=1; continue
            if e.find('rest') is not None: cur.append(('r','R' if len(m.findall('note'))==1 else e.findtext('type'))); continue
            p=e.find('pitch'); h=(int(p.findtext('octave'))*7+ST.index(p.findtext('step'))-base+oit,e.findtext('accidental'),e.findtext('type'))
            if e.find('chord') is not None: cur[-1][1].append(h)
            else: cur.append(('n',[h]))
        X.append([(k,sorted(v,key=lambda h:h[0])) if k=='n' else (k,v) for k,v in cur])
    P=[]; nums=[]; Q=[]; arcos=0; cortes=0; cortesia=[]
    with pdfplumber.open(f"{pasta}/{tit} - {'Grade' if GRADE else inst}.pdf") as d:
        for pg in paginas(d,idx,NP):
            H=float(pg.height); C=[(ord(c['text']),c['matrix'][4],H-c['matrix'][5],c) for c in pg.chars if 0xE000<=ord(c['text'][0])<0xF000]
            clefs=sorted([c for c in C if c[0] in(0xE050,0xE062)],key=lambda c:c[2]); assert all((c[0]==0xE050)==(clef=='G') for c in clefs)
            L=[l for l in pg.lines]; cir=[c for c in pg.curves if c['fill'] and 1.5<c['width']<3.2 and abs(c['width']-c['height'])<.1]
            OITP+=len(re.findall('8va',''.join(c['text'] for c in pg.chars)))
            arcos+=sum(1 for c in pg.curves if c['fill'] and c['stroke'] and c['width']>4)
            for ci,c in enumerate(clefs):
                hl=sorted({round(l['top'],1) for l in L if abs(l['x1']-l['x0'])>500 and abs(l['top']-c[2])<25}); assert len(hl)==5,hl; top,bot=hl[0],hl[-1]; S=bot-top; hs=S/8; lim=.1135*S          # lim: ponto de aumento (menor) x ponto de ritornelo (maior)
                bars=sorted(l['x0'] for l in L if abs(l['x1']-l['x0'])<.01 and abs(min(l['top'],l['bottom'])-top)<.3 and abs(max(l['top'],l['bottom'])-bot)<.3 and l['linewidth']>.055*S)
                ed=[]
                for b in bars:
                    if not ed or b-ed[-1]>.5*S: ed.append(b)
                nx=[z for z in C if top-1.29*S<z[2]<bot+1.29*S]; x0=c[1]; mini=[z for z in nx if z[0] in HD|set(AC) and z[3]['size']<.7*S]; nx=[z for z in nx if z not in mini]; ig=[(q['matrix'][4],H-q['matrix'][5]) for q in pg.chars if q['text']=='=']; mini=[z for z in mini if not any(0<x-z[1]<.8*S and abs(y-z[2])<.3*S for x,y in ig)]   # só as apojaturas: a semínima de "= 115" é andamento
                thick=[l for l in L if l['linewidth']>3 and abs((l['top']+l['bottom'])/2-(top+bot)/2)<1 and l['x1']-l['x0']>S]
                first=len(P)==0; prev=x0; key=max([(i,k) for i,k in kc.items() if i<=len(P)],default=(0,key0))[1]
                hdr=[z for z in nx if z[0] in AC and z[1]<x0+1.1*S+(.31 if key<0 or abs(key)<4 else .29)*S*abs(key)]
                got=[round((bot-z[2])/hs) for z in sorted(hdr,key=lambda z:z[1])]; ref=[k-(0 if clef=='G' else 2) for k in KS['sharp' if key>0 else 'flat'][:abs(key)]]
                if got!=ref: print('ARMADURA',inst,got,ref); bad+=1
                num=''.join(q['text'] for q in sorted([q for q in pg.chars if q['x0']<x0+S and top-1.4*S<H-q['matrix'][5]<top-.5*S and q['text'].isdigit()],key=lambda q:q['x0']))
                if len(P) and not(GRADE and idx): nums.append((int(num or 0),len(P)+1-(part.find('measure').get('implicit')=='yes')))
                txt=[q for q in pg.chars if ord(q['text'][0])<0xE000]; ini=len(P); sobra=[]; cortes+=bool(ini and EX[ini])
                if ini and any(h[0]=='n' for h in X[ini][:1]) and any(e.get('type')=='stop' for e in part.findall('measure')[ini].find('note').iter('tie')): cortes+=sum(1 for e in part.findall('measure')[ini].findall('note')[:len(X[ini][0][1])] for t in e.findall('tie') if t.get('type')=='stop')
                cy=[q[2]+(-S/4 if clef=='G' else S/4) for q in clefs]; perto=lambda y:min(range(len(cy)),key=lambda i:abs(cy[i]-y))==ci   # sinal pertence à pauta mais próxima
                def marcas(a,b):
                    z=collections.Counter(MK[q[0]] for q in C if q[0] in MK and a<q[1]+(.7*S if q[0] in(0xE047,0xE048) else 0)<b and perto(q[2]))
                    for q in cir:
                        x=(q['x0']+q['x1'])/2; y=(q['top']+q['bottom'])/2
                        if a-.8*S*(q['width']>lim)<x<b and perto(y) and q['width']<=lim: z['pontos']+=1
                    return z
                for b in ed:
                    inn=lambda x:prev<x<b
                    hb=[l for l in thick if inn((l['x0']+l['x1'])/2)]
                    if hb:
                        n=int(''.join(str(z[0]-0xE080) for z in sorted(nx,key=lambda z:z[1]) if inn(z[1]) and 0xE080<=z[0]<=0xE089 and z[2]<top)); P+= [[('r','R')]]*n; Q.append((len(P)-n,n,marcas(prev,b))); prev=b; continue
                    ev=[]; acc=[z for z in nx if z[0] in AC and inn(z[1]) and z not in hdr]
                    for z in sorted([z for z in nx if inn(z[1])],key=lambda z:z[1]):
                        if z[0] in RT: ev.append((z[1],'r',RT[z[0]]))
                        elif z[0] in HD:
                            k=(bot-z[2])/hs; assert abs(k-round(k))<.08,k; a=[q for q in acc if abs(q[2]-z[2])<.6 and 0<z[1]-q[1]<.62*S]
                            h=(round(k),AC[a[0][0]] if a else None); [acc.remove(q) for q in a]
                            if ev and ev[-1][1]=='n' and abs(ev[-1][0]-z[1])<1.6: ev[-1][2].append(h)
                            else: ev.append((z[1],'n',[h]))
                    if not ev: continue                       # começo de ritornelo no início do sistema
                    if acc:
                        k=kc.get(len(P)); w=[round((bot-z[2])/hs) for z in sorted(acc,key=lambda z:z[1])]
                        if k is None or w!=[q-(0 if clef=='G' else 2) for q in KS['sharp' if k>0 else 'flat'][:abs(k)]]: print('acidente solto',inst,len(P)+1,w); bad+=1
                    if len(ev)==1 and ev[0][1]=='r' and ev[0][2]=='whole': ev=[(0,'r','R')]
                    mp=sorted([z for z in mini if inn(z[1]) and (P or z[1]>ev[0][0])],key=lambda z:z[1])
                    AL.append((len(P),[(round((bot-z[2])/hs),next((AC[q[0]] for q in mp if q[0] in AC and abs(q[2]-z[2])<.6 and 0<z[1]-q[1]<.4*S),None)) for z in mp if z[0] in HD]))
                    P.append([(k,sorted(v) if k=='n' else v) for _,k,v in ev]); mk=marcas(prev,b); mk['ac.trin']=sum(1 for q in mp if q[0] in AC and not any(z[0] in HD and abs(q[2]-z[2])<.6 and 0<z[1]-q[1]<.4*S for z in mp)); Q.append((len(P)-1,1,mk)); prev=b
                f=sorted([z for z in nx if z[0] in AC and z[1]>prev],key=lambda z:z[1])
                k=kc.get(len(P)); w=[round((bot-z[2])/hs) for z in f]
                if w!=([q-(0 if clef=='G' else 2) for q in KS['sharp' if k>0 else 'flat'][:abs(k)]] if k else []): print('armadura de aviso',inst,len(P)+1,w); bad+=1
                rd=sum(1 for q in cir if q['width']>lim and top<(q['top']+q['bottom'])/2<bot)
                er=sum(Z[i]['rit'] for i in range(ini,len(P)))
                if rd!=2*er: print('ritornelo',inst,ini+1,rd,er); bad+=1
                cs=sum(1 for q in txt if q['text']=='.' and top-1.9*S<H-q['matrix'][5]<top-.2*S and any(t['text'].isdigit() and -.6*S<t['x0']-q['x0']<0 and abs(t['bottom']-q['bottom'])<1 for t in txt) and q['x0']>x0+.5*S)
                ec=sum(Z[i]['casa'] for i in range(ini,len(P)))
                if cs!=ec: print('casa',inst,ini+1,cs,ec); bad+=1
    for i,n,z in Q:
        w=collections.Counter()
        for m in Z[i:i+n]: w+=collections.Counter({k:v for k,v in m.items() if k not in('rit','casa','quialt','caixa')})
        # cada nota de um acorde tem ponto; a articulação é uma por acorde
        if +w!=+z: print('sinais',inst,i+1,'PDF',dict(+z),'XML',dict(+w)); bad+=1
    if GRADE: ARC[0]+=arcos; ARC[1]+=lig+cortes; print(f'{inst}: sinais conferidos')      # entre duas pautas não dá para saber de quem é o arco: confere a soma
    elif arcos!=lig+cortes: print('ligaduras',inst,arcos,lig,cortes); bad+=1
    else: print(f'{inst}: {lig} ligaduras e todos os sinais conferidos')
    ea=[i+1 for i,a in AL if a!=AP[i]]; bad+=len(ea)
    if any(AP) or ea: print(f'{inst}: {sum(map(len,AP))} apojaturas; diferentes: {ea}')
    Y=[[(k,[h[:2] for h in v]) if k=='n' else (k,v) for k,v in m] for m in X]
    e=[i+1 for i,(a,b) in enumerate(zip(P,Y)) if a!=b and [(k,sorted(v,key=lambda h:h[0])) if k=='n' else (k,v) for k,v in a]!=b]
    if OIT and OITP<OIT: print(inst,'8va no PDF',OITP,'no XML',OIT); bad+=1
    print(f'{inst}: PDF {len(P)} compassos, XML {len(Y)}; notas {sum(len(v) for m in Y for k,v in m if k=="n")}; diferentes: {e}; números de compasso ok: {all(a==b for a,b in nums)} ({len(nums)})'); bad+=len(e)+(len(P)!=len(Y))+sum(a!=b for a,b in nums)
    for i in e[:3]: print('   ',i,P[i-1],Y[i-1])
if GRADE: print('ligaduras na grade:',ARC[0],'esperadas:',ARC[1]); bad+=ARC[0]!=ARC[1]
sys.exit(bad>0)
