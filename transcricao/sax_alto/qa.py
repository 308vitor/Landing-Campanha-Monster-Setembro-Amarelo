"""independent check: read the finished Sax Alto PDF back (only what is printed) and compare the sound of
every note with the Sax Tenor of the original MusicXML and with the Sax Alto MusicXML"""
import sys,os,re,collections,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import pdfplumber, xml.etree.ElementTree as ET
import alto
from altopdf import TITLES
HEAD={0xE0A4,0xE0A3,0xE0A2}; ACC={0xE262:1,0xE260:-1,0xE261:0,0xE263:2,0xE264:-2}
ST='CDEFGAB'; SEM=[0,2,4,5,7,9,11]
def read(pdf):
    out=[]; heads=0
    with pdfplumber.open(pdf) as d:
        key=0
        for pn,p in enumerate(d.pages):
            H=p.height
            hor=[l for l in p.lines if abs(l['top']-l['bottom'])<.05 and l['x1']-l['x0']>80]
            ys=sorted({round(l['top'],1) for l in hor}); st=[]
            i=0
            while i+4<len(ys):
                q=ys[i:i+5]; g=[b-a for a,b in zip(q,q[1:])]
                if max(g)-min(g)<.35 and max(g)<9: st.append(q); i+=5
                else: i+=1
            ch=[(ord(c['text'][0]),c['matrix'][4],H-c['matrix'][5],c['matrix'][0]*c['size'] if c['size']<3 else c['size'],c['fontname']) for c in p.chars if 'LivingNota' in c['fontname']]
            for si,q in enumerate(st):
                sp=(q[4]-q[0])/4; lo=(q[4]+st[si+1][0])/2 if si+1<len(st) else 1e9; hi=(q[0]+st[si-1][4])/2 if si else -1e9
                C=[c for c in ch if hi-2.2*sp<c[2]<lo+2.2*sp]
                bars=sorted({round(l['x0'],1) for l in p.lines if abs(l['x0']-l['x1'])<.05 and abs(l['top']-q[0])<.6 and abs(l['bottom']-q[4])<.6})
                bars+= [round(r['x0'],1) for r in p.rects if abs(r['top']-q[0])<.6]
                hs=[c for c in C if c[0] in HEAD]; acc=[c for c in C if c[0] in ACC]
                near=lambda y:min(range(len(st)),key=lambda j:max(st[j][0]-y,y-st[j][4],0))
                hs=[c for c in hs if near(c[2])==si]; acc=[c for c in acc if near(c[2])==si]
                ties=[(max(z[0] for z in c['pts']),max(c['pts'],key=lambda z:z[0])[1]) for c in p.curves if abs((c.get('linewidth') or 0)-.25)<.05]
                yield pn,si,q,sp,bars,hs,acc,C,ties
def main(n):
    t=TITLES[n].replace('/',' - '); base=f'out/{t} - Sax Alto'; msg=[]
    root,dt,names,parts,te,al=alto.load(f'drv/xml/{n}.musicxml')
    want=[]; lm=None
    for m,x,f,beat,d,on in alto.walk(parts[te]):
        if m is not lm: want.append([]); lm=m
        P=alto.pitch(x)
        if P and not alto.isx(x): want[-1].append(alto.midi(*P)-14)            # sound of the tenor part (Bb, octave lower)
    r=ET.fromstring(re.sub(r'<!DOCTYPE[^>]*>','',open(base+'.musicxml',encoding='utf-8').read()).encode())
    assert len(r.findall('part'))==1 and [e.text for e in r.iter('part-name')]==['Sax Alto'],'nome'
    a=r.find('part'); got=[]; lm=None; keyx=[]; f=0; ks=[]
    for m,x,ff,beat,d,on in alto.walk(a):
        if m is not lm: got.append([]); ks.append(ff); lm=m
        P=alto.pitch(x)
        if P and not alto.isx(x): got[-1].append((alto.midi(*P)-9,P))
    if len(want)!=len(got): msg.append('compassos XML')
    for i,(w,g) in enumerate(zip(want,got)):
        for u,v in zip(w,g):
            if (u-v[0]) not in(0,-12): msg.append(f'XML c{i+1} som {u} {v[0]}')
        if len(w)!=len(g): msg.append(f'XML c{i+1} qtd')
    # printed page -> pitches, by bar, with key signature and accidentals exactly as a reader would
    pr=[]; key={}; 
    for pn,si,q,sp,bars,hs,acc,C,ties in read(base+'.pdf'):
        K=lambda y:round((q[4]-y)/(sp/2))
        clef=[c for c in C if c[0]==0xE050][0][1]
        ks0=[]; e=clef+1.088*4*sp
        for c in sorted(acc,key=lambda c:c[1]):
            if abs(c[1]-e)<.3*sp: ks0.append(c); e=c[1]+4*sp*{0xE262:.3,0xE260:.25,0xE261:.227}.get(c[0],.3)
        used={id(c) for c in ks0}; notes=[]
        for h in hs:
            k=K(h[2]); near=[c for c in acc if K(c[2])==k and 0<h[1]-c[1]<sp*4.2 and id(c) not in used]
            # the accidental must have no other head of the same step between
            near=[c for c in near if not any(o is not h and K(o[2])==k and c[1]<o[1]<h[1]-.5 for o in hs)]
            c=max(near,key=lambda c:c[1]) if near else None
            tie=any(-1.2*sp<z[0]-h[1]<2.2*sp and abs((q[4]-z[1])/(sp/2)-k)<2.3 for z in ties)
            notes.append([h[1],k,tie,c])
        ksig=[c for c in acc if not any(n_[3] is c for n_ in notes)]
        fk={}; 
        gl=[]
        for c in sorted(ksig,key=lambda c:c[1]):
            gl.append((c[1],K(c[2])%7,ACC[c[0]]))
        edges=[b for b in bars if b>clef+sp]+[1e9]
        pr.append((pn,si,sorted(notes,key=lambda z:(z[0],z[1])),gl,edges,clef,sp))
    seq=[]; keym={}; last={}; xl=0; bar0=None
    for pn,si,notes,gl,edges,clef,sp in pr:
        # key signature: groups of glyphs
        ev=[(x,'k',(l,v)) for x,l,v in gl]+[(n_[0],'n',n_) for n_ in notes]; 
        cur={}; lastk=-99; st={}; nat=False
        for x,t,v in sorted(ev,key=lambda e:e[0]):
            if t=='k':
                if x-lastk>sp*2.2: cur={}
                if v[1]: cur[v[0]]=v[1]
                lastk=x; keym=cur; st={}; continue
            b=next(i for i,e in enumerate(edges) if x<e-.01); 
            if st.get('b')!=b: st={'b':b}
            k=v[1]; 
            if v[3]: st[k]=ACC[v[3][0]]
            elif k not in st and v[2] and k in last and (pn,si,b)!=bar0: seq.append((12*((k+30)//7+1)+SEM[(k+30)%7]+last[k]-9,pn,si,b,x)); continue
            a_=st.get(k,cur.get(k%7,0)); last=({**last,k:a_} if abs(x-xl)<sp else {k:a_}); xl=x; bar0=(pn,si,b); s=k+30   # bottom line E4 = step 30
            seq.append((12*(s//7+1)+SEM[s%7]+a_-9,pn,si,b,x))
        keyfix=cur
    flat=[y for g in got for y in sorted(v[0] for v in g)]; P=[z[0] for z in seq]
    if sorted(P)!=sorted(flat):
        A,B=collections.Counter(P),collections.Counter(flat); msg.append(f'PDF x XML: impresso {len(P)} xml {len(flat)}; só no PDF {dict(A-B)} só no XML {dict(B-A)}')
    import difflib
    sm=difflib.SequenceMatcher(None,P,[y[0] for g in got for y in g],autojunk=False)
    bad=[(seq[i][1:],P[i:j],k) for t_,i,j,k,l in sm.get_opcodes() if t_!='equal' and i<len(seq)]
    rng=[v[1] for g in got for v in g]; mm=[alto.midi(*p) for p in rng]
    print(f'{n:40} notas {len(P):4} / {len(flat):4}  extensão {min(mm)}-{max(mm)}', 'OK' if not msg else 'ERRO '+'; '.join(msg[:4]), f'| diferenças de ordem {len(bad)}' if bad else '')
    if msg:
        F=[y[0] for g in got for y in g]; i=0
        for key_ in dict.fromkeys(z[1:3] for z in seq):
            z=[y for y in seq if y[1:3]==key_]; A,B=collections.Counter(y[0] for y in z),collections.Counter(F[i:i+len(z)]); i+=len(z)
            if A!=B: print('       pág',key_[0]+1,'sist',key_[1]+1,'impresso',dict(A-B),'xml',dict(B-A),[(y[3],round(y[4])) for y in z if y[0] in A-B])
for n in sys.argv[1:]:
    try: main(n)
    except Exception as e: import traceback; print(n,'FALHA',repr(e)); traceback.print_exc()
