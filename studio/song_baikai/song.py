"""ゴリ田の暗記ソング #1 媒介契約.

Writes, into this folder:
  vocal.wav     VOICEVOX singing (青山龍星 熱血, frame_decode 3081)
  backing.mid   drums / bass / keys / lead (original composition)
  timeline.json line and mora timings for the video
Usage: python3 song.py
"""
import json, os, urllib.request, wave, io

HERE = os.path.dirname(os.path.abspath(__file__))
BPM = 125
E = 60 / BPM / 2            # seconds per eighth note
FPS = 93.75                 # VOICEVOX frame rate
OFFSET = 2                  # eighths of silence before the first sung note
SINGER_TEACHER = 6000
SINGER = 3081               # 青山龍星 熱血

# (display text, [(mora, midi, eighths)]); mora None = rest
def L(text, moras, keys, durs):
    assert len(moras) == len(keys), (text, len(moras), len(keys))
    notes = []
    for i, m in enumerate(moras):
        notes.append((m, keys[i], durs[i]))
    rest = 16 - sum(durs[:len(moras)])
    assert rest >= 0, (text, rest)
    if rest:
        notes.append((None, None, rest))
    return {"text": text, "notes": notes}

ONE = [1] * 16
LINES = [
    L("媒介契約、覚えてる？",
      "ば い か い け い や く お ぼ え て る".split(),
      [57, 57, 60, 57, 55, 55, 57, 52, 55, 57, 60, 62, 64],
      [1] * 12 + [3]),
    L("レインズ登録 専任 7日",
      "れ い ん ず と う ろ く せ ん に ん な の か".split(),
      [57, 57, 57, 60, 57, 55, 52, 55, 57, 57, 60, 57, 62, 62, 64],
      [1] * 14 + [2]),
    L("専属専任は 5日",
      "せ ん ぞ く せ ん に ん は い つ か".split(),
      [57, 57, 57, 60, 57, 55, 52, 55, 57, 62, 62, 64],
      [1] * 11 + [3]),
    L("休みの日は 数えない",
      "や す み の ひ は か ぞ え な い".split(),
      [60, 60, 57, 57, 55, 55, 57, 55, 52, 50, 52],
      [1, 1, 1, 1, 1, 2, 1, 1, 1, 1, 3]),
    L("報告 専任 2週に1回",
      "ほ う こ く せ ん に ん に しゅ う に い っ か い".split(),
      [57, 57, 57, 60, 57, 55, 52, 55, 57, 57, 60, 57, 62, 62, 62, 64],
      ONE),
    L("専属 1週に1回",
      "せ ん ぞ く い っ しゅ う に い っ か い".split(),
      [57, 57, 57, 60, 62, 62, 60, 57, 55, 57, 57, 60, 64],
      [1] * 12 + [3]),
    L("期限はどっちも 3か月",
      "き げ ん は ど っ ち も さ ん か げ つ".split(),
      [57, 57, 60, 60, 62, 62, 60, 57, 55, 57, 60, 60, 57],
      [1] * 12 + [3]),
    L("一般媒介 しばりなし",
      "い っ ぱ ん ば い か い し ば り な し".split(),
      [64, 64, 62, 60, 62, 60, 57, 60, 62, 62, 60, 62, 55],
      [1] * 12 + [3]),
    L("ゴリ押し宅建ゼミ",
      "ご り お し た っ け ん ぜ み".split(),
      [57, 60, 62, 64, 64, 64, 62, 60, 62, 57],
      [1] * 9 + [4]),
]
# chords per line pair: odd lines Am|F, even lines C|G  (root midi, quality)
CHORDS = {0: [(45, "m"), (41, "M")], 1: [(48, "M"), (43, "M")]}


def post(path, body):
    req = urllib.request.Request("http://127.0.0.1:50021" + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req).read()


def build_score():
    notes, timeline = [], []
    t8 = OFFSET
    frame_cursor = 0
    def add(key, lyric, start8, len8):
        nonlocal frame_cursor
        end_f = round((start8 + len8) * E * FPS)
        notes.append({"key": key, "frame_length": end_f - frame_cursor, "lyric": lyric})
        frame_cursor = end_f
    add(None, "", 0, OFFSET)
    for i, line in enumerate(LINES):
        lt = {"i": i, "text": line["text"], "start": t8 * E, "moras": []}
        for m, k, d in line["notes"]:
            if m is None:
                add(None, "", t8, d)
            else:
                add(k, m, t8, d)
                lt["moras"].append({"m": m, "t": t8 * E, "d": d * E})
            t8 += d
        lt["end"] = t8 * E
        timeline.append(lt)
    add(None, "", t8, 2)
    return notes, timeline, t8


def sing(notes):
    q = json.loads(post(f"/sing_frame_audio_query?speaker={SINGER_TEACHER}", {"notes": notes}))
    q["outputSamplingRate"] = 48000
    q["volumeScale"] = 1.0
    wav = post(f"/frame_synthesis?speaker={SINGER}", q)
    open(os.path.join(HERE, "vocal.wav"), "wb").write(wav)


def write_midi(total8):
    import mido
    tpb = 480
    e = tpb // 2
    mid = mido.MidiFile(ticks_per_beat=tpb)
    events = {}  # track -> list of (tick, msg)

    def note(tr, ch, start8, len8, key, vel):
        s = int(start8 * e); l = max(1, int(len8 * e) - 10)
        events.setdefault(tr, []).append((s, mido.Message("note_on", channel=ch, note=key, velocity=vel)))
        events.setdefault(tr, []).append((s + l, mido.Message("note_off", channel=ch, note=key, velocity=0)))

    programs = {"bass": (1, 38), "keys": (2, 4), "brass": (3, 61), "lead": (4, 80), "pluck": (5, 11)}
    end8 = total8
    for li in range(len(LINES)):
        base = OFFSET + li * 16
        for bar in range(2):
            root, qual = CHORDS[li % 2][bar]
            b8 = base + bar * 8
            third = 3 if qual == "m" else 4
            triad = [root + 12, root + 12 + third, root + 19]
            # keys: syncopated stabs
            for s, ln, v in [(0, 1.5, 70), (1.5, 1, 58), (3, 1, 62), (4, 1.5, 70), (5.5, 1, 58), (7, 1, 62)]:
                for k in triad:
                    note("keys", 2, b8 + s, ln, k + 12, v)
            # brass hits on line starts
            if bar == 0:
                for k in triad:
                    note("brass", 3, b8, 1, k + 12, 70)
            # bass: octave pump
            for s in range(8):
                k = root - 12 + (12 if s % 2 else 0)
                note("bass", 1, b8 + s, 1, k, 92 if s % 2 == 0 else 74)
            # drums
            for s in range(8):
                note("drums", 9, b8 + s, 0.5, 42, 70 if s % 2 else 52)  # closed hat
            for s in (0, 3, 4):
                note("drums", 9, b8 + s, 0.5, 36, 112)                  # kick
            for s in (2, 6):
                note("drums", 9, b8 + s, 0.5, 38, 100)                  # snare
                note("drums", 9, b8 + s, 0.5, 39, 70)                   # clap
            if bar == 1 and li % 2 == 1:
                for s in (6.5, 7, 7.5):
                    note("drums", 9, b8 + s, 0.5, 38, 80 + int(s * 3))  # fill
        if li in (0, 4, 8):
            note("drums", 9, base, 4, 49, 96)                           # crash
        # lead doubles the vocal melody an octave up, quietly
        t8 = base
        for m, k, d in LINES[li]["notes"]:
            if m is not None:
                note("lead", 4, t8, d, k + 12, 40)
                note("pluck", 5, t8, min(d, 1), k + 24, 34)
            t8 += d
    # pickup: kick + crash at 0
    note("drums", 9, 0, 1, 36, 120)
    note("drums", 9, 0, 2, 57, 90)
    # final hit
    root = 45
    for k in [root, root + 12, root + 15, root + 19]:
        note("brass", 3, end8, 2, k + 12, 80)
    note("drums", 9, end8, 2, 49, 100)
    note("drums", 9, end8, 1, 36, 120)

    tempo = mido.MidiTrack(); mid.tracks.append(tempo)
    tempo.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM), time=0))
    for name, evs in events.items():
        tr = mido.MidiTrack(); mid.tracks.append(tr)
        if name in programs:
            ch, prog = programs[name]
            tr.append(mido.Message("program_change", channel=ch, program=prog, time=0))
        evs.sort(key=lambda x: (x[0], x[1].type == "note_on"))
        last = 0
        for tick, msg in evs:
            tr.append(msg.copy(time=tick - last)); last = tick
    mid.save(os.path.join(HERE, "backing.mid"))


if __name__ == "__main__":
    notes, timeline, total8 = build_score()
    sing(notes)
    write_midi(total8)
    json.dump({"bpm": BPM, "eighth": E, "offset": OFFSET * E, "end": total8 * E,
               "lines": timeline}, open(os.path.join(HERE, "timeline.json"), "w"), ensure_ascii=False, indent=1)
    print("end", total8 * E)
