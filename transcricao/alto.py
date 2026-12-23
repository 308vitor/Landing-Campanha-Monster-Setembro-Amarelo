"""Sax Tenor MusicXML -> Sax Alto MusicXML.
Usage: alto.py in.musicxml out.musicxml [--part N]
Rule: alto keeps the SAME SOUNDING pitch as the tenor (written down a P4, key +1 sharp).
A phrase is moved up an octave (written up a P5) only when it would go below written LOW (Bb3)
and fits under HIGH (F6) that way. Phrases = notes between rests of >= 1 beat (or bar rests).
Displayed accidentals are recomputed per measure from the new key.
"""
import sys, re, copy
import xml.etree.ElementTree as ET

STEPS = 'CDEFGAB'
SEMI = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
LOW, HIGH = 10 + 12 * 3 + 12, 5 + 12 * 6 + 12   # midi of written Bb3 (58) and F6 (89)
SHARP_ORDER, FLAT_ORDER = 'FCGDAEB', 'BEADGCF'


def midi(step, alter, octv): return 12 * (octv + 1) + SEMI[step] + alter


def key_alter(fifths, step):
    if fifths > 0 and step in SHARP_ORDER[:fifths]: return 1
    if fifths < 0 and step in FLAT_ORDER[:-fifths]: return -1
    return 0


def transpose_pitch(step, alter, octv, dsteps, dsemi):
    i = STEPS.index(step) + dsteps
    nstep, noct = STEPS[i % 7], octv + i // 7
    target = midi(step, alter, octv) + dsemi
    nalter = target - midi(nstep, 0, noct)
    return nstep, nalter, noct


def main():
    src, dst = sys.argv[1], sys.argv[2]
    part_idx = int(sys.argv[sys.argv.index('--part') + 1]) if '--part' in sys.argv else 0
    raw = open(src, encoding='utf-8-sig').read()
    doctype = re.search(r'<!DOCTYPE[^>]*>', raw)
    root = ET.fromstring(raw.encode('utf-8'))
    parts = root.findall('part')
    plist = root.find('part-list')
    sps = plist.findall('score-part')
    keep_id = parts[part_idx].get('id')
    for p in parts:
        if p.get('id') != keep_id: root.remove(p)
    for sp in sps:
        if sp.get('id') != keep_id: plist.remove(sp)
    for g in plist.findall('part-group'): plist.remove(g)
    part = parts[part_idx]
    sp = [s for s in sps if s.get('id') == keep_id][0]
    for tag in ('part-name', 'part-abbreviation'):
        e = sp.find(tag)
        if e is not None: e.text = 'Sax Alto' if tag == 'part-name' else 'A. Sax'
    for e in sp.iter('instrument-name'): e.text = 'Sax Alto'
    for e in sp.iter('midi-program'): e.text = '66'
    for e in root.iter('credit-words'):
        if e.text and re.search(r'sax\s*tenor', e.text, re.I):
            e.text = re.sub(r'sax\s*tenor', 'Sax Alto', e.text, flags=re.I)
    wt = root.find('work/work-title')
    if wt is not None and wt.text:
        wt.text = re.sub(r'\s*-\s*(Grade|Sax Tenor|Sax)\s*$', '', wt.text)

    # ---- pass 1: collect notes in order, find phrases
    divisions = 1; beat = 1
    seq = []  # list of ('note', el) or ('break',)
    for m in part.findall('measure'):
        a = m.find('attributes')
        if a is not None:
            if a.find('divisions') is not None: divisions = int(a.find('divisions').text)
            t = a.find('time')
            if t is not None:
                bt = int(t.find('beat-type').text)
                beat = divisions * 4 // bt
        for n in m.findall('note'):
            if n.find('rest') is not None:
                d = n.find('duration')
                dur = int(d.text) if d is not None else 0
                if n.find('rest').get('measure') == 'yes' or dur >= beat:
                    seq.append(('break',))
            elif n.find('pitch') is not None:
                seq.append(('note', n))
    phrases, cur = [], []
    for it in seq:
        if it[0] == 'break':
            if cur: phrases.append(cur); cur = []
        else:
            cur.append(it[1])
    if cur: phrases.append(cur)

    def pm(n):
        p = n.find('pitch')
        al = p.find('alter')
        return midi(p.find('step').text, int(float(al.text)) if al is not None else 0, int(p.find('octave').text))

    shift = {}
    report = []
    for ph in phrases:
        lo = min(pm(n) for n in ph) - 5; hi = max(pm(n) for n in ph) - 5
        up = lo < LOW and hi + 12 <= HIGH
        # keep tied/slurred continuity: a whole phrase shares the choice
        for n in ph: shift[id(n)] = (4, 7) if up else (-3, -5)
        if up: report.append(len(ph))

    # ---- pass 2: transpose pitches + keys, recompute accidentals
    fifths = 0
    for m in part.findall('measure'):
        for k in m.iter('key'):
            f = k.find('fifths'); fifths = int(f.text) + 1
            if fifths > 7: fifths -= 12
            f.text = str(fifths)
        for tr in m.iter('transpose'):
            tr.find('diatonic').text = '-5'; tr.find('chromatic').text = '-9'
            oc = tr.find('octave-change')
            if oc is not None: tr.remove(oc)
        state = {}
        for n in m.findall('note'):
            p = n.find('pitch')
            if p is None: continue
            al = p.find('alter')
            step, alter, octv = p.find('step').text, int(float(al.text)) if al is not None else 0, int(p.find('octave').text)
            ds, dm = shift.get(id(n), (-3, -5))
            ns, na, no = transpose_pitch(step, alter, octv, ds, dm)
            p.find('step').text = ns; p.find('octave').text = str(no)
            if na:
                if al is None:
                    al = ET.Element('alter'); p.insert(1, al)
                al.text = str(na)
            elif al is not None:
                p.remove(al)
            # accidental display
            tie_stop = any(t.get('type') == 'stop' for t in n.findall('tie'))
            cur_alt = state.get((ns, no), key_alter(fifths, ns))
            acc = n.find('accidental')
            need = (na != cur_alt) and not tie_stop
            if need:
                name = {-2: 'flat-flat', -1: 'flat', 0: 'natural', 1: 'sharp', 2: 'double-sharp'}[na]
                if acc is None:
                    acc = ET.Element('accidental')
                    # MusicXML order: accidental goes after type/dot
                    idx = 0
                    for i, ch in enumerate(list(n)):
                        if ch.tag in ('pitch', 'duration', 'tie', 'voice', 'type', 'dot', 'cue', 'grace', 'chord', 'instrument'):
                            idx = i + 1
                    n.insert(idx, acc)
                acc.text = name
            elif acc is not None:
                n.remove(acc)
            if n.find('grace') is None or True:
                state[(ns, no)] = na
    body = ET.tostring(root, encoding='unicode')
    out = '<?xml version="1.0" encoding="UTF-8"?>\n' + (doctype.group(0) + '\n' if doctype else '') + body
    open(dst, 'w', encoding='utf-8').write(out)
    print(f'{dst}: {len(phrases)} frases, {len(report)} subidas 8va')


if __name__ == '__main__':
    main()
