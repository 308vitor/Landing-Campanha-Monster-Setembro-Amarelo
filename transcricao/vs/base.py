"""Áudio da base (piano elétrico, guitarra, baixo, bateria) tirado do MusicXML pronto, com o fluidsynth.
base.py grade.musicxml pasta [segundos antes do primeiro tempo]  -> pasta/{piano,guitarra,wah,baixo,bateria}.wav e .mid, um por timbre
Lê ligaduras, dinâmica, acento, staccato, nota-fantasma, cabeça em x (abafada), glissando, queda, apojatura e o texto "deixa soar" (pedal).
Guitarra: do texto "wah..." até "...limpo" sai num arquivo separado, para receber o filtro."""
import sys,subprocess,os,numpy as np,mido,zlib
import xml.etree.ElementTree as ET
from fractions import Fraction as Fr
from concurrent.futures import ThreadPoolExecutor
src,dst,pre=sys.argv[1],sys.argv[2],float(sys.argv[3]) if len(sys.argv)>3 else 0; SF='/usr/share/sounds/sf3/MuseScore_General_Full.sf3'; PPQ=480; SR=44100
ST={'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}; KIT={'F4':36,'C5':38,'G5':42,'D4':44,'F5':51,'A5':49,'E5':50,'D5':47,'A4':43}      # bateria: linha da pauta -> nota GM; G5 com bolinha é o chimbal aberto
DIN={'pp':46,'p':58,'mp':68,'mf':80,'f':96,'ff':112}
def eventos(part):
    div=1; tr=0; q0=Fr(0); ev=[]; din=[(Fr(-1),80)]; pend={}; seg=[]; txt=[]
    for mi,m in enumerate(part.findall('measure')):
        t=Fr(0); mx=Fr(0); ult=Fr(0)
        for e in m:
            if e.tag=='attributes':
                div=int(e.findtext('divisions') or div)
                if e.find('transpose') is not None: tr=int(e.findtext('transpose/chromatic') or 0)+12*int(e.findtext('transpose/octave-change') or 0)
            elif e.tag=='backup': t-=Fr(int(e.findtext('duration')),div)
            elif e.tag=='direction':
                for d in e.iter('dynamics'): din.append((q0+t,DIN[d[0].tag]))
                for w in e.iter('words'): txt.append((q0+t,mi,w.text))
            elif e.tag=='note':
                g=e.find('grace') is not None; d=Fr(0) if g else Fr(int(e.findtext('duration')),div); ac=e.find('chord') is not None; on=ult if ac else t; ult=on; v=(e.findtext('staff'),e.findtext('voice'))
                if e.find('rest') is None:
                    p=e.find('pitch'); n=(ST[p.findtext('step')]+int(p.findtext('alter') or 0)+12*(int(p.findtext('octave'))+1)+tr) if p is not None else KIT[e.findtext('unpitched/display-step')+e.findtext('unpitched/display-octave')]+4*(e.find('notations/technical/harmonic') is not None)
                    h=e.find('notehead'); T=[x.get('type') for x in e.findall('tie')]
                    if 'stop' in T and (v,n) in pend: z=pend.pop((v,n)); z['d']+=d
                    else:
                        z=dict(q=q0+on,d=d,n=n,x=h is not None and h.text=='x',G=h is not None and h.get('parentheses')=='yes',g=g,v=v,mi=mi,art={x.tag for x in e.iter() if x.tag in('staccato','accent','tenuto','strong-accent','falloff','slide','glissando')},gl=any(x.get('type')=='start' for x in list(e.iter('slide'))+list(e.iter('glissando')))); ev.append(z)
                    if 'start' in T: pend[(v,n)]=z
                    if 'stop' in T and any(x.tag=='falloff' for x in e.iter()): z['art'].add('falloff')
                if not ac: t+=d; mx=max(mx,t)
        q0+=mx
    din.sort(key=lambda x:x[0]); ev.sort(key=lambda z:(z['q'],not z['g']))
    for z in ev: z['vel']=[v for q,v in din if q<=z['q']][-1]
    return ev,txt
def grava(nome,ev,prog,kit=False,curto=False,pedal=()):
    """um .mid por timbre; volta o .wav estéreo"""
    r=np.random.default_rng(zlib.crc32(nome.encode())); M=mido.MidiFile(ticks_per_beat=PPQ); tk=mido.MidiTrack(); M.tracks.append(tk); L=[]; ch=9 if kit else 0; s2t=lambda s:int(round(s*BPM/60*PPQ))
    at=lambda q:s2t(pre)+int(round(float(q)*PPQ))
    L+=[(0,0,mido.MetaMessage('set_tempo',tempo=mido.bpm2tempo(BPM))),(0,0,mido.Message('program_change',channel=ch,program=prog))]
    if not kit: L+=[(0,1,mido.Message('control_change',channel=ch,control=c,value=v)) for c,v in((101,0),(100,0),(6,12),(38,0))]
    for a,b in pedal: L+=[(at(a),1,mido.Message('control_change',channel=ch,control=64,value=127)),(at(b),0,mido.Message('control_change',channel=ch,control=64,value=0))]
    for i,z in enumerate(ev):
        v=z['vel']+(14 if 'accent' in z['art'] else 18 if 'strong-accent' in z['art'] else 0)-(8 if z['g'] else 0); v=v*(.5 if z['G'] else 1); v=v*(.62 if z['x'] and not kit else 1)+r.normal(0,2.2); v=int(np.clip(v,8,125))
        a=at(z['q'])+int(r.normal(0,1.6)); d=float(z['d'])
        if z['g']: a-=s2t(.07); b=a+s2t(.075)
        elif kit: b=a+s2t(.12 if z['n'] not in(46,49,51) else max(.12,min(1.6,d*60/BPM)))
        elif curto or z['x']: b=a+s2t(.055)
        else: b=a+max(s2t(.06),int(d*PPQ*(.5 if 'staccato' in z['art'] else .93))) 
        a=max(a,1); L+=[(a,3,mido.Message('note_on',channel=ch,note=z['n'],velocity=v)),(b,2,mido.Message('note_off',channel=ch,note=z['n'],velocity=0))]
        if not kit and z['gl']:                      # glissando: desliza no último terço até a próxima nota
            n=next((w for w in ev[i+1:] if w['q']>z['q'] and w['v']==z['v']),None)
            if n:
                e=at(n['q']); c=a+int((e-a)*.6)
                for k in range(13): L.append((c+int((e-14-c)*k/12),1,mido.Message('pitchwheel',channel=ch,pitch=int(np.clip((n['n']-z['n'])*k/12/12,-1,1)*8191))))
                L.append((e-8,1,mido.Message('pitchwheel',channel=ch,pitch=0)))
        if not kit and 'falloff' in z['art']:
            c=b-s2t(.13)
            for k in range(10): L.append((c+int((b-c)*k/9),1,mido.Message('pitchwheel',channel=ch,pitch=int(-5*k/9/12*8191))))
            L.append((b+8,0,mido.Message('pitchwheel',channel=ch,pitch=0)))
    L.sort(key=lambda x:(x[0],x[1])); p=0
    for t,_,m in L: m.time=max(0,t-p); p=max(p,t); tk.append(m)
    f=f'{dst}/{nome}'; M.save(f+'.mid'); q=subprocess.run(['fluidsynth','-ni','-q','-g','0.5','-r',str(SR),'-R','0','-C','0','-O','float','-F',f+'.wav',SF,f+'.mid'],capture_output=True,text=True); return nome,len(ev),q.returncode,q.stderr[-200:]
r=ET.parse(src).getroot(); BPM=float(r.find('.//sound[@tempo]').get('tempo')); P={s.findtext('part-name'):r.find(f"part[@id='{s.get('id')}']") for s in r.iter('score-part')}
if __name__=='__main__':
    os.makedirs(dst,exist_ok=True); job=[]
    ep,tx=eventos(P['Piano']); ped=[(q,min(z['q'] for z in ep if z['mi']>=mi+2)) for q,mi,w in tx if w and 'deixa soar' in w.lower()]; print('pedal',[(float(x),float(y)) for x,y in ped])
    job.append(('piano',ep,4,False,False,ped))
    eg,tg=eventos(P['Guitarra']); T=[]
    for q,_,w in sorted((x for x in tg if x[2]),key=lambda x:x[0]):
        if 'wah' in w.lower() and not(T and T[-1][1]==1e9): T.append([q,1e9])
        elif 'limpo' in w.lower() and T: T[-1][1]=min(T[-1][1],q)
    wah=lambda z:any(a<=z['q']<b for a,b in T)
    job+=[(n,e,27) for n,e in(('wah',[z for z in eg if wah(z)]),('guitarra',[z for z in eg if not wah(z)])) if e]
    eb,_=eventos(P['Baixo']); job.append(('baixo',eb,33)); ed,_=eventos(P['Bateria']); job.append(('bateria',ed,0,True))
    with ThreadPoolExecutor(4) as x:
        for o in x.map(lambda j:grava(*j),job): print(*o)
