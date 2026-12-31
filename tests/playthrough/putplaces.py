# puts mkplaces.py's table into link.js, wrapped, with the five stabilizers for step 16 (they have no step of their own)
import re, subprocess, sys, shutil, os
here = os.path.dirname(os.path.abspath(__file__)); R = here + '/../..'
out = subprocess.run([sys.executable, here + '/mkplaces.py', sys.argv[1], '79B8BC'], capture_output=True, text=True, cwd=here).stdout; line = [l for l in out.split('\n') if l.startswith('{ 2:')][0]
line = re.sub(r'16: \[1, 15, 1, 0\]', '16: [[1, 9, 1, 1], [1, 13, 1, 0], [1, 4, 0, 1], [1, 32, 1, 0], [1, 15, 1, 0]]', line.strip()[1:-1].strip())
rows = []; cur = '    '
for p in re.split(r', (?=\d+: )', line):
    if len(cur + p) > 150: rows.append(cur.rstrip()); cur = '    '
    cur += p + ', '
rows.append(cur.rstrip().rstrip(','))
f = R + '/app/assets/link/link.js'; t = open(f, encoding='utf-8').read(); t2 = re.sub(r'  var PLACES = \{.*?\};', lambda m: '  var PLACES = {\n' + '\n'.join(rows) + ' };', t, count=1, flags=re.S); assert t != t2 or '/*PLACES*/' not in t
open(f, 'w', encoding='utf-8', newline='\n').write(t2); print(len(rows), 'lines')
