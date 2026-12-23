"""MusicXML (single part) -> PDF in the Banda Living part style.
Usage: pdfpart.py in.musicxml out.pdf --title "Mundo Vai" [--inst "Sax Alto"] [--sub "L1|L2"] [--scale 125] [--png]

Pipeline: verovio lays the music out on one very tall page (font MuseJazz) ->
Chromium measures every system -> each system becomes its own SVG slice ->
slices are placed on A4 pages (header on page 1, footer on every page) -> Chromium prints the PDF.
"""
import sys, os, re, argparse, subprocess, html, json, copy
import xml.etree.ElementTree as ET
import verovio

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(os.path.dirname(HERE), 'fonts')

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('out')
ap.add_argument('--title', required=True); ap.add_argument('--inst', default='Sax Alto')
ap.add_argument('--right', default='Banda Living'); ap.add_argument('--sub', default='')
ap.add_argument('--footer', default='Banda Living ®')
ap.add_argument('--staff', type=float, default=9.3, help='staff height in mm (reference ~9.3)')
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
    def plain_rest(m, first=False):
        notes = m.findall('note')
        if len(notes) != 1 or notes[0].find('rest') is None: return False
        if notes[0].find('notations') is not None: return False
        if m.find('direction') is not None and not first: return False
        a_ = m.find('attributes')
        if a_ is not None and (a_.find('key') is not None or a_.find('time') is not None): return False
        if m.find('barline/ending') is not None: return False
        if m.find('barline[@location="left"]') is not None and not first: return False
        return True
    def right_bar(m):
        b = m.find('barline[@location="right"]')
        return b is not None
    i = 0
    while i < len(ms):
        if plain_rest(ms[i], first=True):
            j = i
            while j + 1 < len(ms) and plain_rest(ms[j + 1]) and not right_bar(ms[j]):
                j += 1
            n = j - i + 1
            chunks = [n]
            if n > 16:
                r_ = n % 16
                chunks = ([r_] if r_ >= 2 else []) + [16] * (n // 16)
                if r_ == 1: chunks[0] += 1
            k_ = i
            for c_ in chunks:
                if c_ >= 2:
                    at = ms[k_].find('attributes')
                    if at is None:
                        at = ET.Element('attributes')
                        kids = list(ms[k_])
                        pos = next((q_ for q_, ch in enumerate(kids) if ch.tag == 'note'), len(kids))
                        ms[k_].insert(pos, at)   # right before the rest: verovio drops a left barline
                                                 # or a text that comes after the attributes
                    st = ET.SubElement(at, 'measure-style')
                    ET.SubElement(st, 'multiple-rest').text = str(c_)
                k_ += c_
            i = j + 1
        else:
            i += 1
# rehearsal marks -> boxed words at the first note (verovio centres <rehearsal> on the barline,
# which cuts the box at the left edge of a system)
for d in root.iter('direction'):
    for dt in d.findall('direction-type'):
        r = dt.find('rehearsal')
        if r is not None:
            w = ET.Element('words', {'enclosure': 'rectangle', 'font-weight': 'bold'})
            w.text = (r.text or '').strip()
            dt.remove(r); dt.append(w)

base = os.path.splitext(os.path.abspath(a.out))[0]
work = base + '_work'
os.makedirs(work, exist_ok=True)

FONTCSS = (f"@font-face{{font-family:'JT';src:url('file://{FONTS}/MuseJazzText.otf');}}")
SVGCSS = """
svg text tspan:not([font-family]), svg text{font-family:'JT';font-variant:small-caps}
.mNum text{font-weight:bold;font-style:normal}
svg g.mNum, svg g.dir, svg g.dynam{font-style:normal !important}
svg g.mNum{font-weight:bold !important}
.mNum tspan{font-style:normal}
.dir text, .rend{font-weight:bold}
"""

def run_node(js):
    subprocess.run(['node', '-e', js], check=True)

# ---- rest information per measure (for page turns)
order, rests = [], {}
div = 1; mdur = 4
mr_left = 0
for m in root.findall('part')[0].findall('measure'):
    at = m.find('attributes')
    if at is not None:
        if at.find('divisions') is not None: div = int(at.find('divisions').text)
        if at.find('time') is not None:
            t = at.find('time'); mdur = int(t.find('beats').text) * 4 / int(t.find('beat-type').text)
    ev = []
    for n in m.findall('note'):
        if n.find('chord') is not None or n.find('grace') is not None: continue
        d = n.find('duration'); q = (int(d.text) / div) if d is not None else 0
        if n.find('rest') is not None and n.find('rest').get('measure') == 'yes': q = mdur
        ev.append((n.find('rest') is not None, q))
    order.append(m.get('number')); rests[m.get('number')] = ev

def rest_before(num):
    i = order.index(num) - 1; tot = 0.0
    while i >= 0:
        for r, q in reversed(rests[order[i]]):
            if not r: return tot
            tot += q
        i -= 1
    return tot

def rest_after(num):
    i = order.index(num); tot = 0.0
    while i < len(order):
        for r, q in rests[order[i]]:
            if not r: return tot
            tot += q
        i += 1
    return tot

def turn_pen(num):
    """penalty for turning the page right before measure num"""
    if num is None or num not in rests: return 40
    bef, aft = rest_before(num), rest_after(num)
    t = bef + 0.5 * aft
    if bef >= 4 or t >= 6: return 0
    if bef >= 2 or t >= 3: return 3
    if bef >= 1 or t >= 1.5: return 12
    if t > 0: return 300
    return 400                      # the phrase goes on: only if nothing else is possible

# measures that start a multi-rest group, or lie inside one (no system break inside a group)
inside_group = set()
for m in root.findall('part')[0].findall('measure'):
    mr = m.find('attributes/measure-style/multiple-rest')
    if mr is not None:
        i = order.index(m.get('number'))
        for k in range(1, int(mr.text)): inside_group.add(order[i + k])

# ---- layout: verovio on one tall page, honouring forced system breaks
KZ = a.staff / 7.2                  # verovio staff = 7.2 mm on a 2100-unit page
PW = round(2100 / KZ); ML = round(60 / KZ)
def layout(forced, tag):
    r2 = copy.deepcopy(root)
    for m in r2.findall('part')[0].findall('measure'):
        for pr in m.findall('print'):
            if forced: m.remove(pr)
        if m.get('number') in forced:
            m.insert(0, ET.Element('print', {'new-system': 'yes'}))
    x = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(r2, encoding='unicode')
    tk = verovio.toolkit()
    tk.setOptions({
        'pageWidth': PW, 'pageHeight': 60000, 'adjustPageHeight': True,
        'pageMarginLeft': ML, 'pageMarginRight': ML, 'pageMarginTop': 0, 'pageMarginBottom': 0,
        'scale': 100, 'font': 'MuseJazz', 'fontAddCustom': [os.path.join(FONTS, 'MuseJazz.zip')],
        'header': 'none', 'footer': 'none',
        'breaks': 'encoded' if forced else 'auto',
        'justifyVertically': False, 'spacingSystem': 4, 'spacingStaff': 4,
        'mnumInterval': 0, 'multiRestStyle': 'block', 'svgViewBox': True,
        'staffLineWidth': 0.20, 'barLineWidth': 0.40, 'stemWidth': 0.32, 'multiRestThickness': 1.5,
        'ledgerLineThickness': 0.25, 'spacingLinear': 0.30, 'spacingNonLinear': 0.62,
        'minLastJustification': 0.6,
    })
    tk.loadData(x)
    assert tk.getPageCount() == 1, tk.getPageCount()
    svg = re.sub(r'<\?xml[^>]*>', '', tk.renderToSVG(1))
    def fs(cl, k):
        nonlocal svg
        svg = re.sub(r'(class="' + cl + r'[^"]*">\s*<text[^>]*>\s*<tspan[^>]*>\s*<tspan font-size=")(\d+)(px")',
                     lambda m: m.group(1) + str(int(int(m.group(2)) * k)) + m.group(3), svg)
    fs('mNum', 1.15); fs('dir', 0.8); fs('tempo', 0.85)
    svg = re.sub(r'(<text[^>]*>\s*<tspan[^>]*class="text">\s*<tspan font-size=")(\d+)(px">[^<]*</tspan>\s*</tspan>\s*</text>\s*</g>\s*</g>)',
                 lambda m: m.group(1) + str(int(int(m.group(2)) * 0.75)) + m.group(3), svg)   # lyrics (syl in verse)
    # smaller tuplet numbers
    svg = re.sub(r'(class="tupletNum"[^>]*>\s*<use [^>]*transform="translate\()(\d+), (\d+)\) scale\(([\d.]+), [\d.]+\)',
                 lambda m: f'{m.group(1)}{int(m.group(2)) + 40}, {m.group(3)}) scale({float(m.group(4)) * 0.7:.3f}, {float(m.group(4)) * 0.7:.3f})', svg)
    mhtml = os.path.join(work, f'measure_{tag}.html')
    open(mhtml, 'w', encoding='utf-8').write(
        f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{FONTCSS}{SVGCSS}body{{margin:0}} svg{{width:2100px;height:auto;display:block}}</style></head><body>{svg}</body></html>')
    mjson = os.path.join(work, f'systems_{tag}.json')
    run_node(f"""
const {{chromium}} = require('playwright');
(async () => {{
  const b = await chromium.launch(); const p = await b.newPage({{viewport:{{width:2200,height:1000}}}});
  await p.goto('file://{mhtml}'); await p.waitForTimeout(400);
  const r = await p.evaluate(() => {{
    const outer = document.querySelector('svg'); const o = outer.getBoundingClientRect();
    const vb = outer.viewBox.baseVal; const k = vb.height / o.height;
    return {{vbw: vb.width, systems: [...document.querySelectorAll('g.system')].map(g => {{
      const r = g.getBoundingClientRect();
      return {{top: (r.top - o.top) * k, bottom: (r.bottom - o.top) * k,
               measures: [...g.querySelectorAll('g.measure')].map(m => m.id)}};
    }})}};
  }});
  require('fs').writeFileSync('{mjson}', JSON.stringify(r));
  await b.close();
}})();
""")
    info = json.load(open(mjson))
    U = 210.0 / info['vbw']
    boxes = []
    for s_ in info['systems']:
        nums = [tk.getElementAttr(mid).get('n') for mid in s_['measures']]
        boxes.append(dict(top=s_['top'] * U, bottom=s_['bottom'] * U, h=(s_['bottom'] - s_['top']) * U, nums=nums))
    return svg, boxes

# ---- pagination with page turns at rests
PAGE_H = 297.0
subs = [s for s in a.sub.split('|') if s]
TOP1 = 52.0 if not subs else 38.0 + 5.5 * len(subs)
TOPN = 12.0
BOTTOM = PAGE_H - 22.0
GAP = 4.0
def avail(p): return BOTTOM - (TOP1 if p == 0 else TOPN)
def hsum(bx): return sum(b['h'] for b in bx) + GAP * (len(bx) - 1) if bx else 0

def paginate(boxes):
    """global DP over turn points; a turn may fall inside a system (it is then split there)"""
    pos = []                                    # (system, offset in system)
    for i, b_ in enumerate(boxes):
        for k, num in enumerate(b_['nums']):
            if k == 0 or num not in inside_group:
                pos.append((i, k))
    pos.append((len(boxes), 0))
    N = len(pos)
    def num_at(q):
        i, k = pos[q]
        return boxes[i]['nums'][k] if i < len(boxes) else None
    def page_h(p_, q):
        (i, _), (j, kk) = pos[p_], pos[q]
        last = j if kk > 0 else j - 1
        return hsum(boxes[i:last + 1])
    def split_cost(q):
        i, k = pos[q]
        if k == 0: return 0
        n_ = len(boxes[i]['nums'])
        return 2 + 5 * max(0, 3 - k) + 5 * max(0, 3 - (n_ - k))
    INF = float('inf')
    best = [(INF, None, None)] * N             # cost, prev, page index
    best[0] = (0.0, None, 0)
    for p_ in range(N - 1):
        c0, _, pg = best[p_]
        if c0 == INF: continue
        for q in range(p_ + 1, N):
            h = page_h(p_, q)
            if h > avail(pg) and q > p_ + 1: break
            if q == N - 1:
                c = c0 + 4
            else:
                c = c0 + 4 + turn_pen(num_at(q)) + (0.35 * (avail(pg) - h) + 0.004 * (avail(pg) - h) ** 2) + split_cost(q)
            if c < best[q][0]:
                best[q] = (c, p_, pg + 1)
    cuts, q = [], N - 1
    while q:
        cuts.append(q); q = best[q][1]
    cuts = sorted(cuts)
    return pos, cuts, num_at, best[N - 1][0]

# 1) verovio's own line breaks; 2) the DP picks the turns; a turn inside a system splits
# only that system (encoded breaks keep every other system exactly as it was)
svg, boxes = layout(set(), 0)
starts = {b_['nums'][0] for b_ in boxes}
for it in range(1, 5):
    pos, cuts, num_at, cost = paginate(boxes)
    split = {num_at(q) for q in cuts[:-1] if pos[q][1] > 0}
    if os.environ.get('PDBG'): print('   ', it, sorted(split), round(cost, 1), [(b_['nums'][0], round(b_['h'])) for b_ in boxes], [num_at(q) for q in cuts], avail(0), avail(1), file=sys.stderr)
    if not split:
        break
    starts |= split
    svg, boxes = layout(starts, it)
# pages as lists of systems (all cuts are now at system starts, unless the iteration limit hit)
pages, start = [], 0
for q in cuts:
    i, k = pos[q]
    end = i + 1 if k > 0 else i
    pages.append(list(range(start, end))); start = end
pages = [pg for pg in pages if pg]

for pg in pages[:-1]:
    num = boxes[pg[-1] + 1]['nums'][0]
    print(f'  virada antes do compasso {num}: {rest_before(num):g} tempos de pausa antes, {rest_after(num):g} depois (penalidade {turn_pen(num)})')

# ending numbers '1' -> '1.'
svg = re.sub(r'(class="voltaBracket">\s*<text[^>]*>\s*<tspan[^>]*>\s*<tspan[^>]*>)(\d)(</tspan>)', r'\1\2.\3', svg)

# split the svg into one svg per system
ET.register_namespace('', 'http://www.w3.org/2000/svg')
ET.register_namespace('xlink', 'http://www.w3.org/1999/xlink')
sroot = ET.fromstring(svg)
NS = '{http://www.w3.org/2000/svg}'
def cls(e): return (e.get('class') or '').split()
def systems_of(r):
    return [e for e in r.iter() if e.tag == NS + 'g' and 'system' in cls(e)]
nsys = len(systems_of(sroot))
assert nsys == len(boxes), (nsys, len(boxes))
slices = []
for i in range(nsys):
    r2 = copy.deepcopy(sroot)
    par = {c: p_ for p_ in r2.iter() for c in p_}
    for j, g in enumerate(systems_of(r2)):
        if j != i: par[g].remove(g)
    slices.append(ET.tostring(r2, encoding='unicode'))

body = []
for pi, idxs in enumerate(pages):
    top = TOP1 if pi == 0 else TOPN
    hs = [boxes[i]['bottom'] - boxes[i]['top'] for i in idxs]
    free = BOTTOM - top - sum(hs)
    last = pi == len(pages) - 1
    # spread systems over the page like the reference (not on a short last page)
    used = sum(hs) / (BOTTOM - top)
    if len(idxs) > 1 and (not last or used > 0.5):
        gap = min(free / (len(idxs) - 1), 26.0)
    else:
        gap = min(free / max(len(idxs) - 1, 1), 14.0)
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
.inst{position:absolute;left:6mm;top:15mm;font-size:12pt}
.right{position:absolute;right:6mm;top:17.5mm;font-size:12pt}
.title{position:absolute;left:0;right:0;top:9mm;text-align:center;font-family:'JT';font-size:40pt;font-weight:bold;font-variant:small-caps;letter-spacing:1pt;transform:scale(.88,1.18);transform-origin:50% 0}
.sub{position:absolute;left:0;right:0;top:27mm;text-align:center;font-size:12pt;line-height:1.55}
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
