// Usage: node build_song.js <songDir> <out.mp4> [--sheet sheet.png]
// Renders <songDir>/video.html driven by timeline.json at 30fps, mixes vocal.wav + backing.wav.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
(async () => {
  const [dir, out, flag, sheet] = process.argv.slice(2);
  const FPS = 30;
  const TL = JSON.parse(fs.readFileSync(path.join(dir, 'timeline.json'), 'utf8'));
  const total = TL.end + 0.9;
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.addInitScript(tl => { window.TIMELINE = tl; }, TL);
  await page.goto('file://' + path.resolve(dir, 'video.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(500);
  if (flag === '--sheet') {   // one frame per line (mid-line) + frame 0 + end
    const ts = [0, ...TL.lines.map(l => (l.start + l.end) / 2), TL.end + 0.5];
    const shots = [];
    for (const t of ts) { await page.evaluate(tt => window.setT(tt), t); shots.push((await page.screenshot({ type: 'png' })).toString('base64')); }
    await page.setViewportSize({ width: 1080 * 4, height: 1920 * 3 });
    await page.setContent(`<body style="margin:0;display:flex;flex-wrap:wrap;width:${1080*4}px">${shots.map((s,i)=>`<div style="position:relative"><img src="data:image/png;base64,${s}" width=1080><div style="position:absolute;left:80px;top:230px;width:770px;height:1210px;outline:4px solid red"></div><div style="position:absolute;left:10px;top:10px;font:60px sans-serif;background:#fff">${ts[i].toFixed(1)}</div></div>`).join('')}</body>`);
    await page.screenshot({ path: sheet, fullPage: true });
    await browser.close(); return;
  }
  const frames = path.join(dir, 'frames'); fs.rmSync(frames, { recursive: true, force: true }); fs.mkdirSync(frames);
  const n = Math.ceil(total * FPS);
  for (let i = 0; i < n; i++) {
    await page.evaluate(tt => window.setT(tt), i / FPS);
    await page.screenshot({ path: path.join(frames, String(i).padStart(5, '0') + '.jpg'), type: 'jpeg', quality: 92 });
  }
  await browser.close();
  const wav = path.join(dir, 'mix.wav');
  execFileSync('ffmpeg', ['-y', '-i', path.join(dir, 'vocal.wav'), '-i', path.join(dir, 'backing.wav'), '-filter_complex',
    '[0:a]aresample=48000,highpass=f=90,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,aecho=0.8:0.5:60|120:0.18|0.10,volume=1.6[v];' +
    '[1:a]aresample=48000,volume=0.55[b];[v][b]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[m]',
    '-map', '[m]', '-t', String(total), '-ar', '48000', wav], { stdio: 'ignore' });
  execFileSync('ffmpeg', ['-y', '-framerate', String(FPS), '-i', path.join(frames, '%05d.jpg'), '-i', wav,
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '19', '-r', String(FPS),
    '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], { stdio: 'ignore' });
  console.log('done', out, total.toFixed(2) + 's', n + ' frames');
})();
