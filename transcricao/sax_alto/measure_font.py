"""only measures (bbox/advance) of the reference glyphs, to calibrate the open font"""
import io,glob,json,re
from pypdf import PdfReader
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
M={}
for f in sorted(glob.glob('drv/pdf/*.pdf')):
    r=PdfReader(f)
    for pg in r.pages:
        for k,fo in pg['/Resources'].get('/Font',{}).items():
            fo=fo.get_object(); n=fo['/BaseFont'].split('+')[-1]
            if 'TTk' not in n: continue
            fd=fo['/FontDescriptor'].get_object(); t=TTFont(io.BytesIO(fd['/FontFile2'].get_object().get_data()))
            up=t['head'].unitsPerEm; gs=t.getGlyphSet(); cm={}
            for st in t['cmap'].tables: cm.update({(st.platformID,c):g for c,g in st.cmap.items()})
            enc='mac_roman' if fo.get('/Encoding')=='/MacRomanEncoding' else 'cp1252' if fo.get('/Encoding')=='/WinAnsiEncoding' else None
            tu={}
            if '/ToUnicode' in fo:
                s=fo['/ToUnicode'].get_object().get_data().decode('latin1')
                for blk in re.findall(r'beginbfchar(.*?)endbfchar',s,re.S):
                    for a,b in re.findall(r'<(\w+)>\s*<(\w+)>',blk): tu[int(a,16)]=bytes.fromhex(b).decode('utf-16-be')
                for blk in re.findall(r'beginbfrange(.*?)endbfrange',s,re.S):
                    for a,b,c in re.findall(r'<(\w+)>\s*<(\w+)>\s*<(\w+)>',blk):
                        for i in range(int(a,16),int(b,16)+1): tu[i]=chr(int(c,16)+i-int(a,16))
            for code in range(fo['/FirstChar'],fo['/LastChar']+1):
                g=None
                for pl in (1,3,0):
                    g=g or cm.get((pl,code)) or cm.get((pl,0xF000+code))
                if not g or g=='.notdef': continue
                u=tu.get(code) or (bytes([code]).decode(enc,'replace') if enc else chr(code))
                bp=BoundsPen(gs); gs[g].draw(bp)
                if bp.bounds: M.setdefault(n,{}).setdefault(u,([round(v/up,4) for v in bp.bounds],round(gs[g].width/up,4)))
json.dump(M,open('../fonts/medidas_referencia.json','w'),ensure_ascii=False,indent=0)
for n in M: print(n,len(M[n]))
