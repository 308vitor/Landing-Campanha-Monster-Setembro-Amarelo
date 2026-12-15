"""Compare two MusicXML scores note-by-note (pitch, duration, articulations). Usage: compare.py ref.musicxml mine.musicxml"""
import sys, music21 as m21
def notes(path):
    s = m21.converter.parse(path, forceSource=True)
    out = []
    for pi, p in enumerate(s.parts):
        seq = []
        for me in p.getElementsByClass('Measure'):
            mi = me.number
            for n in me.recurse().notesAndRests:
                if n.duration.isGrace: continue
                if n.isRest: pc = 'r'
                elif n.isChord: pc = '+'.join(sorted(x.nameWithOctave for x in n.pitches))
                else: pc = n.pitch.nameWithOctave
                arts = ''.join(sorted(a.name[0] for a in n.articulations))
                seq.append((mi, float(me.offset + n.offset) if False else float(n.offset), pc, float(n.quarterLength), arts, bool(n.tie and n.tie.type in ('start','continue'))))
        out.append((p.partName, seq))
    return out
A, B = notes(sys.argv[1]), notes(sys.argv[2])
import difflib
tot = ok = 0
for (na, sa), (nb, sb) in zip(A, B):
    # collapse rests: compare sounding notes + positions
    fa = [x for x in sa if x[2] != 'r']; fb = [x for x in sb if x[2] != 'r']
    key = lambda x: (x[0], round(x[1],3), x[2], round(x[3],3))
    sm = difflib.SequenceMatcher(a=[key(x) for x in fa], b=[key(x) for x in fb], autojunk=False)
    match = sum(b.size for b in sm.get_matching_blocks())
    artm = sum(1 for x, y in zip(fa, fb) if key(x) == key(y) and x[4] == y[4])
    print(f'{na:22s} vs {nb:12s}: notas ref={len(fa)} minhas={len(fb)}  iguais(altura+ritmo+posição)={match}  articulações iguais={artm}')
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != 'equal':
            print('   ', tag, 'REF', fa[i1:i2][:6], '\n        MEU', fb[j1:j2][:6])
    tot += max(len(fa), len(fb)); ok += match
print(f'TOTAL: {ok}/{tot} = {100*ok/max(tot,1):.1f}%')
