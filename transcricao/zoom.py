"""Amplia um trecho (x0..x1) de uma imagem de sistema, com guias de nota. Uso: zoom.py img.png out.png G|F x0 x1"""
import sys, subprocess
from PIL import Image
src, out, clef, x0, x1 = sys.argv[1:6]
subprocess.run(['python3', __file__.replace('zoom.py', 'guides.py'), src, out, clef, x0, x1], check=True)
im = Image.open(out); im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS); im.save(out)
