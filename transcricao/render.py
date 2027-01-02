"""Render MusicXML -> SVG pages (verovio) -> PNG (chromium via node). Usage: render.py file.musicxml outdir"""
import sys, os, subprocess, verovio
src, outdir = sys.argv[1], os.path.abspath(sys.argv[2])
os.makedirs(outdir, exist_ok=True)
tk = verovio.toolkit()
tk.setOptions({"pageWidth": 2100, "pageHeight": 2970, "scale": 35, "adjustPageHeight": True,
               "mnumInterval": 1, "header": "none", "footer": "none"})
tk.loadData(open(src, encoding='utf-8-sig').read())
n = tk.getPageCount()
for k in range(1, n+1):
    open(f'{outdir}/page{k}.svg', 'w').write(tk.renderToSVG(k))
subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shot.js'), outdir, str(n)], check=True)
print(n, 'pages ->', outdir)
