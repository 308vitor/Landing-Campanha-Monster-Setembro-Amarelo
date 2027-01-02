#!/usr/bin/env python3
"""Grade -> VS em MP3: click no lado esquerdo, metais no direito.

uso: vs.py grade.musicxml pasta/ [--bpm ...] [--guia pasta_das_falas/]
Metais: gravações reais nota por nota (banco.py + naipe.py), no arquivo indicado por VS_BANCO. Click: fluidsynth com o MuseScore General.
"""
import json, os, re, subprocess, sys, tempfile, unicodedata
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import numpy as np
from scipy.io import wavfile
import grade2midi as g, naipe
SF = os.environ.get('VS_SOUNDFONT', '/usr/share/sounds/sf3/MuseScore_General_Full.sf3')
BANCO = os.environ.get('VS_BANCO', os.path.join(AQUI, 'banco.pkl')); LIMITE = int(os.environ.get('VS_LIMITE', 7_190_000))   # maior arquivo que o envio ao Drive aceita
FOLGA = .5            # silêncio antes do primeiro click, para o tocador não engolir


def nome(f): return unicodedata.normalize('NFC', re.sub(r'\s*- Grade\s*$', '', os.path.splitext(os.path.basename(f))[0]).strip())   # o Drive guarda acento decomposto


def dados(nm):
    R = json.load(open(os.path.join(AQUI, 'roteiro.json'), encoding='utf-8')); A = json.load(open(os.path.join(AQUI, 'andamento.json'), encoding='utf-8'))
    return R.get(nm), A.get(nm)


def separar(midi, manter):
    import struct
    i, tr = 14, []
    while i < len(midi):
        n = struct.unpack('>I', midi[i + 4:i + 8])[0]; tr.append(midi[i:i + 8 + n]); i += 8 + n
    s = [tr[0]] + [t for t in tr[1:] if manter.encode() in t[8:40]]
    return midi[:10] + struct.pack('>H', len(s)) + midi[12:14] + b''.join(s)


def codificar(wav, mp3, tag, limite=None):
    """a melhor qualidade de MP3 que cabe no limite: 320 ou 256 kbps, senão VBR da melhor (V0) para baixo. Sonda no modo rápido, grava no caprichado."""
    def faz(q, nivel): subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-c:a', 'libmp3lame', '-compression_level', str(nivel), *q, *tag, mp3], check=True); return os.path.getsize(mp3)
    for nome_q, q in [('320 kbps', ['-b:a', '320k']), ('256 kbps', ['-b:a', '256k'])] + [(f'V{k}', ['-q:a', str(k)]) for k in (0, .5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.4, 4.8, 5.2, 5.6, 6, 6.3, 6.6, 7, 8, 9)]:
        if limite and faz(q, 9) > limite * 1.02: continue
        if faz(q, 0) <= (limite or 1e12): return nome_q
    raise RuntimeError('não coube: ' + mp3)


def gerar(grade, pasta, bpm=None, nm=None, limite=LIMITE, inteiro=None, guia=None):
    """guia: pasta das falas (falas.py) para pôr a guia de voz junto do click.
    inteiro: pasta para guardar também a versão de 320 kbps quando ela passa do limite."""
    nm = nm or nome(grade); rot, an = dados(nm); midi, inf = g.converter(grade, bpm or an, contagem=True, rot=rot); os.makedirs(pasta, exist_ok=True)
    mix, _, fim = naipe.naipe(midi, inf, BANCO)
    with tempfile.TemporaryDirectory() as t:
        m, w = os.path.join(t, 'c.mid'), os.path.join(t, 'c.wav'); open(m, 'wb').write(separar(midi, 'Click'))
        subprocess.run(['fluidsynth', '-ni', '-q', '-g', '0.5', '-r', '44100', '-R', '0', '-C', '0', '-o', 'synth.dynamic-sample-loading=1', '-F', w, SF, m], check=True, capture_output=True)
        c = wavfile.read(w)[1].astype(np.float32).mean(1) / 32768; folga = 2.6 if guia else FOLGA; n = int((fim + 2.2) * 44100); o = int(folga * 44100); z = np.zeros((n + o, 2), np.float32)
        for k, x in ((0, c / np.abs(c).max() * .63), (1, mix / np.sqrt(np.mean(mix[np.abs(mix) > .01] ** 2)) * .16)): x = x[:n]; z[o:o + len(x), k] = x
        if guia: import guia as gv; v, gc, inf.guia = gv.montar(midi, inf, guia, len(z), folga); z[:, 0] = np.clip(z[:, 0] * gc + v, -.93, .93)
        z[-22050:, 1] *= np.linspace(1, 0, 22050); s = os.path.join(t, 's.wav'); f = os.path.join(t, 'f.wav'); wavfile.write(s, 44100, z)
        # metais: um pouco de ar e de presença, compressão leve de naipe e teto em -1 dB
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', s, '-filter_complex', '[0]channelsplit=channel_layout=stereo[l][r];[r]equalizer=f=320:t=q:w=1:g=-1.5,equalizer=f=3200:t=q:w=.8:g=1.5,'
                        'acompressor=threshold=0.20:ratio=2.2:attack=14:release=140:knee=4:makeup=1.5,alimiter=limit=.88:attack=4:release=60:level=0:latency=1[q];[l][q]join=inputs=2:channel_layout=stereo:map=0.0-FL|1.0-FR[o]', '-map', '[o]', '-c:a', 'pcm_f32le', f], check=True)
        tag = ['-metadata', 'title=' + nm, '-metadata', 'artist=Banda Living', '-metadata', 'comment=Sons: TinySOL e Good-sounds (CC BY 4.0)' + ('. Voz: Piper cadu (CC0)' if guia else '')]
        s1 = os.path.join(pasta, nm + (' - VS com guia.mp3' if guia else ' - VS.mp3')); q = codificar(f, s1, tag, limite)
        if inteiro and q != '320 kbps': os.makedirs(inteiro, exist_ok=True); codificar(f, os.path.join(inteiro, nm + ' - VS (320 kbps).mp3'), tag)
    return s1, q, inf


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; b = None
    if '--bpm' in sys.argv: v = sys.argv[sys.argv.index('--bpm') + 1]; a.remove(v); b = dict((x.split('=')[0], float(x.split('=')[1])) for x in v.split(','))
    gu = None
    if '--guia' in sys.argv: gu = sys.argv[sys.argv.index('--guia') + 1]; a.remove(gu)
    s1, q, inf = gerar(a[0], a[1], b, guia=gu); print(s1, q); print('andamento', inf.andamentos[:12], 'contagem extra:', float(inf.pre), 'tempos')
