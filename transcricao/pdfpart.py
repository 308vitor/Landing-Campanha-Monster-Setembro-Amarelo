"""MusicXML (single part) -> PDF in the Banda Living part style.
Usage: pdfpart.py in.musicxml out.pdf --title "Mundo Vai" [--inst "Sax Alto"] [--sub "L1|L2"] [--scale 125] [--png]

Pipeline: verovio lays the music out on one very tall page (font Petaluma) ->
Chromium measures every system -> each system becomes its own SVG slice ->
slices are placed on A4 pages (header on page 1, footer on every page) -> Chromium prints the PDF.
"""
import sys, os, re, argparse, subprocess, html, json, copy
import xml.etree.ElementTree as ET
import verovio

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, 'fonts') if os.path.isdir(os.path.join(HERE, 'fonts')) else os.path.join(os.path.dirname(HERE), 'fonts')

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('out')
ap.add_argument('--title', required=True); ap.add_argument('--inst', default='Sax Alto')
ap.add_argument('--right', default='Banda Living'); ap.add_argument('--sub', default='')
ap.add_argument('--footer', default='Banda Living ®')
ap.add_argument('--scale', type=int, default=132)
ap.add_argument('--measures', type=float, default=0, help='target measures per system (0 = auto)')
ap.add_argument('--png', action='store_true')
a = ap.parse_args()

# ------------------------------------------------------------------ MusicXML prep
xml = open(a.src, encoding='utf-8-sig').read()
xml = re.sub(r'<credit\b.*?</credit>', '', xml, flags=re.S)
xml = re.sub(r'<part-name>[^<]*</part-name>', '<part-name print-object="no"></part-name>', xml)
xml = re.sub(r'<part-abbreviation>[^<]*</part-abbreviation>', '', xml)
# direction words / rehearsal marks in capitals (the reference font is all-caps)
xml = re.sub(r'(<words\b[^>]*>)([^<]*)(</words>)', lambda m: m.group(1) + m.group(2).upper() + m.group(3), xml)
# "1" / "2" endings -> "1." / "2."
xml = re.sub(r'(<ending\b[^>]*type="start"[^>]*>)\s*(\d)\s*(</ending>)', r'\1\2.\3', xml)
xml = re.sub(r'(<ending number="(\d)" type="start")\s*/>', r'\1>\2.</ending>', xml)

# multi-measure rests: runs of >=2 plain whole-bar rests between "events"
root = ET.fromstring(xml.encode('utf-8'))
for part in root.findall('part'):
    ms = part.findall('measure')
    def plain_rest(m):
        notes = m.findall('note')
        if len(notes) != 1 or notes[0].find('rest') is None: return False
        if notes[0].find('notations') is not None: return False
        if m.find('direction') is not None: return False
        a_ = m.find('attributes')
        if a_ is not None and (a_.find('key') is not None or a_.find('time') is not None): return False
        if m.find('barline/ending') is not None: return False
        if m.find('barline[@location="left"]') is not None: return False
        return True
    def right_bar(m):
        b = m.find('barline[@location="right"]')
        return b is not None
    i = 0
    while i < len(ms):
        if plain_rest(ms[i]):
            j = i
            while j + 1 < len(ms) and plain_rest(ms[j + 1]) and not right_bar(ms[j]):
                j += 1
            n = j - i + 1
            if n >= 2:
                at = ms[i].find('attributes')
                if at is None:
                    at = ET.Element('attributes'); ms[i].insert(0, at)
                st = ET.SubElement(at, 'measure-style')
                ET.SubElement(st, 'multiple-rest').text = str(n)
            i = j + 1
        else:
            i += 1
xml = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode')

# ------------------------------------------------------------------ verovio: one tall page
tk = verovio.toolkit()
opts = {
    'pageWidth': 2100, 'pageHeight': 60000, 'adjustPageHeight': True,
    'pageMarginLeft': 60, 'pageMarginRight': 60, 'pageMarginTop': 0, 'pageMarginBottom': 0,
    'scale': a.scale, 'font': 'Petaluma', 'header': 'none', 'footer': 'none',
    'breaks': 'auto', 'justifyVertically': False, 'spacingSystem': 4, 'spacingStaff': 4,
    'mnumInterval': 0, 'multiRestStyle': 'block', 'svgViewBox': True,
    'staffLineWidth': 0.20, 'barLineWidth': 0.40, 'stemWidth': 0.25, 'ledgerLineThickness': 0.25,
    'spacingLinear': 0.30, 'spacingNonLinear': 0.62, 'minLastJustification': 0.6,
    'lyricTopMinMargin': 2,
}
tk.setOptions(opts)
tk.loadData(xml)
assert tk.getPageCount() == 1, tk.getPageCount()
svg = re.sub(r'<\?xml[^>]*>', '', tk.renderToSVG(1))
# ending numbers '1' -> '1.'
svg = re.sub(r'(class="voltaBracket">\s*<text[^>]*>\s*<tspan[^>]*>\s*<tspan[^>]*>)(\d)(</tspan>)', r'\1\2.\3', svg)

base = os.path.splitext(os.path.abspath(a.out))[0]
work = base + '_work'
os.makedirs(work, exist_ok=True)

FONTCSS = (f"@font-face{{font-family:'PetalumaScript';src:url('file://{FONTS}/PetalumaScript.otf');}}"
           f"@font-face{{font-family:'LS';src:local('Liberation Serif');}}")
SVGCSS = """
svg text tspan:not([font-family]), svg text{font-family:'PetalumaScript';}
.mNum text{font-weight:bold;font-style:normal}
svg g.mNum, svg g.dir, svg g.dynam{font-style:normal !important}
svg g.mNum{font-weight:bold !important}
.mNum tspan{font-style:normal}
.dir text, .rend{font-weight:bold}
"""

def run_node(js):
    subprocess.run(['node', '-e', js], check=True)

# measure systems
mhtml = os.path.join(work, 'measure.html')
open(mhtml, 'w', encoding='utf-8').write(
    f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{FONTCSS}{SVGCSS}body{{margin:0}} svg{{width:2100px;height:auto;display:block}}</style></head><body>{svg}</body></html>')
mjson = os.path.join(work, 'systems.json')
run_node(f"""
const {{chromium}} = require('playwright');
(async () => {{
  const b = await chromium.launch(); const p = await b.newPage({{viewport:{{width:2200,height:1000}}}});
  await p.goto('file://{mhtml}'); await p.waitForTimeout(500);
  const r = await p.evaluate(() => {{
    const outer = document.querySelector('svg'); const o = outer.getBoundingClientRect();
    const vb = outer.viewBox.baseVal; const k = vb.height / o.height;
    return {{vbw: vb.width, vbh: vb.height, systems: [...document.querySelectorAll('g.system')].map(g => {{
      const r = g.getBoundingClientRect();
      const st = g.querySelector('g.staff path'); const sr = st.getBoundingClientRect();
      return {{top: (r.top - o.top) * k, bottom: (r.bottom - o.top) * k, staff: (sr.top - o.top) * k}};
    }})}};
  }});
  require('fs').writeFileSync('{mjson}', JSON.stringify(r));
  await b.close();
}})();
""")
info = json.load(open(mjson))
VBW = info['vbw']
U = 210.0 / VBW                     # mm per svg unit

# split the svg into one svg per system
ET.register_namespace('', 'http://www.w3.org/2000/svg')
ET.register_namespace('xlink', 'http://www.w3.org/1999/xlink')
sroot = ET.fromstring(svg)
NS = '{http://www.w3.org/2000/svg}'
def cls(e): return (e.get('class') or '').split()
def systems_of(r):
    return [e for e in r.iter() if e.tag == NS + 'g' and 'system' in cls(e)]
nsys = len(systems_of(sroot))
assert nsys == len(info['systems']), (nsys, len(info['systems']))
slices = []
for i in range(nsys):
    r2 = copy.deepcopy(sroot)
    par = {c: p for p in r2.iter() for c in p}
    for j, g in enumerate(systems_of(r2)):
        if j != i: par[g].remove(g)
    slices.append(ET.tostring(r2, encoding='unicode'))

# ------------------------------------------------------------------ pagination (mm)
PAGE_H = 297.0
subs = [s for s in a.sub.split('|') if s]
TOP1 = 33.0 + 6.0 * len(subs)       # first system area starts here on page 1
TOPN = 12.0
BOTTOM = PAGE_H - 22.0              # leave room for the footer
GAP = 4.0                           # minimum free space between systems
boxes = []
for s in info['systems']:
    boxes.append(dict(top=s['top'] * U, bottom=s['bottom'] * U, staff=s['staff'] * U))
pages, cur, y = [], [], TOP1
for i, bx in enumerate(boxes):
    h = bx['bottom'] - bx['top']
    if cur and y + h > BOTTOM:
        pages.append(cur); cur = []; y = TOPN
    cur.append(i); y += h + GAP
if cur: pages.append(cur)

body = []
for pi, idxs in enumerate(pages):
    top = TOP1 if pi == 0 else TOPN
    hs = [boxes[i]['bottom'] - boxes[i]['top'] for i in idxs]
    free = BOTTOM - top - sum(hs)
    last = pi == len(pages) - 1
    # spread systems over the page like the reference (not on a short last page)
    if not last and len(idxs) > 1:
        gap = free / (len(idxs) - 1)
    else:
        gap = min(free / max(len(idxs) - 1, 1), 9.0)
    gap = max(gap, GAP)
    y = top
    parts = []
    for i, h in zip(idxs, hs):
        bx = boxes[i]
        parts.append(f'<div class="sl" style="top:{y:.2f}mm;height:{h + 0.6:.2f}mm">'
                     f'<div style="position:absolute;left:0;top:{-bx["top"] + 0.3:.2f}mm;width:210mm">{slices[i]}</div></div>')
        y += h + gap
    hd = ''
    if pi == 0:
        hd = (f'<div class="inst">{html.escape(a.inst)}</div>'
              f'<div class="title">{html.escape(a.title)}</div>'
              f'<div class="right">{html.escape(a.right)}</div>'
              + (f'<div class="sub">' + '<br>'.join(html.escape(x) for x in subs) + '</div>' if subs else ''))
    ft = f'<div class="ft">{html.escape(a.footer)}</div>' if a.footer else ''
    body.append(f'<div class="page">{hd}{"".join(parts)}{ft}</div>')

css = FONTCSS + SVGCSS + """
@page { size: A4; margin: 0; }
html,body{margin:0;padding:0}
.page{position:relative;width:210mm;height:297mm;page-break-after:always;overflow:hidden}
.page:last-child{page-break-after:auto}
.sl{position:absolute;left:0;width:210mm;overflow:hidden}
.sl svg{width:210mm;height:auto;display:block}
.inst,.right,.sub,.ft{font-family:'Liberation Serif','Times New Roman',serif}
.inst{position:absolute;left:6mm;top:12mm;font-size:12pt}
.right{position:absolute;right:6mm;top:12mm;font-size:12pt}
.title{position:absolute;left:0;right:0;top:5mm;text-align:center;font-family:'PetalumaScript';font-size:36pt;font-weight:bold;font-variant:small-caps;letter-spacing:.3pt}
.sub{position:absolute;left:0;right:0;top:22mm;text-align:center;font-size:12pt;line-height:1.55}
.ft{position:absolute;left:0;right:0;bottom:8mm;text-align:center;font-size:9pt}
"""
doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{"".join(body)}</body></html>'
hp = os.path.join(work, 'print.html')
open(hp, 'w', encoding='utf-8').write(doc)
run_node(f"""
const {{chromium}} = require('playwright');
(async () => {{
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://{hp}'); await p.waitForTimeout(500);
  await p.pdf({{path: {json.dumps(os.path.abspath(a.out))}, format: 'A4', printBackground: true, preferCSSPageSize: true}});
  await b.close();
}})();
""")
if a.png:
    for f in os.listdir(os.path.dirname(os.path.abspath(a.out))):
        if f.startswith(os.path.basename(base) + '-') and f.endswith('.png'):
            os.remove(os.path.join(os.path.dirname(os.path.abspath(a.out)), f))
    subprocess.run(['pdftoppm', '-r', '80', '-png', a.out, base], check=True)
print(a.out, f'{len(pages)} pages, {len(boxes)} systems')
