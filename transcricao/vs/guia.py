"""Guia de voz do VS: vai só no canal do click (esquerdo) e nunca no dos metais.

O que ela fala, tirado da própria grade:
- o nome do trecho e a contagem "um, dois, três, quatro" antes de cada trecho com nome e de cada entrada dos metais depois de uma pausa longa;
- "metais em trinta e dois / dezesseis / oito / quatro" quando faltam esses compassos para a entrada.
As falas vêm prontas de uma pasta (falas.py).
"""
import bisect, os, re, subprocess, tempfile
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, sosfiltfilt, resample_poly
from falas import arquivo
SR = 44100
PAUSA = 8                       # compassos sem metais a partir dos quais a entrada é avisada
AVISOS = (32, 16, 8, 4)
CONTA = 'Um, dois, três, quatro.'
FALA = {'Solo (Com Guitar)': 'Solo com guitarra'}   # como dizer o que está escrito
NAO = re.compile(r'(?i)reg[êe]ncia|intro|refr[ãa]o|solo$|rall|accel|desacel|coda|d\.?s\.|^[“"\'(]|\.\.\.|…|^[-_ .]*$')


def relogio(midi):
    """tick -> segundos, pelos andamentos do MIDI"""
    import io, mido
    m = mido.MidiFile(file=io.BytesIO(midi)); t = 0; T = []
    for e in m.tracks[0]:
        t += e.time
        if e.type == 'set_tempo': T.append((t, e.tempo))
    S = [0.]
    for (a, u), (b, _) in zip(T, T[1:]): S.append(S[-1] + (b - a) / m.ticks_per_beat * u / 1e6)
    def seg(k): i = max(0, bisect.bisect_right([a for a, _ in T], k) - 1); return S[i] + (k - T[i][0]) / m.ticks_per_beat * T[i][1] / 1e6
    return seg


def planejar(midi, inf):
    """lista de (tipo, segundo, o quê): 'conta' = número no tempo; 'ate' = fala que termina antes do segundo; 'de' = fala que começa no segundo"""
    from fractions import Fraction as F
    seg = relogio(midi); tk = lambda x: int(round(x * 480)); ini, t = [], inf.pre
    for i in inf.seq: ini.append(t); t += inf.est[i].tam
    N = len(ini); sons = sorted(x[0] for v in inf.sons.values() for x in v)
    toca = [bisect.bisect_left(sons, tk(ini[k])) < bisect.bisect_left(sons, tk(ini[k] + inf.est[i].tam)) for k, i in enumerate(inf.seq)]
    s = lambda x: seg(tk(x)); out = []; visto = set(); alvo = {}
    for k, i in enumerate(inf.seq):                      # trechos com nome (na repetição não fala de novo)
        nomes = [FALA.get(x, x) for x in inf.est[i].txt if x in FALA or not NAO.search(x)]
        if nomes and (i not in visto): alvo[k] = nomes[0]
        visto.add(i)
    vazio = 0; entradas = {}
    for k in range(N):
        if toca[k]:
            if vazio >= PAUSA: entradas[k] = vazio
            vazio = 0
        else: vazio += 1
    for k in sorted(set(alvo) | set(entradas)):
        nome = alvo.get(k)
        # contagem: quatro tempos (três no 3/4) que acabam na entrada, em velocidade que dê para falar
        tempos = []; j = k
        while j > 0 and len(tempos) < 12:
            j -= 1; g = inf.est[inf.seq[j]]; u = F(3, 2) if g.ts[1] == 8 else F(2) if g.ts == (2, 2) else F(4, g.ts[1]); q = F(0); b = []
            while q < g.tam: b.append(ini[j] + q); q += u
            tempos = b + tempos
        if not tempos and inf.pre: tempos = [F(x) for x in range(int(inf.pre))]
        n = 3 if k and inf.est[inf.seq[k - 1]].ts == (3, 4) and inf.est[inf.seq[k]].ts == (3, 4) else 4
        if len(tempos) >= 2 * n and s(ini[k]) - s(tempos[-1]) < .36: tempos = tempos[::-1][1::2][::-1]
        c = tempos[-n:]; out += [('conta', s(x), m) for m, x in enumerate(c, n - len(c))]; t0 = s(c[0]) if c else s(ini[k])
        if nome: out.append(('ate', t0, nome + '.'))
        for a in AVISOS:
            if entradas.get(k, 0) >= a and k - a >= 0:
                x = s(ini[k - a])
                if nome and t0 - x < 3.8: continue       # perto da entrada, o nome do trecho já avisa
                if t0 - x > 1.7: out.append(('de', x, 'Metais em ' + {4: 'quatro', 8: 'oito', 16: 'dezesseis', 32: 'trinta e dois'}[a] + '.'))
    return sorted(out, key=lambda x: x[1])


def _voz(f):
    r, x = wavfile.read(f); x = x.astype(np.float32) / 32768; x = resample_poly(x, SR // 22050 if r == 22050 else SR, 1 if r == 22050 else r)
    x = sosfilt(butter(2, 110, 'high', fs=SR, output='sos'), x); x = x + .8 * sosfilt(butter(2, (1800, 5200), 'band', fs=SR, output='sos'), x)      # presença, para vencer o palco
    return x / np.abs(x).max()


def _env(x, c=30): return np.sqrt(np.maximum(sosfiltfilt(butter(2, c, fs=SR, output='sos'), x * x), 0))


def _apara(x, piso=.03):
    e = _env(x); q = np.flatnonzero(e > piso * e.max()); a, b = max(0, q[0] - 400), min(len(x), q[-1] + 900); x = x[a:b].copy()
    x[:200] *= np.linspace(0, 1, 200); x[-600:] *= np.linspace(1, 0, 600); return x


def _nivel(x, rms=.17):
    e = _env(x, 12); g = np.maximum(e, .12 * e.max()) ** -.45; x = x * g; a = _env(x) > .1 * _env(x).max(); x = x * rms / np.sqrt(np.mean(x[a] ** 2)); return .8 * np.tanh(x / .8)


def numeros(pasta):
    """separa "um, dois, três, quatro" nos três vales mais fundos e marca o ataque de cada vogal"""
    x = _apara(_voz(os.path.join(pasta, arquivo(CONTA)))); e = _env(x, 14); L = len(x); cortes = []
    for m in (1, 2, 3):
        a, b = int(L * (m / 4 - .11)), int(L * (m / 4 + .11)); cortes.append(a + int(e[a:b].argmin()))
    out = []
    for a, b in zip([0] + cortes, cortes + [L]):
        y = _apara(x[a:b], .05); v = _env(sosfilt(butter(2, (250, 3000), 'band', fs=SR, output='sos'), y), 40); out.append((_nivel(y, .19), int(np.argmax(v > .5 * v.max()))))
    return out


def encurta(x, fator):
    with tempfile.TemporaryDirectory() as t:
        a, b = os.path.join(t, 'a.wav'), os.path.join(t, 'b.wav'); wavfile.write(a, SR, x.astype(np.float32)); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a, '-af', f'atempo={fator:.4f}', b], check=True)
        y = wavfile.read(b)[1]; return y.astype(np.float32) / (32768 if y.dtype == np.int16 else 1)


def montar(midi, inf, pasta, n, folga):
    """canal da voz (n amostras) e o ganho do click embaixo dela. Devolve também o plano com os tempos reais."""
    P = planejar(midi, inf); z = np.zeros(n, np.float32); g = np.ones(n, np.float32); N = numeros(pasta); feito = []; ct = [p[1] for p in P if p[0] == 'conta']
    def poe(x, a, baixa):
        a = max(0, a); b = min(n, a + len(x)); z[a:b] += x[:b - a]; r = int(.04 * SR); g[max(0, a - r):b + r] = np.minimum(g[max(0, a - r):b + r], baixa)
    ocupado = []
    for tipo, t, o in sorted(P, key=lambda p: ('conta', 'ate', 'de').index(p[0])):
        if tipo == 'conta':
            x, on = N[o]; k = ct.index(t); vao = (ct[k + 1] - t) if k + 1 < len(ct) and ct[k + 1] - t < 1.2 else t - ct[k - 1] if k else .5; cabe = vao * .94
            if len(x) / SR > cabe: f = min(1.45, len(x) / SR / cabe); x = encurta(x, f); on = int(on / f)
            a = int((folga + t) * SR) - on; poe(x, a, .8); feito.append(('conta', t, o + 1)); ocupado.append((a, a + len(x)))
        else:
            x = _nivel(_apara(_voz(os.path.join(pasta, arquivo(o))))); a = int((folga + t) * SR) + (0 if tipo == 'de' else -len(x) - int(.12 * SR))
            if any(p < a + len(x) and a < q for p, q in ocupado): feito.append(('pulou', t, o)); continue
            poe(x, a, .5); feito.append((tipo, a / SR - folga, o)); ocupado.append((a, a + len(x)))
    k = int(.03 * SR); g = np.convolve(np.pad(g, k, 'edge'), np.hanning(2 * k + 1) / np.hanning(2 * k + 1).sum(), 'valid')[:n].astype(np.float32)
    return z, g, sorted(feito, key=lambda x: x[1])
