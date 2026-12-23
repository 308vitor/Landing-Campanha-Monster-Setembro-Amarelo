"""Build a verovio custom-font zip from a SMuFL OTF (+ metadata.json).
Usage: mkvrvfont.py Font.otf metadata.json Name out.zip
Glyphs missing in the font fall back to verovio's Petaluma.
"""
import sys, os, json, zipfile, base64, re
import xml.etree.ElementTree as ET
import verovio
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen

otf, meta, name, out = sys.argv[1:5]
VD = os.path.join(os.path.dirname(verovio.__file__), 'data')
ref = ET.parse(os.path.join(VD, 'Petaluma.xml')).getroot()
f = TTFont(otf)
upm = f['head'].unitsPerEm
k = 1000.0 / upm
cmap = f.getBestCmap()
gs = f.getGlyphSet()
hmtx = f['hmtx']
md = json.load(open(meta))
anchors = md.get('glyphsWithAnchors', {})

root = ET.Element('bounding-boxes', {'font-family': name, 'units-per-em': '1000'})
z = zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED)
own = fb = 0
for g in ref.findall('g'):
    cp = g.get('c'); gname = g.get('n'); code = int(cp, 16)
    if code in cmap:
        gn = cmap[code]
        pen = SVGPathPen(gs); gs[gn].draw(pen)
        d = pen.getCommands()
        bp = BoundsPen(gs); gs[gn].draw(bp)
        b = bp.bounds or (0, 0, 0, 0)
        adv = hmtx[gn][0]
        if k != 1:
            d = re.sub(r'-?\d+(?:\.\d+)?', lambda m: f'{float(m.group(0)) * k:g}', d)
        e = ET.SubElement(root, 'g', {'c': cp, 'x': f'{b[0]*k:.1f}', 'y': f'{b[1]*k:.1f}',
                                      'w': f'{(b[2]-b[0])*k:.1f}', 'h': f'{(b[3]-b[1])*k:.1f}',
                                      'h-a-x': str(round(adv * k)), 'n': gname})
        for an, (ax, ay) in sorted(anchors.get(gname, {}).items()):
            ET.SubElement(e, 'a', {'n': an, 'x': str(ax), 'y': str(ay)})
        z.writestr(f'{name}/{cp}.xml', f'<g id="{cp}"><path transform="scale(1,-1)" d="{d}"/></g>')
        own += 1
    else:
        root.append(g)
        z.writestr(f'{name}/{cp}.xml', open(os.path.join(VD, 'Petaluma', f'{cp}.xml')).read())
        fb += 1
z.writestr(f'{name}.xml', "<?xml version='1.0' encoding='UTF-8'?>\n" + ET.tostring(root, encoding='unicode'))
b64 = base64.b64encode(open(otf, 'rb').read()).decode()
z.writestr(f'{name}.css', "@font-face {\n    font-family: '%s';\n    src: url(data:font/otf;base64,%s) format('opentype');\n}\n" % (name, b64))
z.close()
print(out, 'glyphs from font:', own, 'fallback Petaluma:', fb)
