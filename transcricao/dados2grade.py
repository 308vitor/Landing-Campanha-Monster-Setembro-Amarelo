"""Notas em batidas -> texto .grade.txt (que o txt2grade.py transforma em MusicXML).

Serve para transcrição medida no áudio: cada voz é uma lista de notas [t, duração, alturas, marcas] em batidas (Fraction), já com
as alturas ESCRITAS (nome, com acidente). O programa reparte em compassos, corta as figuras onde a leitura pede (o tempo 3 aparece),
monta as pausas, as tercinas, os acidentes (só onde precisa, com lembrete no compasso seguinte) e põe dinâmica, crescendo e textos no lugar.

    escreve(arq, cabecalho, compassos, partes)
      compassos: lista de (t0, tamanho, nome ou None, barra 'dbl'/'fin'/None); o primeiro pode ser a anacruse (menor que o compasso)
      partes: dict nome=, clef=, key=, transpose=(d,c), notas=[[t,d,'c#5' ou ('e5','b4'),marcas]], din=[(t,'mf')], gar=[(t0,t1,'cresc')], txt=[(t,'texto')]
Marcas: as do txt2grade ( > ' _ ^ ( ) D DD O S T L F ); o acento e o começo da ligadura vão na primeira figura, queda e fim de ligadura na última.
"""
import re
from fractions import Fraction as Fr
NOMES = {Fr(4): '1', Fr(3): '2.', Fr(2): '2', Fr(3, 2): '4.', Fr(1): '4', Fr(3, 4): '8.', Fr(1, 2): '8', Fr(3, 8): '16.', Fr(1, 4): '16', Fr(1, 8): '32'}
ORDEM = 'FCGDAEB'
PRIMEIRA = ">'_^(TSF"; ULTIMA = 'DOL)'


def cabe(o, d, tam):                                          # esta figura pode ser escrita inteira começando em o?
    f = o % 1
    if d not in NOMES: return False
    if f == 0:
        if tam == 4 and o < 2 < o + d and not (o == 0 and d >= 3): return False
        return o + d <= tam and not (d == Fr(3, 8))
    if f == Fr(1, 2):
        if d in (1, Fr(3, 2)): return tam != 4 or not o < 2 < o + d
        return f + d <= 1
    return f + d <= 1 and (f, d) in {(Fr(1, 4), Fr(1, 4)), (Fr(1, 4), Fr(1, 2)), (Fr(1, 4), Fr(3, 4)), (Fr(3, 4), Fr(1, 4)), (Fr(1, 8), Fr(1, 8)), (Fr(3, 8), Fr(1, 8)), (Fr(5, 8), Fr(1, 8)), (Fr(7, 8), Fr(1, 8)), (Fr(3, 4), Fr(1, 8)), (Fr(1, 4), Fr(1, 8))}


def corta(o, d, tam):                                         # nota: lista de durações
    if cabe(o, d, tam): return [d]
    fim = o + d; meio = [2] if tam == 4 else []
    for g in (meio, range(1, int(tam)), [Fr(k, 2) for k in range(1, 2 * int(tam))], [Fr(k, 4) for k in range(1, 4 * int(tam))]):
        P = [Fr(x) for x in g if o < x < fim]
        if P:
            if g is not meio and len(P) > 1:                  # de preferência a figura maior fica inteira
                for p in P:
                    if cabe(o, p - o, tam) and cabe(p, fim - p, tam): return [p - o, fim - p]
            p = P[0]; return corta(o, p - o, tam) + corta(p, fim - p, tam)
    raise ValueError((o, d))


def pausas(o, d, tam):
    out = []; fim = o + d
    while o < fim:
        for x in (Fr(2), Fr(1), Fr(1, 2), Fr(1, 4), Fr(1, 8)):
            if o % x == 0 and o + x <= fim and (x < 2 or o in (0, 2)): break
        out.append(x); o += x
    return out


def escreve(arq, cab, comps, partes):
    L = [f'{k}: {v}' for k, v in cab.items()]; tam0 = Fr(str(cab.get('time', '4/4')).split('/')[0])
    for p in partes:
        L += ['', f"@part {p['nome']} | clef={p['clef']} | key={p['key']}" + (f" | transpose={p['transpose'][0]},{p['transpose'][1]}" if p.get('transpose') else '')]
        kf = p['key']; arm = {s: 1 for s in ORDEM[:kf]} if kf > 0 else {s: -1 for s in ORDEM[::-1][:-kf]} if kf < 0 else {}
        N = sorted(p['notas'], key=lambda n: n[0]); antes = {}; ligada = set(); fila = []
        dirs = [(Fr(t), 1, '!' + x) for t, x in p.get('din', [])] + [(Fr(t), 0, f'"{x}"') for t, x in p.get('txt', [])]
        for a, b, x in p.get('gar', []): dirs += [(Fr(a), 2, x), (Fr(b), -1, 'hp/')]
        dirs.sort(key=lambda q: (q[0], q[1])); ultimo_t = None; linha = []; tamanho = tam0; usados = [0] * len(dirs)
        for ci, (c0, tam, nome, barra) in enumerate(comps):
            c0 = Fr(c0); tam = Fr(tam); c1 = c0 + tam; cheio = tam if ci or tam == tam0 else tam0; des = cheio - tam      # anacruse: conta do fim do compasso
            tk = []
            if ci and tam != tamanho: tk.append(f'T{tam}/4')
            if ci: tamanho = tam
            if nome: tk.append(f'@"{nome}"')
            seg = []; x = c0                                 # trechos: (início, fim, nota ou None)
            for n in N:
                a, b = max(n[0], c0), min(n[0] + n[1], c1)
                if a >= b: continue
                if a > x: seg.append((x, a, None))
                seg.append((a, b, n)); x = b
            if x < c1: seg.append((x, c1, None))
            vazio = all(s[2] is None for s in seg)
            ter = {(a - c0 + des) // 1 for s in seg for a in s[:2] if (a - c0 + des).denominator % 3 == 0}      # tempos em tercina
            pec = []                                         # peças: (t, figura, tercina?, nota, primeira, última)
            for a, b, n in seg:
                o, e = a - c0 + des, b - c0 + des
                pts = sorted({o, e} | {Fr(k) for t in ter for k in (t, t + 1) if o < k < e})
                for i, j in zip(pts, pts[1:]):
                    q = i // 1
                    if q in ter: fig = [(j - i, True)] if not (n is None and j - i == 1) else [(j - i, False)]
                    else: fig = [(z, False) for z in (corta(i, j - i, cheio) if n else pausas(i, j - i, cheio))]
                    for z, tr in fig: pec.append([i - des + c0, z, tr, n]); i += z
            estado = {}; aberto = False
            def poe(t, fimc=False):                          # directivas que valem aqui
                for k, (dt, _, x) in enumerate(dirs):
                    if not usados[k] and (dt < t or dt == t and not (fimc and x != 'hp/')): tk.append(x); usados[k] = 1
            if vazio and tam == cheio and not any(c0 < q[0] < c1 and not u for q, u in zip(dirs, usados)): poe(c0); tk.append('R')
            else:
                for t, z, tr, n in pec:
                    if aberto and (not tr or t % 1 == 0): tk.append('}'); aberto = False
                    poe(t)
                    if tr and not aberto: tk.append('{3'); aberto = True
                    f = NOMES[z * Fr(3, 2)] if tr else NOMES[z]
                    if n is None: tk.append('r/' + f); continue
                    prim = t == n[0]; ult = t + z == n[0] + n[1]; hs = n[2] if isinstance(n[2], (tuple, list)) else (n[2],); nn = []
                    for h in hs:
                        m = re.match(r'([a-g])(##|bb|#|b)?(\d)$', h); s, ac, oc = m[1].upper(), {'##': 2, 'bb': -2, '#': 1, 'b': -1, None: 0}[m[2]], m[3]
                        vale = estado.get((s, oc), arm.get(s, 0)); lemb = (s, oc) in antes and antes[s, oc] != ac and (s, oc) not in estado
                        if not prim: nn.append(m[1] + oc if (s, oc) in ligada or vale == ac else h); continue
                        mostra = vale != ac or lemb; estado[s, oc] = ac if mostra or (s, oc) in estado else vale
                        nn.append(m[1] + ({2: '##', -2: 'bb', 1: '#', -1: 'b', 0: 'n'}[ac] if mostra else '') + oc)
                    mk = n[3]; m1 = ''.join(c for c in mk if c in PRIMEIRA) if prim else ''; m2 = ''.join(c for c in mk if c in ULTIMA) if ult else '~'
                    tk.append((nn[0] if len(nn) == 1 else '<' + ' '.join(nn) + '>') + '/' + f + m1 + m2)
                    ligada = {(h[0].upper(), h[-1]) for h in hs}
                if aberto: tk.append('}')
                poe(c1, True)
            antes = {k: v for k, v in estado.items() if v != arm.get(k[0], 0)}; antes = {**antes}
            if barra: tk.append(barra)
            linha.append(' '.join(tk))
            if len(linha) == 4: L.append(' | '.join(linha) + ' |'); linha = []
        if linha: L.append(' | '.join(linha) + ' |')
        falta = [dirs[k] for k in range(len(dirs)) if not usados[k]]
        if falta: raise ValueError(f"{p['nome']}: sobrou sinal {falta}")
    open(arq, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
