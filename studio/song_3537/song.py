"""ぶっとびゴリラの歌「35条 vs 37条」: original song. Usage: python3 song.py <singer_id> <credit name> <key shift for synth> """
import json, os, sys, urllib.request, subprocess
import mido
H=os.path.dirname(os.path.abspath(__file__)); SINGER=int(sys.argv[1]); NAME=sys.argv[2]; SH=int(sys.argv[3]) if len(sys.argv)>3 else 0
BPM=152; E=30/BPM; FPS=93.75; OFF=2
# bar = 8 eighths. (moras, keys, lengths); "-" = rest
def B(m,k,d=None):
    m=m.split(); n=len(m); d=d or [1]*n; assert len(k)==n==len(d),(m,len(k),len(d)); r=8-sum(d); assert r>=0,(m,r)
    return [(a,b,c) for a,b,c in zip(m,k,d)]+([(None,None,r)] if r else [])
BARS=[
 B("そ の け い や く",[57,57,60,60,62,62],[1,1,1,1,1,2]),
 B("ちょ っ と ま て",[64,64,62,64,67],[1,1,1,1,4]),
 B("さ ん じゅ う ご じょ う",[57,57,57,57,60,57,55]),
 B("さ ん じゅ う な な じょ う",[60,60,60,60,62,62,60,57]),
 B("ち が い い え る か",[64,64,62,60,62,64,64],[1]*6+[2]),
 B("さ ん じゅ う ご じょ う は",[64,64,64,64,67,64,62,60]),
 B("け い や く の ま え",[62,62,62,60,62,64,64],[1]*6+[2]),
 B("た っ け ん し が",[60,60,62,62,60,57],[1]*5+[2]),
 B("せ つ め い す る",[60,60,62,62,64,62],[1]*5+[3]),
 B("お た が い ご う い で",[57,57,60,60,62,62,60,62]),
 B("け い や く せ い り つ",[64,64,64,62,64,64,65,67]),
 B("さ ん じゅ う な な じょ う",[64,64,64,64,67,67,64,62]),
 B("は け い や く の あ と",[60,62,62,62,60,62,64,64]),
 B("ち た い な く",[60,60,62,62,60],[1,1,1,1,2]),
 B("しょ め ん を と ど け る",[57,57,60,60,62,62,64,62]),
 B("せ つ め い は い ら ん",[57,57,60,60,57,62,64,64]),
 B("わ た す だ け",[62,62,60,62,57],[1,1,1,1,3]),
 B("き め い は ど っ ち も",[57,57,60,60,62,62,62,60]),
 B("た っ け ん し",[64,64,64,62,64],[1,1,1,1,3]),
 B("ほ ぞ ん し て",[60,60,60,62,62],[1,1,1,1,2]),
 B("お ぼ え ろ",[64,65,67,67],[1,1,1,4]),
]
CH="Am C Am F C C G F G F C C G F G Am G F C F C".split(); assert len(CH)==len(BARS)
CHORUS=set(range(5,9))|set(range(11,15))|{18,19,20}
R={"Am":(45,3),"C":(48,4),"F":(41,4),"G":(43,4)}
SC=[52,53,55,57,59,60,62,64,65,67]
third=lambda k:SC[max(0,SC.index(k)-2)]
def post(p,b): return urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:50021"+p,data=json.dumps(b).encode(),headers={"Content-Type":"application/json"})).read()
def score(harm):
    notes=[];cur=0;t=OFF;ms=[]
    def add(k,l,end):
        nonlocal cur
        f=round(end*E*FPS); 
        if k is None and notes and notes[-1]["key"] is None: notes[-1]["frame_length"]+=f-cur
        else: notes.append({"key":k,"frame_length":f-cur,"lyric":l})
        cur=f
    add(None,"",OFF)
    for i,b in enumerate(BARS):
        for m,k,d in b:
            t+=d; on=m and (not harm or i in CHORUS)
            add((third(k) if harm else k) if on else None, m if on else "",t)
            if m: ms.append({"bar":i,"m":m,"t":round((t-d)*E,4),"d":round(d*E,4)})
    add(None,"",t+2); return notes,ms,t
def sing(harm,out):
    n,_,_=score(harm)
    q=json.loads(post("/sing_frame_audio_query?speaker=6000",{"notes":n}))
    if SH: q["f0"]=[f*2**(SH/12) for f in q["f0"]]
    q["outputSamplingRate"]=48000; open(f"{H}/{out}","wb").write(post(f"/frame_synthesis?speaker={SINGER}",q))
sing(False,"lead.wav"); sing(True,"harm.wav")
_,ms,end=score(False)
# backing
ev={}
def nt(ch,s,l,k,v):
    a=int(s*240); ev.setdefault(ch,[]).extend([(a,1,k,v),(a+max(10,int(l*240)-12),0,k,0)])
for i,c in enumerate(CH):
    b=OFF+i*8; r,q=R[c]; ch=i in CHORUS; tri=[r+12,r+12+q,r+19]
    for s in range(8): nt(1,b+s,1,r-12+(12 if s%4==3 else 0),100 if s%2==0 else 84)
    for s,l in ([(0,8)] if ch else [(0,1.4),(1.5,1.4),(3,1),(4,1.4),(5.5,1.4),(7,1)]):   # power chords
        for k in (r,r+7,r+12): nt(2,b+s,l,k,86 if ch else 80)
    if ch:
        for s in range(8):
            nt(4,b+s,.9,tri[[0,1,2,1][s%4]]+24,58)
        for k in tri: nt(3,b,1.5,k+12,84); nt(3,b+3,1,k+12,78)
    else:
        for k in tri: nt(3,b,1,k+12,74)
    for s in range(8): nt(9,b+s,.4,46 if ch and s%2 else 42,72 if s%2 else 84)
    for s in ((0,2,4,6) if ch else (0,3,4)): nt(9,b+s,.4,36,120)
    for s in (2,6): nt(9,b+s,.4,38,115); nt(9,b+s,.4,39,80)
    if i in (0,2,5,9,11,15,17,19): nt(9,b,4,49,105)
    if i in (1,4,10,14,18): [nt(9,b+s,.3,kk,95+int(s*3)) for s,kk in ((5,48),(5.5,48),(6.5,45),(7,43),(7.5,41))]
    if i in (4,10,16): [nt(9,b+s,.3,38,100) for s in (4,4.5,5,5.5)]
for s in (0,1): nt(9,s,.4,38,110); nt(9,s,.4,36,115)
for k in (36,43,48,52,55): nt(2,end,4,k,95); nt(3,end,3,k+12,90); 
nt(1,end,4,36,105); nt(9,end,4,49,115); nt(9,end,1,36,122)
mid=mido.MidiFile(ticks_per_beat=480); t0=mido.MidiTrack([mido.MetaMessage("set_tempo",tempo=mido.bpm2tempo(BPM),time=0)]); mid.tracks.append(t0)
for ch,pr in ((1,34),(2,30),(3,61),(4,81),(9,16)):
    tr=mido.MidiTrack(); mid.tracks.append(tr); tr.append(mido.Message("program_change",channel=ch,program=pr,time=0)); last=0
    for a,on,k,v in sorted(ev.get(ch,[])):
        tr.append(mido.Message("note_on" if on else "note_off",channel=ch,note=k,velocity=v,time=a-last)); last=a
mid.save(f"{H}/backing.mid")
subprocess.run(["fluidsynth","-ni","-g","0.7","-r","48000","-F",f"{H}/backing.wav","/usr/share/sounds/sf2/FluidR3_GM.sf2",f"{H}/backing.mid"],check=True,capture_output=True)
json.dump({"E":E,"off":OFF,"end":round(end*E+2.2,3),"moras":ms,"credit":NAME},open(f"{H}/timeline.json","w"),ensure_ascii=False)
print("end",end*E+2.2)
