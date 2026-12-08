import os
import sys
import json
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_timeline_20261208_163454.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_audio_20261208_163454.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output_fb/motion_pulse_reel_20261208_163454.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 20
TOTAL_DUR = 44.736

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background: #0b0c10;
    overflow: hidden;
    font-family: 'SF Pro Display', -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
  }
  canvas {
    position: absolute;
    top: 0;
    left: 0;
    width: 1080px;
    height: 1920px;
  }
  .hud {
    position: absolute;
    top: 0; left: 0; width: 1080px; height: 1920px;
    pointer-events: none;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 60px 50px 100px 50px;
  }
  .progress-container {
    display: flex;
    gap: 8px;
    width: 100%;
    margin-bottom: 30px;
  }
  .progress-bar-bg {
    flex: 1;
    height: 6px;
    background: rgba(255, 255, 255, 0.15);
    border-radius: 3px;
    overflow: hidden;
    position: relative;
  }
  .progress-bar-fill {
    position: absolute;
    top: 0; left: 0; bottom: 0;
    width: 0%;
    background: linear-gradient(90deg, #f59e0b, #ec4899);
    border-radius: 3px;
  }
  .top-section {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
  }
  .tag-pill {
    display: inline-block;
    background: rgba(245, 158, 11, 0.15);
    color: #f59e0b;
    border: 1px solid rgba(245, 158, 11, 0.4);
    padding: 10px 24px;
    border-radius: 30px;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 3px;
    text-transform: uppercase;
    margin-bottom: 20px;
    box-shadow: 0 0 20px rgba(245, 158, 11, 0.2);
  }
  .headline {
    font-size: 64px;
    font-weight: 900;
    color: #ffffff;
    line-height: 1.15;
    text-transform: uppercase;
    letter-spacing: -1px;
    text-shadow: 0 10px 30px rgba(0,0,0,0.8);
    max-width: 900px;
  }
  .footer-section {
    display: flex;
    justify-content: space-between;
    align-items: center;
    width: 100%;
  }
  .brand {
    font-size: 24px;
    font-weight: 800;
    color: rgba(255, 255, 255, 0.4);
    letter-spacing: 4px;
    text-transform: uppercase;
  }
  .scene-number {
    font-size: 24px;
    font-weight: 700;
    color: #f59e0b;
    letter-spacing: 2px;
  }
</style>
</head>
<body>
<canvas id="stage" width="1080" height="1920"></canvas>
<div class="hud">
  <div class="top-section">
    <div class="progress-container" id="progressContainer"></div>
    <div class="tag-pill" id="tagPill">THE BLOCKADE</div>
    <div class="headline" id="headlineText">STOP FIGHTING THE WALL</div>
  </div>
  <div class="footer-section">
    <div class="brand">@MotionPulse</div>
    <div class="scene-number" id="sceneNum">SCENE 01 / 08</div>
  </div>
</div>

<script>
const timeline = __TIMELINE_JSON__;
const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');

const tagPill = document.getElementById('tagPill');
const headlineText = document.getElementById('headlineText');
const sceneNum = document.getElementById('sceneNum');
const progressContainer = document.getElementById('progressContainer');

// Build progress bars
timeline.forEach((seg, idx) => {
  const bg = document.createElement('div');
  bg.className = 'progress-bar-bg';
  const fill = document.createElement('div');
  fill.className = 'progress-bar-fill';
  fill.id = 'pfill-' + idx;
  bg.appendChild(fill);
  progressContainer.appendChild(bg);
});

// Particles pool
const particles = [];
for(let i=0; i<80; i++) {
  particles.push({
    x: Math.random() * 1080,
    y: Math.random() * 1920,
    vx: (Math.random() - 0.5) * 1.5,
    vy: (Math.random() - 0.5) * 1.5 - 0.5,
    radius: Math.random() * 3 + 1,
    alpha: Math.random() * 0.7 + 0.2,
    color: Math.random() > 0.5 ? '#f59e0b' : '#8b5cf6'
  });
}

function renderAtTime(t) {
  // Find current segment
  let currentSeg = timeline[0];
  let segIndex = 0;
  for (let i = 0; i < timeline.length; i++) {
    if (t >= timeline[i].start && t <= timeline[i].end) {
      currentSeg = timeline[i];
      segIndex = i;
      break;
    }
    if (t > timeline[i].end) {
      currentSeg = timeline[i];
      segIndex = i;
    }
  }

  // Local segment progress (0 to 1)
  const segDur = currentSeg.end - currentSeg.start;
  const localT = Math.max(0, Math.min(1, (t - currentSeg.start) / segDur));

  // Update DOM HUD
  tagPill.innerText = currentSeg.tag || "";
  headlineText.innerText = currentSeg.headline || "";
  sceneNum.innerText = "SCENE " + String(segIndex + 1).padStart(2, '0') + " / 08";

  for (let i = 0; i < timeline.length; i++) {
    const fillEl = document.getElementById('pfill-' + i);
    if (fillEl) {
      if (i < segIndex) {
        fillEl.style.width = '100%';
      } else if (i === segIndex) {
        fillEl.style.width = (localT * 100) + '%';
      } else {
        fillEl.style.width = '0%';
      }
    }
  }

  // DRAW CANVAS BACKGROUND & DYNAMIC GRAPHICS
  ctx.clearRect(0, 0, 1080, 1920);

  // Deep Charcoal Slate Background with gradient ambient glow
  const bgGrad = ctx.createLinearGradient(0, 0, 1080, 1920);
  bgGrad.addColorStop(0, '#0b0c10');
  bgGrad.addColorStop(0.5, '#12141d');
  bgGrad.addColorStop(1, '#07080a');
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0, 0, 1080, 1920);

  // Update & Draw Particles
  particles.forEach(p => {
    p.x += p.vx;
    p.y += p.vy;
    if (p.x < 0) p.x = 1080;
    if (p.x > 1080) p.x = 0;
    if (p.y < 0) p.y = 1920;
    if (p.y > 1920) p.y = 0;

    ctx.save();
    ctx.globalAlpha = p.alpha;
    ctx.fillStyle = p.color;
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  });

  // SCENE SPECIFIC METAPHORS & ANIMATIONS
  ctx.save();
  const cx = 540;
  const cy = 1100;

  // Subtle camera zoom per scene
  const zoom = 1 + localT * 0.08;
  ctx.translate(cx, cy);
  ctx.scale(zoom, zoom);
  ctx.translate(-cx, -cy);

  if (segIndex === 0) {
    // SCENE 0: The Blockade (Heavy obsidian monolith, red warning glow, minimalist pushing character)
    // Red ambient aura
    const redGlow = ctx.createRadialGradient(cx, cy, 50, cx, cy, 500);
    redGlow.addColorStop(0, 'rgba(239, 68, 68, 0.25)');
    redGlow.addColorStop(1, 'transparent');
    ctx.fillStyle = redGlow;
    ctx.fillRect(0, 0, 1080, 1920);

    // Heavy Monolith
    ctx.fillStyle = '#1e1b2e';
    ctx.strokeStyle = '#ef4444';
    ctx.lineWidth = 4;
    ctx.shadowColor = '#ef4444';
    ctx.shadowBlur = 30;
    ctx.fillRect(cx - 200, cy - 350, 400, 600);
    ctx.strokeRect(cx - 200, cy - 350, 400, 600);

    // Character pushing
    ctx.shadowBlur = 15;
    ctx.shadowColor = '#f59e0b';
    ctx.fillStyle = '#f59e0b';
    // Head
    ctx.beginPath();
    ctx.arc(cx - 160 + localT * 10, cy - 50, 30, 0, Math.PI * 2);
    ctx.fill();
    // Body / Limbs
    ctx.lineWidth = 14;
    ctx.strokeStyle = '#f59e0b';
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(cx - 160, cy - 20);
    ctx.lineTo(cx - 180, cy + 100);
    ctx.moveTo(cx - 170, cy + 20);
    ctx.lineTo(cx - 200, cy - 30); // Arms pushing wall
    ctx.stroke();

  } else if (segIndex === 1) {
    // SCENE 1: Exhaustion Zone (Slumping character, stamina bar dropping)
    const blueGlow = ctx.createRadialGradient(cx, cy, 50, cx, cy, 600);
    blueGlow.addColorStop(0, 'rgba(59, 130, 246, 0.15)');
    blueGlow.addColorStop(1, 'transparent');
    ctx.fillStyle = blueGlow;
    ctx.fillRect(0, 0, 1080, 1920);

    // Monolith dimming
    ctx.fillStyle = '#111318';
    ctx.fillRect(cx - 200, cy - 350, 400, 600);

    // Slumped Character
    ctx.fillStyle = '#64748b';
    ctx.beginPath();
    ctx.arc(cx - 120, cy + 50, 28, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = '#64748b';
    ctx.lineWidth = 12;
    ctx.beginPath();
    ctx.moveTo(cx - 120, cy + 80);
    ctx.lineTo(cx - 80, cy + 180);
    ctx.stroke();

    // Stamina bar depleting
    ctx.fillStyle = 'rgba(255,255,255,0.1)';
    ctx.fillRect(cx - 150, cy - 450, 300, 20);
    ctx.fillStyle = '#ef4444';
    ctx.fillRect(cx - 150, cy - 450, 300 * (1 - localT * 0.8), 20);

  } else if (segIndex === 2) {
    // SCENE 2: Perspective Shift (Character stepping into blue spotlight, rock transforming into sand)
    const spot = ctx.createRadialGradient(cx, cy - 100, 20, cx, cy - 100, 500);
    spot.addColorStop(0, 'rgba(59, 130, 246, 0.4)');
    spot.addColorStop(1, 'transparent');
    ctx.fillStyle = spot;
    ctx.fillRect(0, 0, 1080, 1920);

    // Transforming particles
    ctx.fillStyle = '#38bdf8';
    for(let i=0; i<40; i++) {
      let px = cx - 150 + Math.sin(i + localT * 10) * 180;
      let py = cy - 200 + (i * 15 * localT);
      ctx.fillRect(px, py, 6, 6);
    }

    // Character stepping back
    ctx.fillStyle = '#38bdf8';
    ctx.beginPath();
    ctx.arc(cx - 220 + localT * 80, cy, 30, 0, Math.PI * 2);
    ctx.fill();

  } else if (segIndex === 3) {
    // SCENE 3: The Funnel (Scattered amber particles gathering into hourglass neck)
    const amberGlow = ctx.createRadialGradient(cx, cy, 100, cx, cy, 600);
    amberGlow.addColorStop(0, 'rgba(245, 158, 11, 0.25)');
    amberGlow.addColorStop(1, 'transparent');
    ctx.fillStyle = amberGlow;
    ctx.fillRect(0, 0, 1080, 1920);

    // Hourglass silhouette glowing
    ctx.strokeStyle = '#f59e0b';
    ctx.lineWidth = 6;
    ctx.shadowColor = '#f59e0b';
    ctx.shadowBlur = 25;
    ctx.beginPath();
    // Top funnel
    ctx.moveTo(cx - 200, cy - 300);
    ctx.lineTo(cx + 200, cy - 300);
    ctx.lineTo(cx, cy);
    ctx.closePath();
    // Bottom funnel
    ctx.moveTo(cx - 200, cy + 300);
    ctx.lineTo(cx + 200, cy + 300);
    ctx.lineTo(cx, cy);
    ctx.closePath();
    ctx.stroke();

    // Funneling sand stream
    ctx.fillStyle = '#f59e0b';
    for(let i=0; i<30; i++) {
      let sy = cy - 300 + ((localT * 600 + i * 20) % 600);
      let sx = cx + (Math.random() - 0.5) * (Math.abs(sy - cy) * 0.6 + 10);
      ctx.fillRect(sx, sy, 8, 8);
    }

  } else if (segIndex === 4) {
    // SCENE 4: Fluid Acceleration (Smooth flowing sand streams, high velocity lines)
    const violetGlow = ctx.createRadialGradient(cx, cy, 100, cx, cy, 700);
    violetGlow.addColorStop(0, 'rgba(139, 92, 246, 0.3)');
    violetGlow.addColorStop(1, 'transparent');
    ctx.fillStyle = violetGlow;
    ctx.fillRect(0, 0, 1080, 1920);

    ctx.strokeStyle = '#8b5cf6';
    ctx.lineWidth = 8;
    ctx.shadowColor = '#8b5cf6';
    ctx.shadowBlur = 30;

    for(let i = -3; i <= 3; i++) {
      ctx.beginPath();
      let xOffset = i * 60;
      ctx.moveTo(cx + xOffset - 150 * localT, cy - 400);
      ctx.bezierCurveTo(
        cx + xOffset + 100, cy - 100,
        cx + xOffset - 100, cy + 100,
        cx + xOffset + 150 * localT, cy + 400
      );
      ctx.stroke();
    }

  } else if (segIndex === 5) {
    // SCENE 5: Precision Timing (Rotating concentric rings aligning perfectly)
    const ringGlow = ctx.createRadialGradient(cx, cy, 50, cx, cy, 500);
    ringGlow.addColorStop(0, 'rgba(245, 158, 11, 0.2)');
    ringGlow.addColorStop(1, 'transparent');
    ctx.fillStyle = ringGlow;
    ctx.fillRect(0, 0, 1080, 1920);

    const radii = [120, 220, 320];
    radii.forEach((rad, idx) => {
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate((localT * Math.PI * 2 * (idx % 2 === 0 ? 1 : -1)) + idx);
      ctx.strokeStyle = idx === 1 ? '#f59e0b' : '#38bdf8';
      ctx.lineWidth = 6;
      ctx.shadowColor = ctx.strokeStyle;
      ctx.shadowBlur = 20;
      ctx.beginPath();
      ctx.arc(0, 0, rad, 0, Math.PI * 1.5);
      ctx.stroke();
      ctx.restore();
    });

  } else if (segIndex === 6) {
    // SCENE 6: Momentum Unlocked (Surging upward energy pillar, soaring character silhouette)
    const upGlow = ctx.createLinearGradient(cx, cy - 500, cx, cy + 500);
    upGlow.addColorStop(0, 'rgba(245, 158, 11, 0.4)');
    upGlow.addColorStop(0.5, 'rgba(139, 92, 246, 0.2)');
    upGlow.addColorStop(1, 'transparent');
    ctx.fillStyle = upGlow;
    ctx.fillRect(0, 0, 1080, 1920);

    // Rising energy column
    ctx.fillStyle = '#f59e0b';
    ctx.shadowColor = '#f59e0b';
    ctx.shadowBlur = 40;
    ctx.fillRect(cx - 30, cy + 300 - localT * 800, 60, 400);

    // Soaring character
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.arc(cx, cy + 200 - localT * 600, 35, 0, Math.PI * 2);
    ctx.fill();

  } else {
    // SCENE 7: The Master Blueprint (Harmonic glowing geometry, final convergence)
    const finalGlow = ctx.createRadialGradient(cx, cy, 150, cx, cy, 800);
    finalGlow.addColorStop(0, 'rgba(245, 158, 11, 0.35)');
    finalGlow.addColorStop(0.5, 'rgba(59, 130, 246, 0.2)');
    finalGlow.addColorStop(1, 'transparent');
    ctx.fillStyle = finalGlow;
    ctx.fillRect(0, 0, 1080, 1920);

    // Starburst / Hexagon Blueprint
    ctx.strokeStyle = '#f59e0b';
    ctx.lineWidth = 5;
    ctx.shadowColor = '#f59e0b';
    ctx.shadowBlur = 35;

    for(let r = 100; r <= 350; r += 80) {
      ctx.beginPath();
      for(let a = 0; a < Math.PI * 2; a += Math.PI / 3) {
        let hx = cx + Math.cos(a + localT * 0.5) * r;
        let hy = cy + Math.sin(a + localT * 0.5) * r;
        if(a === 0) ctx.moveTo(hx, hy);
        else ctx.lineTo(hx, hy);
      }
      ctx.closePath();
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
    if not os.path.exists(TIMELINE_PATH):
        print(f"Error: Timeline JSON not found at {TIMELINE_PATH}")
        sys.exit(1)

    with open(TIMELINE_PATH, "r") as f:
        timeline_data = json.load(f)

    timeline_json_str = json.dumps(timeline_data)
    final_html = HTML_TEMPLATE.replace("__TIMELINE_JSON__", timeline_json_str)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    html_path = "/tmp/stage_fb.html"
    with open(html_path, "w") as f:
        f.write(final_html)

    print(f"Launching Playwright & Chromium...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path}")

        total_frames = int(TOTAL_DUR * FPS)
        print(f"Starting FFmpeg rendering pipeline ({total_frames} frames @ {FPS} fps)...")

        cmd = [
            FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-",
            "-i", AUDIO_PATH,
            "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.018:d={TOTAL_DUR+1:.2f}",
            "-filter_complex", "[2:a]lowpass=f=340,volume=0.32[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22",
            "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4
        ]

        import subprocess
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"window.renderAtTime({t:.4f})")
            screenshot_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(screenshot_bytes)
            if i % 50 == 0:
                print(f"Rendered frame {i}/{total_frames} (t={t:.2f}s)")

        proc.stdin.close()
        proc.wait()
        await browser.close()

    print(f"Successfully rendered Reel to: {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())