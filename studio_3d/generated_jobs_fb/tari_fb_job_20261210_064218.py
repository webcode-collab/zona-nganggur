import json
import os
import asyncio
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_timeline_20261210_064218.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_audio_20261210_064218.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output_fb/motion_pulse_reel_20261210_064218.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 24
TOTAL_DUR = 53.256
PALETTE = {
    "bg_dark": "#070B14",
    "bg_mid": "#0F172A",
    "accent": "#38BDF8",
    "highlight": "#F59E0B"
}

HTML_TEMPLATE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background: #070B14;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    overflow: hidden;
    color: #F8FAFC;
    position: relative;
  }
  .ambient-glow {
    position: absolute;
    width: 1200px;
    height: 1200px;
    background: radial-gradient(circle, rgba(56, 189, 248, 0.08) 0%, rgba(15, 23, 42, 0) 70%);
    top: 300px;
    left: -60px;
    z-index: 0;
    pointer-events: none;
  }
  .grid-pattern {
    position: absolute;
    top: 0; left: 0; width: 1080px; height: 1920px;
    background-image: linear-gradient(rgba(56, 189, 248, 0.03) 1px, transparent 1px),
                      linear-gradient(90deg, rgba(56, 189, 248, 0.03) 1px, transparent 1px);
    background-size: 60px 60px;
    z-index: 1;
    pointer-events: none;
  }
  #canvas-container {
    position: absolute;
    top: 560px;
    left: 100px;
    width: 880px;
    height: 800px;
    z-index: 3;
    border-radius: 24px;
    background: rgba(15, 23, 42, 0.72);
    border: 1.5px solid rgba(56, 189, 248, 0.25);
    box-shadow: 0 20px 50px rgba(0,0,0,0.6), inset 0 1px 0 rgba(255,255,255,0.1);
    overflow: hidden;
  }
  canvas {
    width: 100%;
    height: 100%;
    display: block;
  }
  /* UI Header & Progress */
  .header-container {
    position: absolute;
    top: 85px;
    left: 100px;
    width: 880px;
    height: 6px;
    background: rgba(255, 255, 255, 0.1);
    border-radius: 3px;
    z-index: 5;
    overflow: hidden;
    display: flex;
    gap: 4px;
  }
  .segment-bar {
    height: 100%;
    background: rgba(255, 255, 255, 0.2);
    border-radius: 3px;
    flex: 1;
    position: relative;
    overflow: hidden;
  }
  .segment-bar .fill {
    position: absolute;
    top: 0; left: 0; bottom: 0;
    width: 0%;
    background: #38BDF8;
  }
  /* Tag Badge */
  .tag-badge {
    position: absolute;
    top: 130px;
    left: 100px;
    padding: 8px 16px;
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.4);
    border-radius: 20px;
    font-size: 20px;
    font-weight: 700;
    color: #38BDF8;
    letter-spacing: 2px;
    z-index: 5;
    text-transform: uppercase;
  }
  /* Headline */
  .headline-container {
    position: absolute;
    top: 190px;
    left: 100px;
    width: 880px;
    height: 150px;
    z-index: 5;
    display: flex;
    flex-direction: column;
    justify-content: center;
  }
  .headline {
    font-size: 52px;
    font-weight: 900;
    line-height: 1.15;
    color: #F8FAFC;
    letter-spacing: -0.5px;
  }
  .highlight-pill {
    display: inline-block;
    padding: 0 14px;
    margin: 0 4px;
    background: #38BDF8;
    color: #070B14;
    border-radius: 8px;
    transform: translateY(-4px);
  }
  .highlight-pill-alt {
    display: inline-block;
    padding: 0 14px;
    margin: 0 4px;
    background: #F59E0B;
    color: #070B14;
    border-radius: 8px;
    transform: translateY(-4px);
  }
  /* Subtitle / Subcard */
  .subtitle-container {
    position: absolute;
    top: 1400px;
    left: 100px;
    width: 880px;
    height: 220px;
    background: rgba(15, 23, 42, 0.85);
    border: 1.5px solid rgba(255, 255, 255, 0.1);
    border-radius: 20px;
    padding: 30px 35px;
    z-index: 5;
    display: flex;
    align-items: center;
    box-shadow: 0 15px 35px rgba(0,0,0,0.4);
  }
  .subtitle-text {
    font-size: 32px;
    font-weight: 500;
    line-height: 1.5;
    color: #CBD5E1;
  }
  .subtitle-text span {
    color: #38BDF8;
    font-weight: 700;
  }
  /* Watermark */
  .watermark {
    position: absolute;
    bottom: 60px;
    left: 0;
    width: 1080px;
    text-align: center;
    font-size: 22px;
    font-weight: 600;
    color: rgba(248, 250, 252, 0.35);
    letter-spacing: 3px;
    z-index: 5;
    text-transform: uppercase;
  }
</style>
</head>
<body>
  <div class="ambient-glow"></div>
  <div class="grid-pattern"></div>
  
  <div class="header-container" id="headerBars"></div>
  <div class="tag-badge" id="tagBadge">01 // FRACTURE</div>
  <div class="headline-container">
    <div class="headline" id="headlineText">THE FRACTAL PRISM</div>
  </div>

  <div id="canvas-container">
    <canvas id="motionCanvas" width="880" height="800"></canvas>
  </div>

  <div class="subtitle-container">
    <div class="subtitle-text" id="subtitleText">Loading narration...</div>
  </div>

  <div class="watermark">@MotionPulse &bull; The Fractal Prism Blueprint</div>

<script>
  const timeline = TIMELINE_DATA_PLACEHOLDER;
  const canvas = document.getElementById('motionCanvas');
  const ctx = canvas.getContext('2d');

  // Build header bars
  const headerBars = document.getElementById('headerBars');
  timeline.forEach((seg, idx) => {
    const bar = document.createElement('div');
    bar.className = 'segment-bar';
    const fill = document.createElement('div');
    fill.className = 'fill';
    fill.id = 'bar-fill-' + idx;
    bar.appendChild(fill);
    headerBars.appendChild(bar);
  });

  function easeOutCubic(t) { return 1 - Math.pow(1 - t, 3); }
  function easeOutBack(t) { const c1 = 1.70158; const c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); }
  function easeInOutQuad(t) { return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }

  function renderAtTime(t) {
    // Find active segment
    let seg = timeline[0];
    for (let i = 0; i < timeline.length; i++) {
      if (t >= timeline[i].start && t <= timeline[i].end) {
        seg = timeline[i];
        break;
      }
      if (t > timeline[timeline.length - 1].end) {
        seg = timeline[timeline.length - 1];
      }
    }

    const dur = seg.end - seg.start;
    const p = Math.max(0, Math.min(1, (t - seg.start) / (dur || 0.001)));

    // Update header progress bars
    timeline.forEach((s, idx) => {
      const fillEl = document.getElementById('bar-fill-' + idx);
      if (!fillEl) return;
      if (t > s.end) {
        fillEl.style.width = '100%';
      } else if (t >= s.start && t <= s.end) {
        let sp = (t - s.start) / (s.end - s.start);
        fillEl.style.width = (sp * 100) + '%';
      } else {
        fillEl.style.width = '0%';
      }
    });

    // Update DOM texts
    document.getElementById('tagBadge').innerText = seg.tag;
    
    // Headline formatting with highlight word
    const hlWord = seg.highlight_word;
    const rawHead = seg.headline;
    let formattedHead = rawHead;
    if (hlWord && rawHead.includes(hlWord)) {
      const pillClass = (seg.index % 2 === 0) ? 'highlight-pill' : 'highlight-pill-alt';
      formattedHead = rawHead.replace(hlWord, `<span class="${pillClass}">${hlWord}</span>`);
    }
    document.getElementById('headlineText').innerHTML = formattedHead;

    // Subtitle text formatting
    document.getElementById('subtitleText').innerHTML = seg.text;

    // Render Canvas Animation
    ctx.clearRect(0, 0, 880, 800);
    const cx = 440;
    const cy = 400;

    ctx.save();
    switch (seg.index) {
      case 0: {
        // SCENE 0: THE FRACTAL PRISM (Cyan triangle morphing into prism with spring physics)
        const scaleAnim = easeOutBack(p);
        ctx.translate(cx, cy);
        ctx.rotate(p * Math.PI * 0.25);
        
        // Outer glowing ring
        ctx.beginPath();
        ctx.arc(0, 0, 220 * scaleAnim, 0, Math.PI * 2);
        ctx.strokeStyle = 'rgba(56, 189, 248, 0.2)';
        ctx.lineWidth = 3;
        ctx.stroke();

        // Prism Polygon
        ctx.beginPath();
        const r = 160 * scaleAnim;
        for (let i = 0; i < 3; i++) {
          const a = (i * Math.PI * 2) / 3 - Math.PI / 2;
          const x = Math.cos(a) * r;
          const y = Math.sin(a) * r;
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.closePath();
        ctx.fillStyle = 'rgba(56, 189, 248, 0.15)';
        ctx.fill();
        ctx.strokeStyle = '#38BDF8';
        ctx.lineWidth = 6;
        ctx.shadowColor = '#38BDF8';
        ctx.shadowBlur = 25;
        ctx.stroke();
        ctx.shadowBlur = 0;

        // Inner core geometric shards
        for (let i = 0; i < 6; i++) {
          const sa = (i * Math.PI / 3) + (p * Math.PI);
          const dist = 60 + Math.sin(p * Math.PI * 2 + i) * 20;
          const sx = Math.cos(sa) * dist;
          const sy = Math.sin(sa) * dist;
          ctx.beginPath();
          ctx.arc(sx, sy, 8, 0, Math.PI * 2);
          ctx.fillStyle = (i % 2 === 0) ? '#38BDF8' : '#F59E0B';
          ctx.fill();
        }
        break;
      }
      case 1: {
        // SCENE 1: THE KINETIC LEVER (Gold fulcrum, cyan vector bar lifting blocks)
        ctx.translate(cx, cy + 50);
        
        // Fulcrum triangle
        ctx.beginPath();
        ctx.moveTo(0, 100);
        ctx.lineTo(-50, 200);
        ctx.lineTo(50, 200);
        ctx.closePath();
        ctx.fillStyle = '#F59E0B';
        ctx.shadowColor = '#F59E0B';
        ctx.shadowBlur = 15;
        ctx.fill();
        ctx.shadowBlur = 0;

        // Lever bar pivoting
        const angle = (p - 0.5) * 0.4;
        ctx.rotate(angle);

        ctx.beginPath();
        ctx.rect(-320, -15, 640, 30);
        ctx.fillStyle = '#38BDF8';
        ctx.shadowColor = '#38BDF8';
        ctx.shadowBlur = 20;
        ctx.fill();
        ctx.shadowBlur = 0;

        // Heavy blocks being lifted on right
        const liftY = -120 - (p * 80);
        ctx.fillStyle = 'rgba(245, 158, 11, 0.85)';
        ctx.fillRect(200, liftY, 90, 90);
        ctx.strokeStyle = '#F59E0B';
        ctx.lineWidth = 3;
        ctx.strokeRect(200, liftY, 90, 90);

        // Counter energy node on left
        ctx.beginPath();
        ctx.arc(-260, 0, 30 * easeOutCubic(p), 0, Math.PI * 2);
        ctx.fillStyle = '#FFFFFF';
        ctx.shadowColor = '#38BDF8';
        ctx.shadowBlur = 30;
        ctx.fill();
        break;
      }
      case 2: {
        // SCENE 2: THE ALGORITHMIC MAZE (Glowing gold bezier lines sweeping grid)
        // Draw grid
        ctx.strokeStyle = 'rgba(255,255,255,0.06)';
        ctx.lineWidth = 1.5;
        for (let x = -350; x <= 350; x += 70) {
          ctx.beginPath(); ctx.moveTo(x, -300); ctx.lineTo(x, 300); ctx.stroke();
        }
        for (let y = -300; y <= 300; y += 70) {
          ctx.beginPath(); ctx.moveTo(-350, y); ctx.lineTo(350, y); ctx.stroke();
        }

        // Sweeping golden bezier pathway
        const sweepProgress = easeOutCubic(p);
        ctx.beginPath();
        ctx.moveTo(-350, 200);
        ctx.bezierCurveTo(-150, -300 + (sweepProgress * 100), 150, 300 - (sweepProgress * 100), 350, -200);
        ctx.strokeStyle = '#F59E0B';
        ctx.lineWidth = 8;
        ctx.shadowColor = '#F59E0B';
        ctx.shadowBlur = 25;
        ctx.stroke();
        ctx.shadowBlur = 0;

        // Secondary cyan pulse curve
        ctx.beginPath();
        ctx.moveTo(-350, 100);
        ctx.bezierCurveTo(-100, 250 * sweepProgress, 100, -250 * sweepProgress, 350, 100);
        ctx.strokeStyle = '#38BDF8';
        ctx.lineWidth = 4;
        ctx.shadowColor = '#38BDF8';
        ctx.shadowBlur = 15;
        ctx.stroke();
        break;
      }
      case 3: {
        // SCENE 3: SUBTRACTIVE DESIGN CLARITY (Layers sliding outward, leaving pristine cyan circle)
        const expand = easeOutCubic(p);
        
        // Outward sliding translucent rectangles
        for (let i = 3; i >= 1; i--) {
          const offset = expand * i * 90;
          ctx.beginPath();
          ctx.roundRect(-140 - offset, -140 - offset, 280 + (offset*2), 280 + (offset*2), 24);
          ctx.strokeStyle = `rgba(56, 189, 248, ${0.4 / i})`;
          ctx.lineWidth = 3;
          ctx.stroke();
        }

        // Pristine pulsing center core
        const coreScale = 0.8 + Math.sin(p * Math.PI * 4) * 0.1;
        ctx.beginPath();
        ctx.arc(cx, cy, 90 * coreScale, 0, Math.PI * 2);
        ctx.fillStyle = '#38BDF8';
        ctx.shadowColor = '#38BDF8';
        ctx.shadowBlur = 35;
        ctx.fill();
        ctx.shadowBlur = 0;

        // Inner ring detail
        ctx.beginPath();
        ctx.arc(cx, cy, 120, 0, Math.PI * 2);
        ctx.strokeStyle = '#FFFFFF';
        ctx.lineWidth = 2;
        ctx.setLineDash([10, 15]);
        ctx.lineDashOffset = -p * 100;
        ctx.stroke();
        ctx.setLineDash([]);
        break;
      }
      case 4: {
        // SCENE 4: THE COGNITIVE KEY (Interlocking vector gears forming cyan lock)
        ctx.translate(cx, cy);
        const rot = p * Math.PI;

        // Left gear
        ctx.save();
        ctx.translate(-90, 0);
        ctx.rotate(-rot);
        ctx.beginPath();
        ctx.arc(0, 0, 110, 0, Math.PI * 2);
        ctx.strokeStyle = '#38BDF8';
        ctx.lineWidth = 12;
        ctx.setLineDash([20, 15]);
        ctx.stroke();
        ctx.restore();

        // Right gear
        ctx.save();
        ctx.translate(90, 0);
        ctx.rotate(rot);
        ctx.beginPath();
        ctx.arc(0, 0, 110, 0, Math.PI * 2);
        ctx.strokeStyle = '#F59E0B';
        ctx.lineWidth = 12;
        ctx.setLineDash([20, 15]);
        ctx.stroke();
        ctx.restore();

        // Center Lock core appearing at end
        if (p > 0.4) {
          const lockAlpha = (p - 0.4) / 0.6;
          ctx.globalAlpha = lockAlpha;
          ctx.beginPath();
          ctx.roundRect(-40, -20, 80, 70, 12);
          ctx.fillStyle = '#F8FAFC';
          ctx.fill();

          ctx.beginPath();
          ctx.arc(0, -20, 35, Math.PI, 0, false);
          ctx.strokeStyle = '#F8FAFC';
          ctx.lineWidth = 10;
          ctx.stroke();
        }
        break;
      }
      case 5: {
        // SCENE 5: THE VECTOR PIVOT (Bold gold arrow hitting barrier and bending 90 deg upward)
        const arrowProgress = easeOutCubic(p);
        const startX = -320;
        const barrierX = 120;
        
        let currentX = startX + (barrierX - startX) * Math.min(1, arrowProgress * 1.5);
        let currentY = 150;

        if (arrowProgress > 0.6) {
          const bendP = (arrowProgress - 0.6) / 0.4;
          currentY = 150 - (bendP * 300);
        }

        // Draw barrier wall
        ctx.beginPath();
        ctx.rect(barrierX, -100, 20, 350);
        ctx.fillStyle = 'rgba(56, 189, 248, 0.4)';
        ctx.fill();

        // Draw trajectory path trace
        ctx.beginPath();
        ctx.moveTo(startX, 150);
        ctx.lineTo(barrierX, 150);
        if (arrowProgress > 0.6) {
          ctx.lineTo(barrierX, -150);
        }
        ctx.strokeStyle = 'rgba(245, 158, 11, 0.3)';
        ctx.lineWidth = 4;
        ctx.setLineDash([8, 8]);
        ctx.stroke();
        ctx.setLineDash([]);

        // Draw Arrowhead / Node
        ctx.beginPath();
        ctx.arc(currentX, currentY, 24, 0, Math.PI * 2);
        ctx.fillStyle = '#F59E0B';
        ctx.shadowColor = '#F59E0B';
        ctx.shadowBlur = 25;
        ctx.fill();
        ctx.shadowBlur = 0;
        break;
      }
      case 6: {
        // SCENE 6: STEPPING STONE DYNAMICS (Floating minimalist rectangular platforms rising sequentially)
        const stepCount = 4;
        for (let i = 0; i < stepCount; i++) {
          const delay = i * 0.15;
          const sp = Math.max(0, Math.min(1, (p - delay) / (1 - delay)));
          const animSp = easeOutBack(sp);

          const px = -280 + (i * 180);
          const py = 200 - (i * 110) - ((1 - animSp) * 150);
          const pWidth = 140;
          const pHeight = 24;

          ctx.beginPath();
          ctx.roundRect(px, py, pWidth, pHeight, 8);
          ctx.fillStyle = (i === stepCount - 1) ? '#F59E0B' : '#38BDF8';
          ctx.shadowColor = (i === stepCount - 1) ? '#F59E0B' : '#38BDF8';
          ctx.shadowBlur = 15;
          ctx.fill();
          ctx.shadowBlur = 0;
        }
        break;
      }
      case 7: {
        // SCENE 7: SYSTEM REBOOT NOW (Disparate fragments converging into luminous gold core)
        const converge = easeOutCubic(p);
        const numParticles = 12;

        for (let i = 0; i < numParticles; i++) {
          const angle = (i * Math.PI * 2) / numParticles;
          const dist = 320 * (1 - converge);
          const px = Math.cos(angle) * dist;
          const py = Math.sin(angle) * dist;

          ctx.beginPath();
          ctx.arc(px, py, 12, 0, Math.PI * 2);
          ctx.fillStyle = (i % 2 === 0) ? '#38BDF8' : '#F59E0B';
          ctx.shadowColor = ctx.fillStyle;
          ctx.shadowBlur = 15;
          ctx.fill();
          ctx.shadowBlur = 0;
        }

        // Final central luminous core explosion at the end
        if (p > 0.7) {
          const coreRadius = ((p - 0.7) / 0.3) * 250;
          ctx.beginPath();
          ctx.arc(0, 0, coreRadius, 0, Math.PI * 2);
          ctx.fillStyle = 'rgba(245, 158, 11, ' + (1 - ((p-0.7)/0.3)) + ')';
          ctx.fill();
        }

        // Center master core
        const coreScale = easeOutBack(p);
        ctx.beginPath();
        ctx.arc(0, 0, 90 * coreScale, 0, Math.PI * 2);
        ctx.fillStyle = '#F59E0B';
        ctx.shadowColor = '#F59E0B';
        ctx.shadowBlur = 40;
        ctx.fill();
        ctx.shadowBlur = 0;
        break;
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
        raise FileNotFoundError(f"Timeline JSON not found at {TIMELINE_PATH}")
    if not os.path.exists(AUDIO_PATH):
        raise FileNotFoundError(f"Audio file not found at {AUDIO_PATH}")

    with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
        timeline_data = json.load(f)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    html_content = HTML_TEMPLATE.replace("TIMELINE_DATA_PLACEHOLDER", json.dumps(timeline_data))

    html_path = "/tmp/stage_fb.html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print("[TARI] Launching Playwright Chromium headless engine...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        context = await browser.new_context(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        page = await context.new_page()

        await page.goto(f"file://{html_path}")
        await page.wait_for_load_state("networkidle")

        # MANDATORY PREFLIGHT VISUAL SANITY CHECK
        print("[TARI] Running Preflight Visual Sanity Check at t=5.0s...")
        await page.evaluate("window.renderAtTime(5.0)")
        test_bytes = await page.screenshot(type="jpeg", quality=85)
        assert len(test_bytes) > 25000, f"Sanity check failed! Screenshot size too small: {len(test_bytes)} bytes."
        print(f"[TARI] Preflight Sanity Check PASSED! Screenshot payload: {len(test_bytes)} bytes.")

        # SETUP FFMPEG PIPE
        cmd = [
            FFMPEG_BIN, "-y",
            "-f", "image2pipe",
            "-vcodec", "mjpeg",
            "-r", str(FPS),
            "-i", "-",
            "-i", AUDIO_PATH,
            "-f", "lavfi",
            "-i", f"anoisesrc=color=brown:amplitude=0.015:d={TOTAL_DUR+1:.2f}",
            "-filter_complex", "[2:a]lowpass=f=290,volume=0.26[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
            "-map", "0:v",
            "-map", "[aout]",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "veryfast",
            "-crf", "20",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            OUTPUT_MP4
        ]

        print(f"[TARI] Spawning FFmpeg rendering pipe -> {OUTPUT_MP4}")
        proc = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)

        total_frames = int(TOTAL_DUR * FPS)
        print(f"[TARI] Rendering {total_frames} frames across {TOTAL_DUR}s at {FPS} FPS...")

        for frame_idx in range(total_frames):
            t = frame_idx / FPS
            await page.evaluate(f"window.renderAtTime({t})")
            frame_bytes = await page.screenshot(type="jpeg", quality=90, animations="disabled")
            
            try:
                proc.stdin.write(frame_bytes)
                await proc.stdin.drain()
            except Exception as e:
                print(f"[TARI ERROR] Pipe broken at frame {frame_idx} (t={t:.2f}s): {e}")
                break

            if frame_idx % 120 == 0:
                print(f"[TARI] Progress: frame {frame_idx}/{total_frames} ({t:.2f}s / {TOTAL_DUR}s)")

        proc.stdin.close()
        stdout, stderr = await proc.communicate()

        if proc.returncode != 0:
            print(f"[TARI ERROR] FFmpeg failed with code {proc.returncode}")
            print(stderr.decode("utf-8", errors="ignore"))
        else:
            print(f"[TARI SUCCESS] Motion Pulse Reel successfully rendered to: {OUTPUT_MP4}")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())