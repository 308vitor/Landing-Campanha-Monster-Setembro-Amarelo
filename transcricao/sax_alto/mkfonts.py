"""Finale Jazz / Finale Jazz Text (SIL OFL 1.1) -> TrueType versions under other names
(OFL Reserved Font Name clause), so that the PDF writer can subset and embed them."""
import sys,os
from fontTools.ttLib import TTFont,newTable
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.fontBuilder import FontBuilder
def conv(src,dst,family,keep=None):
    f=TTFont(src); gs=f.getGlyphSet(); cm=f.getBestCmap()
    if keep: cm={c:g for c,g in cm.items() if keep(c)}
    order=['.notdef']+[g for g in f.getGlyphOrder() if g!='.notdef' and g in set(cm.values())]
    gl={}
    for g in order:
        p=TTGlyphPen(None)
        if g in gs: gs[g].draw(Cu2QuPen(p,f['head'].unitsPerEm/2000,reverse_direction=True))
        gl[g]=p.glyph()
    fb=FontBuilder(f['head'].unitsPerEm,isTTF=True); fb.setupGlyphOrder(order); fb.setupCharacterMap(cm)
    fb.setupGlyf(gl); fb.setupHorizontalMetrics({g:(f['hmtx'][g][0],gl[g].xMin if hasattr(gl[g],'xMin') and gl[g].numberOfContours else 0) for g in order})
    asc,desc=f['hhea'].ascent,f['hhea'].descent; fb.setupHorizontalHeader(ascent=asc,descent=desc)
    fb.setupNameTable({'familyName':family,'styleName':'Regular','uniqueFontIdentifier':family+' 1.0','fullName':family,'psName':family,'version':'Version 1.0',
      'copyright':'Derived from a font by MakeMusic, licensed under the SIL Open Font License 1.1','licenseDescription':'SIL Open Font License 1.1','licenseInfoURL':'https://openfontlicense.org'})
    fb.setupOS2(sTypoAscender=asc,sTypoDescender=desc,usWinAscent=max(asc,0),usWinDescent=abs(desc)); fb.setupPost(); fb.save(dst); print(dst,len(order),os.path.getsize(dst))
if __name__=='__main__':
    conv('cand/finalejazz/package/finalejazz.otf','../fonts/LivingNota.ttf','LivingNota')
    conv('cand/finalejazztext/package/finalejazztext.otf','../fonts/LivingTexto.ttf','LivingTexto')
