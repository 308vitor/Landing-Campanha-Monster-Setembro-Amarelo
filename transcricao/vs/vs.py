#!/usr/bin/env python3
"""Grade -> VS em MP3: "click no lado esquerdo, metais no direito" e "só os metais" (estéreo).

uso: vs.py grade.musicxml pasta/ [--bpm ...]      (precisa de fluidsynth, ffmpeg e do banco MuseScore General, de licença livre)
"""
import json, os, re, subprocess, sys, tempfile, unicodedata, wave
from concurrent.futures import ThreadPoolExecutor
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import grade2midi as g
SF = os.environ.get('VS_SOUNDFONT', '/usr/share/sounds/sf3/MuseScore_General_Full.sf3')
# ganho (dB) e adiantamento (s) de cada som: equilibra o naipe e compensa o ataque lento das amostras
FOLGA = .5            # silêncio antes do primeiro click, para o tocador não engolir
AJ = {'Trompete': (2.0, 0.0), 'Sax Tenor': (1.0, .006), 'Sax Alto': (0.0, .005), 'Trombone': (-2.5, .026), 'Click': (0, 0)}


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


def gerar(grade, pasta, bpm=None, nm=None, so_vs=False):
    nm = nm or nome(grade); rot, an = dados(nm); midi, inf = g.converter(grade, bpm or an, contagem=True, rot=rot); os.makedirs(pasta, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        L = [n for n in ('Sax Alto', 'Sax Tenor', 'Trompete', 'Trombone') if n in inf.nomes] + ['Click']
        def som(n):
            m, w = os.path.join(t, n + '.mid'), os.path.join(t, n + '.wav'); open(m, 'wb').write(separar(midi, n))
            subprocess.run(['fluidsynth', '-ni', '-q', '-g', '0.5', '-r', '44100', '-o', 'synth.chorus.active=0', '-o', 'synth.dynamic-sample-loading=1', '-F', w, SF, m], check=True, capture_output=True); return w
        with ThreadPoolExecutor(4) as ex: W = list(ex.map(som, L))
        ent = sum((['-i', w] for w in W), []); k = len(L) - 1
        f = ''.join(f'[{i}]atrim=start={AJ[n][1]},asetpts=PTS-STARTPTS,volume={AJ[n][0]}dB,adelay={int(FOLGA*1000)}:all=1,apad[a{i}];' for i, n in enumerate(L))
        f += ''.join(f'[a{i}]' for i in range(k)) + f'amix=inputs={k}:normalize=0:duration=longest,acompressor=threshold=0.18:ratio=2:attack=12:release=160[m]'
        mix = os.path.join(t, 'mix.wav')
        T = f'{max(wave.open(w).getnframes() / 44100 for w in W) + FOLGA:.3f}'   # o mais longo manda: a música pode acabar em pausa dos metais
        subprocess.run(['ffmpeg', '-v', 'error', '-y', *ent, '-filter_complex', f.replace(f'[a{k}];', f'[c];') , '-map', '[m]', '-t', T, '-c:a', 'pcm_f32le', mix, '-map', '[c]', '-t', T, '-c:a', 'pcm_f32le', os.path.join(t, 'click.wav')], check=True)
        def pico(x): 
            r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', x, '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
            return float(re.search(r'max_volume: (-?[\d.]+)', r).group(1))
        ga, gc = -1.5 - pico(mix), -4 - pico(os.path.join(t, 'click.wav')); tag = ['-metadata', 'title=' + nm, '-metadata', 'artist=Banda Living']
        s1, s2 = os.path.join(pasta, nm + ' - VS.mp3'), os.path.join(pasta, nm + ' - Metais.mp3')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mix, '-i', os.path.join(t, 'click.wav'), '-filter_complex',
                        f'[0]volume={ga}dB,pan=mono|c0=.5*c0+.5*c1,volume=2dB,alimiter=limit=.89:level=0[r];[1]volume={gc}dB,pan=mono|c0=.5*c0+.5*c1[l];[l][r]join=inputs=2:channel_layout=stereo:map=0.0-FL|1.0-FR[o]',
                        '-map', '[o]', '-b:a', '160k', *tag, s1], check=True)
        if not so_vs: subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mix, '-af', f'volume={ga}dB', '-b:a', '160k', *tag, s2], check=True)
    return s1, s2, inf


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; b = None
    if '--bpm' in sys.argv: v = sys.argv[sys.argv.index('--bpm') + 1]; a.remove(v); b = dict((x.split('=')[0], float(x.split('=')[1])) for x in v.split(','))
    s1, s2, inf = gerar(a[0], a[1], b); print(s1); print(s2); print('andamento', inf.andamentos[:12], 'contagem extra:', float(inf.pre), 'tempos')
