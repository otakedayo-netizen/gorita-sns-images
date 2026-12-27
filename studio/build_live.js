// Usage: node build_live.js <dir> <out.mp4> [--sheet sheet.png]
// Overlays <dir>/overlay.html (transparent, driven by timeline.json) on <dir>/seg/bg.mp4, mixes voice + bgm.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
(async () => {
  const [dir, out, flag, sheet] = process.argv.slice(2);
  const FPS = 30, TL = JSON.parse(fs.readFileSync(path.join(dir, 'timeline.json'), 'utf8')), total = TL.end;
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.addInitScript(tl => { window.TIMELINE = tl; }, TL);
  await page.goto('file://' + path.resolve(dir, 'overlay.html'));
  await page.evaluate(() => document.fonts.ready); await page.waitForTimeout(500);
  const frames = path.join(dir, 'frames'); fs.rmSync(frames, { recursive: true, force: true }); fs.mkdirSync(frames);
  const ts = flag === '--sheet' ? (process.argv[6] ? process.argv[6].split(',').map(Number) : null) || [0.2, ...TL.lines.map(l => (l.start + l.end) / 2), TL.end - 0.2] : null;
  const n = ts ? ts.length : Math.ceil(total * FPS);
  let prev = null, prevFile = null;
  for (let i = 0; i < n; i++) {   // reuse the last frame while the overlay is not moving
    const html = await page.evaluate(tt => { window.setT(tt); return document.getElementById('stage').innerHTML.replace(/scale\(([\d.]+)\)/g, (_, v) => `scale(${(+v).toFixed(3)})`); }, ts ? ts[i] : i / FPS);
    const f = path.join(frames, String(i).padStart(5, '0') + '.png');
    if (html === prev) fs.copyFileSync(prevFile, f);
    else await page.screenshot({ path: f, omitBackground: true });
    prev = html; prevFile = f;
  }
  await browser.close();
  const bg = path.join(dir, 'seg', 'bg.mp4');
  if (ts) {  // contact sheet: overlay each sampled frame on the background at that time
    const tiles = ts.map((t, i) => { const o = path.join(frames, `sheet${i}.png`);
      execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-ss', String(t), '-i', bg, '-i', path.join(frames, String(i).padStart(5, '0') + '.png'),
        '-filter_complex', '[0:v][1:v]overlay,drawbox=x=80:y=230:w=770:h=1210:color=red:t=4', '-frames:v', '1', o]); return o; });
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...tiles.flatMap(t => ['-i', t]), '-filter_complex',
      `${tiles.map((_, i) => `[${i}:v]scale=540:960[t${i}]`).join(';')};${tiles.map((_, i) => `[t${i}]`).join('')}xstack=inputs=${tiles.length}:layout=${tiles.map((_, i) => `${(i % 4) * 540}_${Math.floor(i / 4) * 960}`).join('|')}:fill=white`,
      '-frames:v', '1', sheet]); console.log('sheet', sheet); return;
  }
  const premix = path.join(dir, 'seg', 'mix.wav');
  if (fs.existsSync(premix)) {   // songs come with a finished mix
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', bg, '-framerate', String(FPS), '-i', path.join(frames, '%05d.png'), '-i', premix,
      '-filter_complex', '[0:v][1:v]overlay=shortest=1,format=yuv420p[v]', '-map', '[v]', '-map', '2:a', '-t', String(total), '-c:v', 'libx264', '-crf', '20',
      '-preset', 'medium', '-r', String(FPS), '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', out]);
    console.log('done', out, total + 's', n + ' frames'); return;
  }
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', bg, '-framerate', String(FPS), '-i', path.join(frames, '%05d.png'),
    '-i', path.join(dir, 'seg', 'voice.wav'), '-i', path.join(dir, 'seg', 'bgm.wav'), '-i', path.join(dir, 'seg', 'fx.wav'), '-filter_complex',
    '[0:v][1:v]overlay=shortest=1,format=yuv420p[v];' +
    '[2:a]highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,volume=1.5[n];' +
    `[3:a]volume=0.16,afade=t=out:st=${(total - 1).toFixed(2)}:d=1[b];[4:a]volume=0.55[f];[n][b][f]amix=inputs=3:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[a]`,
    '-map', '[v]', '-map', '[a]', '-t', String(total), '-c:v', 'libx264', '-crf', '19', '-preset', 'medium', '-r', String(FPS),
    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', out]);
  console.log('done', out, total + 's', n + ' frames');
})();
