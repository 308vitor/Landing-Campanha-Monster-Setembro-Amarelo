# Processo de transcrição: PDF → Grade .musicxml (Banda Living)

Aprendido a partir da pasta de referência no Drive (PDFs por instrumento + "Arquivo xml").

## O que é entregue
Um único arquivo **`<Música> - Grade.musicxml`** (MusicXML 3.0) com as 3 partes, nesta ordem:

| Parte      | Clave | Transposição no XML            | Armadura          |
|------------|-------|--------------------------------|-------------------|
| Sax tenor  | Sol   | diatonic -8, chromatic -14     | a escrita no PDF  |
| Trompete   | Sol   | diatonic -1, chromatic -2      | a escrita no PDF  |
| Trombone   | Fá    | nenhuma (som real)             | a escrita no PDF  |

## Convenções observadas nas grades prontas
- As notas ficam como **alturas escritas** (iguais ao PDF de cada instrumento); a tag `transpose` diz ao programa como soar.
- **Compasso 1 = regência**: notas em "x" contando 1-2-3-4 (letra/lyric) com o texto "regência:". Se o PDF tem dois compassos de regência (ex: 2/4 com semínimas e depois colcheias), são dois compassos.
- **Pausas de vários compassos** (o "8", "16"...) são expandidas compasso a compasso, e as 3 partes precisam ter **o mesmo número de compassos**. Os números de compasso no início de cada sistema do PDF servem de checagem.
- Textos de seção: intro, solo, refrão, ponte... Também barras duplas, ritornelos, casas 1/2, barra final.
- Dinâmicas (mf, f, mp...), crescendo/decrescendo, acento, staccato, tenuto, marcato, fermata, ligaduras, apojaturas, glissando, scoop e falloff.
- **Dó♯ em vez de ré♭ e fá♯ em vez de sol♭**, sempre: na armadura, nas notas e nas cifras.
  - Música em dó♯ maior: 7 sustenidos (`K7`), não 5 bemóis. Em fá♯ maior: 6 sustenidos, não 6 bemóis. As outras notas do tom acompanham: lá♯, ré♯, sol♯.
  - Trompete e sax tenor nesse mesmo tom ficam em mi♭ (3 bemóis), que é a escrita deles um tom acima; o ré♭ que aparecer solto vira dó♯.
  - **Dó♮ em vez de si♯ e fá♮ em vez de mi♯** quando o si♯ ou o mi♯ não está na clave. Com 6 sustenidos o mi♯ já é da clave e fica; com 7, o si♯ também.
    `python3 grafia.py entrada.grade.txt saida.grade.txt` troca tudo e refaz os acidentes do compasso. Só trocar a nota não basta: o acidente que ela deixava para as notas seguintes some junto. Provar depois que nenhuma nota mudou de som.
  - Cifra com nome simples continua simples: F7, Fm7, C7 e B7, nunca E♯7 ou B♯7. A nota segue a cifra onde ela manda: fá♮ na sétima do G7, dó♮ no baixo do C7.
  - Depois de trocar os nomes, comparar o arquivo antes e depois: altura que soa, início, duração, ligaduras, articulações e dinâmica têm que dar zero diferenças.
- **"Groove"**, nunca "Vamp", no nome das seções em que a base repete.

## Passo a passo (o que eu faço com cada PDF novo)
1. `split.py parte.pdf pasta/` corta cada sistema ampliado para ler com precisão.
2. Eu transcrevo cada parte no formato texto `.grade.txt` (veja `txt2grade.py` e `exemplos/`), com marcadores `%N` nos números de compasso do PDF.
3. `txt2grade.py musica.grade.txt "Música - Grade.musicxml"` gera o XML e confere:
   a duração de cada compasso, o número de compassos igual nas 3 partes e os marcadores `%N`.
4. `render.py` desenha o resultado e eu comparo visualmente com o PDF original.

Ferramentas de leitura: `guides.py` (linhas-guia com o nome de cada altura sobre o sistema), `zoom.py` (amplia um trecho)
e `heads.py` (detector de cabeças de nota). `refdump.py` lista as notas de uma grade pronta, para comparar.

## Lições aprendidas
- **Quando o olho e o detector discordam, ampliar o trecho.** Nas músicas estudadas, o detector acertou todas as vezes em que discordou da minha leitura.
- **Confiar nos números de compasso impressos no início de cada sistema**, não no número da pausa longa.
  Em Anos 70, a soma das pausas longas dá 1 compasso a mais que a grade.
- **Medleys**: cada música é uma marca de ensaio com o nome dela (`@"Amor Perfeito"`), quase sempre com mudança de armadura.
  Às vezes a peça começa no compasso 0 (anacruse/introdução, `start: 0`, sem regência), como em Anos 70.
- **Partes dobradas**: trompete e sax costumam ser iguais (às vezes em outra oitava), e o trombone faz a mesma linha em som real.
  Mesmo assim, toda parte é conferida sistema por sistema no PDF dela.
- **PDF escaneado/borrado** (ex.: Abertura): o detector de pautas falha. Eu meço a linha de cima de cada pauta manualmente e uso `crop2.py`.
  Ele corta cada sistema em 3 terços ampliados, com linhas-guia de altura. Notas entre linhas são conferidas com zoom.
- **Pautas pequenas** (Pop Rock Animado/Abertura, espaço entre linhas ~15 px a 300 dpi): `staves.py página.png` mede o espaço.
  Re-renderizo o PDF em dpi = 300×20/espaço, para cada espaço ficar com 20 px, e uso `crop2.py` com as linhas de cima que o `staves.py` encontra.
  Em caso de dúvida entre duas alturas, conto os pixels da cabeça direto na página.
- **Notas azuis** (versão simplificada) entram como notas normais. Notas de "canto" (dicas) e letras são omitidas; só o texto fica.
- **Andamentos**: `tempo=73.` para semínima pontuada (6/8) e `tempo=100h` para mínima (2/2).
- **Casa "1.2."** (o trecho repete duas vezes antes da casa 3): `v1,2 … re v1,2e` e depois `v3 … v3o`.
- **Erros do próprio PDF** (compasso que não soma 4 tempos) são corrigidos pelas outras partes e avisados na entrega.

## Validação (feita contra as grades prontas do Drive)
- **Ameaça** (3 partes, transcrita só a partir dos PDFs): 231/231 notas e articulações iguais à grade de referência.
- **Coração Partido** (Sax, com apojaturas, ligaduras, dinâmicas e glissando): 165/165 notas após a revisão.
  A primeira leitura deu 95,8%. Os erros foram notas na linha de cima da pauta (Fá♯ × Sol) e uma ligadura entre compassos.
  As duas causas foram corrigidas no processo.
- **Anos 70** (Sax, compassos 0–74, medley com mudanças de tom e 6/4): 86/90 notas = 95,6%.
  Os 4 erros eram pontos em que eu contrariei o detector; daí veio a regra acima.
- **Axé 1** (sem grade pronta no Drive): transcrição completa das 3 partes, com 207 compassos → `entregas/Axé 1 - Grade.musicxml`.
- **Abertura** (medley Uptown Funk / Treasure / Locked out of Heaven, PDF escaneado): Sax completo, com 160 compassos → `entregas/Abertura - Sax.musicxml`.
  Trompete e trombone aguardam os PDFs.

## Sax Alto a partir do Sax Tenor

Entrada: o PDF do Sax Tenor exportado do Notion e o .musicxml da mesma música. Saída: PDF e .musicxml de Sax Alto.
Na pasta `sax_alto/`, coloque `drv/pdf/<musica>.pdf` e `drv/xml/<musica>.musicxml` e rode `./gerar.sh`; o resultado sai em `out/`. Os erros de escrita das folhas de origem (nomes de músicas, acentos) são corrigidos pela lista de `sax_alto/ortografia.py`, no PDF, no MusicXML e no nome do arquivo.
As 41 músicas prontas estão em `alto/`.

**Formatação:** o PDF do tenor serve de molde. Páginas, linhas, compassos por linha, largura dos compassos, títulos,
caixas, textos e rodapé ficam no mesmo lugar, então as viradas de página são as mesmas do tenor. Só é redesenhado o que
muda com a altura das notas: hastes, barras, ligaduras, articulações, linhas suplementares e armadura. A armadura do alto
costuma ter um sustenido a mais, por isso os compassos ficam cerca de 1% mais estreitos.

**Notas:** mesmo som do tenor: escrito uma 4ª justa abaixo, armadura +1 sustenido (acima de 7 sustenidos vira bemol).

**Oitava:** a frase sobe uma oitava inteira quando ficaria grave demais (abaixo do Sib3 escrito) ou quase toda na
região mais grave. A troca só acontece em pausa ou depois de nota longa, e motivos iguais ficam sempre na mesma oitava.
Extensão usada: Sib3 a Fá6 escritos. Em Axé 1 e Praieiro valem as oitavas da parte de alto que já existia na grade;
em Mundo Vai, Ameaça e Medley É O Tchan, as que já foram aprovadas (`APPROVED` em `alto.py`).

**Conferência:** `qa.py` relê o PDF pronto e compara cada nota com o tenor original e com o .musicxml do alto.
`lifts.py` lista os compassos que subiram uma oitava e a extensão de cada música.

Arquivos: `score.py` (lê o desenho do PDF), `alto.py` (transposição e MusicXML), `altopdf.py` (PDF),
`glyphs.py` (símbolos), `mkfonts.py` e `measure_font.py` (fontes, ver `fonts/LEIAME.txt`).

## Trio de metais com PDF pronto (sem PDF modelo)

Entrada: uma folha só de metais ("Metais Bb") já transcrita em `.grade.txt`. Saída: a grade `.musicxml` com as três
partes e um PDF por instrumento, no formato da banda. Exemplos completos: `entregas/A Galera/` e
`entregas/Medley Ivete (Acelera Aê - Festa - Sorte Grande)/`.

1. `trio/distribuir.py tenor.grade.txt trio.grade.txt ajustes.json` escreve as três partes.
   - Notas empilhadas (oitavas, terças, sextas) ficam iguais nas três partes, como em Anos 70, Tchan e Abertura.
   - Trompete lê a mesma linha do tenor; frase de uma nota só que passa do Lá5 desce uma oitava (medido nas 41 grades).
   - Trombone dobra o som do tenor; nota acima da extensão das outras músicas desce uma oitava.
   - Acorde de três notas: trompete na melodia, tenor no meio, trombone no baixo.
   - `ajustes.json` guarda as exceções de cada música, por compasso.
2. `txt2grade.py trio.grade.txt "Música - Grade.musicxml"`.
3. `trio/partpdf.py "Música - Grade.musicxml" "Música" pasta/` desenha os PDFs. Margens, distância entre sistemas,
   espaço por duração, hastes, barras e textos usam as medidas das 41 partes prontas; a página vira em pausa.
   - Faz ritornelo, casas, segno, coda, D.S., troca de armadura, articulações, dinâmica, crescendo, queda, quiáltera e
     nome da música na caixa. Também cifras (uma altura só por sistema), apojatura de uma nota,
     sextina, andamento, mudança de fórmula de compasso, marcato, glissando, queda longa e trinado com linha ondulada.
     Crescendo e ligadura que atravessam a quebra de linha saem em duas partes; a ligadura de expressão desvia de hastes,
     barras e cabeças. Divisi de sopro vai como notas empilhadas; segunda voz e duas pautas: ver "Base".
   - Medley: `--subtitulo "MÚSICA - MÚSICA"` põe a segunda linha do título e `--arquivo "Nome"` muda o nome do arquivo.
   - Duas músicas: `--titulo2 "Segunda música"` põe os dois nomes no mesmo tamanho, um embaixo do outro, como nas folhas da banda.
   - `--S 21` diminui a pauta e `--abre .45` afasta mais as linhas quando sobra página (`--abre_fim .75`: o mesmo, na última página).
   - `--L1 7,8,9` diz quantas linhas a primeira página pode ter e `--nmax 11` o máximo nas outras: serve para a virada cair em pausa.
   - Quebra de página: em pausa, fora de ritornelo e fora do trecho entre o segno e o D.S.
4. `trio/confere.py "Música - Grade.musicxml" pasta/ "Música"` relê os PDFs e compara cada nota com a grade,
   além de armaduras, pontos, articulações, ritornelos, casas, segno, coda e ligaduras.

Medley Ivete, decisões de leitura (só o impresso; anotações à mão ficaram de fora): c. 82-84 tinham tempo sobrando ou
faltando e viraram semicolcheia de pausa no fim; c. 59 ganhou o ponto que falta no Sol natural; c. 87-89 estão com o
número riscado (lido 3); o compasso vazio do "D.S. al Coda" não conta como compasso.

**Sax Alto dessas músicas:** `trio/para_alto.py tenor.grade.txt ajustes.json "Música - Sax Alto.musicxml"` aplica as regras
das 41 partes de alto (mesmo som do tenor, oitava acima quando fica grave demais); o PDF sai com o mesmo `partpdf.py`.
Em acorde de três notas o alto dobra a melodia do trompete, para os dois saxes sozinhos soarem em duas vozes.

### Solo de sopro tirado de gravação
- Nas folhas de solo não vai mais "Banda Living": `partpdf.py ... --banda ""`.
- Anacruse: `<measure number="0" implicit="yes">`; o PDF e o `confere.py` contam o 1 a partir do primeiro compasso inteiro.
- Grade em PDF: `trio/gradepdf.py "Música - Grade.musicxml" "Título" "Música - Grade.pdf" --S 17` (trio) ou `--S 13.5 --grupos 2,5` (7 pautas:
  colchete das flautas e dos metais). Fica na escrita de cada instrumento ("Grade transposta"). Aceita mudança de tom no meio, `--rotulo Grade`, `--banda "Banda Living"` e `--titulo2`. Confere com `trio/confere.py ... --grade`,
  que relê pauta por pauta; ver também todas as páginas em imagem.
- Separar o sopro com dois separadores diferentes, ler as notas nas duas saídas e conferir cada altura com uma medição direta de frequência (pYIN). Só entra nota confirmada.
- Notas a olhar uma a uma no espectro: superagudos (os detectores perdem acima do Fá♯ agudo), notas fantasma e curvas de afinação (parecem três notas e são uma).
- O que aparece só num dos separadores pode ser vazamento do piano: comparar com a faixa do piano antes de escrever.
- O solista toca atrás do tempo: o atraso é estimado frase a frase, senão colcheia vira semicolcheia pontuada.
- Sax sozinho com reverb: o reverb fica aberto no estéreo e o sax no centro. Tirar do centro a energia do lado (L-R) limpa as notas rápidas.
- Nota duvidosa em passagem rápida: olhar só os parciais que sobem em relação aos milissegundos anteriores; o que já soava é cauda.
- Superagudo com a mão parada na posição do grave (dá para ver no vídeo) é série de harmônicos: escrever o som real e avisar.
- `8va ... 8vae` no texto põe a oitava acima (`octave-shift` no MusicXML, altura real na nota); `S` desenha o scoop.
- `[F#m7(9)]` no texto põe a cifra sobre a próxima nota, já no tom escrito da parte. `T` é o trinado; `Tn`, `T#` e `Tb` põem o acidente da nota de cima
  (precisa quando ela foge da armadura: trinado de semitom, por exemplo).
- Passar solo de trompete para sax tenor: a escrita é a mesma e soa uma oitava abaixo. O que fica abaixo do Si♭ grave sobe uma oitava, sempre a frase inteira.
- Trinado e tremolo: medir quantas notas por segundo e quais, pela troca de energia entre os harmônicos das duas notas, antes de escolher `T` ou fusas.
- Prova final: reler o XML pronto, voltar para o som real e achar cada nota na gravação, na ordem.

### Arranjo de sopros tirado de gravação
- As notas ficam em listas `[tempo, duração, altura, marcas]`, em batidas, uma lista por voz. `dados2grade.py` reparte em compassos,
  corta as figuras onde a leitura pede, põe pausas, tercinas, acidentes de lembrete, dinâmica e textos, e escreve o `.grade.txt`.
- Medir antes o andamento e o início de cada trecho: a introdução pode estar adiantada ou atrasada em relação à banda.
- Voz interna de bloco: a nota fundamental quase some na mixagem. Conferir pelos harmônicos 2 a 5 (se sobem juntos e com a mesma
  afinação, a nota está lá) antes de dizer que a voz não existe.
- Quem toca o quê dentro do bloco sai do volume, do timbre e do lado do estéreo. É dedução: avisar na entrega.
- Frase repetida na música: ler cada vez separada e só depois comparar; as diferenças que sobram são do arranjo.
- Dinâmica e articulação também são medidas: volume do trecho, força do ataque e quanto a nota soa em relação à figura escrita.
- Redução para trio: trompete na linha de cima, tenor na melodia do bloco e trombone na segunda voz. Um baixo sozinho no trombone esvazia o acorde.
- Música cantada tocada só por instrumentos: a melodia sai da voz isolada (ver Voz, abaixo) e vai para um sopro; na volta, trocar de instrumento. Com o tenor, conferir a região:
  oitava abaixo deixa o canto quente e o naipe por cima; oitava acima, com a flauta uma oitava além, serve para a última vez.
  Quem não está com a melodia toca as linhas de sopro do disco. Resposta nova só onde o disco deixa espaço, com o motivo da própria música, e dizer na entrega quais compassos são do disco e quais são novos.

- **Voz escondida uma oitava abaixo**: um instrumento com surdina dobrando a flauta passa por "segunda flauta". Conferir os múltiplos ímpares da metade da frequência: se aparecem, tem alguém uma oitava abaixo.
  Trompete ou flugelhorn com surdina tem pouca energia entre 1,4 e 4 kHz (uns 15 a 20 dB abaixo do aberto). Se os trompetes do naipe tocam outra linha ao mesmo tempo, é mais um músico e pede pauta própria.
- **Flugelhorn**: lê em si♭ como o trompete; no Notion toca com o som do trompete (a surdina escrita não muda o som).

### Revisão antes de entregar (acentos, ligaduras, durações, leitura)
- Um sinal, um sentido: ponto = curta; `^` = curta e forte; `>` = forte com a duração cheia; traço = duração cheia sem acento. Nada na continuação de uma nota ligada, nem acento ou traço no meio de um arco.
- Arco de expressão só entre notas de alturas diferentes. Duas notas iguais sob um arco leem como prolongamento: se há ataque, tirar o arco; se não há, escrever uma nota só.
- Duração: medir onde o som acaba, não só onde começa. Nota que para antes da metade do valor vira valor menor com pausa, ou ponto. Conferir também se há mesmo um ataque em cada nota repetida.
- Pausas juntas no maior valor que ainda mostra o tempo. Dinâmica só quando muda. Nota longa de acompanhamento precisa de lugar para respirar a cada 4 compassos, mais ou menos.
- Quebra de linha no começo da frase ou da seção, sem cortar arco nem ligadura; linha cheia demais é dividida. Mudar a quebra pode fazer a dinâmica encostar num arco: rodar de novo a checagem de colisão.
- As partes que tocam juntas têm as mesmas dinâmicas e articulações: comparar uma com a outra por programa.
- Depois de mexer, comparar antes × depois nota a nota: a lista do que mudou tem de ser só o que se quis mudar.
- No .notion, conferir notas **e** sinais (articulação, arco, dinâmica, crescendo) contra o original. O Notion exporta a dinâmica dentro da nota (`notations/dynamics`), não em `direction`.
- No Drive, `update_file` não troca o conteúdo: subir o novo, conferir o tamanho e só então mandar o antigo (se foi criado por mim) para a lixeira. O link do arquivo muda; o da pasta, não.

### Base (piano, guitarra, baixo e bateria) e grade da banda inteira
- Texto: `clef2=F4` abre a segunda pauta do piano e `&&` separa as mãos; `&` separa duas vozes na mesma pauta; `clef=P` é bateria
  (`bd sn hh ho hf rd cr t1 t2 t3`); `X` é cabeça em x (nota abafada) e `G` é nota-fantasma, entre parênteses. Guitarra e baixo levam `transpose=0,0,-1`.
- Batida no aro (cross-stick): `sn/16X`; junto com o chimbal, `<sn hh>/8X`. Sai com a cabeça de círculo com x, que o Notion toca como aro.
- Troca de tom no meio da música: `K4`, `K-5` em cada parte, com a armadura escrita daquela parte. No PDF o aviso no fim da linha ocupa o mesmo espaço em todas as pautas,
  também na da bateria, que não tem armadura. Sem isso as barras da bateria saem do lugar.
- PDF: `trio/partpdf.py` faz a parte de piano (chave, duas pautas alinhadas), acorde com segunda e acidentes em colunas, ponto por nota,
  ligadura por nota do acorde e bateria a duas vozes. `trio/gradepdf.py ... --S 10.4 --grupos 2,5,1,2,1,1` faz a grade completa: 12 pautas, dois sistemas por página.
- Tamanhos que deram certo em A4: piano `--S 17 --nmax 7`, bateria `--S 18 --nmax 11`, baixo e guitarra `--S 20`.
- Virada de página: no piano, acorde parado também serve (o pedal segura e uma mão vira). Na bateria quase não há pausa: melhor menos páginas, com a quebra em fim de seção.
- Conferir com `trio/confere_banda.py arquivo.musicxml arquivo.pdf`: relê cabeças, acidentes, pausas, pontos, barras, hastes, ligaduras de ponta a ponta,
  articulações, dinâmica, cifras e o alinhamento entre as pautas. Vale para parte e para grade. O `confere.py` continua servindo para uma voz só.
- Leitura: separar os instrumentos, ler as notas com dois leitores e só aceitar o que os dois confirmam ou o que aparece no espectro.
  Repetição de acorde fraca e notas a um semitom uma da outra são o que os leitores mais perdem.
- Baixo: comparar pelos harmônicos; no grave a distância entre semitons é menor que a resolução da análise. Glissando e queda se veem na curva de afinação.
- Bateria: bumbo e caixa pela força do ataque; nota-fantasma é a caixa bem mais fraca entre os golpes; aberto ou fechado sai do tempo que o chimbal soa.
- Cifra: sair do que o piano e o baixo tocam juntos. No solo a harmonia muda; não copiar a da estrofe.
- Áudio: `vs/base.py grade.musicxml pasta` toca a base com o fluidsynth, um arquivo por timbre. Serve também de prova: tocar o XML e comparar com a gravação,
  compasso por compasso, nota e ataque (se um semitom para o lado combina mais, algo está errado na escrita ou no áudio).
- Linhas escolhidas à mão: `--linhas "1,4,8,12/16,20"` (compasso que abre cada sistema; a barra `/` separa as páginas), em `partpdf.py` e em `gradepdf.py`.
  Usar quando a música anda de 4 em 4: quatro compassos por linha, seção sempre abrindo linha e virada de página numa pausa comprida.
- `RF` é pausa de compasso inteiro com fermata, para quem já parou enquanto a última nota de outro instrumento ainda soa. `T5/8` sai com as barras em 2+2+1.
- Cifras com 11ª e 13ª valem no texto: `[Gm7(9,11)]`.
- `| abrev=S. Ten.` é o nome curto nos sistemas seguintes. `| gliss=linha` escreve o glissando só com a linha (ver o Notion, abaixo).
  `| som=piano acústico` escolhe o som da pauta: sem isso, "Piano" entra como piano elétrico. Conferir na gravação qual dos dois é (o elétrico quase não cai nos primeiros 0,2 s).
- Semicolcheia suingada: medir em que fração do tempo cai cada uma (por exemplo .30/.50/.79 em vez de .25/.50/.75), instrumento por instrumento.
  Escrever semicolcheias normais com o aviso no começo ("semicolcheias levemente suingadas") e usar os valores medidos só no áudio.
- Áudio de demonstração de música sem clique: andamento fixo, igual ao da partitura, com um compasso de contagem. Do disco vêm o suingue, o volume de cada seção,
  a força de cada golpe da bateria e o equilíbrio entre graves e agudos; as notas vêm só do MusicXML.
  Provas: altura de cada nota no áudio pronto e semelhança por compasso com a gravação, contra a semelhança com compassos trocados.

- Grade com a cozinha menor que os sopros: `gradepdf.py ... --esc 1,1,1,1,.7,.7,.7,.7` (um valor por pauta). As colunas e as barras continuam alinhadas.

### Grade em vídeo (tela 16:9)
- `gradepdf.fazer(..., mao=linhas, tela=dict(W,H,x0,x1,y0,y1,cifra,fio), esc=[...])` grava uma linha da grade por tela, sem os nomes, e as pautas ficam quase na mesma altura em todas.
  Saem três PDFs (o desenho, as linhas da pauta e só as cabeças de nota) e a lista com o lugar de cada cabeça: compasso, tempo, duração, nota ligada e posição.
- Quem acende a nota é a lista, não a imagem: cada cabeça recebe o segundo em que aquele instrumento toca no áudio. Nota ligada continua acesa até o fim da ligadura.
- Rasterizar com folga (3x) e reduzir; em 72 dpi direto, as linhas da pauta saem com brilho diferente umas das outras.
- Troca de tela: a tela seguinte entra atrás do cursor durante o último compasso, e esse compasso só some depois da barra. Quem toca junto lê sem buraco.
- **Padrão do canal: fundo preto** (escolhido depois de comparar as duas versões da mesma música). Só gravar a versão branca se pedirem.
- As duas cores saem do mesmo desenho, montado como luz sobre preto. Para o branco, as cores entram pelo complemento e o quadro pronto é invertido, então as duas versões têm os mesmos tempos.
  No branco o dourado precisa ser mais escuro (214,120,0) e as linhas da pauta um pouco mais fortes, senão somem na tela do celular.
- Nomes de instrumento com inicial maiúscula em todo texto do vídeo: Flauta, Trompete, Sax Tenor, Trombone, Piano, Baixo e Bateria.
- **Só entram na tela as pautas de quem toca nela.** Tirar as outras partes do MusicXML antes de `fazer` e gravar com `tela=dict(..., so=[telas])`; as linhas continuam as da grade inteira.
  Compasso em que os metais só descansam vai para uma tela sem eles, e a entrada deles (com a anacruse) abre a tela seguinte. Assim a pauta fica bem maior.
- Tamanho da pauta em 2560x1440: até 8 pautas, 60 a 65 px; 9 pautas, 48 px; 11 pautas, 43 px (38 px só onde há muita linha suplementar). Cozinha a 75% dos sopros nas telas mistas.
  Telas vizinhas com a mesma formação dividem o mesmo tamanho e a mesma posição das pautas.
- `partpdf.AR=.2` dá mais respiro entre bandeirola, pausa e acidente vizinhos. É só para a tela: com o valor de fábrica (0) os PDFs saem idênticos aos de antes.
- Compasso que abre linha em `--linhas` sempre abre bloco, mesmo que todas as pautas descansem nele. Os números de `--linhas` são a posição no arquivo: com anacruse (compasso 0), é o número impresso mais 1.
- Apojatura também acende: na lista ela vem com `apo` (quantas faltam até a nota principal); a principal vem com `apo=0`.
  Quando ela abre uma tela, soa antes da virada: acender já na tela que está entrando.
- Conferir no arquivo pronto, não no desenho: ler os quadros, achar em qual deles cada cabeça acende e comparar com a partitura e com o ataque ouvido no áudio do próprio vídeo.
  Semibreve e mínima são ocas: se o medidor acusar uma delas apagada, olhar o quadro antes de mexer.

### Som do vídeo (instrumentos gravados, não sintetizador de fábrica)
- Sopros: notas gravadas de músicos (TinySOL e Good-sounds) ligadas de verdade nas ligaduras, com vibrato e ar; piano elétrico e baixo: NSynth; bateria: DRSKit; sala: resposta medida em Detmold. Tudo CC BY 4.0, com crédito no vídeo e na descrição.
- Um músico de sopro toca uma nota por vez: onde a parte tem duas notas juntas (div.), a segunda vai para um segundo músico. Sem isso a afinação medida sai errada em meio tom ou mais.
- Volume de cada peça da bateria: medir no disco, faixa por faixa, em relação à caixa. O chimbal costuma ficar 10 a 16 dB abaixo dela; mais alto que isso já soa artificial.
- Provas: afinação e ataque nota por nota em cada faixa (mediana de até 6 centésimos de semitom e 15 ms), equilíbrio por seção contra o disco, estalos, e um classificador de sons para ver se cada timbre é reconhecido como o instrumento.
  Glissando escrito aparece como nota desafinada na medida: conferir na partitura antes de corrigir.
- Áudio do vídeo em AAC: `-b:a 448k -aac_pns 0 -aac_is 0 -cutoff 20000`. Com 320k no padrão do ffmpeg, uma mistura a -1,3 dB passou de 0 dB depois de comprimida. Medir o pico real no `.mp4` pronto (até -1 dB) e o volume (-14 LUFS).
- Tirar um instrumento da grade (por exemplo a guitarra): refazer a grade em PDF, `.musicxml` e `.notion`; as partes dos outros instrumentos não mudam.

### Como o Notion lê o arquivo
Testado no aplicativo (Fender Notion 3.6, em português), abrindo, tocando e exportando de volta.
- **Instrumento**: ele usa o primeiro `score-instrument` da parte e procura pelo nome traduzido ou pelo código universal do `instrument-sound`. O que não acha vira piano.
  O programa GM é ignorado. Códigos que funcionam: `pluck.bass.electric`, `pluck.guitar.electric`, `keyboard.piano.electric`, `keyboard.piano.grand`, `voice.vocals`, `drum.group.set`.
- **Bateria**: um instrumento só, "Bateria". Com um instrumento por peça (o jeito do MuseScore) ele fica com o primeiro da lista e a pauta inteira toca com um som só.
  A peça sai da linha e da cabeça da nota: fá4 bumbo, dó5 caixa, lá4 surdo, ré5 e mi5 tons; em x, ré4 chimbal no pé, sol5 chimbal, fá5 condução, lá5 ataque.
  Chimbal aberto é o sol5 em x com `<technical><harmonic/>`, que ele desenha como bolinha. `open-string` ele ignora.
  Batida no aro é o dó5 com `<notehead>circle-x</notehead>` (toca a nota 37 do MIDI). O dó5 com x simples não é aro: vira a nota 3, sem som de aro.
- **"En Bb" depois do nome**: é a chave "Exibir Tom do Instrumento", ligada de fábrica em trompete e sax. O MusicXML não alcança essa chave.
- **Compasso de entrada**: escrito inteiro (pausas e depois as notas), em 4/4, com `number="0" implicit="yes"`. Mesmo assim ele conta esse compasso como 1. À mão: selecionar a pausa
  do primeiro compasso, botão direito, "Compasso 1", "Escolher Compasso" (é a tradução dele para "Pickup Measure").
- Por isso a entrega leva também o documento nativo `.notion`, salvo pelo próprio aplicativo, já com o compasso de entrada marcado, os nomes sem tom e a fonte Jazz.
- **Som**: os timbres são baixados à parte (ícone azul ao lado do instrumento, em Configuração de Partitura). Sem o timbre, o instrumento toca como piano.
- Prova da bateria: exportar MIDI do aplicativo e comparar golpe por golpe com a partitura.
- **Glissando**: `<glissando>` sai com a palavra "gliss." e o Notion alarga o compasso para caber, em todas as pautas da grade. `<slide>` sai só com a linha e não mexe no espaço: `| gliss=linha`.
- **Bateria prolongada**: ele perde a ligadura nas notas da bateria. No golpe final, escrever "deixar soar" e `RF` no compasso seguinte.
- **8va que fica aberta** vaza para a mão esquerda do piano; o `txt2grade.py` já escreve a mão esquerda antes quando isso acontece.
- **Dois textos no mesmo tempo** ficam um por cima do outro: juntar num só.
- **Cifras**: ele desenha só pelo tipo do acorde (`<kind>`); `<degree>` e o texto escrito são ignorados. Gm7(9,11) aparece como Gm11 e Gm7(9) como Gm9; são os mesmos acordes.
  O `txt2grade.py` escolhe o tipo mais perto: 7(9,13) vira 13, 7(♯5,♯9) vira +7, 7sus4(9) vira sus4. O tipo `major-13th` sai como tríade, então 7M(13) vai como 7M.
  No PDF a cifra sai inteira, como foi escrita.
- **Troca de tom no meio**: entra certa em todas as partes, com a armadura nova e a volta.
- **Página**: fonte, tamanho, margens e quebras não passam pelo MusicXML; são postas no aplicativo e só ficam no `.notion`.
  Receita: fonte Jazz, limite de 4 compassos por sistema e, no compasso que abre a primeira seção, botão direito, "Compasso N", "Forçar Novo Sistema": daí em diante as seções caem sozinhas no começo da linha.
  Se o último compasso sobra numa linha só dele, "Vincular Ao Próximo Compasso" no penúltimo traz os dois para a mesma linha.
  Quando uma seção não tem múltiplo de 4 compassos, repetir "Forçar Novo Sistema" no compasso que abre cada seção. O menu é do compasso clicado: conferir o número antes de escolher.
  Armadura de 7 sustenidos ocupa mais espaço que a de 5 bemóis: no piano, linhas de 4 compassos passam a quebrar em 3 + 1. Onde sobrar um compasso sozinho, forçar a linha no meio (2 + 2); o número de páginas não muda.
- **Nome do arquivo exportado**: ele corta no primeiro ponto ("Mr. X" vira "Mr"), então o nome do arquivo não leva ponto; o título na folha pode levar.
  Exportar com o mesmo nome do documento aberto não faz nada, e se já existe um arquivo com aquele nome ele grava "nome(2)", que fica guardado dentro do documento. Apagar a versão antiga antes.
- Prova do `.notion`: abrir de novo, exportar MusicXML e MIDI e comparar nota por nota com a partitura, junto com os nomes, as armaduras e o som de cada peça da bateria.

- **Corrigir um `.notion` pronto sem refazer a página**: o arquivo é uma fila de blocos (nome de 4 letras, tamanho, conteúdo). Texto de seção em `REHR`, texto solto em `TEXT`, altura em `NOTS`/`pith` e `TTIE`/`apch`
  (nota da escala x 100, mais 0 natural, 10 sustenido, 30 bemol; dó4 = 5000, sempre em som real). Cada pauta começa com `part`, número e quantidade de blocos: tirar um bloco sem baixar a quantidade corrompe o arquivo.
  Dá para trocar uma pauta inteira pela de outro documento, renumerando os `scjn`. Reabrir e comparar nota por nota sempre.
- **Muitas grades de uma vez, sem arrumar a página na tela**: abrir o MusicXML, exportar `.notion` e ajustar o arquivo. Página em `LYCT` (um bloco para "Full Score", outro para "Parts"): `gyst`=`jazz` é a fonte, `tpht` o tamanho, `rtlf`/`mgrt`/`fptm`/`mgtp`/`mgbt` as margens em pontos, `sysp` o espaço entre sistemas, `mxms` o limite de compassos.
  Nome sem o tom: `showInstrumentKey="0"` em `Score/instruments.xml`. Quebra de linha: `smsn`=`mdfn` no fim do `MKPT` do compasso (`msno`), só na primeira pauta.
  Pausas juntas: `mnmr` em "Parts"; só vale na visão de parte, na grade o aplicativo ignora. Nome do documento em `DOCU`/`ifti`.
  Abrir uma cópia com nome curto e sem acento: com nome longo ou acentuado a exportação falha.
- **Onde mora o tom do instrumento no `.notion`**: não basta o bloco `INCT`. O pacote embutido (`PCKL`, um zip) tem `Score/instruments.xml` com `builtInInstrument`, `soundingPitch`, `soundingOctave` e `soundingDirection`; é dali que o aplicativo lê a transposição. Trocou flauta por flugelhorn, troque os dois.
- **Ligadura de duração (`TTIE`) vem antes das notas do compasso**, não ao lado da nota. Ela pertence à nota do mesmo trecho (entre dois `MKPT`) que começa na posição `rhcn/rhdv` dela e tem a mesma altura. Mudar a nota sem mudar a ligadura faz a ligadura sumir.
- **Mudar a grafia no `.notion` só nas notas que mudaram no MusicXML**, comparando as duas versões nota por nota: trocar todo si♯/mi♯ estraga as passagens em que eles estão na clave (dó♯ maior).
- **Depois de oitavar uma melodia**, conferir de novo os choques: o que era nona menor com o naipe vira segunda menor.

### Voz (melodia cantada)
- Medir o canto na voz isolada com dois rastreadores de altura diferentes (pYIN e CREPE). Só vale a nota em que os dois concordam; onde discordam, olhar o espectro ampliado.
- O canto chega um pouco depois do tempo e escorrega para dentro da nota. Escrever a nota em que ele para; o escorregão vira semicolcheia ligada só quando fica parado por mais ou menos 1/6 de tempo.
- Ligadura de expressão = a mesma sílaba continua. Mudança de sílaba aparece no espectro (vogal muda) mesmo quando a altura repete.
- Conferir a melodia escrita contra a curva cantada, deixando cada limite de nota andar até 1/5 de tempo, e repetir com tudo um semitom acima e abaixo: os controles têm que cair muito.
- Voz masculina: clave de sol, `transpose=0,0,-1` (soa uma oitava abaixo). Parte com nome que começa com "Voz" leva a dinâmica em cima da pauta, porque embaixo vai a letra.
- A letra não vai no arquivo (direito autoral): quem tem a letra digita no Notion. Deixar espaço embaixo das pautas: `partpdf.py ... --S 16.5 --abre 1.4 --abre_fim 1.6`.
- Na grade a voz fica em cima de tudo: `gradepdf.py ... --S 9.5 --grupos 1,2,5,1,2,1,1` (13 pautas, dois sistemas por página).
- Voz cantando no áudio: `vs/voz.py partitura.musicxml saida.wav --tomadas PASTA --inicio SEGUNDOS --canal`. Canta a pauta "Voz" em "na", com altura, sílaba, dinâmica, nota falada e queda lidas só do MusicXML.
  - Cantor: [VocalSet](https://zenodo.org/records/1193957), de Wilkins, Seetharaman, Wahl e Pardo, CC BY 4.0, cantor m10 (três tomadas; os nomes estão no começo do script). O crédito vai no comentário do MP3.
  - Nunca usar a voz da gravação original nem imitar o cantor dela. A faixa separada serve só para medir volume e equilíbrio por faixa de frequência.
  - A voz não fica no repositório. O registro dele vai até sol4; acima disso é o fá4 esticado, e soa menos natural. Linha de cantora pede outro cantor do banco.
  - Só ciclos que parecem com os vizinhos, em trechos seguidos: pular um ciclo ruim no meio da nota deixa uma emenda audível. A respiração de verdade antes das frases ajuda muito.
  - O script ouve o que cantou e compara com a partitura, com um semitom acima e abaixo de controle. Ver também o espectro das notas longas.
  - Refrão dobrado: outra tomada com `--semente 2 --param atraso=.016`, uns 9 dB abaixo e para um lado.
  - Volume: medir, trecho por trecho, voz menos banda na gravação e repetir a diferença na demonstração.

### Só a grade em PDF, exportada do MuseScore
- O PDF é vetorial: cada nota, pausa, acidente e articulação é um símbolo de fonte com posição exata. Ler com `pdfplumber` e escrever só o ritmo à mão.
- Acento e staccato vão para a nota mais perto na página, não para a pauta mais perto (o acento do trombone cai colado no sax).
- Arco entre duas notas vizinhas da mesma altura é ligadura de prolongamento; os outros são de expressão. Conferir a sequência lida com o ritmo escrito e as três vozes entre si.

## MIDI e VS dos metais (`vs/`)

- `vs/grade2midi.py grade.musicxml saida.mid` faz o MIDI na ordem em que se toca (retornelos, casas, D.S. e coda), com uma faixa por
  instrumento em som real, uma faixa de click, os trechos como marcadores e as articulações (staccato, acentos, fp, crescendo, queda).
  Anacruse com meio tempo: o click segue o compasso, não a primeira nota.
- `vs/vs.py grade.musicxml pasta/` faz o VS em MP3: click no lado esquerdo, metais no direito, na melhor qualidade que cabe em 7,19 MB (limite do envio ao Drive).
  Precisa de `fluidsynth` e MuseScore General (só o click), `ffmpeg`, `numpy`, `scipy`, `mido` e do banco de sons abaixo. Os MP3 e o banco não ficam no repositório; os MIDI estão em `vs/midi/`.
- Som dos metais: gravações reais, nota por nota. `vs/banco.py pasta_tinysol pasta_sax_tenor banco.pkl` monta o banco (afina em Lá 440, iguala volume e ataque) e
  `vs/naipe.py` toca (alterna gravações nas notas repetidas, emenda as ligaduras, vibrato nas longas, scoop, queda, doit, glissando, trinado e apojatura ligada). Caminho do banco: variável `VS_BANCO`.
  - Trompete, trombone e sax alto: [TinySOL](https://zenodo.org/records/3685367), de Cella, Ghisi, Lostanlen, Lévy, Fineberg e Maresz, CC BY 4.0.
  - Sax tenor: [Good-sounds](https://zenodo.org/records/4588740), de Romani Picas, Parra Rodriguez, Dabiri e Serra, CC BY 4.0 (só `sax_tenor`, `good-sound`, microfone Neumann).
  - A licença pede o crédito: ele vai no campo de comentário de cada MP3.
- Notas em "x" são a contagem da regência: vão para o click. Sem regência, o MP3 ganha um compasso de contagem antes (o MIDI não).
- `vs/roteiro.json`: o que está no PDF e o .xml perde ("4x", segno, coda, para onde a barra volta).
- `vs/andamento.json`: BPM das músicas cuja grade não traz andamento, tirado da gravação original (SongBPM, Deezer e medição na prévia pública), com dobro/metade decididos pela escrita e pela duração.
  A banda pode tocar diferente.
  Para testar outro: `--bpm "1=128"` ou, com mudanças, `--bpm "1=128,57=100"` (compasso=BPM).

### Guia de voz (teste)

`vs/falas.py` grava as falas com a voz livre `pt_BR-cadu-medium` do Piper (CC0) e fica com a tomada que um reconhecedor de fala entende melhor. `vs/vs.py --guia pasta_das_falas/` põe a guia no canal do click: nome do trecho, "metais em trinta e dois / dezesseis / oito / quatro" e a contagem antes de cada entrada depois de 8 compassos ou mais de pausa. O canal dos metais não muda. Testado em Pop Rock Abertura.

### Lista de repertório

`vs/lista.py` monta a lista das 43 músicas (BPM, duração, entrada dos metais e músicas de cada medley) com os mesmos tempos do VS; `juntar()` tira os dados da grade convertida e o HTML vira PDF no Chromium. A entrada dos metais foi conferida no áudio de cada VS.
