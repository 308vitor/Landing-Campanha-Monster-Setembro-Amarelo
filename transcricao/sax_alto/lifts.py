import sys,glob,os,collections; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import alto
APPROVED=('mundo_vai','ameaca','medley_e_o_tchan')
for f in sorted(glob.glob('drv/xml/*.musicxml')):
    n=os.path.basename(f)[:-9]; root,dt,names,parts,te,al=alto.load(f)
    info,rep,k=alto.plan(parts[te],parts.get(al),alto.approved(f'drv/xml/{n}.musicxml')); v=[alto.midi(x['step'],x['alter'],x['oct']) for x in info.values() if not x['x']]
    print(n,'| ext',min(v),max(v),'| <58:',sum(x<58 for x in v),'>89:',sum(x>89 for x in v),'| 8va',len(rep),'/',k,[('-'.join(r[:2]) if r[0]!=r[1] else r[0])+('*' if len(r)>2 else '') for r in rep])
