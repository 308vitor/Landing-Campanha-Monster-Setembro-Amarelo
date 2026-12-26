#!/usr/bin/env python3
"""Grava as falas da guia de voz (guia.py) e fica com a tomada mais clara de cada uma.

uso: falas.py voz.onnx pasta/ "texto" ["texto" ...]
Voz: Piper pt_BR-cadu-medium (CC0), huggingface.co/rhasspy/piper-voices. Precisa de piper-tts e faster-whisper.
Cada fala é gravada TOMADAS vezes; um reconhecedor de fala escreve o que entendeu e vale a tomada mais parecida com o texto.
"""
import difflib, os, re, sys, unicodedata, wave
from math import gcd
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
TOMADAS = 5
NUM = {'1': 'um', '2': 'dois', '3': 'três', '4': 'quatro', '8': 'oito', '16': 'dezesseis', '32': 'trinta e dois'}


def chave(t):
    t = re.sub(r'\d+', lambda m: ' ' + NUM.get(m[0], m[0]) + ' ', t.lower()); t = unicodedata.normalize('NFD', t)
    return ' '.join(re.sub(r'[^a-z ]', ' ', ''.join(c for c in t if not unicodedata.combining(c))).split())


def arquivo(t): return chave(t).replace(' ', '_') + '.wav'


if __name__ == '__main__':
    from faster_whisper import WhisperModel
    from piper_tts import PiperVoice, SynthesisConfig
    modelo, pasta, textos = sys.argv[1], sys.argv[2], sys.argv[3:]; os.makedirs(pasta, exist_ok=True)
    V = PiperVoice.load(modelo); W = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=2, download_root=os.environ.get('VS_WHISPER'))
    for t in textos:
        best = None
        for k in range(TOMADAS):
            f = os.path.join(pasta, f'_{os.getpid()}.wav')
            with wave.open(f, 'wb') as w: V.synthesize_wav(t, w, syn_config=SynthesisConfig(length_scale=1.0 + .04 * (k % 3), noise_scale=.35 + .05 * k, noise_w_scale=.3))
            r, x = wavfile.read(f); d = gcd(r, 16000); y = np.pad(resample_poly(x.astype(np.float32) / 32768, 16000 // d, r // d).astype(np.float32), 4000)
            s = list(W.transcribe(y, language='pt', beam_size=1, condition_on_previous_text=False)[0]); ouviu = ' '.join(z.text for z in s)
            nota = difflib.SequenceMatcher(None, chave(t), chave(ouviu)).ratio() + .2 * (sum(z.avg_logprob for z in s) / max(1, len(s)))
            if best is None or nota > best[0]: best = (nota, ouviu.strip(), r, x)
        os.remove(f); wavfile.write(os.path.join(pasta, arquivo(t)), best[2], best[3]); print(f'{t} -> {best[1]} ({best[0]:.2f}; {len(best[3]) / best[2]:.2f} s)', flush=True)
