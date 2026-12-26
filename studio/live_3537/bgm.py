# Original soft BGM (no existing melody): 138 BPM, Am-F-C-G, e-piano + bass + light drums. Renders bgm.wav.
import json, subprocess, mido, os
D = os.path.dirname(os.path.abspath(__file__))
END = json.load(open(f'{D}/timeline.json'))['end']
BPM, TPB = 138, 480; beat = 60 / BPM; bars = int(END / (4 * beat)) + 2
mid = mido.MidiFile(ticks_per_beat=TPB)
def tr(ch, prog):
    t = mido.MidiTrack(); mid.tracks.append(t)
    if ch != 9: t.append(mido.Message('program_change', channel=ch, program=prog, time=0))
    return t
ev = {}
def note(ch, n, at, ln, v):
    ev.setdefault(ch, []).extend([(int(at), 'on', n, v), (int(at + ln), 'off', n, 0)])
CH = [(57, [57, 60, 64, 67]), (53, [53, 57, 60, 64]), (48, [55, 60, 64, 67]), (55, [55, 59, 62, 67])]
for b in range(bars):
    root, chord = CH[b % 4]; t0 = b * 4 * TPB
    for k in (0, 2.5):  # e-piano stabs
        for n in chord: note(0, n, t0 + k * TPB, 1.3 * TPB, 52)
    for k, ln in ((0, 1.5), (1.5, 0.5), (2, 1.5), (3.5, 0.5)): note(1, root - 12 if root > 50 else root, t0 + k * TPB, ln * TPB - 20, 78)
    for k in range(4):
        note(9, 36 if k in (0, 2) else 38, t0 + k * TPB, 100, 70 if k in (0, 2) else 55)
        for h in (0, 0.5): note(9, 42, t0 + (k + h) * TPB, 60, 34)
for ch, prog in ((0, 62), (1, 38), (9, 0)):
    t = tr(ch, prog); last = 0
    for at, kind, n, v in sorted(ev[ch], key=lambda e: (e[0], e[1] == 'on')):
        t.append(mido.Message('note_on' if kind == 'on' else 'note_off', channel=ch, note=n, velocity=v, time=at - last)); last = at
mid.tracks.insert(0, mido.MidiTrack([mido.MetaMessage('set_tempo', tempo=mido.bpm2tempo(BPM), time=0)]))
mid.save(f'{D}/seg/bgm.mid')
subprocess.run(['fluidsynth', '-ni', '-g', '0.8', '-r', '48000', '-F', f'{D}/seg/bgm.wav', '/usr/share/sounds/sf2/FluidR3_GM.sf2', f'{D}/seg/bgm.mid'], check=True, capture_output=True)
print('bgm ok', bars, 'bars')
