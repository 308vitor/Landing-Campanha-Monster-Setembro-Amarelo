#!/usr/bin/env python3
"""Grade (.musicxml) -> MIDI dos metais, na ordem em que se toca (retornelos, casas, D.S. e coda).

uso: grade2midi.py grade.musicxml saida.mid [--bpm 128 | --bpm "1=120,57=100"] [--contagem] [--so-click] [--sem-click]
     --bpm       troca ou completa o andamento: compasso=BPM (na unidade do compasso; ver PROCESSO.md)
     --contagem  acrescenta um compasso de click antes, quando a música não começa com a regência
"""
import argparse, re, struct, sys
from fractions import Fraction as F
import xml.etree.ElementTree as ET

PPQ = 480
SOM = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
INST = {'Sax Alto': (65, 0, 84), 'Sax Tenor': (66, 1, 76), 'Trompete': (56, 2, 50), 'Trombone': (57, 3, 44)}  # programa GM, canal, pan
DIN = {'pp': 50, 'p': 62, 'mp': 76, 'mf': 88, 'f': 98, 'ff': 110, 'fff': 118}
TRINADO = 11.6                                               # notas por segundo
UNID = {'whole': F(4), 'half': F(2), 'quarter': F(1), 'eighth': F(1, 2), '16th': F(1, 4)}


def ler(caminho):
    t = open(caminho, encoding='utf-8-sig').read()
    return ET.fromstring(re.sub(r'<!DOCTYPE[^>]*>', '', t).encode('utf-8'))


def nome_parte(n):
    n = (n or '').lower()
    for k in ('alto', 'tenor', 'tromp', 'tromb'):
        if k in n:
            return {'alto': 'Sax Alto', 'tenor': 'Sax Tenor', 'tromp': 'Trompete', 'tromb': 'Trombone'}[k]


class Compasso:
    pass


def compassos(part):
    """Eventos de cada compasso escrito, em semínimas a partir do início do compasso."""
    div, tr, out, ts, arm = 1, 0, [], (4, 4), 0
    for m in part.findall('measure'):
        c = Compasso(); c.num = m.get('number'); c.notas = []; c.marcas = []; c.bpm = None; c.txt = []; c.nav = set()
        c.imp = m.get('implicit') == 'yes'; c.conta = []; c.ini = c.fim = False; c.vezes = None; c.casa = c.casa2 = None; c.casa_fim = False
        pos = ult = tam = F(0)
        for e in m:
            if e.tag == 'attributes':
                if e.find('divisions') is not None: div = int(e.findtext('divisions'))
                if e.find('key/fifths') is not None: arm = int(e.findtext('key/fifths'))
                if e.find('time') is not None: ts = (int(e.findtext('time/beats')), int(e.findtext('time/beat-type')))
                if e.find('transpose') is not None:
                    tr = int(e.findtext('transpose/chromatic') or 0) + 12 * int(e.findtext('transpose/octave-change') or 0)
            elif e.tag == 'backup': pos -= F(int(e.findtext('duration')), div)
            elif e.tag == 'forward': pos += F(int(e.findtext('duration')), div); tam = max(tam, pos)
            elif e.tag == 'barline':
                r, g = e.find('repeat'), e.find('ending')
                if r is not None:
                    if r.get('direction') == 'forward': c.ini = True
                    else: c.fim = True; c.vezes = int(r.get('times')) if r.get('times') else None
                if g is not None:
                    k = {int(x) for x in re.findall(r'\d+', g.get('number') or '1')}
                    if g.get('type') == 'start': c.casa = k
                    else: c.casa_fim = True; c.casa2 = k
            elif e.tag in ('direction', 'sound'):
                off = pos + F(int(e.findtext('offset') or 0), div)
                for q in e.iter('metronome'):
                    u, pm = q.findtext('beat-unit'), q.findtext('per-minute')
                    if u and pm: c.bpm = float(re.sub(r'[^\d.]', '', pm)) * float(UNID[u] * (F(3, 2) if q.find('beat-unit-dot') is not None else 1))
                for w in list(e.iter('words')) + list(e.iter('rehearsal')):
                    if (w.text or '').strip(): c.txt.append(' '.join(w.text.split()))
                for k in ('segno', 'coda'):
                    if next(e.iter(k), None) is not None: c.nav.add(k)
                for d in e.iter('dynamics'): c.marcas += [(off, 'din', x.tag) for x in d]
                for w in e.iter('wedge'): c.marcas.append((off, 'gancho', w.get('type')))
            elif e.tag == 'note':
                acorde, gr = e.find('chord') is not None, e.find('grace') is not None
                dur = F(0) if gr else F(int(e.findtext('duration')), div)
                t0 = ult if acorde else pos
                if not acorde: ult = pos; pos += dur; tam = max(tam, pos)
                q = e.find('pitch')
                if q is not None:
                    n = Compasso(); n.t, n.d, n.gr = t0, dur, gr
                    n.p = 12 * (int(q.findtext('octave')) + 1) + SOM[q.findtext('step')] + int(float(q.findtext('alter') or 0)) + tr
                    n.lig = {x.get('type') for x in e.findall('tie')}
                    nt = [x for k in e.findall('notations') for x in k.iter()]
                    n.art = {x.tag for x in nt}
                    n.din = [y.tag for x in nt if x.tag == 'dynamics' for y in x]
                    n.lg = [(x.get('type'), x.get('number', '1')) for x in nt if x.tag == 'slur']
                    n.gl = [x.get('type') for x in nt if x.tag in ('glissando', 'slide')]
                    n.cima = None
                    if 'trill-mark' in n.art:                    # nota de cima: a vizinha na armadura, ou com o acidente escrito no trinado
                        s = 'CDEFGAB'; i = s.index(q.findtext('step')); l = s[(i + 1) % 7]; ac = next((x.text for x in nt if x.tag == 'accidental-mark'), None)
                        al = {'sharp': 1, 'flat': -1, 'natural': 0}[ac] if ac else (arm > 'FCGDAEB'.index(l)) - (-arm > 'BEADGCF'.index(l))
                        n.cima = 12 * (int(q.findtext('octave')) + 1 + (i == 6)) + SOM[l] + al + tr
                    n.x = e.findtext('notehead') == 'x'; n.voz = e.findtext('voice') or '1'; n.acorde = acorde
                    if n.x: c.conta.append(t0)               # nota em x = contagem da regência: vai para o click
                    else: c.notas.append(n)
        c.ts = ts; c.tam = tam; out.append(c)
    return out


def juntar(partes):
    """Estrutura comum às partes: tamanho real do compasso, barras, textos e andamento."""
    n = len(partes[0]); est = []
    for i in range(n):
        g = Compasso(); cs = [p[i] for p in partes]; a = cs[0]
        cheio = F(4 * a.ts[0], a.ts[1]); real = max(c.tam for c in cs)
        g.num, g.ts, g.tam = a.num, a.ts, real if real > 0 else cheio
        if g.tam > cheio and all(n.t + n.d <= cheio for c in cs for n in c.notas): g.tam = cheio   # sobra vazia do editor
        g.cheio = cheio; g.conta = sorted({x for c in cs for x in c.conta})
        if real < cheio and i and not a.imp and '.' not in g.num and i + 1 < n and '.' not in partes[0][i + 1].num: g.tam = cheio
        g.ini = any(c.ini for c in cs); g.fim = any(c.fim for c in cs); g.vezes = max((c.vezes or 0) for c in cs) or None
        g.casa = next((c.casa for c in cs if c.casa), None); g.casa_fim = any(c.casa_fim for c in cs); g.casa2 = next((c.casa2 for c in cs if c.casa2), None)
        g.bpm = next((c.bpm for c in cs if c.bpm), None); g.txt = list(dict.fromkeys(t for c in cs for t in c.txt))
        g.nav = set().union(*(c.nav for c in cs)); g.vazio = not any(c.notas for c in cs); est.append(g)
    casa = None                                              # estende cada casa até a sua barra final
    for i, g in enumerate(est):
        if g.casa: casa = g.casa
        elif g.casa2 and not casa: casa = g.casa2            # casa que só tem a marca de fim
        g.na_casa = casa
        if casa and (g.casa_fim or g.fim or (i + 1 < n and est[i + 1].casa)): casa = None
    return est


def aplicar(est, rot):
    """Acrescenta o que só está no PDF da banda (roteiro.json)."""
    ach = lambda k: next(g for g in est if g.num == str(k))
    for k, v in rot.get('vezes', {}).items(): assert ach(k).fim, k; ach(k).vezes = v
    for g in est: g.volta_a = None
    for k, v in rot.get('volta_a', {}).items(): ach(k).volta_a = est.index(ach(v))
    for k in ('segno', 'coda'):
        if k in rot: ach(rot[k]).nav.add(k)


def ordem(est):
    """Sequência de compassos escritos na ordem de execução."""
    seq, i, ini, volta, apos_ds, feitos = [], 0, 0, 1, False, set()
    tx = lambda g, r: any(re.search(r, t, re.I) for t in g.txt)
    segno = next((k for k, g in enumerate(est) if 'segno' in g.nav), None)
    n = len(est)
    while i < n:
        g = est[i]
        if g.ini and i != ini and not (g.na_casa and volta in g.na_casa): ini, volta = i, 1
        if g.na_casa and volta not in g.na_casa and not apos_ds:
            j = i
            while j < n and est[j].na_casa == g.na_casa: j += 1
            i = j; continue
        seq.append(i)
        if len(seq) > 5000: raise SystemExit('repetição sem fim no c. ' + g.num)
        if apos_ds and tx(g, r'to coda'):
            i = next(k for k in range(i + 1, n) if 'coda' in est[k].nav or tx(est[k], r'^coda')); apos_ds = 'coda'; continue
        if not apos_ds and tx(g, r'^d\.? ?[sc]\.?( |$)'):
            i = 0 if tx(g, r'^d\.? ?c') else (segno or 0); apos_ds, ini, volta = True, i, 1; continue
        if g.fim and i not in feitos and apos_ds is not True:
            tot = g.vezes or 2
            if g.na_casa:
                j = i + 1; tot = max(g.na_casa)
                if j < n and est[j].na_casa: tot = max(tot, max(est[j].na_casa))
            if g.volta_a is not None: ini = g.volta_a
            if volta < tot: volta += 1; i = ini; continue
            feitos.add(i); ini, volta = i + 1, 1
        elif g.na_casa and (i + 1 == n or est[i + 1].na_casa != g.na_casa) and not g.fim: ini, volta = i + 1, 1
        i += 1
    return seq


def vlq(n):
    b = [n & 127]
    while n > 127: n >>= 7; b.append(n & 127 | 128)
    return bytes(b[::-1])


def trilha(ev):
    ev = sorted(ev, key=lambda e: (e[0], e[1])); o, t = b'', 0
    for q, _, d in ev: o += vlq(q - t) + d; t = q
    return b'MTrk' + struct.pack('>I', len(o) + 4) + o + b'\0\xff\x2f\0'


def meta(k, b): return bytes([255, k]) + vlq(len(b)) + b


def converter(caminho, bpm=None, contagem=False, click=True, metais=True, padrao=120.0, rot=None):
    raiz = ler(caminho)
    nomes = [nome_parte(s.findtext('part-name')) or nome_parte(s.findtext('.//instrument-name')) for s in raiz.iter('score-part')]
    if nomes.count(None) == 1: nomes[nomes.index(None)] = 'Sax Tenor'
    partes = [compassos(p) for p in raiz.findall('part')]
    est = juntar(partes); aplicar(est, rot or {}); seq = ordem(est)
    for k, v in (bpm or {}).items():
        i = next(j for j, g in enumerate(est) if g.num == k); est[i].bpm = v * 4 / est[i].ts[1] if est[i].ts[1] != 8 else v * 1.5
    info = Compasso(); info.est, info.seq, info.nomes = est, seq, nomes
    info.sem_bpm = est[0].bpm is None
    # andamento vigente em cada compasso escrito
    cur, vig = next((g.bpm for g in est if g.bpm), padrao), []
    for g in est: cur = g.bpm or cur; vig.append(cur)
    regencia = bool(est[0].conta)
    pre = []
    if contagem and not regencia:
        b = est[0].cheio; pre = [b] * (2 if b < 3 else 1)
    quebra = est[0].cheio - est[0].tam if partes[0][0].imp and est[0].tam.denominator != 1 else F(0)   # anacruse com meio tempo: o click segue o compasso, não a nota
    if quebra and pre: pre.append(quebra)
    info.pre = sum(pre, F(0))
    ini, t = [], info.pre                                    # início de cada compasso tocado
    for i in seq: ini.append(t); t += est[i].tam
    fim = t; info.fim = fim
    tk = lambda x: int(round(x * PPQ))
    cond = [(0, 0, meta(3, 'Andamento'.encode()))]
    def tempo(x, b, o=1): cond.append((tk(x), o, meta(0x51, int(round(60e6 / b)).to_bytes(3, 'big'))))
    ts0 = b0 = None; info.andamentos = []
    if pre: ts0 = est[0].ts; cond.append((0, 1, meta(0x58, bytes([ts0[0], {1: 0, 2: 1, 4: 2, 8: 3}[ts0[1]], 24, 8])))); b0 = vig[0]; tempo(0, b0)
    ramp = info_rampas(est, vig)
    for k, i in enumerate(seq):
        g = est[i]
        if g.ts != ts0: ts0 = g.ts; cond.append((tk(ini[k]), 1, meta(0x58, bytes([ts0[0], {1: 0, 2: 1, 4: 2, 8: 3}[ts0[1]], 24, 8]))))
        if i in ramp:
            for q, b in ramp[i]: tempo(ini[k] + q, b)
            b0 = ramp[i][-1][1]
        elif vig[i] != b0: b0 = vig[i]; tempo(ini[k], b0)
        if not info.andamentos or info.andamentos[-1][1] != b0: info.andamentos.append((g.num, b0))
        for s in g.txt:
            if not re.fullmatch(r'[-_ .]*', s): cond.append((tk(ini[k]), 0, meta(6, f'c.{g.num} {s}'.encode('latin-1', 'replace'))))
    trs = []; info.notas = {}; info.sons = {}               # sons: [início, fim, altura, força, gestos] em ticks, para o naipe de amostras
    if metais:
        for nome, p in sorted(zip(nomes, partes), key=lambda x: list(INST).index(x[0])):
            ev, tocadas, ferm, sons = tocar(p, seq, ini, tk, INST[nome], nome, lambda x: vig[seq[max(j for j in range(len(seq)) if ini[j] <= x)]]); trs.append(ev); info.notas[nome] = tocadas; info.sons[nome] = sons
            for a, b in ferm: info.__dict__.setdefault('ferm', set()).add((a, b))
        for a, b in sorted(getattr(info, 'ferm', ())):        # fermata: segura a nota mais ou menos o dobro
            k = max(j for j in range(len(seq)) if ini[j] <= a); bb = vig[seq[k]]
            if not any(a <= F(x[0], PPQ) < b and x[2][:2] == b'\xff\x51' for x in cond): tempo(a, bb / 1.9, 2); tempo(b, bb, 0)
    if click:
        ev = [(0, 0, meta(3, b'Click'))]
        def bate(x0, tam, ts, fase=F(0)):                     # fase: quanto do compasso já passou quando ele começa quebrado
            u = F(4, ts[1]) * (3 if ts[1] == 8 else 1)
            if ts == (2, 2): u = F(1)
            q = -fase % u
            while q < tam:
                um = q + fase == 0; n = 76 if um else 77
                ev.extend([(tk(x0 + q), 1, bytes([0x99, n, 120 if um else 96])), (tk(x0 + q) + 60, 0, bytes([0x89, n, 0]))]); q += u
        x = F(0)
        for b in pre: bate(x, b, est[0].ts); x += b
        for k, i in enumerate(seq):
            bate(ini[k], est[i].tam, est[i].ts, quebra if k == 0 else F(0))
            for q in est[i].conta: ev.extend([(tk(ini[k] + q), 1, bytes([0x99, 37, 118])), (tk(ini[k] + q) + 60, 0, bytes([0x89, 37, 0]))])
        trs.append(ev)
    dados = [trilha(cond)] + [trilha(t) for t in trs]
    return b'MThd' + struct.pack('>IHHH', 6, 1, len(dados), PPQ) + b''.join(dados), info


def info_rampas(est, vig):
    """rall./accel. escritos em texto: muda o andamento aos poucos, compasso a compasso."""
    out = {}
    for i, g in enumerate(est):
        for t in g.txt:
            r = re.match(r'(?i)(rall|rit\b|ritard|desaceler|acceler|accel|acelerando)', t)
            if not r or i in out: continue
            sobe = r.group(1).lower() in ('acceler', 'accel', 'acelerando')
            fim = i + 4                                       # até o próximo andamento, traço final ou o fim da música
            tr = [j for j in range(i, min(len(est), i + 8)) if any(re.fullmatch(r'[-_ ]+', x) for x in est[j].txt)]
            if tr: fim = max(tr) + 1
            if 'poco a poco' in t.lower(): fim = len(est)
            fim = min(fim, len(est)); alvo = vig[i] * (1.25 if sobe else .72)
            tot = sum((est[j].tam for j in range(i, fim)), F(0)); q = F(0)
            for j in range(i, fim):
                L = []; x = F(0)
                while x < est[j].tam: L.append((x, vig[i] + (alvo - vig[i]) * float((q + x) / tot))); x += 1
                out[j] = L; q += est[j].tam
    return out


def tocar(part, seq, ini, tk, inst, nome, andamento=lambda t: 120.0):
    prog, ch, pan = inst
    ev = [(0, 0, meta(3, nome.encode())), (0, 1, bytes([0xC0 | ch, prog])), (0, 1, bytes([0xB0 | ch, 10, pan])), (0, 1, bytes([0xB0 | ch, 7, 104])),
          (0, 1, bytes([0xB0 | ch, 91, 38])), (0, 1, bytes([0xB0 | ch, 11, 112]))]
    ev += [(0, 1, bytes([0xE0 | ch, 0, 64]))]
    cc = lambda x, k, v: ev.append((max(0, tk(x)), 1, bytes([0xB0 | ch, k, max(1, min(127, int(v)))])))
    bend = lambda t, v: ev.append((max(0, int(t)), 1, bytes([0xE0 | ch, (8192 + int(v)) & 127 if v < 8191 else 127, min(127, (8192 + int(v)) >> 7)])))
    vivas, tocadas, ferm, ganchos = {}, [], set(), []
    base, aberto, ligando = 98, None, set()
    grade = []                                               # notas já com ligaduras de prolongamento somadas
    for k, i in enumerate(seq):
        c = part[i]; T = ini[k]
        for off, tipo, v in sorted(c.marcas, key=lambda x: x[0]):
            if tipo == 'din': grade.append((T + off, 'din', v))
            elif v in ('crescendo', 'diminuendo'): aberto = (T + off, v)
            elif v == 'stop' and aberto: ganchos.append((aberto[0], T + off, aberto[1])); aberto = None
        usadas = set(); gr = []
        for n in c.notas:
            if n.gr: gr.append(n); continue
            q = Compasso(); q.t, q.f, q.p, q.art, q.gl, q.gr, q.cima, q.tri = T + n.t, T + n.t + n.d, n.p, set(n.art), n.gl, [], n.cima, T + n.t
            if not n.acorde:
                q.gr, gr = gr, []
                for s in n.lg:
                    if s[0] == 'start': ligando.add(s[1])
                    elif s[0] == 'stop': ligando.discard(s[1])
            q.leg = bool(ligando)
            for d in n.din: grade.append((q.t, 'din', d))
            if 'fermata' in n.art: ferm.add((q.t, q.f))
            ant = vivas.get(n.p)
            if 'stop' in n.lig and ant is not None and ant.f == q.t:
                ant.f = q.f; ant.gl = ant.gl + n.gl; ant.art |= n.art & {'falloff', 'doit'}
                if n.cima and not ant.cima: ant.cima, ant.tri = n.cima, q.t      # trinado que começa no meio da nota ligada
                if 'start' not in n.lig: vivas.pop(n.p)
                continue
            grade.append((q.t, 'nota', q)); tocadas.append(q)
            if 'start' in n.lig: vivas[n.p] = q
            else: vivas.pop(n.p, None)
    ordemt = {'din': 0, 'nota': 1}
    ja = set(); grade = [x for x in grade if x[1] == 'din' or not ((x[2].t, x[2].p) in ja or ja.add((x[2].t, x[2].p)))]   # uníssono de duas vozes: uma nota só
    tocadas = [x[2] for x in grade if x[1] == 'nota']
    porp = {}
    for q in tocadas: porp.setdefault(q.p, []).append(q.t)
    tempos = sorted({q.t for q in tocadas}); prox = dict(zip(tempos, tempos[1:]))
    extra, sons = {}, []
    for t, tipo, v in sorted(grade, key=lambda x: (x[0], ordemt[x[1]])):
        if tipo == 'din':
            if v in DIN: base = DIN[v]
            else: extra[t] = v                                # fp, sf, sfz: só no ataque
            continue
        vel, a = base, v.art
        gate = .93
        if v.leg or 'tenuto' in a or 'detached-legato' in a: gate = 1.0
        if 'accent' in a: vel += 12
        if 'strong-accent' in a: vel += 18; gate = .7
        if 'staccato' in a: gate = .5
        if extra.get(t): vel = max(vel, 112)
        dur = tk(v.f) - tk(v.t); d = int(dur * gate)
        if gate == 1.0 and v.leg and prox.get(v.t) == v.f: d = dur + 6
        elif gate > .9: d = max(d, dur - 60) if dur > 480 else d
        s0, s1 = tk(v.t), tk(v.t) + max(d, 30)
        seg = min((x for x in porp[v.p] if x > v.t), default=None)
        if seg is not None: s1 = max(s0 + 15, min(s1, tk(seg) - 12))   # nota repetida: solta antes de atacar de novo
        for j, g in enumerate(v.gr):                          # apojatura: rápida, antes do tempo
            a0 = max(0, s0 - 50 * (len(v.gr) - j)); sons.append([a0, a0 + 48, g.p, min(120, vel - 8), {'orn': True, 'leg': True}])
        if v.gr:
            a0 = s0 - 50 * len(v.gr)
            for x in sons:
                if x[0] < a0 < x[1]: x[1] = a0 - 2
        gesto = {k: True for k in ('scoop', 'falloff', 'doit') if k in a}; gesto['leg'] = v.leg
        if v.cima:                                            # trinado: começa na nota escrita e acaba nela
            st = tk(v.tri); seg1 = tk(F(1)) / (60 / andamento(v.t)); k = max(3, int(round((s1 - st) / seg1 * TRINADO))); k += k % 2 == 0
            for j in range(k):
                sons.append([st + (s1 - st) * j // k if j else s0, st + (s1 - st) * (j + 1) // k, v.cima if j % 2 else v.p, max(20, min(124, vel - 6 * (j % 2))), {'orn': True, 'leg': j < k - 1 or v.leg}])
        else: sons.append([s0, s1, v.p, max(20, min(124, vel)), gesto])
        if extra.get(t) == 'fp' and tk(v.f) - s0 > 240:
            cc(t, 11, 120); cc(t + F(1, 5), 11, 62)
            if not any(x <= v.f and y > t for x, y, _ in ganchos): cc(v.f, 11, 112)
        # todo bend termina e volta ao centro ANTES da próxima nota, senão o instrumento fica desafinado
        e1 = min(s1, tk(prox[v.t]) - 4) if v.t in prox else s1
        L = max(e1 - s0, 8)
        if 'scoop' in a:
            for j in range(7): bend(s0 + j * min(14, L / 8), -8192 + 8192 * j / 6)
        if 'falloff' in a or 'doit' in a:
            z = -1 if 'falloff' in a else 1; m = min(L // 2, 240)
            for j in range(9): bend(e1 - m + m * j / 8, z * 8191 * (j / 8) ** 1.4)
            bend(e1 + 2, 0)
        if 'start' in v.gl:
            pr = [q for q in tocadas if q.t == prox.get(v.t)]
            if pr:
                alvo = min((q.p - v.p for q in pr), key=abs); gesto['gliss'] = alvo; m = min(L // 2, 300); z = max(-2, min(2, alvo))
                for j in range(9): bend(e1 - m + m * j / 8, 4096 * z * (j / 8) - (1 if z == 2 and j == 8 else 0))
                bend(e1 + 2, 0)
    for a, b, tipo in ganchos:                                # crescendo e diminuendo pela expressão (CC11)
        fp = any(extra.get(x) == 'fp' and x <= a < x + 4 for x in extra)
        x0, x1 = (62, 124) if tipo == 'crescendo' and fp else (84, 122) if tipo == 'crescendo' else (112, 72)
        n = max(2, int((b - a) * 4))
        for j in range(n + 1): cc(a + (b - a) * F(j, n), 11, x0 + (x1 - x0) * j / n)
        volta = min((t for t in tempos if t > b), default=b)
        cc(volta - F(1, 64), 11, 112)
    fim = {}
    for x in sorted(sons, reverse=True):                      # a mesma nota nunca fica presa sob o ataque seguinte
        if x[2] in fim: x[1] = min(x[1], max(x[0] + 10, fim[x[2]] - 6))
        fim[x[2]] = x[0]
        ev += [(x[0], 3, bytes([0x90 | ch, x[2], x[3]])), (x[1], 1, bytes([0x80 | ch, x[2], 0]))]
    return ev, tocadas, ferm, sorted(sons, key=lambda x: (x[0], x[2]))


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('grade'); a.add_argument('saida'); a.add_argument('--bpm')
    a.add_argument('--contagem', action='store_true'); a.add_argument('--so-click', action='store_true'); a.add_argument('--sem-click', action='store_true')
    o = a.parse_args(); b = None
    if o.bpm:
        b = {}
        for x in o.bpm.split(','):
            c, _, v = x.rpartition('='); b[c or None] = float(v)
        if None in b: b[compassos(ler(o.grade).find('part'))[0].num] = b.pop(None)
    import json, os
    R = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'roteiro.json'), encoding='utf-8'))
    import unicodedata
    nm = unicodedata.normalize('NFC', re.sub(r'\s*- Grade\s*$', '', os.path.splitext(os.path.basename(o.grade))[0]).strip())
    b = b or json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'andamento.json'), encoding='utf-8')).get(nm)
    d, inf = converter(o.grade, b, o.contagem, not o.sem_click, not o.so_click, rot=R.get(nm))
    open(o.saida, 'wb').write(d)
    print(o.saida, len(inf.est), 'compassos escritos,', len(inf.seq), 'tocados; andamento', inf.andamentos, 'SEM BPM NA GRADE' if inf.sem_bpm and not b else '')
