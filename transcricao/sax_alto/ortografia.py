"""Erros de escrita das folhas de origem, corrigidos no PDF, no MusicXML e no nome do arquivo.
O texto continua no mesmo lugar: só as letras trocadas são recompostas."""
CORRIGE=[('Locked out Heaven','Locked Out of Heaven'),('Toda Forma de Amar','Toda Forma de Amor'),('Anna Julia','Anna Júlia'),
 ('Ta Escrito','Tá Escrito'),('Sera talvez','Será talvez'),('Maus Bucados','Maus Bocados'),('maus bucados','maus bocados'),
 ('Não To Valendo','Não Tô Valendo'),('nao to valendo','não tô valendo'),('Não Deixa o Samba','Não Deixe o Samba'),
 ('Não deixa o samba','Não deixe o samba'),('Mais Que Nada','Mas Que Nada'),('mais que nada','mas que nada'),
 ('Carnaval- Celebrar','Carnaval - Celebrar'),('Você- Você','Você - Você'),('Fly me To','Fly Me To'),
 ('Olha a Onde','Olha a Onda'),('Vou deixar','Vou Deixar'),('Descer Pra Bc','Descer Pra BC'),('Lilas','Lilás'),
 ('Pout-Pourri','Pot-Pourri'),('Daqui pra Frente','Daqui pra Sempre')]
def certo(t):
    for a,b in CORRIGE: t=t.replace(a,b)
    return t
def no_xml(root):
    for e in root.iter():
        if e.tag in('words','rehearsal','credit-words','work-title','movement-title','text') and e.text: e.text=certo(e.text)
