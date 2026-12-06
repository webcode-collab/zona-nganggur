import os
import json
import asyncio
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_long_20261206_072338.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_long_20261206_072338.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_long_20261206_072338.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1920
HEIGHT = 1080
FPS = 15
TOTAL_DUR = 224.520

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body, html {
    margin: 0; padding: 0; width: 1920px; height: 1080px;
    overflow: hidden; background: #070913; font-family: system-ui, -apple-system, sans-serif;
  }
  #stage {
    width: 1920px; height: 1080px; position: relative;
  }
  canvas {
    display: block; width: 1920px; height: 1080px;
  }
  .hud {
    position: absolute; bottom: 80px; left: 120px; right: 120px;
    display: flex; flex-direction: column; gap: 16px; z-index: 10;
    pointer-events: none;
  }
  .badge-row {
    display: flex; align-items: center; gap: 16px;
  }
  .pill {
    background: linear-gradient(135deg, #6366f1, #a855f7); color: #fff;
    padding: 8px 24px; border-radius: 9999px; font-weight: 700; font-size: 20px;
    letter-spacing: 2px; text-transform: uppercase; box-shadow: 0 0 30px rgba(99, 102, 241, 0.4);
  }
  .tag {
    color: #38bdf8; font-weight: 600; font-size: 22px; letter-spacing: 3px;
    text-transform: uppercase;
  }
  .headline {
    color: #f8fafc; font-size: 64px; font-weight: 800; line-height: 1.1;
    text-shadow: 0 4px 30px rgba(0,0,0,0.8);
    display: flex; gap: 16px; flex-wrap: wrap;
  }
  .word {
    display: inline-block; opacity: 0; transform: translateY(20px);
    transition: opacity 0.3s ease, transform 0.3s ease;
  }
  .word.active {
    opacity: 1; transform: translateY(0);
  }
  .progress-container {
    position: absolute; top: 40px; left: 120px; right: 120px;
    display: flex; gap: 8px; z-index: 10;
  }
  .progress-segment {
    flex: 1; height: 6px; background: rgba(255, 255, 255, 0.15);
    border-radius: 3px; overflow: hidden; position: relative;
  }
  .progress-fill {
    position: absolute; top: 0; left: 0; bottom: 0; width: 0%;
    background: #38bdf8;
  }
  .progress-segment.active .progress-fill {
    background: #a855f7;
  }
  .brand {
    position: absolute; top: 60px; right: 120px; font-size: 24px; font-weight: 900;
    color: rgba(255,255,255,0.4); letter-spacing: 4px; z-index: 10; text-transform: uppercase;
  }
</style>
</head>
<body>
<div id="stage">
  <div class="progress-container" id="progressContainer"></div>
  <div class="brand">Yak Bayak</div>
  <canvas id="canvas" width="1920" height="1080"></canvas>
  <div class="hud">
    <div class="badge-row">
      <div class="pill">Chrono-Lock</div>
      <div class="tag" id="tagEl"></div>
    </div>
    <div class="headline" id="headlineEl"></div>
  </div>
</div>

<script>
const timeline = __TIMELINE_DATA__;
const canvas = document.getElementById('canvas');
const ctx = canvas.getContext('2d');
const tagEl = document.getElementById('tagEl');
const headlineEl = document.getElementById('headlineEl');
const progressContainer = document.getElementById('progressContainer');

// Build progress bars
timeline.forEach((seg, idx) => {
  const segDiv = document.createElement('div');
  segDiv.className = 'progress-segment';
  segDiv.id = 'pseg-' + idx;
  const fill = document.createElement('div');
  fill.className = 'progress-fill';
  fill.id = 'pfill-' + idx;
  segDiv.appendChild(fill);
  progressContainer.appendChild(segDiv);
});

let currentSegIndex = -1;
let cachedWords = [];

function renderAtTime(t) {
  let seg = timeline.find(s => t >= s.start && t < s.end);
  if (!seg && t >= timeline[timeline.length - 1].end) {
    seg = timeline[timeline.length - 1];
  }
  if (!seg) return;

  const segProgress = (t - seg.start) / (seg.end - seg.start);

  // Update Progress bars
  timeline.forEach((s, idx) => {
    const pseg = document.getElementById('pseg-' + idx);
    const pfill = document.getElementById('pfill-' + idx);
    if (t > s.end) {
      pseg.classList.remove('active');
      pfill.style.width = '100%';
    } else if (t >= s.start && t <= s.end) {
      pseg.classList.add('active');
      pfill.style.width = (segProgress * 100) + '%';
    } else {
      pseg.classList.remove('active');
      pfill.style.width = '0%';
    }
  });

  // Update HUD text if segment changed
  if (seg.index !== currentSegIndex) {
    currentSegIndex = seg.index;
    tagEl.innerText = seg.tag || '';
    headlineEl.innerHTML = '';
    cachedWords = seg.headline.split(' ').map(w => {
      const span = document.createElement('span');
      span.className = 'word';
      span.innerText = w;
      headlineEl.appendChild(span);
      return span;
    });
  }

  // Animate words progressively
  const wordCount = cachedWords.length;
  const activeWordIdx = Math.floor(segProgress * (wordCount + 1));
  cachedWords.forEach((span, idx) => {
    if (idx < activeWordIdx) {
      span.classList.add('active');
    } else {
      span.classList.remove('active');
    }
  });

  // Draw rich visual scene
  drawScene(seg.index, segProgress, t);
}

function drawScene(index, p, t) {
  ctx.clearRect(0, 0, 1920, 1080);
  
  // Background gradient based on scene type
  const bgGrad = ctx.createLinearGradient(0, 0, 1920, 1080);
  const themeMod = index % 5;
  if (themeMod === 0) {
    bgGrad.addColorStop(0, '#0f0c29');
    bgGrad.addColorStop(0.5, '#302b63');
    bgGrad.addColorStop(1, '#24243e');
  } else if (themeMod === 1) {
    bgGrad.addColorStop(0, '#141e30');
    bgGrad.addColorStop(1, '#243b55');
  } else if (themeMod === 2) {
    bgGrad.addColorStop(0, '#2b580c');
    bgGrad.addColorStop(1, '#687515');
  } else if (themeMod === 3) {
    bgGrad.addColorStop(0, '#43cea2');
    bgGrad.addColorStop(1, '#185a9d');
  } else {
    bgGrad.addColorStop(0, '#833ab4');
    bgGrad.addColorStop(0.5, '#fd1d1d');
    bgGrad.addColorStop(1, '#fcb045');
  }
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0, 0, 1920, 1080);

  // Procedural visual elements based on index
  ctx.save();
  const sceneType = index % 10;
  
  if (sceneType === 0) {
    // Cosmic horizon & Thinker silhouette
    ctx.fillStyle = 'rgba(255,255,255,0.05)';
    for(let i=0; i<50; i++) {
      let cx = (Math.sin(i*99 + t)*960) + 960;
      let cy = (Math.cos(i*33)*540) + 540;
      let r = (i % 5) + 2;
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI*2); ctx.fill();
    }
    // Glowing orb
    let orbGrad = ctx.createRadialGradient(960, 540, 10, 960, 540, 300);
    orbGrad.addColorStop(0, 'rgba(168, 85, 247, 0.8)');
    orbGrad.addColorStop(1, 'transparent');
    ctx.fillStyle = orbGrad;
    ctx.beginPath(); ctx.arc(960, 540, 300, 0, Math.PI*2); ctx.fill();
  } else if (sceneType === 1) {
    // Rain-streaked window / fog
    ctx.strokeStyle = 'rgba(255,255,255,0.2)';
    ctx.lineWidth = 3;
    for(let i=0; i<30; i++) {
      let rx = (i * 73) % 1920;
      let ry = ((i * 131) + (t * 200)) % 1080;
      ctx.beginPath(); ctx.moveTo(rx, ry); ctx.lineTo(rx - 10, ry + 80); ctx.stroke();
    }
  } else if (sceneType === 2) {
    // Glowing neural web
    ctx.strokeStyle = 'rgba(56, 189, 248, 0.4)';
    ctx.lineWidth = 2;
    for(let i=0; i<20; i++) {
      let x1 = 960 + Math.sin(t + i) * 400;
      let y1 = 540 + Math.cos(t * 0.8 + i) * 300;
      let x2 = 960 + Math.cos(t * 1.2 + i) * 500;
      let y2 = 540 + Math.sin(t * 0.5 + i) * 400;
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
      ctx.fillStyle = '#a855f7';
      ctx.beginPath(); ctx.arc(x1, y1, 6, 0, Math.PI*2); ctx.fill();
    }
  } else if (sceneType === 3) {
    // Rotating clockwork gears
    ctx.translate(960, 540);
    ctx.rotate(t * 0.5);
    ctx.strokeStyle = 'rgba(255, 215, 0, 0.6)';
    ctx.lineWidth = 12;
    ctx.beginPath(); ctx.arc(0, 0, 200, 0, Math.PI*2); ctx.stroke();
    for(let i=0; i<8; i++) {
      ctx.rotate(Math.PI / 4);
      ctx.fillRect(180, -10, 40, 20);
    }
  } else if (sceneType === 4) {
    // Ascending light staircase
    ctx.strokeStyle = 'rgba(255,255,255,0.3)';
    ctx.lineWidth = 6;
    for(let i=0; i<10; i++) {
      let sx = 400 + i * 120;
      let sy = 800 - i * 60;
      ctx.strokeRect(sx, sy, 100, 20);
    }
  } else if (sceneType === 5) {
    // Ocean wave reflections
    ctx.strokeStyle = 'rgba(56, 189, 248, 0.5)';
    ctx.lineWidth = 4;
    for(let i=0; i<15; i++) {
      ctx.beginPath();
      for(let x=0; x<1920; x+=20) {
        let y = 600 + i * 30 + Math.sin(x * 0.01 + t * 3 + i) * 20;
        if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.stroke();
    }
  } else if (sceneType === 6) {
    // Protective orbit shield
    ctx.strokeStyle = 'rgba(168, 85, 247, 0.6)';
    ctx.lineWidth = 8;
    ctx.beginPath(); ctx.ellipse(960, 540, 400, 200, t, 0, Math.PI*2); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(960, 540, 200, 400, -t, 0, Math.PI*2); ctx.stroke();
  } else if (sceneType === 7) {
    // Hourglass particles
    ctx.fillStyle = 'rgba(255, 215, 0, 0.7)';
    for(let i=0; i<60; i++) {
      let px = 960 + (Math.sin(i * 55 + t * 5) * (300 - Math.abs(i - 30) * 8));
      let py = 200 + (i * 12);
      ctx.beginPath(); ctx.arc(px, py, 4, 0, Math.PI*2); ctx.fill();
    }
  } else if (sceneType === 8) {
    // Compass & light rays
    ctx.strokeStyle = 'rgba(255,255,255,0.4)';
    ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(960, 540, 250, 0, Math.PI*2); ctx.stroke();
    for(let i=0; i<12; i++) {
      let angle = i * (Math.PI / 6) + t;
      ctx.beginPath();
      ctx.moveTo(960 + Math.cos(angle)*220, 540 + Math.sin(angle)*220);
      ctx.lineTo(960 + Math.cos(angle)*280, 540 + Math.sin(angle)*280);
      ctx.stroke();
    }
  } else {
    // Expanding focus rings
    for(let i=0; i<5; i++) {
      let r = ((t * 150 + i * 100) % 800);
      let alpha = 1 - (r / 800);
      ctx.strokeStyle = 'rgba(56, 189, 248, ' + alpha + ')';
      ctx.lineWidth = 6;
      ctx.beginPath(); ctx.arc(960, 540, r, 0, Math.PI*2); ctx.stroke();
    }
  }

  ctx.restore();
}
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        print(f"Error: Timeline file not found at {TIMELINE_PATH}")
        return

    with open(TIMELINE_PATH, 'r') as f:
        timeline_data = json.load(f)

    html_content = HTML_TEMPLATE.replace('__TIMELINE_DATA__', json.dumps(timeline_data))
    html_path = "/tmp/stage.html"
    with open(html_path, 'w') as f:
        f.write(html_content)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    cmd = [
        FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.02:d={TOTAL_DUR+1:.2f}",
        "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4
    ]

    import subprocess
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path}")

        total_frames = int(TOTAL_DUR * FPS)
        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"window.renderAtTime({t:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)
            if i % 50 == 0:
                print(f"Rendered frame {i}/{total_frames} ({t:.2f}s)")

        await browser.close()

    proc.stdin.close()
    proc.wait()
    print(f"Successfully rendered video to {OUTPUT_MP4}")

if __name__ == '__main__':
    asyncio.run(main())