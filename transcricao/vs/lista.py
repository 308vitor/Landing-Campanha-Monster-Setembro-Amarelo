"""Lista de repertório em PDF: BPM, duração e entrada dos metais de cada música, com os mesmos tempos do VS.
uso: lista.py dados.json saida.html   (dados.json: um item por música, ver juntar())"""
import json, sys, html, unicodedata

# compasso em que começa cada música dos medleys (nomes como no subtítulo da partitura)
PARTES = {
 'Abertura': [('19', 'Uptown Funk'), ('61', 'Treasure'), ('110', 'Locked Out of Heaven')],
 'Alô Paixão E Beleza Rara': [('2', 'Alô Paixão'), ('32', 'Beleza Rara')],
 'Amor Eterno E Agamamou': [('2', 'Amor Eterno'), ('45', 'Agamamou')],
 'Anos 70': [('0', 'I Will Survive'), ('33', 'Dancing Queen'), ('81', 'Got to Be Real'), ('118', 'Celebration'), ('167', 'September'), ('205', 'Dancing Days'), ('259', 'Descobridor dos Sete Mares'), ('304', 'Não Quero Dinheiro')],
 'Axé 1': [('1', 'Eva'), ('67', 'Amor Perfeito'), ('102', 'Baianidade Nagô'), ('140', 'Prefixo de Verão'), ('163', 'Araketu é Bom Demais')],
 'Axé 4': [('1', 'We Are Carnaval'), ('67', 'Celebrar'), ('127', 'Leva Eu')],
 'Axé 6': [('1', 'Ê Saudade'), ('52', 'Parará')],
 'Léo Santana': [('2', 'Posturado e Calmo'), ('49', 'Parado no Bailão'), ('89', 'Zona de Perigo')],
 'Lilas E Sina': [('1', 'Lilás'), ('45', 'Sina')],
 "Man! I Feel Like A Woman - Don't Start Now": [('1', 'Man! I Feel Like a Woman'), ('91', "Don't Start Now")],
 'Medley Bom Bocado': [('1', 'Bom Bocado'), ('36', 'Pimpolho'), ('54', 'Fricote'), ('97', 'Mal Acostumado')],
 'Medley Ivete': [('1', 'Acelera Aê'), ('61', 'Festa'), ('103', 'Sorte Grande')],
 'Medley É O Tchan': [('1', 'Pau Que Nasce Torto'), ('61', 'Dança da Cordinha'), ('146', 'Dança do Bumbum'), ('202', 'Brincadeira da Tomada'), ('233', 'Dança da Mãozinha'), ('271', 'Olha a Onda')],
 'Medley Tik Tok': [('4', 'Toca o Trompete'), ('9', 'Malvada'), ('54', 'Novinha Ham'), ('78', 'Senta Danada'), ('130', 'Toma Toma Vapo Vapo')],
 'Pop Rock Abertura': [('2', 'Pescador de Ilusões'), ('59', 'Tempo Perdido'), ('227', 'Meu Erro'), ('287', 'Toda Forma de Amor')],
 'Pop Rock Animado': [('2', 'Do Seu Lado'), ('86', 'Vou Deixar'), ('158', 'Anna Júlia'), ('283', 'Mulher de Fases')],
 'Pot-Pourri Belo': [('1', 'Pra Ver o Sol Brilhar'), ('75', 'Reinventar')],
 'Samba Raiz': [('1', 'Não Deixe o Samba Morrer'), ('91', 'Retalhos de Cetim'), ('163', 'Temporal'), ('211', 'Velocidade da Luz')],
 'Samba Rock': [('1', 'Gostava Tanto de Você'), ('51', 'Você'), ('79', 'Burguesinha'), ('163', 'Mas Que Nada')],
 'Sambetes': [('2', 'Flor de Lis'), ('92', 'Fato Consumado'), ('156', 'Ive Brussel')],
 'Vaneiras 2': [('1', 'Maus Bocados'), ('26', 'Não Tô Valendo Nada'), ('51', 'Parece Castigo'), ('76', 'Zuar e Beber')],
 'Voando Pro Pará E Daqui Pra Sempre': [('2', 'Voando Pro Pará'), ('81', 'Daqui Pra Sempre')],
}
TITULO = {'Alô Paixão E Beleza Rara': 'Alô Paixão e Beleza Rara', 'Amor Eterno E Agamamou': 'Amor Eterno e Agamamou', 'Lilas E Sina': 'Lilás / Sina', 'Cria Da Ivete': 'Cria da Ivete', 'Voando Pro Pará E Daqui Pra Sempre': 'Voando Pro Pará e Daqui Pra Sempre',
          "Man! I Feel Like A Woman - Don't Start Now": "Man! I Feel Like a Woman / Don't Start Now", 'Descer Pra Bc': 'Descer Pra BC', 'Ta Escrito': 'Tá Escrito', 'Bola De Sabão': 'Bola de Sabão', 'Cheia De Manias': 'Cheia de Manias', 'Energia De Gostosa': 'Energia de Gostosa',
          'Estrada Da Vida': 'Estrada da Vida', 'Fly Me To The Moon': 'Fly Me to the Moon', 'Trem Das Onze': 'Trem das Onze'}
curto = lambda n: n.split(' (')[0]
ms = lambda s: '%d:%02d' % divmod(int(s + 1e-6), 60)


def juntar(nome, midi, inf, relogio, na_folha, folga=.5):
    """dados de uma música a partir da grade convertida (grade2midi)"""
    import bisect, io, mido
    seg = relogio(midi); m = mido.MidiFile(file=io.BytesIO(midi)); t = 0; T = []
    for e in m.tracks[0]:
        t += e.time
        if e.type == 'set_tempo': T.append((t, 6e7 / e.tempo))
    tk = lambda x: int(round(x * 480)); ini, t = [], inf.pre
    for i in inf.seq: ini.append(t); t += inf.est[i].tam
    def bpm(k):                                  # no 2/2 o click bate a mínima
        b = T[bisect.bisect_right([a for a, _ in T], tk(ini[k])) - 1][1]; return b / 2 if inf.est[inf.seq[k]].ts == (2, 2) else b
    P = PARTES.get(nome) or PARTES.get(curto(nome)) or []; pt = []
    for c, n in P:
        k = next(k for k, i in enumerate(inf.seq) if str(inf.est[i].num) == c); pt.append([n, seg(tk(ini[k])) + folga if k else 0., bpm(k), k])
    a = [x for v in inf.sons.values() for x in v]; rampa = any(x for e in inf.est for x in e.txt if x[:4].lower() in ('rall', 'desa', 'acel', 'acce'))
    B = [bpm(k) for k in range(len(ini))]; muda = []
    for x in B:
        if not muda or abs(muda[-1] - x) > .01: muda.append(x)
    return dict(nome=nome, partes=pt, bpms=muda, compassos=B, rampa=rampa, folha=na_folha, entra=seg(min(x[0] for x in a)) + folga, para=seg(max(x[1] for x in a)) + folga, fim=seg(tk(t)) + folga)


def pagina(L):
    e = html.escape; L = sorted(L, key=lambda x: unicodedata.normalize('NFD', TITULO.get(x['nome'], curto(x['nome']))).encode('ascii', 'ignore').lower()); r = lambda b: '%d' % round(b); tr = []
    for x in L:
        t = TITULO.get(x['nome'], curto(x['nome'])); T = tempos(x); lo, hi = min(map(min, T)), max(map(max, T)); varia = hi - lo > .5
        P = x['partes']; q = []
        for j, (p, u) in enumerate(zip(P, T)):
            q.append('<span class="p"><i>%s</i> %s%s</span>' % (ms(0 if not j and p[1] < 10 else p[1]), e(p[0]), ' <em>%s</em>' % '→'.join(map(r, u)) if varia else ''))
        sub = '<div class="s">' + ' '.join(q) + '</div>' if q else ''
        if x['fim'] - x['para'] > 30: sub += '<div class="n">Metais tocam só até %s</div>' % ms(x['para'])
        tr.append('<tbody><tr><td class="o"><b></b></td><td class="m t">%s</td><td class="b">%s%s</td><td>%s</td><td%s>%s</td></tr>%s</tbody>' % (e(t), r(lo) + ('–' + r(hi) if varia else ''), '' if x['folha'] else '<sup>*</sup>', ms(x['fim']), ' class="g"' if x['entra'] >= 60 else '', ms(x['entra']), '<tr><td></td><td class="m" colspan="4">%s</td></tr>' % sub if sub else ''))
    tot = sum(x['fim'] for x in L); H = '%dh%02d' % divmod(round(tot / 60), 60)
    return L, H, ''.join(tr)


def tempos(x):
    """andamentos de cada parte, na ordem em que aparecem; ralentandos, fermatas e trechos de menos de 4 compassos não contam"""
    ks = [p[3] for p in x['partes']] or [0]; ks[0] = 0; ks.append(len(x['compassos'])); out = []
    for a, b in zip(ks, ks[1:]):
        v = x['compassos'][a:b]; u = [y for y in dict.fromkeys(round(y, 3) for y in v) if abs(y - round(y)) < .02 and sum(abs(z - y) < .01 for z in v) >= 4]; out.append(u or [max(set(v), key=v.count)])
    return out


CSS = """@page{size:A4;margin:11mm 14mm 11mm}*{box-sizing:border-box}body{margin:0;font:10.2pt/1.25 Inter,sans-serif;color:#111;font-feature-settings:'tnum'}
header{display:flex;align-items:flex-end;justify-content:space-between;margin-bottom:2.4mm}h1{font:27pt/1 Titulo,Inter;margin:0}header p{margin:0;font-size:10.5pt}
.leg{font-size:8.8pt;color:#333;margin:0 0 2mm}table{width:100%;border-collapse:collapse}thead{display:table-header-group}th{font-size:8.6pt;font-weight:600;text-align:right;padding:0 0 1.2mm;border-bottom:1.2pt solid #111;vertical-align:bottom}th.m,th.o{text-align:left}
tbody{break-inside:avoid;border-bottom:.4pt solid #bbb}td{padding:1.15mm 0;text-align:right;vertical-align:top;white-space:nowrap}td.m{text-align:left;white-space:normal}tr+tr td{padding-top:0;line-height:1.2}tbody tr:not(:last-child) td{padding-bottom:.4mm}th.o{width:14mm}td.o{text-align:left}td.o b{display:block;width:8mm;height:4.6mm;border:.6pt solid #888;border-radius:1mm}
td.t{font-weight:600;font-size:10.8pt}.s{font-size:8.9pt;color:#222}.p{white-space:nowrap;margin-right:3mm;display:inline-block}.p i{font-style:normal;color:#666}.p em{font-style:normal;font-weight:600}.n{font-size:8.9pt;font-weight:600}
.g{font-weight:700}sup{font-size:7.5pt;line-height:0;margin-right:-1.1mm}th:nth-child(3){width:26mm}th:nth-child(4){width:18mm}th:nth-child(5){width:21mm}"""


def html_(L, titulo_ttf):
    L, H, tr = pagina(L)
    return ('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Lista de Repertório</title><style>@font-face{font-family:Titulo;src:url("file://%s")}%s</style>' % (titulo_ttf, CSS)
        + '<header><h1>Lista de Repertório</h1><p>Banda Living</p></header><p class="leg">%d músicas, %s no total, com os tempos do VS. Nos medleys, o número antes do nome é o minuto em que a música começa; o de depois, em negrito, é o BPM, quando ele muda. Entrada em negrito: metais esperam mais de 1 minuto. * BPM da gravação original, não escrito na partitura.</p>' % (len(L), H)
        + '<table><thead><tr><th class="o">Ordem</th><th class="m">Música</th><th>BPM</th><th>Duração</th><th>Entrada<br>dos metais</th></tr></thead>%s</table></html>' % tr)


if __name__ == '__main__':
    open(sys.argv[2], 'w', encoding='utf-8').write(html_(json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[3]))
