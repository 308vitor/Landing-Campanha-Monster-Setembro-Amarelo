#!/usr/bin/env python3
"""Prepara o banco de sons do naipe a partir de gravações reais, nota por nota (baixadas à parte, não ficam no repositório).

uso: banco.py pasta_tinysol pasta_sax_tenor saida.pkl

  trompete, trombone e sax alto: TinySOL (Cella e outros, 2020), CC BY 4.0      https://zenodo.org/records/3685367
  sax tenor:                     Good-sounds (Romani Picas e outros), CC BY 4.0  https://zenodo.org/records/4588740  (sax_tenor, good-sound, neumann)

Cada amostra sai em 44,1 kHz, afinada em Lá = 440, com o volume igualado, o ataque no lugar e a parte sustentada marcada.
"""
import glob, os, pickle, re, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.signal import butter, lfilter, resample_poly, sosfiltfilt
SR = 44100
ORD = {c: i for i, c in enumerate(['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'])}


def env(y, jan):                                              # RMS deslizante
    k = max(1, int(jan * SR)); c = np.cumsum(np.concatenate([[0], y.astype(np.float64) ** 2])); i = np.arange(len(y))
    a, b = np.maximum(0, i - k // 2), np.minimum(len(y), i + k // 2 + 1); return np.sqrt((c[b] - c[a]) / (b - a) + 1e-14)


def periodo(y, f):                                            # frequência fina perto da esperada: autocorrelação de 1 período, depois de vários
    n = 1 << int(np.ceil(np.log2(2 * len(y)))); ac = np.fft.irfft(np.abs(np.fft.rfft(y * np.hanning(len(y)), n)) ** 2); m, tol = 1, .055
    while True:
        a, b = max(2, int(m * SR / f * (1 - tol))), int(np.ceil(m * SR / f * (1 + tol))) + 2; i = min(max(a + int(np.argmax(ac[a:b])), 1), len(ac) - 2)
        d = ac[i - 1] - 2 * ac[i] + ac[i + 1]; f = m * SR / (i + (.5 * (ac[i - 1] - ac[i + 1]) / d if d else 0))
        if m * 3 > .06 * f: return f
        m *= 3; tol = .25 / m


def peso(y):                                                  # ponderação K (o volume que o ouvido percebe)
    y = lfilter([1.53090959, -2.65116903, 1.16916686], [1, -1.66363794, .71238065], y); return lfilter([1, -2, 1], [1, -1.98916967, .98919159], y)


def preparar(x):
    import soundfile as sf
    arq, inst, cam, p = x; y, sr = sf.read(arq, dtype='float64'); y = y if y.ndim == 1 else y.mean(1)
    if sr != SR: g = np.gcd(sr, SR); y = resample_poly(y, SR // g, sr // g)
    f = 440 * 2 ** ((p - 69) / 12); y = np.concatenate([np.zeros(2000), y, np.zeros(2000)]); y = sosfiltfilt(butter(2, max(35, .6 * f), 'high', fs=SR, output='sos'), y)
    e = env(y, .012); pk = np.percentile(e, 97); ini = int(np.argmax(e > .06 * pk)); on = np.where(e > .4 * pk)[0]; a, b = on[0], on[-1]
    firme = int(np.argmax(e > .75 * pk)); s0 = firme + int(.12 * SR); s1 = b - int(.25 * SR)
    # afinação média da parte sustentada, em pedaços
    w = int(.18 * SR); fs = np.array([periodo(y[i:i + w], f) for i in range(s0, max(s0 + 1, s1 - w), w // 2)]); med = float(np.median(fs)); cents = 1200 * np.log2(med / f); osc = float(np.std(1200 * np.log2(fs / med)))
    # curva de afinação da entrada (a nota costuma começar alta ou baixa): um ponto a cada 20 ms, para o tocador compensar
    w2 = max(int(.07 * SR), int(5 * SR / f)); pts = np.arange(firme, s0 + int(.8 * SR), int(.02 * SR)); cv = np.array([1200 * np.log2(periodo(y[i:i + w2], med) / med) for i in pts])
    cv = np.clip(np.convolve(np.pad(cv, 2, 'edge'), np.ones(5) / 5, 'valid'), -40, 40); cv *= np.clip((len(cv) - np.arange(len(cv))) / 10, 0, 1)
    # tira o sobe e desce lento do volume (o que a gravação tem de "respiração" longa), sem mexer no ataque
    el = env(y, .30); ref = np.median(el[s0:s1]); g = np.clip(ref / el, .5, 2.0); g[:s0] = g[s0]; g[s1:] = g[s1]; y = y * g
    # ataque: gravação de orquestra incha devagar; aproxima do ataque de naipe de baile (cheio em uns 35 ms)
    e2 = env(y, .012); ref2 = np.median(e2[s0:s1]); n = s0 - ini; t = np.arange(n) / SR; alvo = ref2 * (1 - np.exp(-t / .012)) * (1 + .18 * np.exp(-t / .07))
    gg = np.ones(len(y)); gg[ini:s0] = np.clip(alvo / e2[ini:s0], .6, 5.0); r = int(.05 * SR); gg[s0 - r:s0] = gg[s0 - r:s0] * np.linspace(1, 0, r) + np.linspace(0, 1, r)
    k = int(.004 * SR); gg = np.convolve(gg, np.hanning(k) / np.hanning(k).sum(), 'same'); y = y * gg
    y = y / np.sqrt(np.mean(peso(y)[s0:s1] ** 2)) * .1
    corte = max(0, ini - int(.004 * SR)); y = y[corte:b + int(.05 * SR)].copy(); y[:int(.003 * SR)] *= np.linspace(0, 1, int(.003 * SR))
    curva = ((pts + w2 // 2 - corte) / SR, cv); s0, s1 = s0 - corte, s1 - corte; e3 = env(y, .012); ref3 = np.median(e3[s0:s1]); meio = int(np.argmax(e3 > .5 * ref3))
    Y = np.fft.rfft(y[s0:s0 + SR] * np.hanning(SR)); q = np.fft.rfftfreq(SR, 1 / SR); cent = float((np.abs(Y) * q).sum() / np.abs(Y).sum())
    return dict(inst=inst, cam=cam, p=p, cents=cents, osc=osc, y=y.astype(np.float32), s0=int(s0), s1=int(s1), meio=meio, curva=curva, brilho=cent, arq=os.path.basename(arq))


def achar(tiny, tenor):
    for f in glob.glob(os.path.join(tiny, '**', '*.wav'), recursive=True):
        m = re.match(r'(TpC|Tbn|ASax)-ord-([A-G]#?)(\d)-(pp|mf|ff)', os.path.basename(f))
        if m and m[4] != 'pp': yield f, {'TpC': 'Trompete', 'Tbn': 'Trombone', 'ASax': 'Sax Alto'}[m[1]], m[4], ORD[m[2]] + 12 * (int(m[3]) + 1)
    for f in glob.glob(os.path.join(tenor, '*neumann*.wav')): yield f, 'Sax Tenor', 'ff', int(os.path.basename(f)[:3])


if __name__ == '__main__':
    with ProcessPoolExecutor() as ex: B = list(ex.map(preparar, sorted(achar(sys.argv[1], sys.argv[2])), chunksize=4))
    pickle.dump(B, open(sys.argv[3], 'wb'))
    for n in ('Trompete', 'Sax Alto', 'Sax Tenor', 'Trombone'):
        for c in ('ff', 'mf'):
            v = [b for b in B if b['inst'] == n and b['cam'] == c]
            if v: print(n, c, len(v), 'notas', min(b['p'] for b in v), 'a', max(b['p'] for b in v), '| desafinação original máx %.0f cents, média %.0f' % (max(abs(b['cents']) for b in v), np.mean([b['cents'] for b in v])), '| oscila máx %.1f' % max(b['osc'] for b in v), '| ataque médio %.0f ms máx %.0f' % (np.mean([b['meio'] for b in v]) / 44.1, max(b['meio'] for b in v) / 44.1), '| sustenta mín %.1f s' % min((b['s1'] - b['s0']) / SR for b in v), '| brilho %.0f' % np.mean([b['brilho'] for b in v]))
