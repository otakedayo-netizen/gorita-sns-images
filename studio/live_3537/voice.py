# Narration with hand-set accents (VOICEVOX kana notation). speaker 81 = 青山龍星 熱血
import json,urllib.request as U,urllib.parse as P,wave,os
B='http://127.0.0.1:50021'; os.makedirs('audio',exist_ok=True)
K={'l1':"ソノケエヤク'、チョ'ット/マテ'エ",
'l2':"サンジュウゴ'ジョオト、サンジュウナナ'ジョオ、チガイ'/イエル'カ？",
'l3':"サンジュウゴ'ジョオワ、ケエヤクノマ'エ、タッケ'ンシガ/セツメエスル'",
'l4':"オタガイ'/ゴオイシタ'ラ、ケエヤクセ'エリツ",
'l5':"サンジュウナナ'ジョオワ、ケエヤクノア'ト、チタイナ'ク/ショメンオ'/トドケ'ル",
'l6':"セツメエワ'/イラ'ン、ワタスダケ'",
'l7':"キメエワ'/ド'ッチモ/タッケ'ンシ、ホゾンシテ'/オボエ'ロ"}
def post(u,b=b''): return U.urlopen(U.Request(B+u,data=b,headers={'Content-Type':'application/json'},method='POST')).read()
out=[]
for k,kana in K.items():
    q=json.loads(post('/audio_query?speaker=81&text=a')); q['accent_phrases']=json.loads(post(f'/accent_phrases?speaker=81&is_kana=true&text={P.quote(kana)}'))
    q.update(speedScale=1.18,intonationScale=1.35,pitchScale=0.0,prePhonemeLength=.03,postPhonemeLength=.06,outputSamplingRate=48000,pauseLengthScale=.6)
    f=f'audio/{k}.wav'; open(f,'wb').write(post('/synthesis?speaker=81',json.dumps(q).encode()))
    w=wave.open(f); d=w.getnframes()/w.getframerate(); out.append({'id':k,'dur':d,'kana':kana}); print(k,round(d,2))
json.dump(out,open('audio/durations.json','w'),ensure_ascii=False,indent=1); print(sum(x['dur'] for x in out))
