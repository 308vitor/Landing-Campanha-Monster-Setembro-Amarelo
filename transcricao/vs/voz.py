"""Canta em "na" a linha de voz de um MusicXML, com a voz de um cantor de banco livre, para o áudio de demonstração.

    python3 voz.py partitura.musicxml saida.wav --tomadas PASTA [--parte Voz] [--inicio 0] [--tom 0] [--semente 1] [--canal]

Cada ciclo da voz nova é um ciclo de verdade do cantor, recolocado na altura e no tempo da nota escrita (PSOLA). Altura, dinâmica, sílaba
(ligadura de expressão = mesma sílaba), nota falada (cabeça x), apojatura e queda saem só da partitura, nunca da gravação original.
Tomadas: VocalSet, cantor m10 (Wilkins, Seetharaman, Wahl e Pardo, 2018, CC BY 4.0, zenodo.org/records/1193957): m10_dona_straight.wav,
m10_long_straight_a.wav e m10_caro_straight.wav. Citar o VocalSet no áudio que sair. Precisa de numpy, scipy e pyworld.
O cantor vai de dó#3 a sol4 (altura que soa); mais agudo que isso é o fá4 dele esticado.
--inicio: segundos antes do primeiro compasso. --canal: já com corpo, compressão e brilho de canal de voz. --param nome=valor muda o jeito de cantar.
No fim ouve o próprio resultado e compara com a partitura, com um semitom para cima e para baixo de controle.
"""
import argparse, os, xml.etree.ElementTree as ET
import numpy as np, pyworld as pw
from scipy.io import wavfile
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.signal import butter, fftconvolve, firwin, firwin2, lfilter, oaconvolve, resample_poly, sosfilt, sosfiltfilt

SR, FINO, BORDA = 44100, 4, 4000                              # as tomadas ficam 4x mais finas, com uma borda de silêncio
PASTA = '.'
am = lambda db: 10 ** (db / 20)
dB = lambda x: 10 * np.log10(x)
rampa = lambda t, a, b: .5 - .5 * np.cos(np.pi * np.clip((t - a) / (b - a), 0, 1))


# ------------------------------------------------------------------ tomadas do cantor
def le(nome):
    s, y = wavfile.read(os.path.join(PASTA, nome + '.wav')); assert s == SR, f'{nome}: {s} Hz'
    y = y.astype(np.float64) / 32768
    return y if y.ndim == 1 else y.mean(1)


def altura(y):
    """f0 a cada 1 ms (0 onde não há voz), volume em dB e instante de cada ciclo (pela fase do primeiro harmônico)"""
    f0, t = pw.harvest(y, SR, f0_floor=90, f0_ceil=620, frame_period=1.); f0 = pw.stonemask(y, f0, t, SR)
    m = np.where(f0 > 0, np.log2(np.maximum(f0, 1)), np.nan); med = median_filter(np.where(np.isnan(m), 0, m), 301)
    for k in (-1, 1): m[(~np.isnan(m)) & (med > 0) & (np.abs(m + k - med) < .25) & (np.abs(m - med) > .6)] += k           # salto de oitava
    f0 = np.where(np.isnan(m), 0, 2 ** np.where(np.isnan(m), 0, m)); w = np.hanning(2 * int(.010 * SR)); i = np.arange(len(y))
    db = dB(np.interp(t * SR, i, np.convolve(y ** 2, w / w.sum(), 'same')) + 1e-12)
    v = f0 > 0; g = gaussian_filter1d(np.interp(t, t[v], f0[v]), 2); fi = 2 * np.pi * np.cumsum(np.interp(i / SR, t, g)) / SR
    z = fftconvolve(y * np.exp(-1j * fi), firwin(2 * int(.012 * SR) + 1, 45, fs=SR), 'same'); ph = np.unwrap(fi + np.angle(z))
    k = np.arange(np.ceil(ph[0] / (2 * np.pi)), np.floor(ph[-1] / (2 * np.pi)) + 1)
    return f0, db, np.interp(k * 2 * np.pi, np.maximum.accumulate(ph), i / SR)


class Tomada:
    """onda mais fina (x), ciclos (ep) e volume alisado (nv)"""
    _t = {}

    def __new__(cls, nome):
        if nome not in cls._t:
            o = object.__new__(cls); y = le(nome); o.f0, o.db, o.ep = altura(y); o.onda(y); o.nv = gaussian_filter1d(o.db, 35); cls._t[nome] = o
        return cls._t[nome]

    def onda(o, y):
        b = np.zeros(BORDA); o.x = np.concatenate([b, resample_poly(y, FINO, 1), b])

    def corrigida(o, y):                                      # a mesma tomada com outra onda (depois de um filtro)
        q = object.__new__(Tomada); q.__dict__.update(o.__dict__); q.onda(y); w = np.hanning(int(.012 * SR)); e = np.convolve(y ** 2, w / w.sum(), 'same')
        q.nv = gaussian_filter1d(dB(np.interp(np.arange(len(q.f0)) * .001 * SR, np.arange(len(y)), e) + 1e-12), 30); return q

    def em(o, t): return np.interp(np.asarray(t) * SR * FINO + BORDA, np.arange(len(o.x)), o.x)

    def ciclos(o, a, b): return np.where((o.ep > a) & (o.ep < b))[0]


def media(d, a, b, m): return np.mean([d.em(d.ep[j] + np.arange(-m, m) / SR) for j in d.ciclos(a, b)], 0)


def fase(d, a, b, ref=None):
    """quanto andar com as marcas (s) para o centro cair no pico do ciclo; com ref, para o desenho do ciclo bater com o dela"""
    T = np.median(np.diff(d.ep[d.ciclos(a, b)])); g = media(d, a, b, 600); n = np.arange(-600, 600) / SR; melhor = None
    for s in np.linspace(-T / 2, T / 2, 81):
        if ref is None: w = np.exp(-.5 * ((n - s) / (T * .16)) ** 2); v = np.sum(g ** 2 * w) / w.sum()
        else: q = np.interp(np.arange(-130, 130) / SR + s, n, g); v = np.dot(q, ref) / np.sqrt(np.dot(q, q) * np.dot(ref, ref))
        if melhor is None or v > melhor[0]: melhor = (v, s)
    return melhor[1]


def costura(ts, trilha, n):
    """ts: instante de cada ciclo novo; trilha: em cada um, a lista de (tomada, instante nela, peso, desvio, ganho). Volta n amostras"""
    o = np.zeros(n + 2 * BORDA)
    for t, L in zip(ts, trilha):
        for d, tau, w, des, g in L:
            if w <= 1e-3: continue
            j = int(np.clip(np.searchsorted(d.ep, tau), 1, len(d.ep) - 2)); j -= abs(d.ep[j - 1] - tau) < abs(d.ep[j] - tau)
            h = float(np.clip((d.ep[j + 1] - d.ep[j - 1]) / 2, 1 / 560, 1 / 85))
            i = np.arange(int(np.ceil((t - h) * SR)), int(np.floor((t + h) * SR)) + 1); u = i / SR - t; p = (d.ep[j] + des + u) * SR * FINO + BORDA
            k = p.astype(int); r = p - k; k = np.clip(k, 0, len(d.x) - 2); s = d.x[k] * (1 - r) + d.x[k + 1] * r
            i += BORDA; ok = (i >= 0) & (i < len(o)); o[i[ok]] += (s * (.5 + .5 * np.cos(np.pi * u / h)) * w * g)[ok]
    return o[BORDA:BORDA + n]


# ------------------------------------------------------------------ cor: todas as tomadas com o mesmo brilho, só ciclos limpos
REG = {'A': ('m10_dona_straight', 1.10, 2.45), 'C': ('m10_long_straight_a', 2.95, 4.72), 'F': ('m10_long_straight_a', 5.50, 7.20),  # grave, médio, agudo
       'N': ('m10_dona_straight', 10.745, 11.04)}             # a sílaba "na"
ALT = {'A': (54, 56, 57, 59), 'C': (57, 59, 61, 62), 'F': (64, 65, 66, 69), 'N': (56, 59, 61, 64)}
RESPIRA = [('m10_dona_straight', 9.17, 9.66), ('m10_caro_straight', 15.60, 15.98), ('m10_caro_straight', 23.49, 23.86), ('m10_caro_straight', 7.78, 8.01)]


def espectro(y, fr, larg, N, salto):
    w = np.hanning(N); S = np.mean([np.abs(np.fft.rfft(y[i:i + N] * w)) ** 2 for i in range(0, len(y) - N, salto)], 0); f = np.fft.rfftfreq(N, 1 / SR); o = []
    for c in fr: k = np.exp(-.5 * (np.log2(np.maximum(f, 1) / c) / larg) ** 2); o.append(dB((S * k).sum() / k.sum() + 1e-14))
    return np.array(o)


def estavel(d, a, b, al, s, n):
    """nota reta na altura al, com o trecho a-b indo e voltando"""
    T = 1 / (440 * 2 ** ((al - 69) / 12)); ts = np.arange(.01, n, T); e = d.ep[d.ciclos(a, b)]; L = len(e) - 1
    return costura(ts, [[(d, e[z], 1, s, 1)] for z in np.abs((np.arange(len(ts)) + L) % (2 * L) - L)], int(n * SR))


def prepara():
    """{região: (tomada com a cor acertada, desvio, a, b)}; NA, NC, NF: o "na" com a cor de cada vogal"""
    d = Tomada('m10_long_straight_a'); s0 = fase(d, 3.0, 4.6); ref = np.interp(np.arange(-130, 130) / SR + s0, np.arange(-700, 700) / SR, media(d, 3.0, 4.6, 700))
    fr = np.geomspace(90, 14000, 60); o = {}; E = {}
    for k, (nome, a, b) in REG.items():
        d = Tomada(nome); s = fase(d, a, b, ref); s = s if abs(s) < 1.6e-3 else s0; L = []
        for al in ALT[k]: l = espectro(estavel(d, a, b, al, s, 1.2), fr, .22, 4096, 1024); L.append(l - dB(np.sum(10 ** (l[(fr > 90) & (fr < 1200)] / 10))))
        E[k] = np.mean(L, 0); o[k] = (d, s, a, b)
    alvo = np.mean([E[k] for k in 'ACF'], 0); alvo = np.where(fr > 2000, alvo - 1.5, alvo)
    for k, (d, s, a, b) in o.items():
        y = le(REG[k][0]); g = np.clip(alvo - E[k], -10, 10); g = np.where(fr < 250, g * .4, g)
        q = d.corrigida(fftconvolve(y, firwin2(1025, np.r_[0, fr, SR / 2], am(np.r_[g[0], g, g[-1]]), fs=SR), 'same')); o[k] = (q, s, a, b)
        # ficam de fora os ciclos com estalo e os que não parecem com os vizinhos; só valem trechos seguidos
        h = sosfiltfilt(butter(4, 9000, 'high', fs=SR, output='sos'), y); j = q.ciclos(a - .1, b + .1)
        e = np.array([dB(np.max(h[int((q.ep[z] - .004) * SR):int((q.ep[z] + .004) * SR)] ** 2) + 1e-14) for z in j])
        ruim = set(j[e > median_filter(e, 41) + 7].tolist()); ruim |= {z + x for z in ruim for x in (-1, 1)}
        G = np.array([q.em(q.ep[z] + s + np.arange(-140, 140) / SR) for z in j]); G /= np.sqrt((G ** 2).sum(1, keepdims=True))
        m = median_filter(G, (9, 1)); m /= np.sqrt((m ** 2).sum(1, keepdims=True)); ruim |= set(j[(G * m).sum(1) < .93].tolist()); run = [[]]
        for z in q.ciclos(a, b):
            if z not in ruim: run[-1].append(z)
            elif run[-1]: run.append([])
        q.limpos = sorted([np.array(r[6:-6]) for r in run if len(r) > 13 and q.ep[r[-7]] - q.ep[r[6]] > .16], key=lambda r: -len(r))
    fz = np.geomspace(150, 9000, 90)
    def envoltoria(k, al):
        d, s, a, b = o[k]; l = dB(np.mean([10 ** (espectro(estavel(d, a, b, al + z, s, .8), fz, .09, 8192, 2048) / 10) for z in (-1.5, -.75, 0, .75, 1.5)], 0))
        return l - dB(np.mean(10 ** (l[(fz > 300) & (fz < 1200)] / 10)))
    d, s, a, b = o['N']; y = d.x[BORDA:-BORDA][::FINO]
    for k, al in (('A', 57), ('C', 61), ('F', 65)):
        g = np.clip(envoltoria(k, al) - envoltoria('N', al), -14, 12); g = np.where(fz < 450, g * .35, g)
        o['N' + k] = (d.corrigida(fftconvolve(y, firwin2(2049, np.r_[0, fz, SR / 2], am(np.r_[g[0] * .35, g, 0]), fs=SR), 'same')), s, a, b)
    return o


# ------------------------------------------------------------------ partitura
NIVEL = {'ppp': -13., 'pp': -10.5, 'p': -7.5, 'mp': -4.5, 'mf': -2.2, 'f': 0., 'ff': 1.5, 'fff': 2.5}


def partitura(arq, parte='Voz', inicio=0.):
    """notas [q, duração em semínimas, altura que soa, sílaba nova?, {'x' falada, 'g' apojatura, 'D' queda}], dinâmica, começo dos compassos, fim e q -> segundos"""
    r = ET.parse(arq).getroot(); nomes = [p.findtext('part-name') for p in r.iter('score-part')]; P = r.findall('part')
    div, div1, tr, q0, liga, cunha = 1, 1, 0, 0., 0, None; N, DY, bar, T = [], [], {}, []; passo = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
    for ci, (m, m1) in enumerate(zip(P[nomes.index(parte)], P[0])):
        t = 0.; bar[ci] = q0
        for e in m1:                                          # andamento: sempre na primeira parte
            div1 = int(e.findtext('divisions') or div1) if e.tag == 'attributes' else div1
            T += [(q0 + t, float(s.get('tempo'))) for s in e.iter('sound') if s.get('tempo')]
            if e.tag in ('note', 'backup', 'forward') and e.find('chord') is None: t += int(e.findtext('duration') or 0) / div1 * (-1 if e.tag == 'backup' else 1)
        t = 0.
        for e in m:
            if e.tag == 'attributes':
                div = int(e.findtext('divisions') or div)
                if e.find('transpose') is not None: tr = int(e.findtext('transpose/chromatic') or 0) + 12 * int(e.findtext('transpose/octave-change') or 0)
            elif e.tag in ('backup', 'forward'): t += int(e.findtext('duration')) / div * (1 if e.tag == 'forward' else -1)
            elif e.tag == 'direction':
                DY += [(q0 + t, NIVEL[d[0].tag], 0) for d in e.iter('dynamics') if len(d) and d[0].tag in NIVEL]
                for w in e.iter('wedge'):
                    if w.get('type') != 'stop': cunha = (q0 + t, w.get('type'))
                    elif cunha: DY += [(cunha[0], None, 0), (q0 + t, None, -5.5 if cunha[1] == 'diminuendo' else 3.)]; cunha = None
            elif e.tag == 'note' and e.find('chord') is None:
                g = e.find('grace') is not None; d = 0. if g else int(e.findtext('duration')) / div
                if e.find('rest') is None:
                    al = 12 * (int(e.findtext('pitch/octave')) + 1) + passo[e.findtext('pitch/step')] + int(float(e.findtext('pitch/alter') or 0)) + tr
                    md = {x for x, v in (('x', e.findtext('notehead') == 'x'), ('g', g), ('D', next(e.iter('falloff'), None) is not None)) if v}
                    if any(x.get('type') == 'stop' for x in e.findall('tie')): assert N[-1][2] == al, f'ligadura entre alturas diferentes no compasso {ci}'; N[-1][1] += d; N[-1][4] |= md
                    else: N.append([q0 + t, d, al, liga == 0, md])
                    s = [x.get('type') for x in e.iter('slur')]; liga += s.count('start') - s.count('stop')
                t += d
        q0 += t
    T = T or [(0., 120.)]; T = [(0., T[0][1])] + T; seg = [inicio]
    for (a, v), (b, _) in zip(T, T[1:]): seg.append(seg[-1] + (b - a) * 60 / v)
    def segundo(q): k = max(i for i, (a, _) in enumerate(T) if a <= q + 1e-9); return seg[k] + (q - T[k][0]) * 60 / T[k][1]
    return N, sorted(DY, key=lambda x: x[0]), bar, q0, segundo


# ------------------------------------------------------------------ canto
def faz(N, DY, fim, seg, semente=1, tom=0., atraso=.010, solto=.005, vibr=1., deriva=1., ar=1., ataque=1.2, rapidez=68., freio=.68, tremor=.0016, liso=.5):
    """voz seca, em mono. atraso/solto: quanto cada sílaba chega depois do tempo e quanto varia (s); rapidez/freio: como a altura vai de uma nota para a outra;
    vibr, deriva, ar: quantidade de vibrato, de flutuação e de respiração. Outra semente = outra tomada da mesma linha (para dobrar)"""
    folga = 0 if seg(N[0][0]) > .8 else 1; relogio = seg; seg = lambda q: relogio(q) + folga                       # nota logo no começo: canta com folga e corta no fim
    rg = np.random.default_rng(semente); R = prepara(); tot = seg(fim) + 3; m = round(tot * 1000); tt = np.arange(m) * .001; S = []
    for x in N:                                               # sílabas: a primeira nota e as que vêm ligadas a ela
        if 'g' in x[4]: S.append(dict(n=[x], g=True))
        elif S and S[-1].get('g') and len(S[-1]['n']) == 1 or not x[3]: S[-1]['n'].append(x)
        else: S.append(dict(n=[x]))
    for s in S:
        ns = s['n']; s['t0'] = seg(ns[0][0]) + atraso + float(np.clip(rg.normal(0, solto), -2 * solto, 2 * solto)) - (.075 if s.get('g') else 0)
        s['fim'] = seg(ns[-1][0] + ns[-1][1]); s['x'] = 'x' in ns[0][4]; s['D'] = 'D' in ns[-1][4]
    FR = []                                                   # frases: sílabas sem respiro entre elas
    for i, s in enumerate(S):
        FR[-1].append(s) if i and s['t0'] - S[i - 1]['fim'] < .09 else FR.append([s])
        s['ate'] = S[i + 1]['t0'] if i + 1 < len(S) and S[i + 1]['t0'] - s['fim'] < .09 else s['fim'] - .02
        w = [(max(x[1], .15), x[2]) for x in s['n']]; s['med'] = sum(a * b for a, b in w) / sum(a for a, _ in w); s['reg'] = 'A' if s['med'] < 58 else 'C' if s['med'] < 63.2 else 'F'
    # altura: degraus que passam por um filtro de 2a ordem (chega, passa um pouco e assenta), vibrato que entra depois e uma flutuação pequena
    P = np.full(m, np.nan); vib = np.zeros(m)
    for fr in FR:
        a, b = fr[0]['t0'] - .16, fr[-1]['ate'] + .45; i0, i1 = int(a * 1000), int(b * 1000); alvo = np.zeros(i1 - i0); deg = [(a, fr[0]['n'][0][2] + tom - rg.uniform(.7, 1.3))]; NT = []
        for s in fr:
            for j, x in enumerate(s['n']):
                t = s['t0'] if j == 0 else seg(x[0]) + atraso; deg.append((t - (.042 if j else .055), x[2] + tom + (.6 if s['x'] else 0))); NT.append((t, x, s))
        for (t, p), (u, _) in zip(deg, deg[1:] + [(b + 1, 0)]): alvo[max(0, int(t * 1000) - i0):max(0, int(u * 1000) - i0)] = p
        fins = [z[0] for z in NT[1:]] + [None]
        for (t, x, s), e in zip(NT, fins):                    # a nota falada cai dentro dela mesma
            if s['x']: e = e - .06 if e else s['ate']; k = np.arange(int(t * 1000), min(int(e * 1000), i1)) - i0; alvo[k] -= np.clip((k - k[0]) * .001 / max(e - t, .05), 0, 1) * 3.
        if not fr[-1]['D']: k = np.arange(int((fr[-1]['ate'] - .03) * 1000), i1) - i0; alvo[k] -= np.clip((k - k[0]) * .001 / .12, 0, 1) * .7
        c, v, y = alvo[0], 0., np.zeros_like(alvo)
        for k in range(len(alvo)): v += (rapidez ** 2 * (alvo[k] - c) - 2 * freio * rapidez * v) * .001; c += v * .001; y[k] = c
        P[i0:i1] = y
        for (t, x, s), e in zip(NT, fins):
            e = e or s['ate']; d = e - t
            if d >= .42:
                at = .20 if d < 1 else .30; prof = np.interp(d, [.42, .7, 1.2, 2.], [.13, .24, .34, .42]) * rg.uniform(.9, 1.1); k = np.arange(int((t + at) * 1000), min(int((e + .05) * 1000), m)); u = k * .001 - t - at
                arg = 2 * np.pi * np.cumsum(rg.uniform(5.3, 5.8) * (1 + .04 * np.sin(2 * np.pi * .9 * u + rg.uniform(0, 6)))) * .001; vib[k] += vibr * prof * np.clip(u / .28, 0, 1) * np.clip((e + .05 - k * .001) / .10, 0, 1) * np.sin(arg)
            if s['D'] and x is NT[-1][1]: k = np.arange(int((e - .30) * 1000), min(i1, int((e + .35) * 1000))); P[k] -= 9 * np.clip((k * .001 - e + .30) / .62, 0, 1) ** 1.5
    lenta = gaussian_filter1d(rg.standard_normal(m), 110); fina = gaussian_filter1d(rg.standard_normal(m), 14)
    H = 440 * 2 ** ((np.nan_to_num(P, nan=60) + vib + deriva * (lenta * .045 / lenta.std() + fina * .022 / fina.std()) - 69) / 12)
    # dinâmica escrita
    at = NIVEL['mp']; pon = [(0, at)]; it = iter(DY)
    for q, v, _ in it:
        if v is not None: pon += [(seg(q) - .06, at), (seg(q) + .01, v)]; at = v
        else: q2, _, dd = next(it); pon += [(seg(q), at), (seg(q2), at + dd)]; at += dd
    lv = np.interp(tt, *zip(*pon, (tot, at)))
    n = round(tot * SR); o = np.zeros(n); ds = R['N'][1]; nc = Tomada('m10_dona_straight'); nN = float(np.median(nc.nv[2605:2636])); vN = {k: float(np.median(R['N' + k][0].nv[10760:10900])) for k in 'ACF'}
    for fr in FR:
        a = fr[0]['t0'] - .085; b = fr[-1]['ate'] + (.38 if fr[-1]['D'] else .10); ts, L, st, t = [], [], {}, a; ult = len(fr) - 1
        while t < b:
            f = float(np.interp(t, tt, H)) * (1 + rg.normal(0, tremor)); itens = []
            for q, s in enumerate(fr):
                prox = s['ate'] + .12 if q == ult else fr[q + 1]['t0']; u = t - s['t0']
                if u < -.09 or t > prox + (.38 if s['D'] else 0): continue
                w = (rampa(u, -.070, -.052) if q else 1.) * (1 - rampa(t - prox, -.070, -.052) if q < ult else 1.)
                if w <= 0: continue
                wn = 1 - rampa(u, -.017, -.007); ps = rampa(u, .030, .105)                                          # [n], passagem para o [a], vogal parada
                if wn > 0: itens.append((nc, 2.602 + ((u + .072) * .62) % .034, w * wn, ds, am(-10 - nN)))
                if wn < 1 and ps < 1: itens.append((R['N' + s['reg']][0], 10.7135 + u + .017, w * (1 - wn) * (1 - ps), ds, am(-vN[s['reg']])))
                if ps > 0:
                    d, de = R[s['reg']][:2]
                    if q not in st:                           # cada vogal começa num ponto diferente da tomada e anda para a frente e para trás
                        dur = s['ate'] - s['t0']; cab = [r for r in d.limpos if d.ep[r[-1]] - d.ep[r[0]] > min(.30, .5 * dur)] or d.limpos[:1]; cab = cab[:1] if dur > 1.2 else cab
                        r = cab[int(rg.integers(len(cab)))]; st[q] = [r, int(rg.integers(0, max(1, len(r) - 30))), 1 if rg.random() < .7 else -1]
                    r, k, anda = st[q]
                    for z, wz in ((-1, liso / 2), (0, 1 - liso), (1, liso / 2)): e = d.ep[r[min(max(k + z, 0), len(r) - 1)]]; itens.append((d, e, w * (1 - wn) * ps * wz, de, am(-d.nv[int(e * 1000)])))
                    if not 0 <= k + anda < len(r): anda = -anda
                    st[q][1:] = [k + anda, anda]
            ts.append(t); L.append(itens); t += 1 / f
        i0 = int((a - .05) * SR); y = costura(np.array(ts) - i0 / SR, L, int((b + .1) * SR) - i0); x = np.arange(len(y)) / SR + i0 / SR
        # volume: cada sílaba com a mesma força, depois a dinâmica escrita e o desenho da frase
        w = np.hanning(2205); e = np.sqrt(fftconvolve(y ** 2, w / w.sum(), 'same').clip(1e-12)); pt = []; lo = np.interp(x, tt, lv)
        for q, s in enumerate(fr):
            j = int((s['t0'] + .03) * SR) - i0; g = -.85 * 20 * np.log10(np.median(e[j:max(j + 900, int((min(s['ate'], s['t0'] + 1.2) - .05) * SR) - i0)])); pt.append((s['t0'] - .02, g))
            if s['ate'] - s['t0'] > .15: pt.append((s['ate'] - .08, g))
            j = (x >= s['t0'] - .05) & (x < (fr[q + 1]['t0'] - .05 if q < ult else x[-1] + 1)); u = x[j] - s['t0']
            lo[j] += ataque * np.exp(-np.maximum(u, 0) / .07) - .8 * np.clip((u - .25) / .8, 0, 1) + np.clip(s['med'] - 61, -6, 9) * .12 - (7.5 if s['x'] else 0)
        lo = gaussian_filter1d(lo, int(.012 * SR)); y = y * am(np.interp(x, *zip(*pt)) + lo); z = fr[-1]
        y *= np.clip((x - a) / .028, 0, 1) ** 1.3 * (.5 + .5 * np.cos(np.pi * np.clip((x - z['ate'] + (.12 if z['D'] else .01)) / (.46 if z['D'] else .085), 0, 1)))
        y -= sosfiltfilt(butter(1, 1700, 'high', fs=SR, output='sos'), y) * (1 - am(np.minimum(lo, 0) * .45)); o[i0:i0 + len(y)] += y                 # mais fraco = mais escuro
    antes = -9.                                               # respiração do próprio cantor, quando a pausa deixa
    for q, fr in enumerate(FR):
        a = fr[0]['t0'] - .085; vao = a - (FR[q - 1][-1]['ate'] + .08 if q else a - 3); cantou = sum(s['ate'] - s['t0'] for f in FR[max(0, q - 6):q] for s in f if s['t0'] > antes)
        if not ar or vao < .21 or vao < .40 and cantou < 1.6: continue
        cab = [k for k in RESPIRA if k[2] - k[1] < vao - .02] or RESPIRA[-1:]; nome, c0, c1 = cab[int(rg.integers(len(cab)))]; y = le(nome)[int(c0 * SR):int(c1 * SR)]; k = min(len(y), int((vao - .01) * SR)); y = y[-k:]; u = np.arange(k) / SR
        y = y * np.clip(u / .05, 0, 1) * np.clip((u[-1] - u) / .05, 0, 1); y *= am(-31 + rg.uniform(-2, 1.5) + .5 * float(np.interp(a, tt, lv))) / (np.sqrt(np.mean(y ** 2)) + 1e-9)
        i0 = int((a - .012) * SR) - k; o[max(i0, 0):i0 + k] += ar * y[max(-i0, 0):]; antes = a
    return sosfiltfilt(butter(2, 75, 'high', fs=SR, output='sos'), o).astype(np.float32)[folga * SR:]


# ------------------------------------------------------------------ canal de voz
def compressor(y, lim, razao=3., entra=.006, sai=.12):
    e = 20 * np.log10(np.sqrt(np.convolve(y ** 2, np.ones(441) / 441, 'same')) + 1e-7)[::32]; g = np.where(e > lim, (lim - e) * (1 - 1 / razao), 0.); o = np.zeros_like(g); a = 0.
    ke, ks = np.exp(-32 / SR / entra), np.exp(-32 / SR / sai)
    for i, v in enumerate(g): k = ke if v < a else ks; a = k * a + (1 - k) * v; o[i] = a
    return y * am(np.interp(np.arange(len(y)), np.arange(len(o)) * 32, o))


def pico(y, f, q, db):
    a = 10 ** (db / 40); w = 2 * np.pi * f / SR; al = np.sin(w) / 2 / q
    return lfilter(np.array([1 + al * a, -2 * np.cos(w), 1 - al * a]) / (1 + al / a), np.array([1 + al / a, -2 * np.cos(w), 1 - al / a]) / (1 + al / a), y)


def canal(y):
    """dá corpo, comprime e põe brilho (parte dele são harmônicos novos tirados da própria voz: a tomada tem pouco acima de 4 kHz)"""
    y = y.astype(float); y = .7 * y / np.percentile(np.abs(y[np.abs(y) > 1e-3]), 99.5); y = compressor(pico(pico(y, 240, .7, 9.), 850, 1.1, -2.5), -21.)
    alto = sosfilt(butter(1, 4200, 'high', fs=SR, output='sos'), y); m = sosfilt(butter(2, (2600, 5200), 'band', fs=SR, output='sos'), y)
    return pico(y, 2600, 1., -2.5) + 4.6 * alto + 3.4 * sosfilt(butter(2, (5000, 14000), 'band', fs=SR, output='sos'), np.tanh(m * 14) / 14 - m)


def chapa(y, semente, dura=1.5, espera=.028):
    """reverberação de placa; usar baixinho (uns 15% da voz), uma semente para cada lado"""
    r = np.random.default_rng(semente); n = int(1.9 * SR); t = np.arange(n) / SR; ir = np.zeros(n)
    for a, b, k in ((250, 900, 1.), (900, 3000, .9), (3000, 6500, .6)): ir += sosfilt(butter(2, (a, b), 'band', fs=SR, output='sos'), r.standard_normal(n)) * 10 ** (-3 * t / (dura * k))
    ir *= np.clip(t / .006, 0, 1); return oaconvolve(y, np.concatenate([np.zeros(int(espera * SR)), ir / np.sqrt((ir ** 2).sum())]))[:len(y)]


# ------------------------------------------------------------------ prova
def confere(y, N, seg, tom=0.):
    """ouve o que saiu: altura de cada nota (com um semitom acima e abaixo de controle) e ataque de cada sílaba"""
    y = y.astype(float) / np.abs(y).max(); f = np.concatenate([pw.harvest(y[i:i + 30 * SR], SR, f0_floor=80, f0_ceil=900, frame_period=5.)[0][:6000] for i in range(0, len(y), 30 * SR)])
    t = np.arange(len(f)) * .005; m = np.where(f > 0, 69 + 12 * np.log2(np.maximum(f, 1) / 440), np.nan); V = [x for x in N if x[1] and 'x' not in x[4]]
    for controle in (0, 1, -1):
        E = []
        for q, d, al, _, md in V:
            a, b = seg(q) + .010, seg(q + d) + .010; a, b = (a + .45 * (b - a), b - .03) if b - a < .2 else (a + .3 * (b - a), a + .3 * (b - a) + .2 if 'D' in md else b - .06)
            z = m[(t >= a) & (t <= b) & np.isfinite(m)]; E.append(np.median(z) - al - tom - controle if len(z) > 1 else np.nan)
        E = np.abs(E); print(f'{"como está escrito" if not controle else "um semitom " + ("acima" if controle > 0 else "abaixo"):18s} {len(E)} notas, {np.isnan(E).sum()} sem leitura; até 25 cents {np.mean(E <= .25):.1%}; até 50 cents {np.mean(E <= .5):.1%}; erro mediano {100 * np.nanmedian(E):.0f} cents')
    b = sosfiltfilt(butter(3, (550, 1500), 'band', fs=SR, output='sos'), y); w = np.hanning(441); L = 20 * np.log10(np.sqrt(np.convolve(b ** 2, w / w.sum(), 'same'))[::44] + 1e-6); t = np.arange(len(L)) * 44 / SR; A = []
    for q, _, _, nova, md in N:
        if not nova or 'g' in md: continue
        j = np.where((t > seg(q) - .06) & (t < seg(q) + .08))[0]; g = np.convolve(L[j], [1, 1, 1, 1, 0, -1, -1, -1, -1], 'same')[5:-5]; A.append(1000 * (t[j[5 + int(np.argmax(g))]] - seg(q)))
    print(f'ataques: {len(A)} sílabas, mediana {np.median(A):+.0f} ms, de {np.percentile(A, 5):+.0f} a {np.percentile(A, 95):+.0f} ms (5%-95%), pior {max(A, key=abs):+.0f} ms')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('xml'); p.add_argument('saida'); p.add_argument('--tomadas', required=True); p.add_argument('--parte', default='Voz')
    p.add_argument('--inicio', type=float, default=0.); p.add_argument('--tom', type=float, default=0.); p.add_argument('--semente', type=int, default=1); p.add_argument('--canal', action='store_true'); p.add_argument('--param', nargs='*', default=[])
    a = p.parse_args(); PASTA = a.tomadas; N, DY, bar, fim, seg = partitura(a.xml, a.parte, a.inicio); y = faz(N, DY, fim, seg, a.semente, a.tom, **{k: float(v) for k, v in (x.split('=') for x in a.param)})
    confere(y, N, seg, a.tom); y = canal(y) if a.canal else y; wavfile.write(a.saida, SR, (y / np.abs(y).max() * .89).astype(np.float32)); print(a.saida, f'{len(y) / SR:.1f} s')
