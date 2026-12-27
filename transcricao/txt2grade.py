#!/usr/bin/env python3
"""
txt2grade.py - converte uma transcrição em texto (.grade.txt) para MusicXML 3.0 no
padrão das "Grades" da Banda Living (Sax tenor / Trompete / Trombone, como exportado do Notion).

Uso:  python3 txt2grade.py entrada.grade.txt [saida.musicxml]

FORMATO DO TEXTO
----------------
Cabeçalho (linhas "chave: valor" antes da primeira parte):
    title: Ameaça               -> work-title "Ameaça - Grade" (com uma parte só, "Ameaça")
    pickup: 1                   (opcional) 1º compasso incompleto (anacruse) sem renumerar
    start: 0                    (opcional) numeração começa em 0 (compasso 0 = intro/anacruse)
    composer: Banda Living
    arranger: Fulano            (opcional) arranjador
    time: 4/4                   (fórmula inicial)
    beams: half                 (opcional) colcheias ligadas por meio compasso no 4/4, como o Notion

Cada parte começa com:
    @part Sax tenor | clef=G2 | key=-1 | transpose=-8,-14
    @part Trompete  | clef=G2 | key=-1 | transpose=-1,-2
    @part Guitarra  | clef=G2 | key=3 | transpose=0,0,-1        (terceiro número: oitavas, para quem soa uma oitava abaixo do escrito)
    @part Trombone  | clef=F4 | key=-3
    @part Voz       | clef=G2 | key=3 | transpose=0,0,-1        (nome que começa com "Voz": dinâmica em cima, porque embaixo vai a letra)
    @part Piano     | clef=G2 | clef2=F4 | key=3      duas pautas (mão esquerda depois de "&&")
    @part Bateria   | clef=P                          bateria: bd bumbo, sn caixa, hh chimbal fechado, ho aberto, hf no pé,
                                                      rd condução, cr ataque, t1 t2 t3 tons (agudo, médio, surdo)
(key = armadura ESCRITA da parte; alturas sempre ESCRITAS, como aparecem no PDF; "| abrev=S. Ten." é o nome curto dos sistemas seguintes;
 "| gliss=linha" troca o glissando com texto pela linha simples: no Notion a palavra "gliss." alarga o compasso inteiro da grade;
 "| som=piano acústico" escolhe o som que o programa toca: sem isso, a pauta de piano entra como piano elétrico)

Depois, compassos separados por "|". Linhas começando com # são comentários.
Opcionalmente "%60" dentro de um compasso afirma que ele é o compasso 60 (checagem com o PDF).

Notas:  <altura><oitava>/<dur>[pontos][mods]
    altura: c d e f g a b, acidente opcional '#','b','n','##','bb' (acidente escrito = impresso)
    oitava: número científico (c4 = dó central). dur: 1 2 4 8 16 32 ('.' pontos de aumento)
    Se omitir "/dur", repete a duração anterior.  Ex: d5/8 e5 f#5 g5/4.
    r/4 = pausa;  R = pausa de compasso inteiro;  R*8 = 8 compassos de pausa (expande)
    <c5 e5>/4 = acorde          <c5~ e5>/4 = só o dó fica ligado          <sn hh>/8 = caixa e chimbal juntos
    g:f#5/16 = nota de apojatura (grace)
Modificadores (sufixo da nota): >  acento  '  staccato  _ tenuto  ^ marcato
    ~ ligadura (tie) para a próxima   ( início de ligadura de expressão   ) fim
    F fermata   G nota-fantasma (entre parênteses)   X cabeça em x   S scoop   D falloff (DD queda longa)   O doit   L glissando até a próxima nota
    M mordente   W mordente superior   T trinado (numa nota ligada, a linha ondulada vai até a última);
    Tn T# Tb = trinado com acidente na nota de cima
    =txt  letra/lyric (ex: =1)
Quiálteras: {3 d5/8 e5 f5}  (3 no tempo de 2),  {5:4 ...}, {6:4 ...}
Diretivas (tokens soltos no compasso, valem na posição em que aparecem):
    "texto"     texto acima (intro, solo, refrão...)      _"texto"   texto abaixo da pauta
    @A  @"I Will Survive"   marca de ensaio (nome da música no pot-pourri)
    [F#m7(9)] [A7/C#]       cifra em cima da próxima nota (no tom ESCRITO da parte, sem espaço dentro)
    !mf !f !p !ff !sfz ...   dinâmica
    cresc  dim  hp/        início de < , início de > , fim do hairpin
    tempo=120   metrônomo (semínima)    tempo=73.  semínima pontuada (6/8)   tempo=100h  mínima (2/2)
    T2/4        mudança de fórmula        K-2  mudança de armadura
    8va  8vae   início / fim de oitava acima (a altura no texto continua a REAL, uma oitava acima do que se vê)
    rs  re      início / fim de ritornelo (repeat)
    dbl  fin    barra dupla (direita) / barra final
    dblL        barra dupla à esquerda (como o Notion exporta)
    v1 v2 v1,2  início de casa (volta) N (v1,2 = casa "1.2.")        v1e  fim da casa (fechada)   v2o fim aberto
    REG         compasso de regência: semínimas em x numeradas 1..n + texto "regência:"
    REG8        idem com colcheias (1..2n)
    SEGNO CODA  sinais de segno / coda (D.S., To Coda: use "texto")
    &           segunda voz no compasso (o que vem depois do & é a voz 2, hastes para baixo)
    &&          pauta de baixo (mão esquerda do piano): os acidentes de uma pauta não valem na outra
"""
import re, sys, math
from fractions import Fraction as Fr
from xml.sax.saxutils import escape

TYPES = {Fr(4): 'whole', Fr(2): 'half', Fr(1): 'quarter', Fr(1, 2): 'eighth',
         Fr(1, 4): '16th', Fr(1, 8): '32nd', Fr(1, 16): '64th'}
STEPS = 'CDEFGAB'
SHARP_ORDER = 'FCGDAEB'
# sufixo da cifra -> tipo no MusicXML (o que aparece na folha é sempre o sufixo escrito, em "text")
CIFRAS = {'': 'major', 'm': 'minor', '7': 'dominant', '7M': 'major-seventh', 'm7': 'minor-seventh', '6': 'major-sixth', 'm6': 'minor-sixth',
          '9': 'dominant-ninth', '7(9)': 'dominant-ninth', '7M(9)': 'major-ninth', 'm7(9)': 'minor-ninth', 'm7(9,11)': 'minor-11th', '7(9,11)': 'dominant-11th', '7M(9,11)': 'major-11th', 'm7(9,11,13)': 'minor-13th', '13': 'dominant-13th', '7(13)': 'dominant-13th',
          'm7(b5)': 'half-diminished', 'º': 'diminished', 'º7': 'diminished-seventh', '+': 'augmented', '7(#5)': 'augmented-seventh',
          'm(7M)': 'major-minor', 'sus4': 'suspended-fourth', '4': 'suspended-fourth', '7(11)': 'dominant-11th', 'm7(11)': 'minor-11th'}
# bateria: linha da pauta (como na clave de sol), cabeça, nota do General MIDI e nome da peça. São as posições do kit do Notion.
PERC = {'bd': ('F', 4, None, 36, 'Bumbo'), 'sn': ('C', 5, None, 38, 'Caixa'), 'hh': ('G', 5, 'x', 42, 'Chimbal fechado'), 'ho': ('G', 5, 'x', 46, 'Chimbal aberto'),
        'hf': ('D', 4, 'x', 44, 'Chimbal no pé'), 'rd': ('F', 5, 'x', 51, 'Prato de condução'), 'cr': ('A', 5, 'x', 49, 'Prato de ataque'),
        't1': ('E', 5, None, 50, 'Tom agudo'), 't2': ('D', 5, None, 47, 'Tom médio'), 't3': ('A', 4, None, 43, 'Surdo')}
def tipo_cifra(suf):
    """tipo MusicXML de um sufixo de cifra. O Notion desenha a cifra pelo tipo (ignora o texto e os <degree>), então as tensões escolhem o tipo mais próximo."""
    if suf in CIFRAS:
        return CIFRAS[suf]
    base, _, resto = suf.partition('(')
    t = set(re.findall(r'[b#]?\d+', resto))
    if 'sus' in base:
        return 'suspended-fourth'
    if base == 'm' and '7M' in resto:
        return 'major-minor'
    if base.startswith('7M'):
        return 'major-ninth' if '9' in t else 'major-seventh'
    if base.startswith('m7'):
        return 'half-diminished' if 'b5' in t else 'minor-11th' if '11' in t else 'minor-ninth' if '9' in t else 'minor-seventh'
    if base.startswith('m'):
        return 'minor'
    if base.startswith('7'):
        return 'augmented-seventh' if t & {'#5', 'b13'} else 'dominant-13th' if '13' in t else 'dominant-11th' if '11' in t else 'dominant-ninth' if '9' in t else 'dominant'
    return 'other'


CIFRA_RE = re.compile(r'\[([A-G])(#|b)?([^\]]*?)(?:/([A-G])(#|b)?)?\]')


def key_alter(fifths, step):
    if fifths > 0 and step in SHARP_ORDER[:fifths]:
        return 1
    if fifths < 0 and step in SHARP_ORDER[::-1][:-fifths]:
        return -1
    return 0


class Err(Exception):
    pass


def dur_of(den, dots):
    base = Fr(4, int(den))  # in quarters
    d, add = base, base
    for _ in range(dots):
        add /= 2
        d += add
    return base, d


NOTE_RE = re.compile(r"^(g:)?(<[^>]+>|[a-gA-G](?:##|bb|#|b|n)?\d|r|R)(?:/(\d+))?(\.*)(.*)$")
PERC_RE = re.compile(r"^(g:)?(<[^>]+>|%s|r|R)(?:/(\d+))?(\.*)(.*)$" % '|'.join(PERC))
PITCH_RE = re.compile(r"^([a-gA-G])(##|bb|#|b|n)?(\d)(~)?$")


def tokenize(m):
    # keep quoted strings and {tuplet groups} as markers
    toks = re.findall(r'@"[^"]*"|_"[^"]*"|"[^"]*"|\{\d+(?::\d+)?|\}|<[^>]+>[^\s{}]*|[^\s{}]+', m)
    return toks


class Part:
    def __init__(self, header):
        bits = [b.strip() for b in header.split('|')]
        self.name = bits[0]
        self.clef = 'G2'
        self.clef2 = None
        self.abrev = None
        self.som = None
        self.gliss = 'glissando'
        self.key = 0
        self.transpose = None
        for b in bits[1:]:
            k, v = b.split('=')
            if k == 'clef':
                self.clef = v
            elif k == 'clef2':
                self.clef2 = v
            elif k == 'abrev':
                self.abrev = v
            elif k == 'som':
                self.som = v
            elif k == 'gliss':
                self.gliss = {'linha': 'slide', 'texto': 'glissando'}[v]
            elif k == 'key':
                self.key = int(v)
            elif k == 'transpose':
                self.transpose = tuple(int(x) for x in v.split(','))
        self.perc = self.clef == 'P'
        self.raw = []


def ordem_pautas(evs):
    """Para o Notion, o "8va" vale para tudo o que vem depois dele no arquivo, até na outra pauta: se a linha fica aberta
    no fim do compasso, a mão esquerda vai escrita antes da direita (o MusicXML aceita as duas ordens)."""
    i2 = next((i for i, e in enumerate(evs) if e.kind != 'backup' and getattr(e, 'staff', 1) == 2), None)
    if i2 is None:
        return evs
    b = max(i for i in range(i2) if evs[i].kind == 'backup')
    linha = [e.text for e in evs[:b] if e.kind == 'oitava']
    return evs[b + 1:] + [evs[b]] + evs[:b] if linha and linha[-1] == 'down' else evs


def parse(path):
    head, parts = {}, []
    cur = None
    for line in open(path, encoding='utf-8'):
        line = line.rstrip('\n')
        s = line.strip()
        if not s or s.startswith('#'):
            continue
        if s.startswith('@part '):
            cur = Part(s[6:])
            parts.append(cur)
            continue
        if cur is None:
            k, v = s.split(':', 1)
            head[k.strip()] = v.strip()
        else:
            cur.raw.append(s)
    for p in parts:
        body = ' '.join(p.raw)
        ms = [m.strip() for m in body.split('|')]
        p.measures_src = [m for m in ms if m]
    return head, parts


class Ev:  # a musical event (note/chord/rest) or direction
    def __init__(self, **kw):
        self.__dict__.update(kw)


def build_part(p, head):
    """Returns list of measures; each measure = dict(attrs..., events=[...])"""
    num, den = map(int, head.get('time', '4/4').split('/'))
    ts = (num, den)
    fifths = p.key
    out = []
    lastdur = ('4', 0)
    ligadas = {}  # voz -> {(step, oct): alter} das notas ligadas à próxima (o acidente atravessa a barra)
    for src in p.measures_src:
        toks = tokenize(src)
        # multi-rest expansion
        mm = re.fullmatch(r'R\*(\d+)', toks[-1]) if toks else None
        meas = dict(events=[], left=None, right=None, ending=None, time=None, key=None,
                    assert_no=None, src=src)
        events = meas['events']
        tuplet = None
        accs = {}
        voz = pauta = 1   # vozes 1, 2... na pauta de cima e 5, 6... na de baixo
        reps = 1
        for t in toks:
            if t.startswith('%'):
                meas['assert_no'] = int(t[1:]); continue
            if t in ('&', '&&'):
                if t == '&&':
                    if not p.clef2 or pauta == 2:
                        raise Err(f'"&&" só uma vez, em parte com clef2: {src}')
                    pauta, voz, accs = 2, 5, {}
                else:
                    voz += 1
                events.append(Ev(kind='backup')); continue
            if t.startswith('['):
                c = CIFRA_RE.fullmatch(t)
                if not c:
                    raise Err(f'cifra inválida "{t}" no compasso: {src}')
                events.append(Ev(kind='harm', cifra=c.groups())); continue
            if t in ('SEGNO', 'CODA'):
                events.append(Ev(kind=t.lower())); continue
            if t.startswith('"'):
                events.append(Ev(kind='words', text=t[1:-1])); continue
            if t.startswith('_"'):
                events.append(Ev(kind='words', text=t[2:-1], below=True)); continue
            if t.startswith('@'):
                events.append(Ev(kind='rehearsal', text=t[1:].strip('"'))); continue
            if t.startswith('!'):
                events.append(Ev(kind='dyn', text=t[1:])); continue
            if t in ('8va', '8vae'):
                events.append(Ev(kind='oitava', text='down' if t == '8va' else 'stop')); continue
            if t in ('cresc', 'dim', 'hp/'):
                events.append(Ev(kind='wedge', text={'cresc': 'crescendo', 'dim': 'diminuendo', 'hp/': 'stop'}[t])); continue
            if t.startswith('tempo='):
                events.append(Ev(kind='tempo', text=t[6:])); continue
            if re.fullmatch(r'T\d+/\d+', t):
                a, b = t[1:].split('/'); ts = (int(a), int(b)); meas['time'] = ts; continue
            if re.fullmatch(r'K-?\d+', t):
                fifths = int(t[1:]); meas['key'] = fifths; continue
            if t == 'rs': meas['left'] = 'repeat'; continue
            if t == 'dblL': meas['left'] = 'light-light'; continue
            if t == 're': meas['right'] = 'repeat'; continue
            if t == 'dbl': meas['right'] = 'light-light'; continue
            if t == 'fin': meas['right'] = 'light-heavy'; continue
            if re.fullmatch(r'v\d+(,\d+)*', t): meas['ending'] = ('start', t[1:].replace(',', ', ')); continue
            if re.fullmatch(r'v\d+(,\d+)*e', t): meas['ending_stop'] = ('stop', t[1:-1].replace(',', ', ')); continue
            if re.fullmatch(r'v\d+(,\d+)*o', t): meas['ending_stop'] = ('discontinue', t[1:-1].replace(',', ', ')); continue
            if t in ('REG', 'REG8'):
                if t == 'REG8' and ts[1] < 8:
                    n, d = ts[0] * (8 // ts[1]), '8'
                else:
                    n, d = ts[0], str(ts[1])
                events.append(Ev(kind='words', text='regência:', below=True))
                for i in range(1, n + 1):
                    base, dd = dur_of(d, 0)
                    events.append(Ev(kind='note', grace=False, rest=False, pitches=[('B', key_alter(fifths, 'B'), 4, None, False, None)] if p.clef.startswith('G') else [('A', key_alter(fifths, 'A'), 3, None, False, None)],
                                     dur=dd, typ=TYPES[base], dots=0, mods=dict(X=True, lyric=str(i)), tuplet=None, mrest=False))
                continue
            if re.fullmatch(r'R\*\d+', t):
                reps = int(t[2:]); t = 'R'
            if t.startswith('{'):
                a = t[1:].split(':'); act = int(a[0]); nor = int(a[1]) if len(a) > 1 else {3: 2, 5: 4, 6: 4, 7: 4, 2: 3}[act]
                tuplet = dict(actual=act, normal=nor, notes=[]); continue
            if t == '}':
                tn = tuplet['notes']; tn[0].tup_start = True; tn[-1].tup_stop = True; tuplet = None; continue
            m = (PERC_RE if p.perc else NOTE_RE).match(t)
            if not m:
                raise Err(f'token inválido "{t}" no compasso: {src}')
            tied = ligadas.get(voz, {})
            grace, ptxt, dden, dots, mods = m.groups()
            if dden:
                lastdur = (dden, len(dots))
            elif dots:
                lastdur = (lastdur[0], len(dots))
            if ptxt == 'R':
                events.append(Ev(kind='note', rest=True, mrest=True, pitches=[], grace=False, mods={'fermata': True} if 'F' in mods else {}, tuplet=None))      # RF: pausa do compasso com fermata
                ligadas[voz] = {}
                continue
            base, dd = dur_of(lastdur[0], lastdur[1])
            if base not in TYPES:
                raise Err(f'duração inválida em "{t}"')
            pitches = []
            if ptxt != 'r':
                plist = ptxt[1:-1].split() if ptxt.startswith('<') else [ptxt]
                for pp in plist:
                    if p.perc:
                        if pp not in PERC:
                            raise Err(f'peça da bateria desconhecida "{pp}" em "{t}"')
                        pitches.append((PERC[pp][0], 0, PERC[pp][1], None, False, pp)); continue
                    pm = PITCH_RE.match(pp)
                    if not pm:
                        raise Err(f'altura inválida "{pp}" em "{t}"')
                    step, acc, octv = pm.group(1).upper(), pm.group(2), int(pm.group(3))
                    if acc:
                        alter = {'#': 1, 'b': -1, 'n': 0, '##': 2, 'bb': -2}[acc]
                        accs[(step, octv)] = alter
                        accname = {'#': 'sharp', 'b': 'flat', 'n': 'natural', '##': 'double-sharp', 'bb': 'flat-flat'}[acc]
                    elif (step, octv) in tied and (step, octv) not in accs:
                        alter = tied[(step, octv)]; accname = None
                    else:
                        alter = accs.get((step, octv), key_alter(fifths, step))
                        accname = None
                    pitches.append((step, alter, octv, accname, bool(pm.group(4)), None))
            md = {}
            mm2 = re.search(r'=(.+)$', mods)
            if mm2:
                md['lyric'] = mm2.group(1); mods = mods[:mm2.start()]
            for ch in mods:
                if ch == '>': md['accent'] = True
                elif ch == "'": md['staccato'] = True
                elif ch == '_': md['tenuto'] = True
                elif ch == '^': md['strong'] = True
                elif ch == '~': md['tie'] = True
                elif ch == '(': md['slur_start'] = md.get('slur_start', 0) + 1
                elif ch == ')': md['slur_stop'] = md.get('slur_stop', 0) + 1
                elif ch == 'F': md['fermata'] = True
                elif ch == 'X': md['X'] = True
                elif ch == 'G': md['fantasma'] = True
                elif ch == 'S': md['scoop'] = True
                elif ch == 'D': md['falloff'] = 'long' if md.get('falloff') else True
                elif ch == 'O': md['doit'] = True
                elif ch == 'L': md['gliss'] = True
                elif ch == 'M': md['mordent'] = True
                elif ch == 'W': md['invmordent'] = True
                elif ch == 'T': md['trill'] = True
                elif ch in '#bn' and md.get('trill'): md['trill'] = {'#': 'sharp', 'b': 'flat', 'n': 'natural'}[ch]
                else:
                    raise Err(f'modificador desconhecido "{ch}" em "{t}"')
            ev = Ev(kind='note', grace=bool(grace), rest=(ptxt == 'r'), mrest=False, pitches=pitches,
                    dur=dd if not grace else Fr(0), typ=TYPES[base], dots=lastdur[1], mods=md, tuplet=tuplet)
            if md.get('tie'):
                ev.pitches = pitches = [q[:4] + (True,) + q[5:] for q in pitches]
            if not grace:
                ligadas[voz] = {(q[0], q[2]): q[1] for q in pitches if q[4]}
            if tuplet is not None and not grace:
                ev.dur = dd * Fr(tuplet['normal'], tuplet['actual'])
                tuplet['notes'].append(ev)
            events.append(ev)
        meas['ts'] = ts
        meas['fifths'] = fifths
        vv, st, vozes = 1, 1, {}
        for tk in [t for t in toks if t in ('&', '&&')] + [None]:
            vozes[st] = vozes.get(st, 0) + 1
            if tk == '&&': st = 2
        st = 1; seps = iter([t for t in toks if t in ('&', '&&')])
        for ev in events:
            if ev.kind == 'backup':
                if next(seps) == '&&': vv, st = 5, 2
                else: vv += 1
            ev.voice, ev.staff = vv, st
        meas['nvoices'] = vozes          # pauta -> número de vozes
        if reps > 1:
            out.append(meas)
            for _ in range(reps - 1):
                out.append(dict(events=[Ev(kind='note', rest=True, mrest=True, pitches=[], grace=False, mods={}, tuplet=None)],
                                left=None, right=None, ending=None, time=None, key=None, assert_no=None, ts=ts, fifths=fifths, src='(R*)'))
            # barline tokens written with R*n belong to the LAST measure of the run (right side)
            last = out[-1]
            for k in ('right', 'ending_stop'):
                if meas.get(k):
                    last[k] = meas[k]; meas[k] = None if k == 'right' else meas.pop(k)
        else:
            out.append(meas)
    return out


def beam_groups(ms, beat, half=False):
    """assign beams per beat (per voice)"""
    segs, cur = [], []
    for ev in ms['events']:
        if ev.kind == 'backup':
            segs.append(cur); cur = []
        else:
            cur.append(ev)
    segs.append(cur)
    for seg in segs:
        _beam_groups({'events': seg}, beat, half)


def _beam_groups(ms, beat, half=False):
    pos = Fr(0)
    only8 = {}   # metade do compasso só com colcheias: uma barra só (4/4)
    if half:
        for ev in ms['events']:
            if ev.kind != 'note' or ev.grace or ev.mrest:
                continue
            h = int(pos // 2)
            only8[h] = only8.get(h, True) and (ev.typ not in ('16th', '32nd', '64th') and not (ev.typ == 'eighth' and ev.dots) and ev.tuplet is None)
            pos += ev.dur
        pos = Fr(0)
    groups, cur, curbeat = [], [], None
    for ev in ms['events']:
        if ev.kind != 'note' or ev.grace or ev.mrest:
            continue
        h = int(pos // 2)
        b = ('h', h) if only8.get(h) else int(pos // beat)
        beamable = (not ev.rest and not ev.mrest and ev.typ in ('eighth', '16th', '32nd', '64th'))
        if not beamable or b != curbeat:
            if len(cur) > 1: groups.append(cur)
            cur = []
        if beamable:
            if not cur: curbeat = b
            cur.append(ev)
        pos += ev.dur
        if pos % (2 if only8.get(h) else beat) == 0 and pos > 0:
            if len(cur) > 1: groups.append(cur)
            cur, curbeat = [], None
    if len(cur) > 1: groups.append(cur)
    lvl = {'eighth': 1, '16th': 2, '32nd': 3, '64th': 4}
    for g in groups:
        for i, ev in enumerate(g):
            ev.beams = {1: 'begin' if i == 0 else 'end' if i == len(g) - 1 else 'continue'}
        for L in (2, 3, 4):
            i = 0
            while i < len(g):
                if lvl[g[i].typ] >= L:
                    j = i
                    while j + 1 < len(g) and lvl[g[j + 1].typ] >= L:
                        j += 1
                    if j > i:
                        for k in range(i, j + 1):
                            g[k].beams[L] = 'begin' if k == i else 'end' if k == j else 'continue'
                    else:
                        g[i].beams[L] = 'backward hook' if i == len(g) - 1 or (i > 0 and g[i - 1].dots) else 'forward hook'
                    i = j + 1
                else:
                    i += 1


def lcm(a, b): return a * b // math.gcd(a, b)


def emit(head, parts, built):
    divs = 1
    for ms in built:
        for m in ms:
            for ev in m['events']:
                if ev.kind == 'note' and not ev.mrest and not ev.grace:
                    divs = lcm(divs, ev.dur.denominator)
    O = []
    w = O.append
    title = head.get('title', 'Sem título')
    w('<?xml version="1.0" encoding="UTF-8"?>')
    w('<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">')
    w('<score-partwise version="3.0">')
    w(f'  <work><work-title>{escape(title)}{" - Grade" if len(parts) > 1 else ""}</work-title></work>')
    w(f'  <identification><creator type="composer">{escape(head.get("composer", "Banda Living"))}</creator>'
      + (f'<creator type="arranger">{escape(head["arranger"])}</creator>' if head.get('arranger') else '') +
      '<encoding><software>txt2grade</software></encoding></identification>')
    w('  <defaults><scaling><millimeters>5.6444</millimeters><tenths>40</tenths></scaling>'
      '<page-layout><page-height>2104</page-height><page-width>1488</page-width>'
      '<page-margins type="both"><left-margin>112</left-margin><right-margin>112</right-margin>'
      '<top-margin>135</top-margin><bottom-margin>112</bottom-margin></page-margins></page-layout></defaults>')
    w('  <part-list>')
    # O Notion acha o instrumento pelo instrument-name traduzido ou pelo código universal do instrument-sound; o que ele
    # não acha vira piano ("Baixo elétrico" virava). Nos metais vale o nome dele; na base, o código. Programa GM ele ignora.
    # O "En Bb" depois do nome é uma chave dele ("Exibir Tom do Instrumento") que o MusicXML não alcança: ver PROCESSO.md.
    sounds = {'sax alto': ('Sax alto (orq.)',) * 2, 'sax': ('Sax tenor (Jazz)',) * 2, 'trompete': ('Trompete',) * 2, 'flugelhorn': ('Trompete',) * 2, 'trombone': ('Trombone',) * 2,
              'flauta': ('Flauta',) * 2, 'piano acústico': ('Piano', 'keyboard.piano.grand'), 'piano': ('Piano elétrico', 'keyboard.piano.electric'), 'guitarra': ('Guitarra elétrica', 'pluck.guitar.electric'),
              'baixo': ('Baixo elétrico', 'pluck.bass.electric'), 'voz': ('Voz', 'voice.vocals')}
    for i, p in enumerate(parts, 1):
        # Bateria é um instrumento só, como o Notion exporta: a peça ele tira da linha e da cabeça da nota (PERC). Com um
        # instrumento por peça ele ficava com o primeiro ("Bumbo") e a pauta inteira tocava com um som só.
        nome, snd = ('Bateria', 'drum.group.set') if p.perc else sounds[p.som.lower()] if p.som else next((v for k, v in sounds.items() if k in p.name.lower()), (p.name, p.name))
        canal = 10 if p.perc else i + (i >= 10)          # o 10 é o da bateria
        w(f'    <score-part id="P{i}"><part-name>{escape(p.name)}</part-name>' + (f'<part-abbreviation>{escape(p.abrev)}</part-abbreviation>' if p.abrev else '') +
          f'<score-instrument id="P{i}-I1"><instrument-name>{escape(nome)}</instrument-name><instrument-sound>{escape(snd)}</instrument-sound></score-instrument>'
          f'<midi-instrument id="P{i}-I1"><midi-channel>{canal}</midi-channel></midi-instrument></score-part>')
    w('  </part-list>')
    for i, (p, ms) in enumerate(zip(parts, built), 1):
        w(f'  <part id="P{i}">')
        lado_din = 'above' if p.name.lower().startswith('voz') else 'below'     # parte cantada: embaixo vai a letra
        start = int(head.get('start', 1))
        for n, m in enumerate(ms, start):
            ts = m['ts']
            # tempo das barras de colcheia: 6/8, 9/8 e 12/8 em semínima pontuada; 5/8 e 7/8 de duas em duas (2+2+1)
            beat = Fr(4, ts[1]) if ts[1] != 8 else Fr(3, 2) if ts[0] % 3 == 0 else Fr(1)
            beam_groups(m, beat, head.get('beams') == 'half' and ts == (4, 4))
            w(f'    <!-- Part {i} | Measure {n} -->')
            w(f'    <measure number="{n}"' + (' implicit="yes"' if n == 0 or (n == start and head.get('pickup')) else '') + '>')
            attrs = []
            if n == start:
                attrs.append(f'<divisions>{divs}</divisions>')
            if n == start or m['key'] is not None:
                attrs.append(f'<key><fifths>{m["fifths"]}</fifths><mode>major</mode></key>')
            if n == start or m['time'] is not None:
                attrs.append(f'<time><beats>{ts[0]}</beats><beat-type>{ts[1]}</beat-type></time>')
            if n == start:
                if p.clef2:
                    attrs.append('<staves>2</staves>' + ''.join(f'<clef number="{j}"><sign>{c[0]}</sign><line>{c[1:]}</line></clef>' for j, c in ((1, p.clef), (2, p.clef2))))
                elif p.perc:
                    attrs.append('<clef><sign>percussion</sign><line>2</line></clef>')
                else:
                    attrs.append(f'<clef><sign>{p.clef[0]}</sign><line>{p.clef[1:]}</line></clef>')
                if p.transpose:
                    oit = f'<octave-change>{p.transpose[2]}</octave-change>' if len(p.transpose) > 2 else ''
                    attrs.append(f'<transpose><diatonic>{p.transpose[0]}</diatonic><chromatic>{p.transpose[1]}</chromatic>{oit}</transpose>')
            if attrs:
                w('      <attributes>' + ''.join(attrs) + '</attributes>')
            if m['left'] or m.get('ending'):
                s = '<barline location="left">'
                if m['left'] == 'repeat':
                    s += '<bar-style>heavy-light</bar-style>'
                elif m['left']:
                    s += f'<bar-style>{m["left"]}</bar-style>'
                if m.get('ending'):
                    s += f'<ending number="{m["ending"][1]}" type="start">{m["ending"][1].replace(", ", ".")}.</ending>'
                if m['left'] == 'repeat':
                    s += '<repeat direction="forward"/>'
                w('      ' + s + '</barline>')
            mdur = Fr(ts[0] * 4, ts[1])
            anda = Fr(0)
            for ev in ordem_pautas(m['events']) if p.clef2 else m['events']:
                pauta = f'<staff>{getattr(ev, "staff", 1)}</staff>' if p.clef2 else ''
                nv = m.get('nvoices', {}).get(getattr(ev, 'staff', 1), 1)
                if ev.kind == 'backup':
                    w(f'      <backup><duration>{int(anda * divs)}</duration></backup>'); anda = Fr(0)
                elif ev.kind == 'harm':
                    fund, ac, suf, bx, bac = ev.cifra
                    alt = lambda q, tag: f'<{tag}>{1 if q == "#" else -1}</{tag}>' if q else ''
                    tipo = tipo_cifra(suf)
                    w(f'      <harmony><root><root-step>{fund}</root-step>{alt(ac, "root-alter")}</root>'
                      f'<kind text="{escape(suf.replace("b", "♭").replace("#", "♯"))}">{tipo}</kind>'
                      + (f'<bass><bass-step>{bx}</bass-step>{alt(bac, "bass-alter")}</bass>' if bx else '') + pauta + '</harmony>')
                elif ev.kind == 'words':
                    pl = 'below' if getattr(ev, 'below', False) else 'above'
                    w(f'      <direction placement="{pl}"><direction-type><words>{escape(ev.text)}</words></direction-type>{pauta}</direction>')
                elif ev.kind == 'segno':
                    w(f'      <direction placement="above"><direction-type><segno/></direction-type>{pauta}<sound segno="s1"/></direction>')
                elif ev.kind == 'coda':
                    w(f'      <direction placement="above"><direction-type><coda/></direction-type>{pauta}<sound coda="c1"/></direction>')
                elif ev.kind == 'rehearsal':
                    w(f'      <direction placement="above"><direction-type><rehearsal enclosure="square">{escape(ev.text)}</rehearsal></direction-type>{pauta}</direction>')
                elif ev.kind == 'dyn':
                    w(f'      <direction placement="{lado_din}"><direction-type><dynamics><{ev.text}/></dynamics></direction-type>{pauta}</direction>')
                elif ev.kind == 'oitava':
                    w(f'      <direction placement="above"><direction-type><octave-shift type="{ev.text}" size="8"/></direction-type>{pauta}</direction>')
                elif ev.kind == 'wedge':
                    w(f'      <direction placement="{lado_din}"><direction-type><wedge type="{ev.text}"/></direction-type>{pauta}</direction>')
                elif ev.kind == 'tempo':
                    if ev.text.endswith('h'):  # tempo=100h -> mínima = 100
                        bpm = ev.text[:-1]; snd = int(bpm) * 2
                        w(f'      <direction placement="above"><direction-type><metronome><beat-unit>half</beat-unit><per-minute>{bpm}</per-minute></metronome></direction-type>{pauta}<sound tempo="{snd}"/></direction>')
                    elif ev.text.endswith('.'):  # tempo=73. -> semínima pontuada = 73
                        bpm = ev.text[:-1]; snd = round(float(bpm) * 1.5, 2)
                        w(f'      <direction placement="above"><direction-type><metronome><beat-unit>quarter</beat-unit><beat-unit-dot/><per-minute>{bpm}</per-minute></metronome></direction-type>{pauta}<sound tempo="{snd:g}"/></direction>')
                    else:
                        w(f'      <direction placement="above"><direction-type><metronome><beat-unit>quarter</beat-unit><per-minute>{ev.text}</per-minute></metronome></direction-type>{pauta}<sound tempo="{ev.text}"/></direction>')
                elif ev.kind == 'note':
                    if ev.mrest:
                        w(f'      <note><rest measure="yes"/><duration>{int(mdur * divs)}</duration><voice>{getattr(ev, "voice", 1)}</voice>{pauta}'
                          + ('<notations><fermata type="upright"/></notations>' if ev.mods.get('fermata') else '') + '</note>')
                        anda += mdur
                        continue
                    if not ev.grace: anda += ev.dur
                    pitches = ev.pitches or [None]
                    for ci, pt in enumerate(pitches):
                        s = '<note>'
                        if ev.grace:
                            s += '<grace slash="yes"/>' if ev.typ in ('eighth',) else '<grace/>'
                        if ci > 0:
                            s += '<chord/>'
                        if pt is None:
                            s += '<rest/>'
                        else:
                            st, al, oc, accn, lig, peca = pt
                            s += (f'<unpitched><display-step>{st}</display-step><display-octave>{oc}</display-octave></unpitched>' if peca else
                                  f'<pitch><step>{st}</step>' + (f'<alter>{al}</alter>' if al else '') + f'<octave>{oc}</octave></pitch>')
                        if not ev.grace:
                            s += f'<duration>{int(ev.dur * divs)}</duration>'
                        vem = pt is not None and (pt[0], pt[2]) in getattr(ev, 'tied_from', ())
                        if vem:      # nota no meio: fecha a ligadura antes de abrir a próxima
                            s += '<tie type="stop"/>'
                        if pt is not None and pt[4]:
                            s += '<tie type="start"/>'
                        s += f'<voice>{getattr(ev, "voice", 1)}</voice><type>{ev.typ}</type>' + '<dot/>' * ev.dots
                        if pt is not None and pt[3]:
                            s += f'<accidental>{pt[3]}</accidental>'
                        if ev.tuplet is not None:
                            s += f'<time-modification><actual-notes>{ev.tuplet["actual"]}</actual-notes><normal-notes>{ev.tuplet["normal"]}</normal-notes></time-modification>'
                        if (nv > 1 or p.perc) and pt is not None:
                            s += '<stem>' + ('up' if getattr(ev, 'voice', 1) in (1, 5) else 'down') + '</stem>'
                        cab = 'x' if ev.mods.get('X') or (pt is not None and pt[5] and PERC[pt[5]][2]) else None
                        if pt is not None and pt[5] == 'sn' and ev.mods.get('X'):
                            cab = 'circle-x'      # toque no aro da caixa: é a cabeça que o Notion toca como aro (o x simples em C5 ele não reconhece)
                        if pt is not None and (cab or ev.mods.get('fantasma')):
                            s += '<notehead' + (' parentheses="yes"' if ev.mods.get('fantasma') else '') + f'>{cab or "normal"}</notehead>'
                        s += pauta
                        if ci == 0 and hasattr(ev, 'beams'):
                            for L, v in sorted(ev.beams.items()):
                                s += f'<beam number="{L}">{v}</beam>'
                        nots, arts, orn = [], [], []
                        if vem:
                            nots.append('<tied type="stop"/>')
                        if pt is not None and pt[4]:
                            nots.append('<tied type="start"/>')
                        if pt is not None and pt[5] == 'ho':
                            nots.append('<technical><harmonic/></technical>')      # a bolinha que o Notion desenha e toca aberta; open-string ele ignora
                        if ci == 0:
                            for _ in range(ev.mods.get('slur_stop', 0)):
                                nots.append('<slur type="stop" number="1"/>')
                            for _ in range(ev.mods.get('slur_start', 0)):
                                nots.append('<slur type="start" number="1"/>')
                            if getattr(ev, 'tup_start', False):
                                nots.append('<tuplet type="start" bracket="%s"/>' % ('yes' if ev.typ in ('quarter', 'half') else 'no'))
                            if getattr(ev, 'tup_stop', False):
                                nots.append('<tuplet type="stop"/>')
                            if getattr(ev, 'gliss_to', False):
                                nots.append(f'<{p.gliss} type="stop" line-type="solid"/>')
                            if ev.mods.get('gliss'):
                                nots.append(f'<{p.gliss} type="start" line-type="solid"/>')
                            if ev.mods.get('fermata'):
                                nots.append('<fermata type="upright"/>')
                            for k, tag in (('accent', 'accent'), ('staccato', 'staccato'), ('tenuto', 'tenuto'),
                                           ('strong', 'strong-accent type="up"'), ('scoop', 'scoop'), ('falloff', 'falloff'), ('doit', 'doit')):
                                if ev.mods.get(k):
                                    arts.append(f'<{tag}/>' if ev.mods[k] != 'long' else f'<{tag} line-length="long"/>')
                        if arts:
                            nots.append('<articulations>' + ''.join(arts) + '</articulations>')
                        if ci == 0:
                            orn = [f'<{t}/>' for k, t in (('mordent', 'mordent'), ('invmordent', 'inverted-mordent'), ('trill', 'trill-mark')) if ev.mods.get(k)]
                            if isinstance(ev.mods.get('trill'), str): orn.append(f'<accidental-mark placement="above">{ev.mods["trill"]}</accidental-mark>')
                            if ev.mods.get('trill') and ev.mods.get('tie'): orn.append('<wavy-line type="start" number="1"/>')
                            if getattr(ev, 'trill_fim', False): orn.append('<wavy-line type="stop" number="1"/>')
                            if orn:
                                nots.append('<ornaments>' + ''.join(orn) + '</ornaments>')
                        if nots:
                            s += '<notations>' + ''.join(nots) + '</notations>'
                        if ci == 0 and ev.mods.get('lyric'):
                            s += f'<lyric number="1"><syllabic>single</syllabic><text>{escape(ev.mods["lyric"])}</text></lyric>'
                        s += '</note>'
                        w('      ' + s)
            if m['right'] or m.get('ending_stop'):
                s = '<barline location="right">'
                if m['right'] == 'repeat':
                    s += '<bar-style>light-heavy</bar-style>'
                elif m['right']:
                    s += f'<bar-style>{m["right"]}</bar-style>'
                if m.get('ending_stop'):
                    s += f'<ending number="{m["ending_stop"][1]}" type="{m["ending_stop"][0]}"/>'
                if m['right'] == 'repeat':
                    s += '<repeat direction="backward"/>'
                w('      ' + s + '</barline>')
            w('    </measure>')
        w('  </part>')
    w('</score-partwise>')
    return '\n'.join(O) + '\n'


def mark_ties(ms):
    """marca em cada nota as alturas que vêm ligadas da anterior (na mesma voz); devolve as ligaduras sem chegada"""
    prevs = {}
    soltas = []
    for m in ms:
        for ev in m['events']:
            if ev.kind == 'note' and not ev.grace:
                v = getattr(ev, 'voice', 1)
                prev = prevs.get(v)
                saem = {(q[0], q[2]) for q in prev.pitches if q[4]} if prev is not None else set()
                ev.tied_from = saem & {(q[0], q[2]) for q in ev.pitches}
                soltas += [(m, a) for a in saem - ev.tied_from]
                if prev is not None and prev.mods.get('gliss'):
                    ev.gliss_to = True
                ev.trina = bool(ev.mods.get('trill')) or bool(prev is not None and prev.mods.get('tie') and getattr(prev, 'trina', False))
                if ev.trina and not ev.mods.get('trill') and not ev.mods.get('tie'): ev.trill_fim = True
                prevs[v] = ev
    return soltas


def check(parts, built, head):
    problems = []
    counts = [len(b) for b in built]
    if len(set(counts)) > 1:
        problems.append('Número de compassos diferente entre as partes: ' + ', '.join(f'{p.name}={c}' for p, c in zip(parts, counts)))
    for p, ms in zip(parts, built):
        start = int(head.get('start', 1))
        for n, m in enumerate(ms, start):
            ts = m['ts']
            want = Fr(ts[0] * 4, ts[1])
            gots = {}
            for ev in m['events']:
                if ev.kind == 'note' and not ev.grace and not ev.mrest:
                    gots[getattr(ev, 'voice', 1)] = gots.get(getattr(ev, 'voice', 1), Fr(0)) + ev.dur
            got = gots.get(1, Fr(0))
            for vk, vg in gots.items():
                if vk > 1 and vg != want and not (n == start and vg == got):      # anacruse
                    problems.append(f'{p.name} compasso {n} voz {vk}: duração {vg}, esperado {want}')
            hasm = any(ev.kind == 'note' and ev.mrest and getattr(ev, 'voice', 1) == 1 for ev in m['events'])
            if not hasm and got != want and not (n == start and got < want):
                problems.append(f'{p.name} compasso {n}: duração {got} semínimas, esperado {want}  [{m["src"]}]')
            if m.get('assert_no') and m['assert_no'] != n:
                problems.append(f'{p.name}: marcador %{m["assert_no"]} caiu no compasso {n}')
    return problems


def main():
    src = sys.argv[1]
    head, parts = parse(src)
    built = [build_part(p, head) for p in parts]
    soltas = []
    for p, b in zip(parts, built):
        soltas += [f'{p.name}: ligadura de {a[0]}{a[1]} sem a mesma nota em seguida  [{m["src"]}]' for m, a in mark_ties(b)]
    probs = check(parts, built, head) + soltas
    for pr in probs:
        print('AVISO:', pr)
    out = sys.argv[2] if len(sys.argv) > 2 else f'{head.get("title", "saida")} - Grade.musicxml'
    open(out, 'w', encoding='utf-8').write(emit(head, parts, built))
    print(f'OK -> {out}  ({len(built[0])} compassos, {len(parts)} partes, {len(probs)} avisos)')
    sys.exit(1 if probs else 0)


if __name__ == '__main__':
    main()
