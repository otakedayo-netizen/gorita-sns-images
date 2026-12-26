# Compose the live-action sample: clips/ (from Kaggle) + overlay.html + VOICEVOX narration + soft BGM.
# Usage: python3 build_live.py [--placeholder]
import json, os, subprocess, sys
D = os.path.dirname(os.path.abspath(__file__))
GAP, LEAD, TAIL = 0.35, 0.3, 1.4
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
    a = 0 if i == 0 else TL[i]['start'] - 0.15
    b = END if i == len(TL) - 1 else TL[i + 1]['start'] - 0.15
    segs.append((l['id'], l['clip'], a, b))
json.dump({'lines': TL, 'end': END}, open(f'{D}/timeline.json', 'w'), ensure_ascii=False, indent=1)

clips = f'{D}/clips'
if '--placeholder' in sys.argv:
    os.makedirs(clips, exist_ok=True)
    cols = {'s1_gorilla': '0x3b3b4f', 's2_explain': '0x4f463b', 's3_sign': '0x3b4f44', 's4_handover': '0x4f3b48'}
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
    vf = f"setpts={slow:.4f}*PTS,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30"
    if lid == 'l5':  # recap over a blurred, darker shot
        vf += ",gblur=sigma=18,eq=brightness=-0.12"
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
print(json.dumps({'end': END, 'segs': [(s[0], s[1], round(s[3] - s[2], 2)) for s in segs]}, ensure_ascii=False))
