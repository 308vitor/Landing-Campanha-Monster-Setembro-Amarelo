"""Detecta cabeças de nota (cheias e vazadas) numa imagem de sistema e diz a altura de cada uma.
Uso: python3 heads.py img.png [G|F]   -> lista x, altura (escrita, sem acidentes)"""
import sys
from PIL import Image
src = sys.argv[1]; clef = sys.argv[2] if len(sys.argv) > 2 else 'G'
g = Image.open(src).convert('L'); W, H = g.size; px = g.load()
dark = lambda x, y: px[x, y] < 128
rows = [y for y in range(H) if sum(1 for x in range(0, W, 2) if dark(x, y)) > W * 0.25]
lines = []
for y in rows:
    if lines and y - lines[-1][-1] <= 2: lines[-1].append(y)
    else: lines.append([y])
ys = [sum(l) / len(l) for l in lines][:5]
sp = (ys[4] - ys[0]) / 4  # space height
staffset = set()
for l in lines[:5]:
    for y in l: staffset.add(y)
# mask: remove staff lines (only where thin)
def isdark(x, y):
    if not dark(x, y): return False
    if y in staffset:
        # keep if pixel above/below (outside the line) is dark too
        return any(dark(x, yy) for yy in (y - 3, y + 3) if 0 <= yy < H)
    return True
# notehead: a blob roughly sp*1.1 wide and sp*0.8 tall. scan with window
hw = int(sp * 1.0); hh = int(sp * 0.7)
cands = []
step = 2
for y in range(int(ys[0] - 6 * sp), int(ys[4] + 6 * sp), step):
    if y < 0 or y + hh >= H: continue
    for x in range(0, W - hw, step):
        # fast reject
        if not isdark(x + hw // 2, y + hh // 2): continue
        tot = 0; cnt = 0
        for yy in range(y, y + hh, 2):
            for xx in range(x, x + hw, 2):
                cnt += 1; tot += isdark(xx, yy)
        if tot / cnt > 0.85:
            cands.append((x + hw / 2, y + hh / 2))
# cluster candidates
cl = []
for x, y in sorted(cands):
    for c in cl:
        if abs(c[0] / c[2] - x) < hw * 0.8 and abs(c[1] / c[2] - y) < sp * 0.6:
            c[0] += x; c[1] += y; c[2] += 1; break
    else:
        cl.append([x, y, 1])
names = 'CDEFGAB'; base = (2, 4) if clef == 'G' else (4, 2)
out = []
for c in cl:
    if c[2] < 3: continue
    x, y = c[0] / c[2], c[1] / c[2]
    k = round((ys[4] - y) / (sp / 2))
    idx = base[0] + k
    out.append((int(x), names[idx % 7] + str(base[1] + idx // 7)))
out.sort()
# group by x (chords)
grp = []
for x, n in out:
    if grp and x - grp[-1][0] < hw * 0.6: grp[-1][1].append(n)
    else: grp.append([x, [n]])
print(' '.join(f'{x}:{"+".join(n)}' for x, n in grp))
