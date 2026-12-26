# Compose the live-action sample: clips/ (from Kaggle) + overlay.html + VOICEVOX narration + soft BGM.
# Usage: python3 build_live.py [--placeholder]
import json, os, subprocess, sys
D = os.path.dirname(os.path.abspath(__file__))
GAP, LEAD, TAIL = 0.2, 0.12, 3.2
dur = {x['id']: x['dur'] for x in json.load(open(f'{D}/audio/durations.json'))}
lines = json.load(open(f'{D}/lines.json', encoding='utf-8'))
t = LEAD; TL = []
for ln in lines:
    TL.append({'id': ln['id'], 'clip': ln['clip'], 'start': round(t, 3), 'end': round(t + dur[ln['id']], 3)})
    t += dur[ln['id']] + GAP
END = round(TL[-1]['end'] + TAIL, 3)
# segment boundaries: each line owns [start-lead, next start-lead)
segs = []
for i, l in enumerate(TL):
    a = 0 if i == 0 else TL[i]['start'] - 0.08
    b = END if i == len(TL) - 1 else TL[i + 1]['start'] - 0.08
    segs.append((l['id'], l['clip'], a, b))
json.dump({'lines': TL, 'end': END}, open(f'{D}/timeline.json', 'w'), ensure_ascii=False, indent=1)

clips = f'{D}/clips'
if '--placeholder' in sys.argv:
    os.makedirs(clips, exist_ok=True)
    cols = {l['clip']: c for l, c in zip(lines, ['0x3b3b4f','0x4f463b','0x3b4f44','0x4f3b48','0x3b5f8f','0x4a5f3b','0x5f4a3b'])}
    for k, c in cols.items():
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', f'color=c={c}:s=480x832:d=5.04:r=24',
                        '-vf', f"drawgrid=w=60:h=60:t=1:c=white@0.15", f'{clips}/{k}.mp4'], check=True)

# 1) background: each segment from its clip, scaled to cover 1080x1920, slowed if the clip is short
os.makedirs(f'{D}/seg', exist_ok=True)
parts = []
for i, (lid, clip, a, b) in enumerate(segs):
    need = b - a; src = f'{clips}/{clip}.mp4'
    cd = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src]))
    slow = max(1.0, need / (cd - 0.05))
    # punch-in on every cut, plus a decaying camera shake on the impact shots
    amp = {'l1': 34, 'l4': 22, 'l6': 34, 'l7': 20}.get(lid, 0)
    z = "(1.05+0.13*exp(-t*9))"
    vf = (f"setpts={slow:.4f}*PTS,fps=30,scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,"
          f"scale=w='2*trunc(540*{z})':h='2*trunc(960*{z})':eval=frame,"
          f"crop=1080:1920:x='(iw-1080)/2+min((iw-1080)/2,{amp}*exp(-t*3))*sin(t*61)':y='(ih-1920)/2+min((ih-1920)/2,{amp}*exp(-t*3))*sin(t*47)',unsharp=5:5:0.5")
    out = f'{D}/seg/{i}.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', src, '-vf', vf, '-t', f'{need:.3f}', '-an',
                    '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
    parts.append(out)
open(f'{D}/seg/list.txt', 'w').write(''.join(f"file '{p}'\n" for p in parts))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{D}/seg/list.txt',
                '-c', 'copy', f'{D}/seg/bg.mp4'], check=True)

# 2) narration track
import wave, struct
sr = 48000; total = int(END * sr); buf = [0] * total
for l in TL:
    with wave.open(f"{D}/audio/{l['id']}.wav") as w:
        assert w.getframerate() == sr and w.getnchannels() == 1
        s = struct.unpack(f'<{w.getnframes()}h', w.readframes(w.getnframes()))
    o = int(l['start'] * sr)
    for j, v in enumerate(s):
        if o + j < total: buf[o + j] += v
with wave.open(f'{D}/seg/voice.wav', 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(struct.pack(f'<{total}h', *[max(-32768, min(32767, v)) for v in buf]))
# 3) synthesized sound effects: whoosh on cuts, boom on impacts
import numpy as np
rng = np.random.default_rng(3); fx = np.zeros(total)
def add(x, at, g):
    o = max(0, int(at * sr)); x = x[:total - o]; fx[o:o + len(x)] += g * x
def whoosh(d):
    n = int(d * sr); x = np.arange(n) / n; w = rng.standard_normal(n); y = np.zeros(n); lp = bp = 0.0
    f = 2 * np.sin(np.pi * (300 + 2600 * np.sin(np.pi * x)) / sr)
    for i in range(n):
        lp += f[i] * bp; hp = w[i] - lp - 0.7 * bp; bp += f[i] * hp; y[i] = bp
    y *= np.sin(np.pi * x) ** 2; return y / np.abs(y).max()
def boom(d=1.1):
    n = int(d * sr); t = np.arange(n) / sr
    y = np.sin(2 * np.pi * (38 * t + 90 * (1 - np.exp(-t * 14)) / 14)) * np.exp(-t * 4.5)
    nz = np.convolve(rng.standard_normal(n), np.ones(24) / 24, 'same') * np.exp(-t * 9); return y * .8 + nz * 1.2
for i, (lid, _, a0, _) in enumerate(segs):
    if i: add(whoosh(.35), a0 - .18, .30)
    if lid in ('l1', 'l4', 'l6', 'l7'): add(boom(), a0 + .02, .75 if lid != 'l4' else .5)
    if lid == 'l5': add(whoosh(2.6), a0, .32)
fx = np.clip(fx, -1, 1)
with wave.open(f'{D}/seg/fx.wav', 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((fx * 32000).astype('<i2').tobytes())
print(json.dumps({'end': END, 'segs': [(s[0], s[1], round(s[3] - s[2], 2)) for s in segs]}, ensure_ascii=False))
