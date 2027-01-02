"""Folha do tenor (.grade.txt) -> parte de Sax Alto (.musicxml), com as mesmas regras das 41 partes de alto:
mesmo som do tenor, frase uma oitava acima quando ficaria grave demais (ver ../sax_alto/alto.py).
Uso: para_alto.py tenor.grade.txt ajustes.json "Música - Sax Alto.musicxml"
Em ajustes.json, "Sax Alto": {"trocas": {...}, "8va": ["122"]} guarda as exceções da música ("8va": lista completa
de compassos em que a frase sobe; sem ela o programa decide)."""
import sys,os,json,subprocess,tempfile
A=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(A,'..','sax_alto'))
import alto
src,adj,dst=sys.argv[1:4]; c=json.load(open(adj)).get('Sax Alto',{})
with tempfile.TemporaryDirectory() as t:
    json.dump({'Sax Tenor':{'trocas':c.get('trocas',{})}},open(f'{t}/a.json','w'))
    for q in([f'{A}/distribuir.py',src,f'{t}/g.txt',f'{t}/a.json'],[f'{A}/../txt2grade.py',f'{t}/g.txt',f'{t}/g.xml']): subprocess.run([sys.executable,*q],check=True,stdout=subprocess.DEVNULL)
    root,dt,names,parts,te,_=alto.load(f'{t}/g.xml')
fx=None
if '8va' in c:
    fx=set()
    for k in c['8va']: a,_,b=k.partition('-'); fx|={str(i) for i in range(int(a),int(b or a)+1)}
info,rep,n=alto.plan(parts[te],None,fx); alto.apply(parts[te],info); alto.finish(root,dt,te,dst)
print(dst,n,'frases; uma oitava acima:',rep)
