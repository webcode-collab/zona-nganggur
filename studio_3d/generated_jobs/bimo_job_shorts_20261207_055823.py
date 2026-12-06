import os
import sys
import json
import asyncio
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261207_055823.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261207_055823.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261207_055823.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 90.720

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@400;700;900&display=swap');
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: #0D1B2A;
    font-family: 'Montserrat', sans-serif;
  }
  canvas {
    display: block;
    width: 1080px;
    height: 1920px;
  }
</style>
</head>
<body>
<canvas id="stage" width="1080" height="1920"></canvas>
<script>
const timeline = __TIMELINE_JSON__;
const totalDur = __TOTAL_DUR__;
const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');

const C_NAVY = '#0D1B2A';
const C_CORAL = '#FF6B6B';
const C_MINT = '#4ECDC4';
const C_SKY = '#45B7D1';
const C_WHITE = '#FFFFFF';

function getSegment(t) {
  for (let s of timeline) {
    if (t >= s.start && t < s.end) return s;
  }
  return timeline[timeline.length - 1];
}

window.renderAtTime = function(t) {
  const seg = getSegment(t);
  const segDur = seg.end - seg.start;
  const segProgress = Math.max(0, Math.min(1, (t - seg.start) / segDur));
  const globalProgress = Math.max(0, Math.min(1, t / totalDur));
  const idx = seg.index;

  // Background
  ctx.fillStyle = C_NAVY;
  ctx.fillRect(0, 0, 1080, 1920);

  // Parallax background elements
  ctx.save();
  if (idx % 4 === 0) {
    // Hourglass / sand theme
    ctx.fillStyle = C_SKY;
    ctx.globalAlpha = 0.15;
    ctx.beginPath();
    ctx.arc(540, 960, 400 + Math.sin(t*2)*20, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    ctx.save();
    ctx.fillStyle = C_CORAL;
    ctx.beginPath();
    ctx.moveTo(440, 600); ctx.lineTo(640, 600); ctx.lineTo(590, 960); ctx.lineTo(490, 960); ctx.closePath();
    ctx.fill();
    ctx.fillStyle = C_MINT;
    let sandHeight = 360 * (1 - segProgress);
    ctx.fillRect(490, 960 - sandHeight, 100, sandHeight);
    ctx.restore();

  } else if (idx % 4 === 1) {
    // Geometric hills & exclamation
    ctx.fillStyle = C_SKY;
    ctx.beginPath();
    ctx.moveTo(0, 1200);
    ctx.bezierCurveTo(300, 1000, 700, 1400, 1080, 1100);
    ctx.lineTo(1080, 1920); ctx.lineTo(0, 1920);
    ctx.closePath();
    ctx.fill();

    ctx.fillStyle = C_CORAL;
    let scalePulse = 1 + Math.sin(segProgress * Math.PI * 4) * 0.05;
    ctx.save();
    ctx.translate(540, 800);
    ctx.scale(scalePulse, scalePulse);
    ctx.fillRect(-40, -180, 80, 240);
    ctx.beginPath();
    ctx.arc(0, 100, 45, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

  } else if (idx % 4 === 2) {
    // Blocks & arrow
    ctx.fillStyle = C_CORAL;
    let slideOffset = Math.sin(segProgress * Math.PI) * 50;
    ctx.fillRect(200 - slideOffset, 700, 250, 250);
    ctx.fillStyle = C_SKY;
    ctx.fillRect(500 + slideOffset, 800, 300, 300);

    ctx.fillStyle = C_MINT;
    ctx.beginPath();
    ctx.moveTo(700, 500); ctx.lineTo(400, 500); ctx.lineTo(450, 440);
    ctx.moveTo(400, 500); ctx.lineTo(450, 560);
    ctx.lineWidth = 20;
    ctx.strokeStyle = C_MINT;
    ctx.stroke();

  } else {
    // Mammoth skeleton / night sky lines
    ctx.strokeStyle = C_MINT;
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.moveTo(300, 900); ctx.lineTo(780, 900);
    ctx.moveTo(380, 900); ctx.lineTo(340, 1200);
    ctx.moveTo(700, 900); ctx.lineTo(740, 1200);
    ctx.moveTo(450, 900); ctx.lineTo(400, 650); ctx.lineTo(650, 650); ctx.lineTo(600, 900);
    ctx.stroke();
  }

  // Top Progress Bar
  ctx.fillStyle = 'rgba(255,255,255,0.2)';
  ctx.fillRect(0, 0, 1080, 12);
  ctx.fillStyle = C_MINT;
  ctx.fillRect(0, 0, 1080 * globalProgress, 12);

  // Segment Progress Bar Container
  let segBarWidth = 1040 / timeline.length;
  for (let i = 0; i < timeline.length; i++) {
    let bx = 20 + i * (segBarWidth + 4);
    ctx.fillStyle = 'rgba(255,255,255,0.3)';
    ctx.fillRect(bx, 30, segBarWidth, 6);
    if (i <= idx) {
      ctx.fillStyle = C_CORAL;
      let p = (i === idx) ? segProgress : 1;
      ctx.fillRect(bx, 30, segBarWidth * p, 6);
    }
  }

  // Badge
  ctx.fillStyle = C_CORAL;
  ctx.fillRect(60, 60, 260, 50);
  ctx.fillStyle = C_NAVY;
  ctx.font = '700 22px Montserrat';
  ctx.fillText("YAK BAYAK • FLAT", 85, 93);

  // Safe Zone Card for text
  ctx.fillStyle = 'rgba(13, 27, 42, 0.85)';
  ctx.fillRect(60, 1450, 960, 320);

  // Tag
  ctx.fillStyle = C_MINT;
  ctx.font = '700 24px Montserrat';
  ctx.fillText(seg.tag.toUpperCase(), 100, 1515);

  // Headline
  ctx.fillStyle = C_WHITE;
  ctx.font = '900 54px Montserrat';
  let words = seg.headline.split(' ');
  let line = '';
  let ly = 1590;
  for(let n = 0; n < words.length; n++) {
    let testLine = line + words[n] + ' ';
    if (ctx.measureText(testLine).width > 880 && n > 0) {
      ctx.fillText(line, 100, ly);
      line = words[n] + ' ';
      ly += 65;
    } else {
      line = testLine;
    }
  }
  ctx.fillText(line, 100, ly);
};
</script>
</body>
</html>
"""

async def main():
    if not os.path.exists(TIMELINE_PATH):
        print(f"Timeline path not found: {TIMELINE_PATH}")
        sys.exit(1)

    with open(TIMELINE_PATH, "r") as f:
        timeline_data = json.load(f)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    html_path = os.path.abspath("stage.html")
    
    filled_html = (HTML_TEMPLATE
                   .replace("__TIMELINE_JSON__", json.dumps(timeline_data))
                   .replace("__TOTAL_DUR__", str(TOTAL_DUR)))
    
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(filled_html)

    cmd = [
        FFMPEG_BIN, "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-r", str(FPS),
        "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi",
        "-i", f"anoisesrc=color=brown:amplitude=0.02:d={TOTAL_DUR+1:.2f}",
        "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "ultrafast",
        "-crf", "22",
        "-c:a", "aac",
        "-b:a", "160k",
        "-shortest",
        OUTPUT_MP4
    ]

    proc = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path}")

        total_frames = int(TOTAL_DUR * FPS)
        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"window.renderAtTime({t:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)
            await proc.stdin.drain()

        await browser.close()

    proc.stdin.close()
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        print(f"FFmpeg error:\n{stderr.decode('utf-8', errors='ignore')}")
        sys.exit(proc.returncode)
    else:
        print(f"Successfully rendered video to {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())