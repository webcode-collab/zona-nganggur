import os
import json
import asyncio
import subprocess
import math
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261206_051526.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261206_051526.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261206_051526.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 24
TOTAL_DUR = 100.632

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body, html {
    margin: 0;
    padding: 0;
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: #05020a;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  }
  #canvas {
    width: 1080px;
    height: 1920px;
    position: absolute;
    top: 0;
    left: 0;
  }
  .hud {
    position: absolute;
    top: 0;
    left: 0;
    width: 1080px;
    height: 1920px;
    box-sizing: border-box;
    padding: 80px 60px;
    pointer-events: none;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .progress-container {
    display: flex;
    gap: 8px;
    width: 100%;
  }
  .progress-segment {
    flex: 1;
    height: 6px;
    background: rgba(255, 255, 255, 0.2);
    border-radius: 3px;
    overflow: hidden;
    position: relative;
  }
  .progress-fill {
    position: absolute;
    top: 0;
    left: 0;
    height: 100%;
    width: 0%;
    background: #00ffcc;
  }
  .header-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 20px;
  }
  .brand {
    font-size: 28px;
    font-weight: 900;
    color: #ffffff;
    letter-spacing: 4px;
    text-transform: uppercase;
    text-shadow: 0 0 10px rgba(0, 255, 204, 0.6);
  }
  .tag-badge {
    background: rgba(180, 0, 255, 0.3);
    border: 2px solid #b400ff;
    padding: 8px 20px;
    border-radius: 20px;
    font-size: 22px;
    font-weight: 700;
    color: #00ffcc;
    letter-spacing: 2px;
    text-transform: uppercase;
    box-shadow: 0 0 15px rgba(180, 0, 255, 0.4);
  }
  .footer-area {
    margin-bottom: 220px;
    display: flex;
    flex-direction: column;
    gap: 15px;
  }
  .headline {
    font-size: 64px;
    font-weight: 900;
    color: #ffffff;
    line-height: 1.1;
    text-transform: uppercase;
    letter-spacing: 2px;
    text-shadow: 0 0 30px rgba(0, 255, 204, 0.5), 0 4px 10px rgba(0, 0, 0, 0.8);
    max-width: 900px;
  }
</style>
</head>
<body>
<canvas id="canvas" width="1080" height="1920"></canvas>
<div class="hud">
  <div class="progress-container" id="progressContainer"></div>
  <div class="header-row">
    <div class="brand">YAK BAYAK</div>
    <div class="tag-badge" id="tagBadge">HIDDEN HABIT</div>
  </div>
  <div class="footer-area">
    <div class="headline" id="headlineText">Rehearsing Fake Arguments</div>
  </div>
</div>

<script>
const segments = __SEGMENTS_JSON__;
const canvas = document.getElementById('canvas');
const ctx = canvas.getContext('2d');

const progressContainer = document.getElementById('progressContainer');
const tagBadge = document.getElementById('tagBadge');
const headlineText = document.getElementById('headlineText');

// Build progress bars
segments.forEach((seg, i) => {
  const segDiv = document.createElement('div');
  segDiv.className = 'progress-segment';
  const fillDiv = document.createElement('div');
  fillDiv.className = 'progress-fill';
  fillDiv.id = 'prog_fill_' + i;
  segDiv.appendChild(fillDiv);
  progressContainer.appendChild(segDiv);
});

// Seeded random for deterministic particles
function pseudoRandom(seed) {
  const x = Math.sin(seed++) * 10000;
  return x - Math.floor(x);
}

const particles = [];
for(let i=0; i<120; i++) {
  particles.push({
    x: pseudoRandom(i*3) * 1080,
    y: pseudoRandom(i*3+1) * 1920,
    vx: (pseudoRandom(i*3+2) - 0.5) * 2,
    vy: (pseudoRandom(i*7) - 0.5) * 2,
    size: pseudoRandom(i*5) * 4 + 1,
    color: i % 2 === 0 ? '#00ffcc' : '#b400ff'
  });
}

function renderAtTime(t) {
  // Find active segment
  let activeIndex = 0;
  for(let i=0; i<segments.length; i++) {
    if(t >= segments[i].start && t <= segments[i].end) {
      activeIndex = i;
      break;
    }
    if(t > segments[segments.length-1].end) {
      activeIndex = segments.length - 1;
    }
  }

  const seg = segments[activeIndex];
  const segDur = seg.end - seg.start;
  const segLocalT = Math.max(0, Math.min(segDur, t - seg.start));
  const segProgress = segDur > 0 ? segLocalT / segDur : 0;

  // Update HUD DOM elements
  tagBadge.innerText = seg.tag;
  headlineText.innerText = seg.headline;

  for(let i=0; i<segments.length; i++) {
    const fill = document.getElementById('prog_fill_' + i);
    if(fill) {
      if(i < activeIndex) fill.style.width = '100%';
      else if(i === activeIndex) fill.style.width = (segProgress * 100) + '%';
      else fill.style.width = '0%';
    }
  }

  // Clear background
  ctx.fillStyle = '#05020a';
  ctx.fillRect(0, 0, 1080, 1920);

  // Draw background grid / cyberpunk aesthetics
  ctx.save();
  ctx.strokeStyle = 'rgba(180, 0, 255, 0.08)';
  ctx.lineWidth = 2;
  const gridSize = 80;
  const gridOffset = (t * 20) % gridSize;
  for(let x=0; x<=1080; x+=gridSize) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, 1920);
    ctx.stroke();
  }
  for(let y=gridOffset; y<=1920; y+=gridSize) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(1080, y);
    ctx.stroke();
  }
  ctx.restore();

  // Draw ambient particles
  particles.forEach((p, idx) => {
    p.x += p.vx;
    p.y += p.vy;
    if(p.x < 0) p.x = 1080;
    if(p.x > 1080) p.x = 0;
    if(p.y < 0) p.y = 1920;
    if(p.y > 1920) p.y = 0;

    ctx.fillStyle = p.color;
    ctx.globalAlpha = 0.6 + 0.4 * Math.sin(t * 3 + idx);
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
    ctx.fill();
  });
  ctx.globalAlpha = 1.0;

  // Scene-specific generative graphics based on activeIndex
  const cx = 540;
  const cy = 960;

  ctx.save();
  switch(activeIndex) {
    case 0: // Rehearsing Fake Arguments
      // Pacing wireframe human silhouette + thought bubbles
      ctx.strokeStyle = '#00ffcc';
      ctx.lineWidth = 4;
      let walkX = cx + Math.sin(segLocalT * 4) * 80;
      // Head
      ctx.beginPath(); ctx.arc(walkX, cy - 200, 50, 0, Math.PI*2); ctx.stroke();
      // Body
      ctx.beginPath(); ctx.moveTo(walkX, cy - 150); ctx.lineTo(walkX, cy + 100); ctx.stroke();
      // Arms
      ctx.beginPath(); ctx.moveTo(walkX - 40, cy - 50); ctx.lineTo(walkX + 40, cy - 30); ctx.stroke();
      // Legs
      ctx.beginPath(); ctx.moveTo(walkX, cy + 100); ctx.lineTo(walkX - 50, cy + 300); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(walkX, cy + 100); ctx.lineTo(walkX + 50, cy + 300); ctx.stroke();
      
      // Thought bubbles popping
      for(let i=0; i<3; i++) {
        let bx = walkX + 100 + i * 80;
        let by = cy - 300 - i * 80 - (segLocalT * 20) % 60;
        ctx.fillStyle = 'rgba(0, 255, 204, 0.2)';
        ctx.strokeStyle = '#00ffcc';
        ctx.beginPath(); ctx.arc(bx, by, 30 + i*10, 0, Math.PI*2); ctx.fill(); ctx.stroke();
      }
      break;

    case 1: // Broadcasting Your Life
      // Floating TV in deep space with glowing eyes
      ctx.strokeStyle = '#b400ff';
      ctx.lineWidth = 6;
      ctx.strokeRect(cx - 250, cy - 250, 500, 350);
      ctx.fillStyle = 'rgba(0, 255, 204, 0.1)';
      ctx.fillRect(cx - 250, cy - 250, 500, 350);
      
      for(let i=0; i<12; i++) {
        let angle = i * (Math.PI / 6) + t;
        let ex = cx + Math.cos(angle) * 150;
        let ey = cy - 75 + Math.sin(angle) * 80;
        ctx.fillStyle = '#ff0055';
        ctx.beginPath(); ctx.arc(ex, ey, 15, 0, Math.PI*2); ctx.fill();
        ctx.fillStyle = '#ffffff';
        ctx.beginPath(); ctx.arc(ex, ey, 5, 0, Math.PI*2); ctx.fill();
      }
      break;

    case 2: // The Phantom Audience
      // Stadium of shadow spectators leaning forward
      for(let row=0; row<6; row++) {
        let rowY = cy - 400 + row * 120;
        let count = 8 + row * 2;
        for(let col=0; col<count; col++) {
          let colX = 100 + col * (880 / count);
          let pulse = Math.sin(t * 5 + row + col);
          ctx.fillStyle = row % 2 === 0 ? 'rgba(0, 255, 204, 0.3)' : 'rgba(180, 0, 255, 0.3)';
          ctx.beginPath(); ctx.arc(colX, rowY + pulse * 10, 25 + row * 4, 0, Math.PI*2); ctx.fill();
        }
      }
      break;

    case 3: // Wired For Tribes
      // Campfire to Neural Network
      let progressVal = segProgress;
      for(let i=0; i<20; i++) {
        let nx = cx + Math.cos(i * 1.5 + t * 2) * (100 + progressVal * 300);
        let ny = cy + Math.sin(i * 1.2 - t) * (100 + progressVal * 300);
        ctx.strokeStyle = progressVal > 0.5 ? '#00ffcc' : '#ff7700';
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(nx, ny); ctx.stroke();
        ctx.fillStyle = '#ffffff';
        ctx.beginPath(); ctx.arc(nx, ny, 8, 0, Math.PI*2); ctx.fill();
      }
      break;

    case 4: // Invisible Crowd
      // Neon street with giant camera lens overhead
      ctx.strokeStyle = '#00ffcc';
      ctx.lineWidth = 5;
      // Person
      ctx.strokeRect(cx - 40, cy - 100, 80, 300);
      // Lens overhead
      ctx.beginPath(); ctx.arc(cx, cy - 400, 180, 0, Math.PI*2); ctx.stroke();
      ctx.beginPath(); ctx.arc(cx, cy - 400, 100, 0, Math.PI*2); ctx.stroke();
      // Laser scan beam
      ctx.fillStyle = 'rgba(0, 255, 204, 0.15)';
      ctx.beginPath();
      ctx.moveTo(cx - 180, cy - 400);
      ctx.lineTo(cx - 80, cy + 200);
      ctx.lineTo(cx + 80, cy + 200);
      ctx.lineTo(cx + 180, cy - 400);
      ctx.closePath();
      ctx.fill();
      break;

    case 5: // Instant Posture Shift
      // Spine snapping upright with vertical laser grid
      ctx.strokeStyle = '#ff0055';
      ctx.lineWidth = 6;
      ctx.beginPath();
      for(let y = -250; y <= 250; y += 30) {
        let bend = segProgress > 0.3 ? 0 : Math.sin(y * 0.1) * 50;
        ctx.lineTo(cx + bend, cy + y);
      }
      ctx.stroke();
      // Laser grid
      let laserY = cy - 400 + (segLocalT * 400) % 800;
      ctx.strokeStyle = '#00ffcc';
      ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(100, laserY); ctx.lineTo(980, laserY); ctx.stroke();
      break;

    case 6: // Starring In Movies
      // Coffee mug with golden lens flares and film strip
      ctx.strokeStyle = '#ffaa00';
      ctx.lineWidth = 6;
      ctx.strokeRect(cx - 100, cy - 50, 200, 300);
      // Lens flare circles
      for(let i=0; i<5; i++) {
        ctx.fillStyle = 'rgba(255, 170, 0, ' + (0.2 + i*0.1) + ')';
        ctx.beginPath(); ctx.arc(cx - 300 + i * 150, cy - 250 + i * 80, 20 + i * 15, 0, Math.PI*2); ctx.fill();
      }
      break;

    case 7: // Invisible Director
      // Giant translucent hand with puppet strings
      ctx.strokeStyle = '#b400ff';
      ctx.lineWidth = 4;
      // Hand representation
      ctx.strokeRect(cx - 150, cy - 500, 300, 150);
      // Strings
      for(let i=-2; i<=2; i++) {
        ctx.beginPath();
        ctx.moveTo(cx + i * 50, cy - 350);
        ctx.lineTo(cx + i * 30, cy + 200);
        ctx.stroke();
      }
      // Silhouette
      ctx.fillStyle = 'rgba(180, 0, 255, 0.2)';
      ctx.fillRect(cx - 60, cy + 200, 120, 300);
      break;

    case 8: // Hyperactive Agency
      // Brain scan synapses firing with question marks
      for(let i=0; i<30; i++) {
        let bx = cx + (pseudoRandom(i*9) - 0.5) * 500;
        let by = cy + (pseudoRandom(i*9+1) - 0.5) * 500;
        ctx.fillStyle = i % 2 === 0 ? '#ff0055' : '#ffaa00';
        ctx.beginPath(); ctx.arc(bx, by, 12, 0, Math.PI*2); ctx.fill();
        
        ctx.font = '32px sans-serif';
        ctx.fillStyle = '#ffffff';
        ctx.fillText('?', bx - 10, by + 10);
      }
      break;

    case 9: // Draining Energy
      // Battery icon draining
      ctx.strokeStyle = '#00ffcc';
      ctx.lineWidth = 8;
      ctx.strokeRect(cx - 150, cy - 250, 300, 500);
      ctx.strokeRect(cx - 40, cy - 300, 80, 50);
      
      let fillHeight = 460 * (1 - segProgress);
      ctx.fillStyle = segProgress > 0.7 ? '#ff0055' : '#00ffcc';
      ctx.fillRect(cx - 130, cy + 230 - fillHeight, 260, fillHeight);
      break;

    case 10: // Phantom Embarrassment
      // Hand hesitating, shadowy hands blocking
      ctx.fillStyle = '#00ffcc';
      ctx.beginPath(); ctx.arc(cx, cy, 60, 0, Math.PI*2); ctx.fill();
      
      for(let i=0; i<8; i++) {
        let angle = i * (Math.PI / 4);
        let hx = cx + Math.cos(angle) * (200 + segProgress * 100);
        let hy = cy + Math.sin(angle) * (200 + segProgress * 100);
        ctx.strokeStyle = 'rgba(255, 0, 85, 0.7)';
        ctx.lineWidth = 10;
        ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(hx + 80, hy + 80); ctx.stroke();
      }
      break;

    case 11: // Renting Headspace
      // Empty theatre auditorium, spotlight on vacant chair
      ctx.fillStyle = 'rgba(255, 255, 255, 0.15)';
      ctx.beginPath();
      ctx.moveTo(cx, cy - 600);
      ctx.lineTo(cx - 300, cy + 500);
      ctx.lineTo(cx + 300, cy + 500);
      ctx.closePath();
      ctx.fill();
      
      // Chair
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 6;
      ctx.strokeRect(cx - 50, cy + 300, 100, 150);
      break;

    case 12: // Turn Off Cameras
      // Security monitor screens smashing
      for(let i=0; i<4; i++) {
        let sx = cx + (i % 2 === 0 ? -220 : 20);
        let sy = cy + (i < 2 ? -300 : 50);
        ctx.strokeStyle = '#00ffcc';
        ctx.lineWidth = 4;
        ctx.strokeRect(sx, sy, 200, 200);
        
        // Smash lines
        ctx.strokeStyle = '#ff0055';
        ctx.beginPath();
        ctx.moveTo(sx, sy); ctx.lineTo(sx + 200, sy + 200);
        ctx.moveTo(sx + 200, sy); ctx.lineTo(sx, sy + 200);
        ctx.stroke();
      }
      break;

    case 13: // True Freedom
      // Single human figure amidst neon pink particle dust
      ctx.strokeStyle = '#ff00aa';
      ctx.lineWidth = 5;
      // Figure
      ctx.beginPath(); ctx.arc(cx, cy - 100, 40, 0, Math.PI*2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(cx, cy - 60); ctx.lineTo(cx, cy + 150); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(cx - 50, cy + 50); ctx.lineTo(cx + 50, cy + 50); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(cx, cy + 150); ctx.lineTo(cx - 40, cy + 300); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(cx, cy + 150); ctx.lineTo(cx + 40, cy + 300); ctx.stroke();
      break;

    case 14: // Nobody Is Watching
      // Two people back to back with private bubbles
      for(let dir of [-1, 1]) {
        let px = cx + dir * 150;
        ctx.strokeStyle = '#00ffcc';
        ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(px, cy, 120, 0, Math.PI*2); ctx.stroke();
        ctx.fillStyle = 'rgba(0, 255, 204, 0.1)';
        ctx.fill();
      }
      break;

    case 15: // End The Performance
      // Theatrical stage curtain dropping with shockwave
      ctx.fillStyle = '#ff0055';
      let curtainDrop = segProgress * 1200;
      ctx.fillRect(0, 0, 1080, curtainDrop);
      
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 10;
      ctx.beginPath(); ctx.arc(cx, cy, segProgress * 600, 0, Math.PI*2); ctx.stroke();
      break;

    case 16: // Drop The Script
      // Digital manuscript dissolving into butterflies
      for(let i=0; i<25; i++) {
        let bx = cx + (pseudoRandom(i*11) - 0.5) * 600;
        let by = cy + 300 - (segProgress * 800 * pseudoRandom(i*13));
        ctx.fillStyle = '#ffaa00';
        ctx.beginPath();
        ctx.ellipse(bx, by, 20, 10, i, 0, Math.PI*2);
        ctx.fill();
      }
      break;

    case 17: // Subscribe Now
      // Kinetic typography Yak Bayak pulsing rings
      for(let i=1; i<=4; i++) {
        ctx.strokeStyle = i % 2 === 0 ? '#00ffcc' : '#ffaa00';
        ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(cx, cy, i * 120 + Math.sin(t * 5) * 20, 0, Math.PI*2); ctx.stroke();
      }
      ctx.font = '900 80px sans-serif';
      ctx.fillStyle = '#ffffff';
      ctx.textAlign = 'center';
      ctx.fillText('YAK BAYAK', cx, cy + 20);
      break;
  }
  ctx.restore();
}
</script>
</body>
</html>
"""

def generate_video():
    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    
    with open(TIMELINE_PATH, "r") as f:
        timeline_data = json.load(f)
    
    segments = timeline_data.get("segments", [])
    
    html_content = HTML_TEMPLATE.replace("__SEGMENTS_JSON__", json.dumps(segments))
    html_path = "/tmp/yak_bayak_render.html"
    with open(html_path, "w") as f:
        f.write(html_content)

    total_frames = int(TOTAL_DUR * FPS)
    
    ffmpeg_cmd = [
        FFMPEG_BIN, "-y",
        "-f", "image2pipe",
        "-vcodec", "png",
        "-r", str(FPS),
        "-i", "-",
        "-i", AUDIO_PATH,
        "-filter_complex", "anoisesrc=color=brown:amplitude=0.02[noise];[1:a][noise]amix=inputs=2:duration=first[aout]",
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-shortest",
        OUTPUT_MP4
    ]

    print(f"Starting rendering {total_frames} frames via Playwright...")

    async def run_puppeteer():
        async with async_playwright() as p:
            browser = await p.chromium.launch(args=["--no-sandbox", "--disable-setuid-sandbox"])
            page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
            await page.goto(f"file://{html_path}")
            
            proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            
            for frame_idx in range(total_frames):
                t = frame_idx / FPS
                await page.evaluate(f"renderAtTime({t})")
                screenshot_bytes = await page.screenshot(type="png", omit_background=False)
                proc.stdin.write(screenshot_bytes)
                if frame_idx % 50 == 0:
                    print(f"Rendered frame {frame_idx}/{total_frames} (t={t:.2f}s)")
            
            proc.stdin.close()
            proc.wait()
            await browser.close()

    asyncio.run(run_puppeteer())
    print(f"Successfully rendered video to {OUTPUT_MP4}")

if __name__ == "__main__":
    generate_video()