#!/usr/bin/env python3
"""grafia.py entrada.grade.txt [saida.grade.txt]

Regra de escrita: dó natural no lugar de si♯ e fá natural no lugar de mi♯, quando o si♯/mi♯ não está na clave.
Só muda o nome da nota, nunca o som. Como no texto da grade o acidente vale até o fim do compasso, trocar só a nota
não basta: o acidente que ela deixava some e o da nota nova passa a valer. Aqui cada nota é lida com o som que tinha
e reescrita com o acidente que precisa agora (mais o de lembrete, no compasso seguinte, se houve um ali antes)."""
import re
import sys
import collections

SOM = {'#': 1, 'b': -1, 'n': 0, '##': 2, 'bb': -2}
SINAL = {v: k for k, v in SOM.items()}
ORD_SUS = 'FCGDAEB'
TOKEN = re.compile(r'@"[^"]*"|_"[^"]*"|"[^"]*"|\[[^\]]*\]|\{\d+(?::\d+)?|\}|<[^>]+>[^\s{}]*|[^\s{}]+')
NOTA = re.compile(r'^(g:)?(<[^>]+>|[a-g](?:##|bb|#|b|n)?\d|r|R)((?:/\d+)?\.*.*)$')
ALT = re.compile(r'^([a-g])(##|bb|#|b|n)?(\d)(~)?$')


def da_clave(k, s):
    s = s.upper()
    return (s in ORD_SUS[:k]) if k > 0 else -(s in ORD_SUS[::-1][:-k]) if k < 0 else 0


def novo_nome(s, o, a, k):
    if s == 'b' and a == 1 and not da_clave(k, 'b'):
        return 'c', o + 1, 0
    if s == 'e' and a == 1 and not da_clave(k, 'e'):
        return 'f', o, 0
    return s, o, a


class Estado:
    """o que o músico lê: acidentes do compasso, notas ligadas do compasso anterior e o que ficou alterado nele"""
    def __init__(s): s.ac, s.lig, s.ant = {}, {}, {}
    def le(s, st, o, voz, k): return s.ac.get((st, o), s.lig.get(voz, {}).get((st, o), int(da_clave(k, st))))


def parte(cab, corpo, conta):
    k = int((re.search(r'key=(-?\d+)', cab) or [0, 0])[1])
    if 'clef=P' in cab:
        return corpo
    nome = cab.split('|')[0].replace('@part', '').strip()
    V, N, fora = Estado(), Estado(), []
    for c in corpo.split('|'):
        ini = {'': None}; voz = pauta = 1
        antV, antN = V.ant, N.ant
        V.ant, N.ant = {}, {}; V.ac, N.ac = {}, {}; vistos = set()

        def fecha():
            for E in (V, N):
                E.ant.update({(pauta, *q): a for q, a in E.ac.items() if a != int(da_clave(k, q[0]))})
        out, p = [], 0
        for m in TOKEN.finditer(c):
            out.append(c[p:m.start()]); p = m.end(); t = m[0]
            if t == '&&':
                fecha(); pauta, voz = 2, 5; V.ac, N.ac = {}, {}; vistos = set()
            elif t == '&':
                voz += 1
            elif re.fullmatch(r'K-?\d+', t):
                k = int(t[1:])
            n = None if t[0] in '"@_[!{}' else NOTA.match(t)
            if n and n[2] in 'rR':
                V.lig[voz] = N.lig[voz] = {}
            elif n:
                novas, lv, ln = [], {}, {}
                for q in (n[2][1:-1].split() if n[2][0] == '<' else [n[2]]):
                    s, ac, o, li = ALT.match(q).groups(); o = int(o)
                    antes = V.le(s, o, voz, k); a = SOM[ac] if ac else antes
                    lembrete = ac and a == antes                                       # acidente escrito sem precisar
                    if lembrete and antV.get((pauta, s, o)) is not None and (pauta, s, o) not in antN and (s, o) not in V.ac:
                        lembrete = False                                               # lembrava um acidente que não existe mais
                    if ac:
                        V.ac[s, o] = a
                    s2, o2, a2 = novo_nome(s, o, a, k); agora = N.le(s2, o2, voz, k)
                    ligada = (s2, o2) in N.lig.get(voz, {})
                    novo_lembrete = (pauta, s2, o2) in antN and (pauta, s2, o2) not in antV and (s2, o2) not in vistos and not ligada and a2 != antN[pauta, s2, o2]
                    poe = a2 != agora or (lembrete and (s2, o2) == (s, o)) or novo_lembrete
                    if poe:
                        N.ac[s2, o2] = a2
                    vistos.add((s2, o2))
                    if (s2, o2) != (s, o):
                        conta[nome, s + '#'] += 1
                    novas.append(((o2, 'cdefgab'.index(s2)), s2 + (SINAL[a2] if poe else '') + str(o2) + (li or '')))
                    if li or '~' in n[3].split('=')[0]:
                        lv[s, o] = a; ln[s2, o2] = a2
                if len({q[0] for q in novas}) < len(novas):
                    print('ATENÇÃO: duas notas na mesma linha', nome, t, file=sys.stderr)
                if not n[1]:
                    V.lig[voz], N.lig[voz] = lv, ln
                txt = ' '.join(q[1] for q in (sorted(novas) if n[2][0] == '<' else novas))
                t = (n[1] or '') + ('<' + txt + '>' if n[2][0] == '<' else txt) + n[3]
            out.append(t)
        out.append(c[p:]); fecha(); fora.append(''.join(out))
    return '|'.join(fora)


def troca(x):
    conta = collections.Counter(); ps = re.split(r'(?m)^(?=@part )', x)
    for i, p in enumerate(ps[1:], 1):
        cab, corpo = p.split('\n', 1); ps[i] = cab + '\n' + parte(cab, corpo, conta)
    return ''.join(ps), conta


if __name__ == '__main__':
    y, conta = troca(open(sys.argv[1], encoding='utf8').read())
    print(sys.argv[1].split('/')[-1], {'%s %s' % q: v for q, v in conta.items()})
    if len(sys.argv) > 2:
        open(sys.argv[2], 'w', encoding='utf8').write(y)
