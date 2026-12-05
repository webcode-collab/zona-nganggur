import os, json, asyncio, subprocess
from playwright.async_api import async_playwright

TIMELINE_JSON_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261205_202838.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_us_shorts_20261205_202838.mp3"
OUTPUT_MP4_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/quiet_mind_shorts_20261205_202838.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH, HEIGHT, FPS, TOTAL_DUR = 1080, 1920, 24, 30.192

with open(TIMELINE_JSON_PATH, "r", encoding="utf-8") as f:
    timeline = json.load(f)

html_path = TIMELINE_JSON_PATH + ".html"
html = '''<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#090d16;color:#f8fafc;font-family:'DejaVu Sans',Arial,sans-serif;overflow:hidden}
#wrap{width:1080px;height:1920px;position:relative;background:radial-gradient(circle at 50% 40%,#131c31,#070a12 80%)}
canvas{position:absolute;inset:0}
#hud{position:absolute;top:60px;left:80px;right:80px;display:flex;justify-content:space-between;font-size:20px;letter-spacing:3px;color:#38bdf8;font-weight:700}
#bar{position:absolute;top:105px;left:80px;right:80px;height:4px;background:rgba(255,255,255,.12)}
#fill{height:100%;width:0;background:linear-gradient(90deg,#38bdf8,#fbbf24)}
#txt{position:absolute;bottom:160px;left:90px;right:90px;text-align:center}
#tag{font-size:18px;letter-spacing:4px;color:#38bdf8;font-weight:800;margin-bottom:14px}
#head{font-size:48px;font-weight:800;line-height:1.25;text-shadow:0 6px 24px rgba(0,0,0,.8)}
</style></head><body><div id="wrap"><canvas id="c" width="1080" height="1920"></canvas>
<div id="hud"><span id="act">CHAPTER I</span><span id="pct">0%</span></div><div id="bar"><div id="fill"></div></div>
<div id="txt"><div id="tag">REFLECTION</div><div id="head">...</div></div></div>
<script>
const TL = __TIMELINE_JSON__;
const DUR = 30.192, W = 1080, H = 1920;
const ctx = document.getElementById('c').getContext('2d');
window.renderAtTime = function(t) {
  const p = Math.min(1, Math.max(0, t / DUR));
  let cur = TL[TL.length - 1];
  for (const s of TL) if (t >= s.start && t <= s.end) { cur = s; break; }
  document.getElementById('act').innerText = 'CHAPTER ' + cur.act;
  document.getElementById('pct').innerText = Math.round(p * 100) + '%';
  document.getElementById('fill').style.width = (p * 100) + '%';
  document.getElementById('tag').innerText = cur.tag || 'INSIGHT';
  document.getElementById('head').innerText = cur.headline || '';
  ctx.clearRect(0, 0, W, H);
  const cx = W / 2, cy = H / 2 - 60;
  for (let i = 0; i < 6; i++) {
    ctx.beginPath();
    ctx.arc(cx, cy, 70 + i * 36 + Math.sin(t * 2 + i) * 10, 0, Math.PI * 2);
    ctx.strokeStyle = i % 2 === 0 ? 'rgba(56,189,248,0.28)' : 'rgba(251,191,36,0.2)';
    ctx.lineWidth = 3;
    ctx.stroke();
  }
  ctx.beginPath();
  ctx.arc(cx, cy, 26 + Math.sin(t * 3) * 5, 0, Math.PI * 2);
  ctx.fillStyle = cur.act === 3 ? '#fbbf24' : '#38bdf8';
  ctx.fill();
};
</script></body></html>'''.replace("__TIMELINE_JSON__", json.dumps(timeline))

with open(html_path, "w", encoding="utf-8") as f:
    f.write(html)

async def run():
    total_frames = int(TOTAL_DUR * FPS)
    cmd = [
        FFMPEG_BIN, "-y",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(FPS), "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.022:d={TOTAL_DUR + 2:.2f}",
        "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k", "-shortest", OUTPUT_MP4_PATH
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        await page.goto("file://" + os.path.abspath(html_path).replace("\\", "/"))
        await page.wait_for_function("typeof window.renderAtTime === 'function'")
        for i in range(total_frames):
            await page.evaluate(f"window.renderAtTime({i / FPS})")
            proc.stdin.write(await page.screenshot(type="png"))
        await browser.close()
    proc.stdin.close()
    proc.wait()

asyncio.run(run())
