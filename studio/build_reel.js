// Usage: node build_reel.js <reelDir> <out.mp4>
// Reads <reelDir>/audio/durations.json, lays the lines end to end, renders reel.html
// frame by frame (30fps) with Playwright, mixes the narration (+ a buzzer on l4), encodes H.264.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');

(async () => {
  const [dir, out] = process.argv.slice(2);
  const FPS = 30, GAP = 0.12, TAIL = 0.3;
  const durs = JSON.parse(fs.readFileSync(path.join(dir, 'audio/durations.json'), 'utf8'));
  let t = 0; const TL = [];
  for (const d of durs) { TL.push({ id: d.id, start: +t.toFixed(3), dur: d.dur + GAP }); t += d.dur + GAP; }
  const total = t + TAIL;
  fs.writeFileSync(path.join(dir, 'timeline.json'), JSON.stringify(TL, null, 1));

  const frames = path.join(dir, 'frames'); fs.rmSync(frames, { recursive: true, force: true }); fs.mkdirSync(frames);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.addInitScript(tl => { window.TIMELINE = tl; }, TL);
  await page.goto('file://' + path.resolve(dir, 'reel.html'));
  await page.evaluate(() => document.fonts.ready);
  const n = Math.ceil(total * FPS);
  for (let i = 0; i < n; i++) {
    await page.evaluate(tt => window.setT(tt), Math.min(i / FPS, t - 0.001));
    if (i === 0) await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(frames, String(i).padStart(5, '0') + '.jpg'), type: 'jpeg', quality: 92 });
  }
  await browser.close();

  // audio: each line delayed to its start; buzzer at l4
  const args = ['-y'];
  const filt = [];
  TL.forEach((s, k) => { args.push('-i', path.join(dir, 'audio', s.id + '.wav')); filt.push(`[${k}:a]adelay=${Math.round(s.start * 1000)}:all=1[a${k}]`); });
  const l4 = TL.find(s => s.id === 'l4');
  args.push('-f', 'lavfi', '-i', 'sine=frequency=180:duration=0.35:sample_rate=48000');
  const bz = TL.length;
  filt.push(`[${bz}:a]volume=0.25,adelay=${Math.max(0, Math.round(l4.start * 1000) - 150)}:all=1[bz]`);
  filt.push(TL.map((_, k) => `[a${k}]`).join('') + `[bz]amix=inputs=${TL.length + 1}:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[mix]`);
  const wav = path.join(dir, 'mix.wav');
  execFileSync('ffmpeg', [...args, '-filter_complex', filt.join(';'), '-map', '[mix]', '-t', String(total), '-ar', '48000', wav], { stdio: 'ignore' });
  execFileSync('ffmpeg', ['-y', '-framerate', String(FPS), '-i', path.join(frames, '%05d.jpg'), '-i', wav,
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '19', '-r', String(FPS),
    '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], { stdio: 'ignore' });
  console.log('done', out, total.toFixed(2) + 's', n + ' frames');
})();
