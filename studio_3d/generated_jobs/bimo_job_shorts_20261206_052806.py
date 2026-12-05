import os
import json
import asyncio
import subprocess
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261206_052806.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261206_052806.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261206_052806.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 24
TOTAL_DUR = 100.656

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body, html {
    margin: 0; padding: 0; width: 1080px; height: 1920px;
    background: #090d16; overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  }
  canvas {
    position: absolute; top: 0; left: 0; width: 1080px; height: 1920px;
  }
  .hud {
    position: absolute; top: 0; left: 0; width: 1080px; height: 1920px;
    box-sizing: border-box; padding: 60px 80px; pointer-events: none;
    display: flex; flex-direction: column; justify-content: space-between;
  }
  .top-bar {
    display: flex; flex-direction: column; gap: 20px;
  }
  .progress-container {
    display: flex; gap: 6px; width: 100%; height: 6px;
  }
  .progress-segment {
    flex: 1; background: rgba(255,255,255,0.15); border-radius: 3px; overflow: hidden;
  }
  .progress-fill {
    width: 0%; height: 100%; background: #00ff88; transition: width 0.1s linear;
  }
  .header-row {
    display: flex; justify-content: space-between; align-items: center;
  }
  .badge {
    background: rgba(0, 255, 136, 0.15); border: 2px solid #00ff88; color: #00ff88;
    padding: 10px 24px; font-size: 20px; font-weight: 800; letter-spacing: 3px;
    border-radius: 30px; text-transform: uppercase;
    box-shadow: 0 0 20px rgba(0,255,136,0.2);
  }
  .tag {
    color: #00ff88; font-size: 24px; font-weight: 700; letter-spacing: 5px;
    text-transform: uppercase; text-shadow: 0 0 10px rgba(0,255,136,0.4);
  }
  .bottom-box {
    position: absolute; bottom: 290px; left: 80px; right: 80px;
    display: flex; flex-direction: column; align-items: center; text-align: center;
  }
  .headline {
    color: #ffffff; font-size: 58px; font-weight: 900; line-height: 1.25;
    letter-spacing: 2px; text-transform: uppercase;
    text-shadow: 0 4px 30px rgba(0,0,0,0.8), 0 0 20px rgba(0,255,136,0.3);
  }
</style>
</head>
<body>
  <canvas id="canvas" width="1080" height="1920"></canvas>
  <div class="hud">
    <div class="top-bar">
      <div class="progress-container" id="progContainer"></div>
      <div class="header-row">
        <div class="badge">YAK BAYAK</div>
        <div class="tag" id="tagEl"></div>
      </div>
    </div>
    <div class="bottom-box">
      <div class="headline" id="headlineEl"></div>
    </div>
  </div>

<script>
const timeline = __TIMELINE_JSON__;
const canvas = document.getElementById('canvas');
const ctx = canvas.getContext('2d');

const progContainer = document.getElementById('progContainer');
timeline.forEach(() => {
  const seg = document.createElement('div');
  seg.className = 'progress-segment';
  seg.innerHTML = '<div class="progress-fill"></div>';
  progContainer.appendChild(seg);
});
const progressFills = document.querySelectorAll('.progress-fill');

// Particle background dust
const particles = [];
for(let i=0; i<80; i++) {
  particles.push({
    x: Math.random() * 1080,
    y: Math.random() * 1920,
    size: Math.random() * 3 + 1,
    speedY: (Math.random() - 0.5) * 0.8,
    speedX: (Math.random() - 0.5) * 0.8,
    alpha: Math.random() * 0.7 + 0.2
  });
}

function renderAtTime(t) {
  // Find active segment
  let activeIndex = 0;
  let currentSeg = timeline[0];
  for(let i=0; i<timeline.length; i++) {
    if(t >= timeline[i].start && t <= timeline[i].end) {
      activeIndex = i;
      currentSeg = timeline[i];
      break;
    }
    if(t > timeline[i].end) {
      activeIndex = i;
      currentSeg = timeline[i];
    }
  }

  // Update HUD
  document.getElementById('tagEl').innerText = currentSeg.tag || "";
  document.getElementById('headlineEl').innerText = currentSeg.headline || "";

  progressFills.forEach((fill, idx) => {
    const s = timeline[idx];
    const dur = s.end - s.start;
    if(t < s.start) fill.style.width = '0%';
    else if(t > s.end) fill.style.width = '100%';
    else fill.style.width = ((t - s.start) / dur * 100) + '%';
  });

  // Clear & Background
  ctx.clearRect(0, 0, 1080, 1920);
  
  // Slate gradient background
  let bgGrad = ctx.createLinearGradient(0, 0, 1080, 1920);
  bgGrad.addColorStop(0, '#0f172a');
  bgGrad.addColorStop(1, '#05070a');
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0, 0, 1080, 1920);

  // Draw ambient particles
  ctx.save();
  for(let p of particles) {
    p.y += p.speedY;
    p.x += p.speedX;
    if(p.y < 0) p.y = 1920;
    if(p.y > 1920) p.y = 0;
    if(p.x < 0) p.x = 1080;
    if(p.x > 1080) p.x = 0;

    ctx.fillStyle = `rgba(0, 255, 136, ${p.alpha * 0.4})`;
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  // Procedural visual modes mapped across 18 scenes (activeIndex % 10)
  const mode = activeIndex % 10;
  const localT = t - currentSeg.start;
  const segDur = currentSeg.end - currentSeg.start;
  const progress = Math.min(Math.max(localT / segDur, 0), 1);

  ctx.save();
  
  // Global center translate for modular drawings
  ctx.translate(540, 960);

  if (mode === 0) {
    // 0: Cosmic horizon & thinker silhouette
    ctx.strokeStyle = '#00ff88';
    ctx.lineWidth = 3;
    ctx.beginPath();
    for(let i=-5; i<=5; i++) {
      let yOffset = i * 60 + (localT * 20) % 60;
      ctx.moveTo(-400, yOffset);
      ctx.lineTo(400, yOffset);
    }
    ctx.stroke();

    // Human silhouette wireframe
    ctx.fillStyle = '#00ff88';
    ctx.beginPath();
    ctx.arc(0, -200, 70, 0, Math.PI * 2); // head
    ctx.fill();
    ctx.fillRect(-60, -100, 120, 250); // torso
    
    // Spiderweb cracks
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, -100);
    ctx.lineTo(120, 50);
    ctx.lineTo(220, 20);
    ctx.moveTo(0, -50);
    ctx.lineTo(-150, 100);
    ctx.stroke();

  } else if (mode === 1) {
    // 1: Brain & geometric puzzle pieces
    let scaleZoom = 1 + Math.sin(localT * 3) * 0.05;
    ctx.scale(scaleZoom, scaleZoom);
    
    // Skull outline
    ctx.strokeStyle = '#00ff88';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.arc(0, -50, 220, Math.PI, Math.PI * 2);
    ctx.lineTo(180, 250);
    ctx.quadraticCurveTo(0, 320, -180, 250);
    ctx.closePath();
    ctx.stroke();

    // Frantic puzzle polygons
    for(let i=0; i<12; i++) {
      let angle = (i / 12) * Math.PI * 2 + localT * 2;
      let dist = 100 + Math.sin(i + localT * 5) * 40;
      let px = Math.cos(angle) * dist;
      let py = Math.sin(angle) * dist - 50;
      ctx.fillStyle = i % 2 === 0 ? 'rgba(0,255,136,0.3)' : 'rgba(255,255,255,0.2)';
      ctx.strokeStyle = '#00ff88';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.rect(px - 25, py - 25, 50, 50);
      ctx.fill();
      ctx.stroke();
    }

  } else if (mode === 2) {
    // 2: Glass cube shattering into shards
    let shatterProg = progress;
    ctx.rotate(localT * 0.5);
    for(let i=0; i<8; i++) {
      let angle = (i / 8) * Math.PI * 2;
      let offset = shatterProg * 250;
      let sx = Math.cos(angle) * offset;
      let sy = Math.sin(angle) * offset;
      
      ctx.save();
      ctx.translate(sx, sy);
      ctx.rotate(shatterProg * i);
      ctx.strokeStyle = '#00ff88';
      ctx.fillStyle = 'rgba(0,255,136,0.1)';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.rect(-60, -60, 120, 120);
      ctx.fill();
      ctx.stroke();
      ctx.restore();
    }

  } else if (mode === 3) {
    // 3: Neon casino slot machine reels
    ctx.strokeStyle = '#00ff88';
    ctx.lineWidth = 6;
    ctx.strokeRect(-300, -200, 600, 400);

    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 80px monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    
    let num1 = Math.floor((localT * 15) + 3) % 10;
    let num2 = Math.floor((localT * 18) + 7) % 10;
    let num3 = Math.floor((localT * 12) + 2) % 10;
    
    ctx.fillText(`${num1}   ${num2}   ${num3}`, 0, 0);

  } else if (mode === 4) {
    // 4: Primitive stick figure in dark forest
    ctx.strokeStyle = '#00ff88';
    ctx.lineWidth = 4;
    
    // Trees
    for(let i=-3; i<=3; i++) {
      let tx = i * 140;
      ctx.beginPath();
      ctx.moveTo(tx, 400);
      ctx.lineTo(tx, -400);
      ctx.stroke();
    }

    // Stick figure running
    let runOffset = Math.sin(localT * 10) * 30;
    ctx.beginPath();
    ctx.arc(runOffset, -100, 30, 0, Math.PI * 2); // head
    ctx.moveTo(runOffset, -70);
    ctx.lineTo(runOffset, 50); // body
    ctx.moveTo(runOffset, 50);
    ctx.lineTo(runOffset - 30, 180); // leg 1
    ctx.moveTo(runOffset, 50);
    ctx.lineTo(runOffset + 30, 180); // leg 2
    ctx.stroke();

  } else if (mode === 5) {
    // 5: Vibrant emerald berries turning into dark silhouettes
    for(let i=0; i<6; i++) {
      let bx = (i - 2.5) * 100;
      let by = Math.sin(i + localT) * 40;
      
      ctx.fillStyle = progress > 0.5 ? '#111827' : '#00ff88';
      ctx.strokeStyle = '#00ff88';
      ctx.lineWidth = 3;
      
      ctx.beginPath();
      ctx.arc(bx, by, 45, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }

  } else if (mode === 6) {
    // 6: Rotating clockwork gears
    ctx.strokeStyle = '#00ff88';
    ctx.lineWidth = 4;
    
    for(let dir of [-1, 1]) {
      ctx.save();
      ctx.rotate(localT * dir * 1.5);
      ctx.beginPath();
      ctx.arc(0, 0, 180, 0, Math.PI * 2);
      ctx.stroke();
      
      for(let g=0; g<8; g++) {
        let ga = (g / 8) * Math.PI * 2;
        ctx.beginPath();
        ctx.moveTo(Math.cos(ga) * 160, Math.sin(ga) * 160);
        ctx.lineTo(Math.cos(ga) * 200, Math.sin(ga) * 200);
        ctx.stroke();
      }
      ctx.restore();
    }

  } else if (mode === 7) {
    // 7: Ascending light staircase
    ctx.strokeStyle = '#00ff88';
    ctx.lineWidth = 4;
    
    for(let i=0; i<8; i++) {
      let stairX = (i - 4) * 80;
      let stairY = (4 - i) * 80 - Math.sin(localT + i) * 20;
      ctx.strokeRect(stairX, stairY, 70, 20);
    }

  } else if (mode === 8) {
    // 8: Hourglass particles
    ctx.strokeStyle = '#00ff88';
    ctx.lineWidth = 4;
    
    ctx.beginPath();
    ctx.moveTo(-150, -300);
    ctx.lineTo(150, -300);
    ctx.lineTo(0, 0);
    ctx.lineTo(150, 300);
    ctx.lineTo(-150, 300);
    ctx.lineTo(0, 0);
    ctx.lineTo(-150, -300);
    ctx.stroke();

    // Falling sand dots
    for(let p=0; p<20; p++) {
      let py = ((localT * 200 + p * 30) % 300);
      let px = (Math.random() - 0.5) * (py * 0.5);
      ctx.fillStyle = '#00ff88';
      ctx.fillRect(px, py, 6, 6);
    }

  } else {
    // 9: Expanding focus rings
    for(let r=1; r<=5; r++) {
      let ringRadius = (localT * 150 + r * 80) % 600;
      let alpha = 1 - (ringRadius / 600);
      ctx.strokeStyle = `rgba(0, 255, 136, ${alpha})`;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(0, 0, ringRadius, 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  ctx.restore();
}
</script>
</body>
</html>
"""

async def main():
    timeline = json.load(open(TIMELINE_PATH))
    html_content = HTML_TEMPLATE.replace("__TIMELINE_JSON__", json.dumps(timeline))
    
    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    html_path = "/tmp/yak_bayak_stage.html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print("Launching Playwright...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox", "--disable-setuid-sandbox"])
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        await page.goto(f"file://{html_path}")

        total_frames = int(TOTAL_DUR * FPS)
        print(f"Rendering {total_frames} frames at {FPS} FPS...")

        ffmpeg_cmd = [
            FFMPEG_BIN, "-y",
            "-f", "image2pipe",
            "-r", str(FPS),
            "-i", "-",
            "-i", AUDIO_PATH,
            "-filter_complex", "[1:a]volume=1.0[a1];anullsrc=r=44100:cl=stereo[a_silent];[a_silent]volume=0.02[a2];[a1][a2]amix=inputs=2:duration=first[aout]",
            "-map", "0:v",
            "-map", "[aout]",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "18",
            "-preset", "fast",
            "-shortest",
            OUTPUT_MP4
        ]

        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        for frame_idx in range(total_frames):
            t = frame_idx / FPS
            await page.evaluate(f"renderAtTime({t})")
            png_bytes = await page.screenshot(type="png")
            proc.stdin.write(png_bytes)
            if frame_idx % 50 == 0:
                print(f"Rendered frame {frame_idx}/{total_frames} (t={t:.2f}s)")

        proc.stdin.close()
        proc.wait()
        await browser.close()

    print(f"Successfully generated video at: {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())