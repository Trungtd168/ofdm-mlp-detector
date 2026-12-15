from pathlib import Path
import json, re

root = Path(__file__).resolve().parents[1]
src = root.parent / 'member2_fixed_point'
dst = root / 'build'
dst.mkdir(exist_ok=True)
vec = src / 'vectors'

def words(path, n, width):
    lines = path.read_text().splitlines()
    assert len(lines) == n and all(re.fullmatch('[0-9A-F]{%d}' % width, s) for s in lines), path
    return [int(s,16) for s in lines]

def write(name, values, width):
    (dst/name).write_text(''.join(f'{x:0{width//4}X}\n' for x in values),encoding='ascii')

for kind, counts, bits in [('w',[76800,182400,291840,15360],16),('b',[600,304,960,128],32)]:
    data = []
    for i,n in enumerate(counts):
        data.extend(words(src/'rom'/f'{kind}{i}_rom.hex',n,bits//4))
    depth = 32768 if kind=='w' else 2048
    data.extend([0]*(-len(data)%depth))
    for j in range(0,len(data),depth):
        write(f'{kind}{j//depth}.mem',data[j:j+depth],bits)

x = words(vec/'vectors_input.hex',2048,4)
assert 32768 in x
trace = json.loads((vec/'demo_trace.json').read_text())
acc = trace['L0']['acc'] + trace['L1']['acc'] + sum(trace['L2']['acc'],[]) + trace['L3']['acc_128']
assert len(acc)==1992
(dst/'trace.hex').write_text(''.join(f'{a & ((1<<48)-1):012X}\n' for a in acc))
for name,n in [('vectors_expected',112),('vectors_expected_128',128)]:
    rows = (vec/(name+'.txt')).read_text().splitlines()
    assert len(rows)==16 and all(re.fullmatch('[01]{%d}' % n,s) for s in rows)
print('ROM and vector formats checked')
