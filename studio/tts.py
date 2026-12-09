# Usage: python3 tts.py lines.json outdir speaker_id speed
import json, sys, urllib.request, urllib.parse, wave, os
lines, outdir, spk, speed = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4])
os.makedirs(outdir, exist_ok=True)
B = 'http://127.0.0.1:50021'
res = []
for ln in json.load(open(lines, encoding='utf-8')):
    q = urllib.request.urlopen(urllib.request.Request(
        f"{B}/audio_query?text={urllib.parse.quote(ln['text'])}&speaker={spk}", method='POST')).read()
    qj = json.loads(q); qj['speedScale'] = speed; qj['prePhonemeLength'] = 0.05; qj['postPhonemeLength'] = 0.08
    qj['outputSamplingRate'] = 48000
    wav = urllib.request.urlopen(urllib.request.Request(f"{B}/synthesis?speaker={spk}",
        data=json.dumps(qj).encode(), headers={'Content-Type': 'application/json'}, method='POST')).read()
    p = os.path.join(outdir, ln['id'] + '.wav'); open(p, 'wb').write(wav)
    with wave.open(p) as w: d = w.getnframes() / w.getframerate()
    res.append({'id': ln['id'], 'text': ln['text'], 'dur': round(d, 3), 'kana': qj['kana']})
json.dump(res, open(os.path.join(outdir, 'durations.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for r in res: print(r['id'], r['dur'], r['kana'])
