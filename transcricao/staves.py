"""staves.py page.png -> imprime as linhas superiores das pautas e o espaçamento entre linhas."""
import sys
from PIL import Image
g=Image.open(sys.argv[1]).convert('L'); W,H=g.size; px=g.load()
rows=[y for y in range(H) if sum(1 for x in range(0,W,3) if px[x,y]<128) > (W/3)*0.5]
# junta linhas consecutivas
lines=[]
for y in rows:
    if lines and y-lines[-1][-1]<=1: lines[-1].append(y)
    else: lines.append([y])
c=[sum(l)/len(l) for l in lines]
tops=[];sp=[]
i=0
while i+4<len(c):
    d=[c[i+k+1]-c[i+k] for k in range(4)]
    if max(d)-min(d)<3 and 8<d[0]<60: tops.append(round(c[i])); sp.append(sum(d)/4); i+=5
    else: i+=1
print(' '.join(map(str,tops))); print('esp', round(sum(sp)/len(sp),2) if sp else None)
