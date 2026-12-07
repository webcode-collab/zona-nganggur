import os
import sys
import json
import asyncio
from playwright.async_api import async_playwright
import subprocess

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_timeline_20261207_125316.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_audio_20261207_125316.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output_fb/motion_pulse_reel_20261207_125316.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 20
TOTAL_DUR = 51.048

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@700;900&family=Inter:wght@400;600;800&display=swap');
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background: #05060a;
    overflow: hidden;
    font-family: 'Inter', sans-serif;
  }
  canvas {
    position: absolute;
    top: 0;
    left: 0;
    width: 1080px;
    height: 1920px;
  }
  .ui-layer {
    position: absolute;
    top: 0;
    left: 0;
    width: 1080px;
    height: 1920px;
    pointer-events: none;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 60px 50px 140px 50px;
  }
  .top-bar {
    display: flex;
    flex-direction: column;
    gap: 15px;
  }
  .progress-container {
    display: flex;
    gap: 6px;
    width: 100%;
  }
  .progress-segment {
    flex: 1;
    height: 6px;
    background: rgba(255,255,255,0.15);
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
    background: #3b82f6;
  }
  .tag-pill {
    align-self: flex-start;
    background: rgba(59, 130, 246, 0.15);
    border: 1px solid rgba(59, 130, 246, 0.4);
    color: #60a5fa;
    font-family: 'Orbitron', sans-serif;
    font-size: 18px;
    font-weight: 700;
    letter-spacing: 3px;
    padding: 10px 22px;
    border-radius: 30px;
    text-transform: uppercase;
    box-shadow: 0 0 20px rgba(59,130,246,0.2);
  }
  .headline-box {
    position: absolute;
    top: 290px;
    left: 50px;
    right: 50px;
  }
  .headline {
    font-family: 'Orbitron', sans-serif;
    font-size: 58px;
    font-weight: 900;
    color: #ffffff;
    line-height: 1.2;
    text-transform: uppercase;
    letter-spacing: 1px;
    text-shadow: 0 4px 30px rgba(0,0,0,0.8);
    opacity: 0;
    transform: translateY(25px);
    transition: opacity 0.4s ease, transform 0.4s ease;
  }
  .headline.active {
    opacity: 1;
    transform: translateY(0);
  }
  .watermark {
    position: absolute;
    bottom: 130px;
    left: 50px;
    font-family: 'Orbitron', sans-serif;
    font-size: 20px;
    font-weight: 700;
    color: rgba(255,255,255,0.4);
    letter-spacing: 4px;
    text-transform: uppercase;
  }
</style>
</head>
<body>
<canvas id="stage" width="1080" height="1920"></canvas>
<div class="ui-layer">
  <div class="top-bar">
    <div class="progress-container" id="progressContainer"></div>
    <div class="tag-pill" id="tagPill">THE BLOCKADE</div>
  </div>
  <div class="headline-box">
    <div class="headline" id="headlineText">STOP GRINDING AGAINST WALLS</div>
  </div>
  <div class="watermark">@MotionPulse</div>
</div>

<script>
const timeline = __TIMELINE_JSON__;
const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');

const progressContainer = document.getElementById('progressContainer');
const tagPill = document.getElementById('tagPill');
const headlineText = document.getElementById('headlineText');

// Build progress bars
timeline.forEach((seg, idx) => {
  const segDiv = document.createElement('div');
  segDiv.className = 'progress-segment';
  const fillDiv = document.createElement('div');
  fillDiv.className = 'progress-fill';
  fillDiv.id = 'prog_' + idx;
  segDiv.appendChild(fillDiv);
  progressContainer.appendChild(segDiv);
});

// Particles setup
const particles = [];
for(let i=0; i<80; i++) {
  particles.push({
    x: Math.random() * 1080,
    y: Math.random() * 1920,
    vx: (Math.random() - 0.5) * 0.8,
    vy: (Math.random() - 0.5) * 0.8 - 0.3,
    size: Math.random() * 3 + 1,
    alpha: Math.random() * 0.6 + 0.2,
    color: Math.random() > 0.4 ? '#3b82f6' : '#f59e0b'
  });
}

let activeSegmentIndex = -1;

function renderAtTime(t) {
  // Find active segment
  let currentSeg = timeline[0];
  let segIndex = 0;
  for (let i = 0; i < timeline.length; i++) {
    if (t >= timeline[i].start && t <= timeline[i].end) {
      currentSeg = timeline[i];
      segIndex = i;
      break;
    }
    if (t > timeline[i].end && i === timeline.length - 1) {
      currentSeg = timeline[i];
      segIndex = i;
    }
  }

  // Update UI DOM if changed
  if (segIndex !== activeSegmentIndex) {
    activeSegmentIndex = segIndex;
    tagPill.textContent = currentSeg.tag || '';
    headlineText.textContent = currentSeg.headline || '';
    headlineText.classList.remove('active');
    void headlineText.offsetWidth; // trigger reflow
    headlineText.classList.add('active');
  }

  // Update progress bars
  timeline.forEach((seg, idx) => {
    const fill = document.getElementById('prog_' + idx);
    if (!fill) return;
    if (t < seg.start) {
      fill.style.width = '0%';
    } else if (t > seg.end) {
      fill.style.width = '100%';
    } else {
      let pct = ((t - seg.start) / (seg.end - seg.start)) * 100;
      fill.style.width = pct + '%';
    }
  });

  // Clear background
  ctx.fillStyle = '#05060a';
  ctx.fillRect(0, 0, 1080, 1920);

  // Draw background grid & industrial elements
  ctx.strokeStyle = 'rgba(59, 130, 246, 0.04)';
  ctx.lineWidth = 2;
  const gridSize = 80;
  ctx.beginPath();
  for(let x=0; x<=1080; x+=gridSize) {
    ctx.moveTo(x, 0); ctx.lineTo(x, 1920);
  }
  for(let y=0; y<=1920; y+=gridSize) {
    ctx.moveTo(0, y); ctx.lineTo(1080, y);
  }
  ctx.stroke();

  // Update & Draw Particles
  particles.forEach(p => {
    p.x += p.vx;
    p.y += p.vy;
    if(p.x < 0) p.x = 1080;
    if(p.x > 1080) p.x = 0;
    if(p.y < 0) p.y = 1920;
    if(p.y > 1920) p.y = 0;

    ctx.fillStyle = p.color;
    ctx.globalAlpha = p.alpha;
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
    ctx.fill();
  });
  ctx.globalAlpha = 1.0;

  // Scene specific visual metaphors based on segIndex
  const segDur = currentSeg.end - currentSeg.start;
  const segProgress = Math.min(Math.max((t - currentSeg.start) / segDur, 0), 1);

  ctx.save();
  if (segIndex === 0) {
    // Scene 0: The Blockade - Character pushing heavy glass wall, cobalt energy line cracking
    let camZoom = 1.0 + segProgress * 0.15;
    ctx.translate(540, 1100);
    ctx.scale(camZoom, camZoom);
    ctx.translate(-540, -1100);

    // Glass Barrier
    ctx.fillStyle = 'rgba(30, 41, 59, 0.6)';
    ctx.strokeStyle = 'rgba(59, 130, 246, 0.6)';
    ctx.lineWidth = 4;
    ctx.fillRect(340, 800, 400, 700);
    ctx.strokeRect(340, 800, 400, 700);

    // Cracking energy line
    if (segProgress > 0.4) {
      ctx.strokeStyle = '#3b82f6';
      ctx.lineWidth = 6;
      ctx.shadowColor = '#3b82f6';
      ctx.shadowBlur = 20;
      ctx.beginPath();
      ctx.moveTo(540, 800);
      ctx.lineTo(520, 1000);
      ctx.lineTo(560, 1150);
      ctx.lineTo(510, 1350);
      ctx.lineTo(540, 1500);
      ctx.stroke();
      ctx.shadowBlur = 0;
    }

    // Minimalist Character pushing
    drawCharacter(ctx, 450 - segProgress * 20, 1150, true);

  } else if (segIndex === 1) {
    // Scene 1: The Weight - Dark silhouette straining under massive boulder, amber pulse
    let pullBack = 1.15 - segProgress * 0.15;
    ctx.translate(540, 1100);
    ctx.scale(pullBack, pullBack);
    ctx.translate(-540, -1100);

    // Amber pulse beneath base
    let glowAlpha = 0.3 + Math.sin(t * 8) * 0.2;
    ctx.fillStyle = `rgba(245, 158, 11, ${glowAlpha})`;
    ctx.shadowColor = '#f59e0b';
    ctx.shadowBlur = 30;
    ctx.fillRect(380, 1480, 320, 20);
    ctx.shadowBlur = 0;

    // Massive Boulder / Weight
    ctx.fillStyle = '#1e293b';
    ctx.strokeStyle = '#f59e0b';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(540, 950, 180, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Character straining
    drawCharacter(ctx, 540, 1300, false, true);

  } else if (segIndex === 2) {
    // Scene 2: The Elevator - Character steps onto neon platform, pistons raise upward
    let tiltUp = segProgress * 40;
    ctx.translate(0, tiltUp);

    // Platform
    let platY = 1300 - segProgress * 250;
    ctx.fillStyle = '#1e293b';
    ctx.strokeStyle = '#3b82f6';
    ctx.lineWidth = 4;
    ctx.shadowColor = '#3b82f6';
    ctx.shadowBlur = 25;
    ctx.fillRect(340, platY, 400, 30);
    ctx.strokeRect(340, platY, 400, 30);
    ctx.shadowBlur = 0;

    // Pistons underneath
    ctx.strokeStyle = '#64748b';
    ctx.lineWidth = 16;
    ctx.beginPath();
    ctx.moveTo(420, platY + 30); ctx.lineTo(420, 1600);
    ctx.moveTo(660, platY + 30); ctx.lineTo(660, 1600);
    ctx.stroke();

    // Character standing on platform
    drawCharacter(ctx, 540, platY - 90, false, false, true);

  } else if (segIndex === 3) {
    // Scene 3: The Knot - Tangled geometric puzzle, finger taps anchor node
    let rotAngle = segProgress * Math.PI * 0.5;
    ctx.translate(540, 1050);
    ctx.rotate(rotAngle);

    // Floating tangled rings / nodes
    ctx.strokeStyle = segProgress > 0.5 ? '#3b82f6' : '#f59e0b';
    ctx.lineWidth = 5;
    ctx.shadowColor = ctx.strokeStyle;
    ctx.shadowBlur = 15;

    for(let r=0; r<3; r++) {
      ctx.beginPath();
      ctx.arc(0, 0, 180 + r * 60, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.shadowBlur = 0;

    // Anchor node
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.arc(0, -180, 16, 0, Math.PI * 2);
    ctx.fill();

    // Tapping indicator (ripple)
    if (segProgress > 0.4 && segProgress < 0.7) {
      let rProg = (segProgress - 0.4) / 0.3;
      ctx.strokeStyle = 'rgba(59, 130, 246, ' + (1 - rProg) + ')';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(0, -180, rProg * 80, 0, Math.PI * 2);
      ctx.stroke();
    }

  } else {
    // Default fallback or remaining scenes (4, 5, 6, 7) dynamic abstract tech lines
    ctx.translate(540, 1100);
    let scalePulse = 1.0 + Math.sin(segProgress * Math.PI * 4) * 0.05;
    ctx.scale(scalePulse, scalePulse);
    ctx.translate(-540, -1100);

    ctx.strokeStyle = '#3b82f6';
    ctx.lineWidth = 4;
    ctx.shadowColor = '#3b82f6';
    ctx.shadowBlur = 20;

    ctx.beginPath();
    ctx.moveTo(240, 1100);
    ctx.lineTo(440, 950 + Math.sin(segProgress * 10) * 50);
    ctx.lineTo(640, 1250);
    ctx.lineTo(840, 1100);
    ctx.stroke();
    ctx.shadowBlur = 0;

    drawCharacter(ctx, 540, 1150, false, false, true);
  }

  ctx.restore();
}

function drawCharacter(ctx, x, y, isPushing, isStraining, isFloating) {
  ctx.save();
  ctx.translate(x, y);

  // Aura / Glow
  ctx.shadowColor = isStraining ? '#f59e0b' : '#3b82f6';
  ctx.shadowBlur = 20;

  // Head
  ctx.fillStyle = '#f8fafc';
  ctx.beginPath();
  ctx.arc(0, -120, 32, 0, Math.PI * 2);
  ctx.fill();

  // Torso
  ctx.fillStyle = '#3b82f6';
  if (isStraining) ctx.fillStyle = '#f59e0b';
  ctx.fillRect(-24, -80, 48, 110);

  // Limbs (Articulated lines with joints)
  ctx.strokeStyle = '#f8fafc';
  ctx.lineWidth = 10;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  // Arms
  ctx.beginPath();
  if (isPushing) {
    ctx.moveTo(0, -60); ctx.lineTo(100, -60);
  } else if (isStraining) {
    ctx.moveTo(0, -60); ctx.lineTo(-40, -130);
    ctx.moveTo(0, -60); ctx.lineTo(40, -130);
  } else {
    ctx.moveTo(0, -60); ctx.lineTo(-40, -10);
    ctx.moveTo(0, -60); ctx.lineTo(40, -10);
  }
  ctx.stroke();

  // Legs
  ctx.beginPath();
  if (isStraining) {
    ctx.moveTo(0, 30); ctx.lineTo(-30, 120);
    ctx.moveTo(0, 30); ctx.lineTo(30, 120);
  } else {
    ctx.moveTo(0, 30); ctx.lineTo(-25, 120);
    ctx.moveTo(0, 30); ctx.lineTo(25, 120);
  }
  ctx.stroke();

  ctx.shadowBlur = 0;
  ctx.restore();
}
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        print(f"Error: TIMELINE_PATH not found at {TIMELINE_PATH}")
        sys.exit(1)
        
    with open(TIMELINE_PATH, 'r') as f:
        timeline_data = json.load(f)

    timeline_json_str = json.dumps(timeline_data)
    html_content = HTML_TEMPLATE.replace('__TIMELINE_JSON__', timeline_json_str)

    html_path = "/tmp/stage_fb.html"
    with open(html_path, 'w') as f:
        f.write(html_content)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    total_frames = int(TOTAL_DUR * FPS)
    print(f"Starting render: {total_frames} frames at {FPS} FPS, Duration: {TOTAL_DUR}s")

    cmd = [
        FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.018:d={TOTAL_DUR+1:.2f}",
        "-filter_complex", "[2:a]lowpass=f=340,volume=0.32[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path}")

        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"renderAtTime({t:.4f})")
            screenshot_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            try:
                proc.stdin.write(screenshot_bytes)
            except BrokenPipeError:
                break

            if i % 50 == 0:
                print(f"Rendered frame {i}/{total_frames} (t={t:.2f}s)")

        await browser.close()

    if proc.stdin:
        proc.stdin.close()
    proc.wait()
    print(f"Render complete! Output saved to {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())