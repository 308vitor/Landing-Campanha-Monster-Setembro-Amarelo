"""Toca as notas da grade com o banco de gravações reais (banco.py) e devolve o naipe mixado, em mono.

Cada nota escolhe a gravação da própria altura (repetidas alternam a gravação, para não soar metralhadora), entra com o ataque no tempo,
emenda sem novo ataque quando há ligadura, ganha vibrato só nas longas e faz scoop, queda, doit e glissando pela afinação.
"""
import io, os, pickle, zlib
import mido, numpy as np
from scipy.signal import butter, lfilter, oaconvolve, resample_poly, sosfilt
SR = 44100
#          volume, soltura(s), vibrato(cents), velocidade(Hz), corte grave
SOM = {'Trompete': (1.00, .045, 13, 5.4, 150), 'Sax Alto': (.86, .040, 13, 5.2, 120), 'Sax Tenor': (.90, .042, 12, 5.0, 90), 'Trombone': (.92, .060, 8, 5.0, 70)}
_B = {}


def banco(arq):
    if arq not in _B:
        d = {}
        for b in pickle.load(open(arq, 'rb')): d.setdefault((b['inst'], b['cam']), {}).setdefault(b['p'], []).append(b)
        _B[arq] = d
    return _B[arq]


def relogio(midi):                                            # tick -> segundo, com todas as mudanças de andamento
    M = mido.MidiFile(file=io.BytesIO(midi)); x = 0; T, S, V = [0], [0.0], [500000]
    for e in M.tracks[0]:
        x += e.time
        if e.type == 'set_tempo':
            s = S[-1] + (x - T[-1]) * V[-1] / 1e6 / M.ticks_per_beat
            if x == T[-1]: V[-1] = e.tempo
            else: T.append(x); S.append(s); V.append(e.tempo)
    T, S, V = map(np.array, (T, S, V)); k = M.ticks_per_beat
    def f(t): i = np.searchsorted(T, t, 'right') - 1; return S[i] + (t - T[i]) * V[i] / 1e6 / k
    fim = max(sum(e.time for e in t) for t in M.tracks); cc = {}
    for t in M.tracks[1:]:
        x, L = 0, []
        for e in t:
            x += e.time
            if e.type == 'control_change' and e.control == 11: L.append((f(x), e.value))
        cc[t.name] = L
    return f, f(fim), cc


def dobro(b, falta):
    """gravação em 88,2 kHz, com a parte sustentada emendada nela mesma se a nota for mais longa que a gravação."""
    if 'x2' not in b: b['x2'] = resample_poly(b['y'], 2, 1).astype(np.float32); b['fim'] = 2 * b['s1']
    while b['fim'] < falta:
        y, z = b['x2'][:b['fim']], b['x2']; c = int(.16 * SR) * 2; per = 2 * SR / (440 * 2 ** ((b['p'] - 69) / 12)); a = 2 * b['s0'] + int(.25 * SR) * 2
        cauda = y[-c:]; J = np.arange(a, a + int(per * 6)); w = np.lib.stride_tricks.sliding_window_view(z[a:a + int(per * 6) + c - 1], c)[:len(J)]
        r = (w @ cauda) / np.sqrt((w ** 2).sum(1) + 1e-9); j = int(J[np.argmax(r)]); f = .5 - .5 * np.cos(np.pi * np.arange(c) / c)
        novo = z[j:2 * b['s1']].copy(); novo[:c] = novo[:c] * f + cauda * (1 - f); b['x2'] = np.concatenate([y[:-c], novo]).astype(np.float32); b['fim'] = len(b['x2'])
    return b['x2']


def ler_em(y, pos):                                           # leitura em posição fracionária (cúbica de Hermite sobre o dobro da taxa)
    i = np.floor(pos).astype(np.int64); f = (pos - i).astype(np.float32); ok = (i >= 1) & (i < len(y) - 2); i = np.where(ok, i, 1)
    a, b, c, d = y[i - 1], y[i], y[i + 1], y[i + 2]; return ok * (b + .5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a))))


def tocar(nome, sons, seg, cc, total, B, rng):
    vol, solta, vib, hz, grave = SOM[nome]; sai = np.zeros(int(total * SR) + 3 * SR, np.float32); abaf = np.zeros_like(sai)   # abaf: a mesma coisa, parte que passa pelo filtro escuro
    ult, emenda = {}, {}
    for a, b, p, v, ge in sons:
        if ge.get('leg') or 'gliss' in ge: emenda.setdefault(b, True)
    fins = sorted(emenda)
    for a, b, p, v, ge in sons:
        i = np.searchsorted(fins, a); lig = i < len(fins) and fins[i] <= a + 12 or any(abs(a - x) <= 5 for x in fins[max(0, i - 1):i + 1])
        t0, t1 = float(seg(a)), float(seg(b)); cam = 'ff' if v >= 86 or (nome, 'mf') not in B else 'mf'; G = B[(nome, cam)]
        perto = sorted((q for q in G if abs(q - p) <= 1), key=lambda q: abs(q - p)) or [min(G, key=lambda q: abs(q - p))]
        op = [x for q in perto for x in G[q]]; u, tu = ult.get(p, (None, -9)); k = 0
        if u is not None and t0 - tu < 1.5 and len(op) > 1: outras = [j for j in range(len(op)) if j != u]; k = outras[0] if rng.random() < .6 else outras[rng.integers(len(outras))]
        ult[p] = (k, t1); s = op[k]
        if not lig: t0 += float(np.clip(rng.normal(0, .0035), -.008, .008))
        dur = max(.03, t1 - t0); queda = 'falloff' in ge; sobe = 'doit' in ge
        ent = .030 if lig else 0; base = (p - s['p']) * 100 - s['cents'] + float(rng.normal(0, 2.5)); r0 = 2 ** (base / 1200)
        antes = ent / 2 if lig else s['meio'] / SR / r0
        n = int((antes + dur + solta) * SR); t = np.arange(n) / SR - antes; ct = np.full(n, base)
        if dur > .55 and not ge.get('orn'):
            prof = vib * np.clip((t - .30) / .45, 0, 1) * (.85 + .3 * rng.random()); fase = 2 * np.pi * np.cumsum(hz * (1 + .03 * np.sin(2 * np.pi * .7 * t + rng.random() * 6))) / SR; ct += prof * np.sin(fase); trem = 1 + .045 * prof / vib * np.sin(fase + .6)
        else: trem = 1
        amp = np.ones(n)
        if not lig: ct -= .85 * np.interp((t + antes) * r0, *s['curva'])
        if 'scoop' in ge: ct -= 220 * np.exp(-np.maximum(t, 0) / .045)
        if queda or sobe:
            m = min(dur * .6, .38); x = np.clip((t - (dur - m)) / (m + solta), 0, 1); ct += (-900 if queda else 600) * x ** 1.5; amp *= 1 - .75 * x ** 1.3
        if 'gliss' in ge:
            m = min(dur * .5, .28); x = np.clip((t - (dur - m)) / m, 0, 1); ct += 100 * np.clip(ge['gliss'], -12, 12) * (.5 - .5 * np.cos(np.pi * x)) * .92
        ini = (s['s0'] + rng.integers(0, int(.15 * SR))) * 2 if lig else 0
        pos = ini + np.concatenate([[0], np.cumsum(2 * 2 ** (ct[:-1] / 1200))]); y = ler_em(dobro(s, pos[-1] + 8), pos)
        if lig: q = int(ent * SR); amp[:q] *= np.sin(np.pi / 2 * np.arange(q) / q)
        f = np.clip((t - dur) / solta, 0, 1); amp *= np.cos(np.pi / 2 * f) if ge.get('leg') or 'gliss' in ge else (.5 + .5 * np.cos(np.pi * f)) ** 1.4
        y = y * amp * trem * (min(v, 122) / 104) ** 1.15; esc = float(np.clip((112 - v) / 32, 0, .8))
        o = int(round((t0 - antes) * SR)); c0 = max(0, -o); y = y[c0:].astype(np.float32); o += c0; sai[o:o + len(y)] += y * (1 - esc); abaf[o:o + len(y)] += y * esc
    b, a = butter(1, 2300 / (SR / 2)); y = sai + lfilter(b, a, abaf).astype(np.float32) * 1.12
    if cc and len(cc) > 1:                                    # crescendo e diminuendo: volume e brilho juntos
        T = np.arange(len(y)) / SR; e = np.interp(T, [x[0] for x in cc], [x[1] for x in cc]).astype(np.float32) / 112; k = int(.03 * SR); e = np.convolve(e, np.ones(k, np.float32) / k, 'same')
        e[:k] = e[k]; e[-k:] = e[-k - 1]; esc = np.clip((1 - e) * 1.2, 0, .8); y = ((1 - esc) * y + esc * lfilter(b, a, y)) * e ** 1.5
    return (sosfilt(butter(2, grave, 'high', fs=SR, output='sos'), y) * vol).astype(np.float32)


def sala(seco, rng):                                          # sala curta de estúdio: junta o naipe sem embolar
    n = int(1.1 * SR); t = np.arange(n) / SR; r = rng.standard_normal(n); ir = np.zeros(n)
    for lo, hi, rt in ((150, 500, .85), (500, 2000, .95), (2000, 5000, .70), (5000, 11000, .42)): ir += sosfilt(butter(2, (lo, hi), 'band', fs=SR, output='sos'), r) * 10 ** (-3 * t / rt)
    ir *= np.clip(t / .012, 0, 1); ir /= np.sqrt((ir ** 2).sum()); ir *= .17
    for ms, g in ((9, .10), (14, -.08), (19, .07), (27, -.055), (34, .05)): ir[int(ms * SR / 1000)] += g
    ir = np.concatenate([np.zeros(int(.008 * SR)), ir]); ir[0] = 1; return oaconvolve(seco, ir.astype(np.float32))


def naipe(midi, info, arq):
    seg, fim, cc = relogio(midi); B = banco(arq); partes = {}
    for n, S in info.sons.items(): partes[n] = tocar(n, S, seg, cc.get(n), fim, B, np.random.default_rng(zlib.crc32((n + str(len(S))).encode())))
    N = max(len(x) for x in partes.values()); seco = np.zeros(N, np.float32)
    for x in partes.values(): seco[:len(x)] += x
    return sala(seco, np.random.default_rng(7))[:N].astype(np.float32), partes, fim
