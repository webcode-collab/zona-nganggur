import os
import json
import asyncio
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261207_110024.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261207_110024.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261207_110024.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 100.968

HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;600;700&family=JetBrains+Mono:wght@400;700&display=swap');
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background: #F8F6F0;
    color: #111111;
    font-family: 'Space Grotesk', sans-serif;
    overflow: hidden;
    position: relative;
  }
  canvas {
    display: block;
    position: absolute;
    top: 0;
    left: 0;
    width: 1080px;
    height: 1920px;
  }
  .header {
    position: absolute;
    top: 60px;
    left: 80px;
    right: 80px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    z-index: 10;
  }
  .brand {
    font-family: 'JetBrains Mono', monospace;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 2px;
    text-transform: uppercase;
    color: #111111;
  }
  .badge {
    background: #111111;
    color: #F8F6F0;
    padding: 8px 16px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 1px;
    text-transform: uppercase;
  }
  .progress-container {
    position: absolute;
    top: 130px;
    left: 80px;
    right: 80px;
    height: 4px;
    background: #E5E2D9;
    display: flex;
    gap: 6px;
    z-index: 10;
  }
  .progress-segment {
    flex: 1;
    height: 100%;
    background: #D1CEC5;
    position: relative;
    overflow: hidden;
  }
  .progress-fill {
    position: absolute;
    top: 0;
    left: 0;
    height: 100%;
    width: 0%;
    background: #111111;
  }
  .progress-fill.active {
    background: #FACC15;
  }
  .caption-box {
    position: absolute;
    bottom: 220px;
    left: 80px;
    right: 80px;
    min-height: 240px;
    background: #F8F6F0;
    border: 3px solid #111111;
    padding: 40px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    box-shadow: 10px 10px 0px #111111;
    z-index: 10;
  }
  .tag-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 18px;
    font-weight: 700;
    text-transform: uppercase;
    color: #777777;
    margin-bottom: 12px;
    letter-spacing: 1.5px;
  }
  .headline-text {
    font-size: 46px;
    font-weight: 700;
    line-height: 1.2;
    color: #111111;
  }
</style>
</head>
<body>
  <div class="header">
    <div class="brand">Yak Bayak</div>
    <div class="badge" id="badge-text">MINIMALIST</div>
  </div>
  <div class="progress-container" id="progress-container"></div>
  
  <canvas id="c" width="1080" height="1920"></canvas>

  <div class="caption-box">
    <div class="tag-label" id="tag-label">SOCIAL BIAS</div>
    <div class="headline-text" id="headline-text">Loading...</div>
  </div>

<script>
const timeline = TIMELINE_DATA_PLACEHOLDER;
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');

const progressContainer = document.getElementById('progress-container');
timeline.forEach((seg, i) => {
  const segDiv = document.createElement('div');
  segDiv.className = 'progress-segment';
  const fillDiv = document.createElement('div');
  fillDiv.className = 'progress-fill';
  fillDiv.id = 'prog-fill-' + i;
  segDiv.appendChild(fillDiv);
  progressContainer.appendChild(segDiv);
});

function renderAtTime(t) {
  let currentSeg = timeline[0];
  let segIdx = 0;
  for (let i = 0; i < timeline.length; i++) {
    if (t >= timeline[i].start && t <= timeline[i].end) {
      currentSeg = timeline[i];
      segIdx = i;
      break;
    }
    if (t > timeline[i].end) {
      currentSeg = timeline[i];
      segIdx = i;
    }
  }

  document.getElementById('tag-label').innerText = currentSeg.tag || "MINIMALIST";
  document.getElementById('headline-text').innerText = currentSeg.headline || "";

  for (let i = 0; i < timeline.length; i++) {
    const fill = document.getElementById('prog-fill-' + i);
    const s = timeline[i];
    const dur = s.end - s.start;
    if (i < segIdx) {
      fill.style.width = '100%';
      fill.className = 'progress-fill';
    } else if (i === segIdx) {
      const elapsed = Math.max(0, t - s.start);
      const pct = Math.min(100, (elapsed / dur) * 100);
      fill.style.width = pct + '%';
      fill.className = 'progress-fill active';
    } else {
      fill.style.width = '0%';
      fill.className = 'progress-fill';
    }
  }

  ctx.clearRect(0, 0, 1080, 1920);

  ctx.fillStyle = '#F8F6F0';
  ctx.fillRect(0, 0, 1080, 1920);

  ctx.strokeStyle = '#EAE6DD';
  ctx.lineWidth = 1;
  for (let x = 80; x < 1080; x += 120) {
    ctx.beginPath();
    ctx.moveTo(x, 200);
    ctx.lineTo(x, 1300);
    ctx.stroke();
  }

  const localT = t - currentSeg.start;
  const progress = Math.max(0, Math.min(1, (t - currentSeg.start) / (currentSeg.end - currentSeg.start)));

  ctx.save();
  ctx.translate(540, 750);

  const styleMod = segIdx % 6;

  if (styleMod === 0) {
    // Speech bubble closing tightly
    const scaleBubble = 1 + Math.sin(localT * 3) * 0.05;
    ctx.scale(scaleBubble, scaleBubble);
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 8;
    ctx.fillStyle = '#FFFFFF';
    ctx.beginPath();
    ctx.roundRect(-250, -200, 500, 350, 40);
    ctx.fill();
    ctx.stroke();

    // Tail
    ctx.beginPath();
    ctx.moveTo(-50, 150);
    ctx.lineTo(-100, 250);
    ctx.lineTo(0, 150);
    ctx.fill();
    ctx.stroke();

    // Internal text lines collapsing
    ctx.fillStyle = '#111111';
    const squeeze = Math.max(0, 150 - localT * 30);
    ctx.fillRect(-180, -100, 360 + squeeze, 20);
    ctx.fillRect(-180, -40, 260 + squeeze, 20);
    
    // Amber accent
    ctx.fillStyle = '#FACC15';
    ctx.beginPath();
    ctx.arc(180, -100, 20 + Math.sin(localT * 8) * 5, 0, Math.PI * 2);
    ctx.fill();

  } else if (styleMod === 1) {
    // Human profile with glowing amber gear
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 8;
    ctx.beginPath();
    // Head outline
    ctx.arc(0, -120, 100, 0, Math.PI * 2);
    ctx.stroke();
    // Shoulders
    ctx.beginPath();
    ctx.arc(0, 300, 250, Math.PI, 0);
    ctx.stroke();

    // Gear inside head
    ctx.save();
    ctx.translate(0, -120);
    ctx.rotate(localT * 1.5);
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 6;
    ctx.fillStyle = '#FACC15';
    ctx.beginPath();
    ctx.arc(0, 0, 50, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    
    // Gear teeth
    for (let i = 0; i < 8; i++) {
      ctx.rotate(Math.PI / 4);
      ctx.fillRect(-10, -65, 20, 25);
    }
    ctx.restore();

  } else if (styleMod === 2) {
    // Row of identical tokens, one turning away
    const count = 5;
    const spacing = 120;
    const startX = -((count - 1) * spacing) / 2;

    for (let i = 0; i < count; i++) {
      ctx.save();
      const xPos = startX + i * spacing;
      const isSpecial = (i === 2);
      const yOffset = isSpecial ? Math.sin(localT * 4) * -20 : 0;
      
      ctx.translate(xPos, yOffset);

      if (isSpecial) {
        ctx.fillStyle = '#FACC15';
      } else {
        ctx.fillStyle = '#FFFFFF';
      }

      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 6;

      ctx.beginPath();
      ctx.arc(0, 0, 45, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      // Token core detail
      ctx.fillStyle = '#111111';
      ctx.beginPath();
      ctx.arc(isSpecial ? 10 : 0, 0, 15, 0, Math.PI * 2);
      ctx.fill();

      ctx.restore();
    }

  } else if (styleMod === 3) {
    // Concentric soundwaves fading outward into amber center
    const maxR = 350;
    const rings = 6;
    for (let i = 0; i < rings; i++) {
      const r = ((localT * 80 + i * 60) % maxR);
      const alpha = 1 - (r / maxR);
      ctx.strokeStyle = `rgba(17, 17, 17, ${alpha})`;
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.arc(0, 0, r, 0, Math.PI * 2);
      ctx.stroke();
    }

    // Amber center
    ctx.fillStyle = '#FACC15';
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.arc(0, 0, 40 + Math.sin(localT * 6) * 10, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

  } else if (styleMod === 4) {
    // Pendulum swinging across minimal grid
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 6;
    
    // Anchor
    ctx.beginPath();
    ctx.arc(0, -350, 15, 0, Math.PI * 2);
    ctx.fillStyle = '#111111';
    ctx.fill();

    const angle = Math.sin(localT * 3) * 0.8;
    const len = 400;
    const bobX = Math.sin(angle) * len;
    const bobY = -350 + Math.cos(angle) * len;

    // String
    ctx.beginPath();
    ctx.moveTo(0, -350);
    ctx.lineTo(bobX, bobY);
    ctx.stroke();

    // Bob
    ctx.fillStyle = '#FACC15';
    ctx.beginPath();
    ctx.arc(bobX, bobY, 45, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

  } else {
    // Expanding minimal geometric node matrix
    const nodes = 6;
    const radius = 250;
    
    for (let i = 0; i < nodes; i++) {
      const theta = (i / nodes) * Math.PI * 2 + localT * 0.5;
      const x = Math.cos(theta) * radius;
      const y = Math.sin(theta) * radius;

      // Connecting lines to center
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(x, y);
      ctx.stroke();

      // Node circle
      ctx.fillStyle = (i === 0) ? '#FACC15' : '#FFFFFF';
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.arc(x, y, 35, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }

    // Center node
    ctx.fillStyle = '#111111';
    ctx.beginPath();
    ctx.arc(0, 0, 50, 0, Math.PI * 2);
    ctx.fill();
  }

  ctx.restore();
}
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        raise FileNotFoundError(f"Timeline JSON not found at {TIMELINE_PATH}")
    
    with open(TIMELINE_PATH, 'r') as f:
        timeline_data = json.load(f)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    html_path = os.path.abspath("stage.html")
    
    final_html = HTML_TEMPLATE.replace("TIMELINE_DATA_PLACEHOLDER", json.dumps(timeline_data))
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(final_html)

    cmd = [
        FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.02:d={TOTAL_DUR+1:.2f}",
        "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4
    ]

    print(f"Launching FFmpeg: {' '.join(cmd)}")
    proc = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path}")

        total_frames = int(TOTAL_DUR * FPS)
        print(f"Rendering {total_frames} frames at {FPS} FPS...")

        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"renderAtTime({t:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)
            await proc.stdin.drain()
            if i % 90 == 0:
                print(f"Progress: frame {i}/{total_frames} ({t:.2f}s)")

        await browser.close()

    if proc.stdin:
        proc.stdin.close()
    await proc.wait()
    
    if os.path.exists(html_path):
        os.remove(html_path)

    print(f"Successfully rendered minimalist motion graphics video to {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())