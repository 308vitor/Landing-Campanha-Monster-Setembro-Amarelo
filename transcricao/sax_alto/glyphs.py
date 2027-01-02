"""drawing symbols of the reference part (Sonata-style codes) -> Finale Jazz (SMuFL), scaled to the same box"""
import json,os
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
MAP={'œ':0xE0A4,'˙':0xE0A3,'w':0xE0A2,'¿':0xE0A9,'#':0xE262,'b':0xE260,'n':0xE261,'x':0xE263,'B':0xE264,'.':0xE4A2,'‰':0xE4E6,'\uf0c5':0xE4E7,'Œ':0xE4E5,'Ó':0xE4E4,'\uf0b7':0xE4E3,
'J':0xE241,'j':0xE240,'R':0xE243,'r':0xE242,'&':0xE050,'?':0xE062,'>':0xE4A0,'^':0xE4AC,'v':0xE4AD,'-':0xE4A4,'˘':0xE4B0,'ﬂ':0xE4B1,'¨':0xE4AE,'Ë':0xE4AF,"'":0xE4B2,'tsb':0xE4B3,'\uf042':0xE4B4,'¸':0xE4B5,'U':0xE4C0,
'F':0xE52D,'P':0xE52C,'f':0xE522,'p':0xE520,'ƒ':0xE52F,'Í':0xE534,'ß':0xE539,'é':0xE5D7,'\uf0ca':0xE5D0,'⁄':0xE5D4,'%':0xE047,'sf':0xE536,'ﬁ':0xE048,'\ued02':0xE56D}
for d in '0123456789': MAP[d]=0xE080+int(d)
class Glyphs:
    def __init__(s,metrics,nota,texto):
        M=json.load(open(metrics)); s.ref={}
        for f in('TTkJazz','TTkJazzAdd','TTkStava'):
            for k,(b,w) in M[f].items(): s.ref[k]=(b,w)
        s.tempo=M['TTkTempo']; s.N=s._open(nota); s.T=s._open(texto)
    def _open(s,p):
        f=TTFont(p); gs=f.getGlyphSet(); cm=f.getBestCmap(); up=f['head'].unitsPerEm; d={}
        for c,g in cm.items():
            b=BoundsPen(gs); gs[g].draw(b)
            if b.bounds: d[c]=[v/up for v in b.bounds]
        return d
    def box(s,t):            # box in em units of the reference symbol (y up)
        return s.ref[t][0] if t in s.ref else s.N[MAP[t]]
    def fit(s,t):            # (font, codepoint, sx, sy, dx, dy)
        c=MAP[t]; o=s.N[c]
        if t not in s.ref: return 'N',c,1,1,0,0
        r=s.ref[t][0]
        if t=='\ued02':
            k=(r[2]-r[0])/(o[2]-o[0]); return 'N',c,k,k,r[0]-k*o[0],(r[1]+r[3]-k*(o[1]+o[3]))/2
        sx=(r[2]-r[0])/(o[2]-o[0]); sy=(r[3]-r[1])/(o[3]-o[1])
        if abs(sx-1)<.02: sx=1
        if abs(sy-1)<.02: sy=1
        return 'N',c,sx,sy,(r[0]+r[2]-sx*(o[0]+o[2]))/2,(r[1]+r[3]-sy*(o[1]+o[3]))/2
    def fit_tempo(s,t):
        r=s.tempo[t][0]; F,c=('N',0xE1D5) if t=='D' else ('T',ord(t)); o=(s.N if F=='N' else s.T)[c]
        sx=(r[2]-r[0])/(o[2]-o[0]); sy=(r[3]-r[1])/(o[3]-o[1]); return F,c,sx,sy,r[0]-sx*o[0],r[1]-sy*o[1]
