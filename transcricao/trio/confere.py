"""Lê o PDF pronto e compara com a grade: alturas, acidentes, pausas, compassos e números. Uso: confere.py grade.musicxml pasta "Título" """
import sys,re,collections,pdfplumber
import xml.etree.ElementTree as ET
src,pasta,tit=sys.argv[1:4]; r=ET.parse(src).getroot(); nm={p.get('id'):p.findtext('part-name') for p in r.iter('score-part')}
ST='CDEFGAB'; RT={0xE4E3:'whole',0xE4E4:'half',0xE4E5:'quarter',0xE4E6:'eighth',0xE4E7:'16th'}; HD={0xE0A2,0xE0A3,0xE0A4}; AC={0xE262:'sharp',0xE260:'flat',0xE261:'natural'}
KS={'sharp':[8,5,9,6,3,7,4],'flat':[4,7,3,6,2,5,1]}; bad=0
for part in r.findall('part'):
    inst=nm[part.get('id')]; clef=part.findtext('measure/attributes/clef/sign'); base=30 if clef=='G' else 18; key=int(part.findtext('measure/attributes/key/fifths'))
    X=[]
    for m in part.findall('measure'):
        cur=[]
        for e in m.findall('note'):
            if e.find('rest') is not None: cur.append(('r','R' if len(m.findall('note'))==1 else e.findtext('type'))); continue
            p=e.find('pitch'); h=(int(p.findtext('octave'))*7+ST.index(p.findtext('step'))-base,e.findtext('accidental'),e.findtext('type'))
            if e.find('chord') is not None: cur[-1][1].append(h)
            else: cur.append(('n',[h]))
        X.append([(k,sorted(v,key=lambda h:h[0])) if k=='n' else (k,v) for k,v in cur])
    P=[]; nums=[]
    with pdfplumber.open(f'{pasta}/{tit} - {inst}.pdf') as d:
        for pg in d.pages:
            H=float(pg.height); C=[(ord(c['text']),c['matrix'][4],H-c['matrix'][5],c) for c in pg.chars if 0xE000<=ord(c['text'][0])<0xF000]
            clefs=sorted([c for c in C if c[0] in(0xE050,0xE062)],key=lambda c:c[2]); assert all((c[0]==0xE050)==(clef=='G') for c in clefs)
            L=[l for l in pg.lines]
            for ci,c in enumerate(clefs):
                hl=sorted({round(l['top'],1) for l in L if abs(l['x1']-l['x0'])>500 and abs(l['top']-c[2])<25}); assert len(hl)==5,hl; top,bot=hl[0],hl[-1]; S=bot-top; hs=S/8
                bars=sorted(l['x0'] for l in L if abs(l['x1']-l['x0'])<.01 and abs(min(l['top'],l['bottom'])-top)<.3 and abs(max(l['top'],l['bottom'])-bot)<.3 and l['linewidth']>1.2)
                ed=[]
                for b in bars:
                    if not ed or b-ed[-1]>.5*S: ed.append(b)
                nx=[z for z in C if top-1.29*S<z[2]<bot+1.29*S]; x0=c[1]
                thick=[l for l in L if l['linewidth']>3 and abs((l['top']+l['bottom'])/2-(top+bot)/2)<1 and l['x1']-l['x0']>S]
                first=len(P)==0; prev=x0
                hdr=[z for z in nx if z[0] in AC and z[1]<x0+1.1*S+.31*S*abs(key)]
                got=[round((bot-z[2])/hs) for z in sorted(hdr,key=lambda z:z[1])]; ref=[k-(0 if clef=='G' else 2) for k in KS['sharp' if key>0 else 'flat'][:abs(key)]]
                if got!=ref: print('ARMADURA',inst,got,ref); bad+=1
                num=''.join(q['text'] for q in sorted([q for q in pg.chars if q['x0']<x0+S and top-1.4*S<H-q['matrix'][5]<top-.5*S and q['text'].isdigit()],key=lambda q:q['x0']))
                if len(P): nums.append((int(num or 0),len(P)+1))
                for b in ed:
                    inn=lambda x:prev<x<b
                    hb=[l for l in thick if inn((l['x0']+l['x1'])/2)]
                    if hb:
                        n=int(''.join(str(z[0]-0xE080) for z in sorted(nx,key=lambda z:z[1]) if inn(z[1]) and 0xE080<=z[0]<=0xE089 and z[2]<top)); P+= [[('r','R')]]*n; prev=b; continue
                    ev=[]; acc=[z for z in nx if z[0] in AC and inn(z[1]) and z not in hdr]
                    for z in sorted([z for z in nx if inn(z[1])],key=lambda z:z[1]):
                        if z[0] in RT: ev.append((z[1],'r',RT[z[0]]))
                        elif z[0] in HD:
                            k=(bot-z[2])/hs; assert abs(k-round(k))<.08,k; a=[q for q in acc if abs(q[2]-z[2])<.6 and 0<z[1]-q[1]<.5*S]
                            h=(round(k),AC[a[0][0]] if a else None); [acc.remove(q) for q in a]
                            if ev and ev[-1][1]=='n' and abs(ev[-1][0]-z[1])<1.6: ev[-1][2].append(h)
                            else: ev.append((z[1],'n',[h]))
                    if acc: print('acidente solto',inst,len(P)+1); bad+=1
                    if len(ev)==1 and ev[0][1]=='r' and ev[0][2]=='whole': ev=[(0,'r','R')]
                    P.append([(k,sorted(v) if k=='n' else v) for _,k,v in ev]); prev=b
    Y=[[(k,[h[:2] for h in v]) if k=='n' else (k,v) for k,v in m] for m in X]
    e=[i+1 for i,(a,b) in enumerate(zip(P,Y)) if a!=b and [(k,sorted(v,key=lambda h:h[0])) if k=='n' else (k,v) for k,v in a]!=b]
    print(f'{inst}: PDF {len(P)} compassos, XML {len(Y)}; notas {sum(len(v) for m in Y for k,v in m if k=="n")}; diferentes: {e}; números de compasso ok: {all(a==b for a,b in nums)} ({len(nums)})'); bad+=len(e)+(len(P)!=len(Y))+sum(a!=b for a,b in nums)
    for i in e[:3]: print('   ',i,P[i-1],Y[i-1])
sys.exit(bad>0)
