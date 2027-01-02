"""Corta cada sistema (pauta) de um PDF de parte em imagens ampliadas para leitura.
Uso: python3 split.py parte.pdf pasta_saida [dpi=250]"""
import sys, os, subprocess, glob
from PIL import Image
pdf, out = sys.argv[1], sys.argv[2]; dpi = sys.argv[3] if len(sys.argv) > 3 else '250'
os.makedirs(out, exist_ok=True)
subprocess.run(['pdftoppm', '-r', dpi, '-png', pdf, f'{out}/pg'], check=True)
for pg in sorted(glob.glob(f'{out}/pg-*.png')):
    pn = pg.rsplit('-', 1)[1].split('.')[0]
    im = Image.open(pg).convert('L'); W, H = im.size; px = im.load()
    lines = [y for y in range(H) if sum(1 for x in range(0, W, 2) if px[x, y] < 100) > W * 0.3]
    systems, cur = [], []
    for y in lines:
        if cur and y - cur[-1] > 60: systems.append((cur[0], cur[-1])); cur = []
        cur.append(y)
    if cur: systems.append((cur[0], cur[-1]))
    for i, (a, b) in enumerate(systems):
        top, bot = max(0, a - 150), min(H, b + 130)
        for h, (x0, x1) in enumerate([(0, W // 2 + 60), (W // 2 - 60, W)]):
            im.crop((x0, top, x1, bot)).save(f'{out}/p{pn}_s{i:02d}{"ab"[h]}.png')
    print(pg, len(systems), 'sistemas')
