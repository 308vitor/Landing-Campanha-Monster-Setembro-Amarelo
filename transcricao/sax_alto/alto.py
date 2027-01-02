"""Sax Tenor (part of the Notion score, MusicXML) -> Sax Alto.
Usage: alto.py in.musicxml out.musicxml

* The alto keeps the SAME SOUNDING pitch as the tenor: written a P4 lower, key +1 sharp
  (8 sharps are written as 4 flats).
* A motif is played an octave up (written a P5 higher than the tenor) when its low notes weigh too
  much on the alto; nothing may leave the range Bb3-F6; changes happen at rests or wide leaps and
  equal motifs always get the same octave (see decide()).
* When the score already has an alto part made by the arranger, its octaves are copied.
* Conducting cues (x noteheads) are not transposed.
"""
import sys, re
import xml.etree.ElementTree as ET
STEPS='CDEFGAB'; SEMI=dict(C=0,D=2,E=4,F=5,G=7,A=9,B=11); HIGH=89
rng=lambda *R:{str(i) for a,b in R for i in range(a,b+1)}
# parts already approved by the arranger: bars that go up
APPROVED={'mundo vai':set(),'ameaca':rng((60,68)),'medley e o tchan':rng((59,61),(74,75),(344,345),(348,349),(352,353))}
SHARPS,FLATS='FCGDAEB','BEADGCF'
def midi(step,alter,octv): return 12*(octv+1)+SEMI[step]+alter
def key_alter(f,step): return 1 if f>0 and step in SHARPS[:f] else -1 if f<0 and step in FLATS[:-f] else 0
def alto_key(f): return f+1 if f+1<=7 else f+1-12
def pitch(n):
    p=n.find('pitch')
    return None if p is None else (p.findtext('step'),int(float(p.findtext('alter') or 0)),int(p.findtext('octave')))
def isx(n): return (n.findtext('notehead') or '')=='x' or n.find('unpitched') is not None
def load(path):
    raw=open(path,encoding='utf-8-sig').read(); dt=re.search(r'<!DOCTYPE[^>]*>',raw)
    root=ET.fromstring(re.sub(r'<!DOCTYPE[^>]*>','',raw).encode()); names={s.get('id'):(s.findtext('part-name') or '') for s in root.iter('score-part')}
    parts={p.get('id'):p for p in root.findall('part')}
    al=[i for i in names if 'alto' in names[i].lower()]; te=[i for i in names if i not in al and 'sax' in names[i].lower()] or [i for i in names if i not in al][:1]
    return root,(dt.group(0) if dt else ''),names,parts,te[0],(al[0] if al else None)
def walk(part):
    """yield (measure, note, fifths, beat duration, duration, onset in beats)"""
    div=1;bt=4;f=0
    for m in part.findall('measure'):
        t=last=0
        for e in m:
            if e.tag=='attributes':
                if e.find('divisions') is not None: div=int(e.findtext('divisions'))
                if e.find('key/fifths') is not None: f=int(e.findtext('key/fifths'))
                if e.find('time') is not None: bt=int(e.findtext('time/beat-type'))
            elif e.tag in('backup','forward'): t+=int(e.findtext('duration'))*(1 if e.tag=='forward' else -1)
            elif e.tag=='note':
                d=int(e.findtext('duration') or 0); b=div*4/bt
                if e.find('chord') is None: last=t; t+=d
                yield m,e,f,b,d,last/b
def cost(m):
    """discomfort of a written note for a section player (fitted to the arranger's own alto parts)"""
    return 6 if m==58 else 4 if m==59 else 0 if m<82 else 1 if m<85 else 3 if m<87 else 9 if m<=HIGH else 0
def units_of(part):
    """streams (one per voice) of units: notes not separated by a rest of half a beat or more"""
    V={};mi=-1;lm=None
    for m,n,f,beat,d,on in walk(part):
        if m is not lm: mi+=1;lm=m
        V.setdefault(n.findtext('voice') or '1',[]).append((m,n,beat,d,on,mi))
    for v,L in V.items():
        U=[];gap=9;pm=None;long=False
        for m,n,beat,d,on,mi in L:
            if pm is not None and mi>pm+1: gap=9
            pm=mi
            if n.find('rest') is not None: gap+=4 if n.find('rest').get('measure')=='yes' else d/beat
            elif pitch(n) and not isx(n):
                chord=U and U[-1]['notes'][-1][3]==(mi,on)
                if not U or gap>=.49 or (long and not chord and not any(t.get('type')=='stop' for t in n.findall('tie'))): U.append(dict(gap=gap,notes=[]))
                U[-1]['notes'].append((midi(*pitch(n))-5,n,m.get('number'),(mi,on))); gap=0; long=d/beat>=2
        yield U
def decide(U,fixed=None):
    """dynamic programming over the units of one voice: stay (same sounding pitch as the tenor) or go up"""
    def feasible(v): return min(v)>=58,max(v)+12<=HIGH
    # units that fit neither way are cut into beats, half beats, notes
    todo=U;U=[]
    for u in todo:
        def cut(u,lev):
            if any(feasible([x[0] for x in u['notes']])) or lev>3: return [u]
            key=[lambda x:(x[3][0],int(x[3][1]+.001)),lambda x:(x[3][0],int(x[3][1]*2+.001)),lambda x:x[3]][min(lev-1,2)]; out=[]
            for x in u['notes']:
                if not out or key(out[-1]['notes'][-1])!=key(x): out.append(dict(gap=0 if out else u['gap'],notes=[]))
                out[-1]['notes'].append(x)
            return [z for q in out for z in cut(q,lev+1)]
        U+=cut(u,1)
    seq=[tuple(x[0] for x in u['notes']) for u in U]
    if fixed is not None:      # octaves already approved by the arranger, bar numbers
        return U,[(u['notes'][0][2] in fixed) or min(v)<58 for u,v in zip(U,seq)]
    def trans(i,a,b):
        if a==b: return 0
        if U[i]['gap']>=2: return 1
        A,B=U[i-1]['notes'],U[i]['notes']; p=max(x[0] for x in A if x[3]==A[-1][3]); q=max(x[0] for x in B if x[3]==B[0][3]); return 1+(.5 if U[i]['gap']>=.49 else 1)*max(0,abs((q+12*b)-(p+12*a))-abs(q-p))
    def run(force):
        best={0:(0,[]),1:(1e9,[])}
        for i,v in enumerate(seq):
            lo,hi=feasible(v); g=sum(map(cost,v))-sum(cost(x+12) for x in v)-.6*len(v)
            if max(v)+12>86 and lo: g=min(g,-5)
            node={0:0 if lo else 1e6,1:-g if hi else 1e6}
            if v in force: node[1-force[v]]+=1e5
            best={b:min(((best[a][0]+(trans(i,a,b) if i else 0)+node[b],best[a][1]+[b]) for a in(0,1)),key=lambda z:z[0]) for b in(0,1)}
        return min(best.values(),key=lambda z:z[0])
    force={}
    c,S=run(force)
    for v in sorted(set(seq),key=lambda v:-len(v)):       # the same motif always gets the same octave
        st={S[i] for i,w in enumerate(seq) if w==v}
        if len(st)>1:
            A={b:run({**force,v:b}) for b in(0,1)}; b=min(A,key=lambda b:A[b][0]); force[v]=b; c,S=A[b]
    return U,S
def plan(part,arranger=None,fixed=None):
    """id(note) -> dict(ds, dm, step, alter, oct, fifths, need)"""
    up={};rep=[];nu=0
    given={}
    if arranger is not None:
        a=[n for m,n,f,*_ in walk(part) if pitch(n) and not isx(n)]; b=[n for m,n,f,*_ in walk(arranger) if pitch(n) and not isx(n)]
        assert len(a)==len(b),(len(a),len(b))
        for x,y in zip(a,b):
            d=midi(*pitch(y))-midi(*pitch(x)); assert d in(-5,7),(d,pitch(x),pitch(y)); given[id(x)]=d==7
    for U in units_of(part):
        if given: S=None
        else: U,S=decide(U,fixed)
        nu+=len(U)
        for i,u in enumerate(U):
            for x in u['notes']: up[id(x[1])]=given[id(x[1])] if given else bool(S[i])
            if up[id(u['notes'][0][1])]: rep.append((u['notes'][0][2],u['notes'][-1][2]))
    out={};state={};last=None
    for m,n,f,_,_,_ in walk(part):
        if m is not last: state={};last=m
        P=pitch(n)
        if P is None: continue
        g=alto_key(f)
        if isx(n): out[id(n)]=dict(ds=0,dm=0,step=P[0],alter=key_alter(g,P[0]),oct=P[2],fifths=g,need=False,x=True); continue
        ds=(4 if up[id(n)] else -3)+(1 if g!=f+1 else 0); dm=7 if up[id(n)] else -5
        i=STEPS.index(P[0])+ds; st,oc=STEPS[i%7],P[2]+i//7; al=midi(*P)+dm-midi(st,0,oc)
        tied=any(t.get('type')=='stop' for t in n.findall('tie'))
        need=al!=state.get((st,oc),key_alter(g,st)) and not tied
        if not tied or al==state.get((st,oc),key_alter(g,st)): state[(st,oc)]=al
        out[id(n)]=dict(ds=ds,dm=dm,step=st,alter=al,oct=oc,fifths=g,need=need,x=False)
    return out,rep,nu
NAMES={-2:'flat-flat',-1:'flat',0:'natural',1:'sharp',2:'double-sharp'}
ORDER=('grace','cue','chord','pitch','unpitched','duration','tie','instrument','voice','type','dot')
def apply(part,info):
    f=None
    for m in part.findall('measure'):
        for k in m.iter('key'): k.find('fifths').text=str(alto_key(int(k.findtext('fifths'))))
        for tr in m.iter('transpose'):
            tr.find('diatonic').text='-5'; tr.find('chromatic').text='-9'
            if tr.find('octave-change') is not None: tr.remove(tr.find('octave-change'))
        for n in m.findall('note'):
            i=info.get(id(n)); p=n.find('pitch')
            if i is None or p is None: continue
            p.find('step').text=i['step']; p.find('octave').text=str(i['oct']); al=p.find('alter')
            if al is not None: p.remove(al)
            if i['alter']: al=ET.Element('alter'); al.text=str(i['alter']); p.insert(1,al)
            acc=n.find('accidental'); show=i.get('show',i['need'] or (acc is not None and not i['x']))
            if acc is not None: n.remove(acc)
            if show:
                acc=ET.Element('accidental'); acc.text=NAMES[i['alter']]
                n.insert(max([j+1 for j,c in enumerate(n) if c.tag in ORDER] or [0]),acc)
            if not i['x'] and i['ds']!=0:       # let the notation program choose stems again
                for s in n.findall('stem'): n.remove(s)
def approved(path):
    import unicodedata,os
    k=unicodedata.normalize('NFKD',os.path.basename(path)).encode('ascii','ignore').decode().lower().replace('_',' ')
    return next((v for a,v in APPROVED.items() if k.startswith(a)),None)
def finish(root,doctype,pid,path):
    for p in root.findall('part'):
        if p.get('id')!=pid: root.remove(p)
    pl=root.find('part-list')
    for e in list(pl):
        if e.tag=='part-group' or (e.tag=='score-part' and e.get('id')!=pid): pl.remove(e)
    sp=pl.find('score-part'); sp.find('part-name').text='Sax Alto'
    for t in('part-abbreviation',):
        if sp.find(t) is not None: sp.find(t).text='A. Sax'
    for t in('part-name-display','part-abbreviation-display'):
        if sp.find(t) is not None: sp.remove(sp.find(t))
    for t in('instrument-name','instrument-sound'):      # the name Notion itself writes in the band's alto parts
        for e in sp.iter(t): e.text='Sax alto (orq.)'
    for e in sp.iter('midi-program'): e.text='66'
    for e in [*root.iter('credit-words'),*root.iter('words')]:
        if e.text: e.text=re.sub(r'sax\s*tenor','Sax Alto',e.text,flags=re.I)
    wt=root.find('work/work-title')
    if wt is not None and wt.text: wt.text=re.sub(r'\s*-\s*(Grade|Sax Tenor|Sax)\s*$','',wt.text)
    open(path,'w',encoding='utf-8').write('<?xml version="1.0" encoding="UTF-8"?>\n'+(doctype+'\n' if doctype else '')+ET.tostring(root,encoding='unicode'))
if __name__=='__main__':
    root,dt,names,parts,te,al=load(sys.argv[1]); info,rep,n=plan(parts[te],parts.get(al),approved(sys.argv[1]))
    apply(parts[te],info); finish(root,dt,te,sys.argv[2]); print(sys.argv[2],n,'frases,',len(rep),'uma oitava acima',rep)
