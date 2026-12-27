#!/bin/bash
# lead + harmony up front, band ducked under the voice, gentle master
cd "$(dirname "$0")"; T=$(python3 -c "import json;print(json.load(open('timeline.json'))['end'])")
ffmpeg -y -loglevel error -i lead.wav -i harm.wav -i backing.wav -filter_complex "
[0:a]aformat=channel_layouts=stereo,highpass=f=110,equalizer=f=3000:t=q:w=1:g=4,acompressor=threshold=-24dB:ratio=4:attack=4:release=90:makeup=5,asplit=3[l][lk][ld];
[ld]adelay=197|296,volume=0.16,lowpass=f=4500[dly];
[1:a]aformat=channel_layouts=stereo,highpass=f=160,acompressor=threshold=-26dB:ratio=4:makeup=4,adelay=14|24,volume=0.42[h];
[2:a]volume=0.42,equalizer=f=2500:t=q:w=1.2:g=-4[b];[b][lk]sidechaincompress=threshold=0.05:ratio=3:attack=8:release=140[bd];
[l]volume=1.5[lv];[lv][dly][h][bd]amix=inputs=4:normalize=0:duration=longest,alimiter=limit=0.9,loudnorm=I=-14:TP=-1.5:LRA=7,afade=t=out:st=$(python3 -c "print($T-.7)"):d=0.7[m]" -map "[m]" -t $T -ar 48000 seg/mix.wav
