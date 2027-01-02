"""Desenha guias com nome de nota em cada linha/espaço das pautas de uma imagem de sistema.
Uso: python3 guides.py img.png saida.png [G|F] [xstart xend]"""
import sys
from PIL import Image, ImageDraw, ImageFont
src, dst = sys.argv[1], sys.argv[2]
clef = sys.argv[3] if len(sys.argv) > 3 else 'G'
im = Image.open(src).convert('RGB'); W, H = im.size
if len(sys.argv) > 5: im = im.crop((int(sys.argv[4]), 0, int(sys.argv[5]), H)); W = im.size[0]
g = im.convert('L'); px = g.load()
rows = [y for y in range(H) if sum(1 for x in range(0, W, 2) if px[x, y] < 100) > W * 0.25]
lines = []
for y in rows:
    if lines and y - lines[-1][-1] <= 2: lines[-1].append(y)
    else: lines.append([y])
ys = [sum(l) / len(l) for l in lines]
staffs = [ys[i:i+5] for i in range(0, len(ys) - 4, 5)]
names = 'CDEFGAB'
# bottom line: G clef -> E4 ; F clef -> G2
base = (2, 4) if clef == 'G' else (4, 2)  # index in names, octave
d = ImageDraw.Draw(im)
try: font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 18)
except Exception: font = ImageFont.load_default()
cols = [(220, 0, 0), (0, 120, 220)]
for st in staffs:
    sp = (st[4] - st[0]) / 8  # half-space
    for k in range(-6, 15):  # steps from bottom line
        y = st[4] - k * sp
        idx = base[0] + k; octv = base[1] + idx // 7; nm = names[idx % 7] + str(octv)
        c = cols[k % 2]
        for x in range(0, W, 6): d.point((x, y), fill=c)
        d.text((W - 48, y - 10), nm, fill=c, font=font)
        d.text((2, y - 10), nm, fill=c, font=font)
im.save(dst)
