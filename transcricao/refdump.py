"""Mostra as notas de uma parte de um MusicXML por compasso. Uso: refdump.py arq.musicxml P1 ini fim"""
import re, sys
x = open(sys.argv[1], encoding='utf-8-sig').read(); pid = sys.argv[2]; a, b = int(sys.argv[3]), int(sys.argv[4])
i = x.find(f'<part id="{pid}"'); j = x.find('</part>', i); p = x[i:j]
for m in re.finditer(r'<measure number="(\d+)"[^>]*>(.*?)</measure>', p, re.S):
    n, body = int(m.group(1)), m.group(2)
    if not a <= n <= b: continue
    s = []
    for nt in re.findall(r'<note[ >](.*?)</note>', body, re.S):
        t = re.search(r'<type>(\w+)', nt); t = t.group(1)[:3] if t else ''
        t += '.' * nt.count('<dot/>')
        if '<rest' in nt: s.append('r' + t); continue
        pm = re.search(r'<step>(\w)</step>(?:\s*<alter>([-\d.]+)</alter>)?\s*<octave>(\d)', nt)
        al = {'1': '#', '-1': 'b', '2': '##', '-2': 'bb'}.get((pm.group(2) or '0').split('.')[0], '')
        arts = ''.join(k for k, tag in (('>', 'accent'), ("'", 'staccato'), ('_', 'tenuto'), ('^', 'strong-accent'), ('~', 'tie type="start"')) if '<' + tag in nt)
        s.append(('+' if '<chord/>' in nt else '') + ('g:' if '<grace' in nt else '') + pm.group(1) + al + pm.group(3) + t + arts)
    print(n, ' '.join(s))
