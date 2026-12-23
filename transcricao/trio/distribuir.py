"""Sax Tenor (.grade.txt, altura escrita) -> grade do trio (Sax Tenor, Trompete, Trombone).
Regras tiradas das 41 grades prontas da Banda Living:
 - fonte com notas empilhadas ("Metais Bb"): as mesmas notas ficam nas três partes;
 - Trompete lê a mesma linha do tenor; frase que passa do Lá5 desce uma oitava;
 - Trombone dobra o som do tenor (escrito uma nona maior abaixo, clave de fá).
Uso: distribuir.py entrada.grade.txt saida.grade.txt [ajustes.json]
ajustes.json: {"Trompete": {"8vb": ["31-32"], "trocas": {"11-12": [["<c5 g5 c6>","<c5 c6>"]]}}, ...}
              (compassos da música; as trocas usam sempre a escrita do tenor)"""
import re,sys,json
STEPS='cdefgab'; SEMI=dict(c=0,d=2,e=4,f=5,g=7,a=9,b=11); ORD='fcgdaeb'
SYM={'':None,'n':0,'#':1,'b':-1,'##':2,'bb':-2}; INV={0:'n',1:'#',-1:'b',2:'##',-2:'bb'}
def ka(f,s): return 1 if f>0 and s in ORD[:f] else -1 if f<0 and s in ORD[::-1][:-f] else 0
NOTE=re.compile(r'(?<![A-Za-z#])([a-g])(##|bb|#|b|n)?(\d)')
def shift(tok,steps,kin,kout):
    def one(m):
        s,a,o=m.group(1),m.group(2) or '',int(m.group(3)); p=o*7+STEPS.index(s)+steps; t=STEPS[p%7]
        if a: a=INV[SYM[a]-ka(kin,s)+ka(kout,t)]
        return f'{t}{a}{p//7}'
    return NOTE.sub(one,tok)
def toks(m): return re.findall(r'[_@]?"[^"]*"|<[^>]*>\S*|\S+',m)
def span(ks):
    r=set()
    for k in ks: a,_,b=k.partition('-'); r|=set(range(int(a),int(b or a)+1))
    return r
def main(src,dst,adj=None):
    A=json.load(open(adj)) if adj else {}
    txt=open(src,encoding='utf-8').read(); head,part=txt.split('@part',1); line,body=part.split('\n',1)
    kin=int(re.search(r'key=(-?\d+)',line).group(1)); kc=kin-2
    body='\n'.join(l for l in body.split('\n') if not l.lstrip().startswith('#'))
    ms=[toks(m) for m in body.split('|') if m.strip()]; num=[]; n=1
    for m in ms: num.append(n); n+=next((int(t[2:]) for t in m if re.fullmatch(r'R\*\d+',t)),1)
    out=[head.rstrip(),'']
    for name,clef,key,tr,steps in(('Sax Tenor','G2',kin,'-8,-14',0),('Trompete','G2',kin,'-1,-2',0),('Trombone','F4',kc,None,-8)):
        k0,k1=kin,key; a=A.get(name,{}); low=span(a.get('8vb',[])); out.append(f'@part {name} | clef={clef} | key={key}'+(f' | transpose={tr}' if tr else ''))
        for m,i in zip(ms,num):
            t=[x for x in m if not re.fullmatch(r'%\d+',x)]
            for k,sw in a.get('trocas',{}).items():
                if i in span([k]):
                    for o,nw in sw:
                        if not any(o in x for x in t): sys.exit(f'{name} c{i}: não achei {o}')
                        t=[x.replace(o,nw) for x in t]
            o=[]
            for x in t:
                if re.fullmatch(r'K-?\d+',x): k0=int(x[1:]); k1=k0+key-kin; o.append(f'K{k1}'); continue
                o.append(x if '"' in x or re.match(r'[rR!T@]',x) else shift(x,steps-(7 if i in low else 0),k0,k1))
            t=o
            out.append(f'%{i} '+' '.join(t)+' |')
        out[-1]=out[-1][:-2]; out.append('')
    open(dst,'w',encoding='utf-8').write('\n'.join(out)); print(dst,'compassos',n-1)
main(*sys.argv[1:])
