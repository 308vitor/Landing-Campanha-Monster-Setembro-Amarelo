#!/bin/sh
# Gera o Sax Alto (PDF + MusicXML) de todas as músicas que estiverem em drv/.
# drv/pdf/<musica>.pdf       PDF do Sax Tenor exportado do Notion
# drv/xml/<musica>.musicxml  a mesma música em MusicXML (grade ou só o tenor)
# drv/index.json (opcional)  {"<musica>": {"pdf": "Título - Sax Tenor.pdf"}} para dar o nome certo aos arquivos
cd "$(dirname "$0")" || exit 1
python3 pdfprim.py                                                     # lê o desenho de cada PDF
ls drv/pdf | sed 's/\.pdf$//' | xargs -P4 -I{} python3 altopdf.py {}   # escreve em out/
ls drv/pdf | sed 's/\.pdf$//' | xargs -P4 -n3 python3 qa.py            # relê os PDFs prontos e compara as notas
