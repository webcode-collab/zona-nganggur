import os
import json
import asyncio
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_timeline_20261210_194130.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_audio_20261210_194130.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output_fb/motion_pulse_reel_20261210_194130.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 24
TOTAL_DUR = 42.744
PALETTE = {
    "bg_dark": "#070B14",
    "bg_mid": "#0F172A",
    "accent": "#38BDF8",
    "highlight": "#F59E0B"
}

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Motion Pulse Reel</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background-color: #070B14;
    font-family: 'Plus Jakarta+Sans', sans-serif;
    overflow: hidden;
    position: relative;
    color: #F8FAFC;
  }

  .grid-bg {
    position: absolute;
    top: 0; left: 0; width: 1080px; height: 1920px;
    background-image: 
      linear-gradient(to right, rgba(56, 189, 248, 0.04) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(56, 189, 248, 0.04) 1px, transparent 1px);
    background-size: 60px 60px;
    z-index: 1;
  }

  canvas {
    position: absolute;
    top: 0; left: 0;
    width: 1080px; height: 1920px;
    z-index: 2;
  }

  .ui-layer {
    position: absolute;
    top: 0; left: 0; width: 1080px; height: 1920px;
    z-index: 3;
    pointer-events: none;
    display: flex;
    flex-direction: column;
    padding: 60px 80px;
  }

  /* Top Progress Segments */
  .progress-container {
    display: flex;
    gap: 8px;
    width: 100%;
    height: 6px;
    margin-bottom: 30px;
  }
  .progress-bar-bg {
    flex: 1;
    background: rgba(255, 255, 255, 0.15);
    border-radius: 3px;
    overflow: hidden;
    position: relative;
  }
  .progress-bar-fill {
    width: 0%;
    height: 100%;
    background: #38BDF8;
    border-radius: 3px;
  }

  /* Badge */
  .badge-wrapper {
    align-self: flex-start;
    background: rgba(15, 23, 42, 0.85);
    border: 1.5px solid rgba(56, 189, 248, 0.4);
    padding: 8px 18px;
    border-radius: 20px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 18px;
    font-weight: 700;
    color: #38BDF8;
    letter-spacing: 2px;
    margin-bottom: 25px;
    box-shadow: 0 4px 20px rgba(56, 189, 248, 0.15);
  }

  /* Headline */
  .headline-container {
    min-height: 150px;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
  }
  .headline {
    font-size: 60px;
    font-weight: 800;
    line-height: 1.15;
    color: #FFFFFF;
    text-transform: uppercase;
    letter-spacing: -1px;
  }
  .highlight-pill {
    display: inline-block;
    padding: 0px 14px;
    border-radius: 8px;
    background: #38BDF8;
    color: #070B14;
    transform: translateY(-4px);
  }
  .highlight-pill.alt {
    background: #F59E0B;
  }

  /* Stage Card Frame */
  .stage-frame {
    position: absolute;
    top: 580px;
    left: 80px;
    width: 920px;
    height: 780px;
    background: rgba(15, 23, 42, 0.72);
    border: 1.5px solid rgba(56, 189, 248, 0.25);
    border-radius: 28px;
    backdrop-filter: blur(16px);
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.5);
    overflow: hidden;
  }

  /* Subtitle / Narration Box */
  .subtitle-container {
    position: absolute;
    top: 1400px;
    left: 80px;
    width: 920px;
    min-height: 140px;
    background: rgba(7, 11, 20, 0.85);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 20px;
    padding: 24px 32px;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
  }
  .subtitle-text {
    font-size: 30px;
    font-weight: 600;
    line-height: 1.4;
    color: #E2E8F0;
  }
  .subtitle-text span.active {
    color: #38BDF8;
    font-weight: 700;
    text-shadow: 0 0 12px rgba(56, 189, 248, 0.4);
  }

  /* Watermark */
  .watermark {
    position: absolute;
    bottom: 50px;
    width: 100%;
    text-align: center;
    font-family: 'JetBrains Mono', monospace;
    font-size: 18px;
    font-weight: 500;
    color: rgba(248, 250, 252, 0.4);
    letter-spacing: 3px;
  }
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <canvas id="motionCanvas" width="920" height="780" style="position: absolute; top: 580px; left: 80px;"></canvas>

  <div class="ui-layer">
    <div class="progress-container" id="progressContainer"></div>
    <div class="badge-wrapper" id="badgeTag">01 // GRAVITY</div>
    <div class="headline-container">
      <div class="headline" id="headlineText">GRAVITATIONAL PULL TRAPS</div>
    </div>
  </div>

  <div class="stage-frame"></div>

  <div class="subtitle-container">
    <div class="subtitle-text" id="subtitleText">Loading narration...</div>
  </div>

  <div class="watermark">@MotionPulse // ORBITAL ESCAPE BLUEPRINT</div>

<script>
  const TIMELINE = __TIMELINE_JSON__;
  const canvas = document.getElementById('motionCanvas');
  const ctx = canvas.getContext('2d');

  // Build progress bars
  const progContainer = document.getElementById('progressContainer');
  TIMELINE.forEach((seg, idx) => {
    const bg = document.createElement('div');
    bg.className = 'progress-bar-bg';
    const fill = document.createElement('div');
    fill.className = 'progress-bar-fill';
    fill.id = `prog-fill-${idx}`;
    bg.appendChild(fill);
    progContainer.appendChild(bg);
  });

  function getActiveSegment(t) {
    for (let i = 0; i < TIMELINE.length; i++) {
      if (t >= TIMELINE[i].start && t <= TIMELINE[i].end) {
        return { seg: TIMELINE[i], index: i };
      }
    }
    return { seg: TIMELINE[TIMELINE.length - 1], index: TIMELINE.length - 1 };
  }

  function easeOutCubic(x) { return 1 - Math.pow(1 - x, 3); }
  function easeOutBack(x) {
    const c1 = 1.70158;
    const c3 = c1 + 1;
    return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
  }

  function renderAtTime(t) {
    const { seg, index } = getActiveSegment(t);
    const dur = seg.end - seg.start;
    const p = Math.max(0, Math.min(1, (t - seg.start) / (dur || 0.001)));

    // Update UI Elements
    document.getElementById('badgeTag').innerText = seg.tag;
    
    // Format headline with highlight word in pill
    const hw = seg.highlight_word;
    let hlHtml = seg.headline;
    if (hw && hlHtml.includes(hw)) {
      const isAlt = index % 2 === 1;
      hlHtml = hlHtml.replace(hw, `<span class="highlight-pill ${isAlt ? 'alt' : ''}">${hw}</span>`);
    }
    document.getElementById('headlineText').innerHTML = hlHtml;

    // Subtitle active word highlighting
    const words = seg.text.split(' ');
    const activeWordIdx = Math.floor(p * words.length);
    const subHtml = words.map((w, wi) => wi <= activeWordIdx ? `<span class="active">${w}</span>` : w).join(' ');
    document.getElementById('subtitleText').innerHTML = subHtml;

    // Progress bars update
    TIMELINE.forEach((s, idx) => {
      const fill = document.getElementById(`prog-fill-${idx}`);
      if (idx < index) {
        fill.style.width = '100%';
      } else if (idx === index) {
        fill.style.width = (p * 100) + '%';
      } else {
        fill.style.width = '0%';
      }
    });

    // Canvas Motion Graphics Rendering per Scene
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const cw = canvas.width;
    const ch = canvas.height;
    const cx = cw / 2;
    const cy = ch / 2;

    ctx.save();
    switch(index) {
      case 0: {
        // Gravitational Pull / Vortex
        const pulse = Math.sin(t * 6) * 15;
        for (let r = 350; r > 50; r -= 50) {
          ctx.beginPath();
          ctx.arc(cx, cy, r * (1 - p * 0.3) + pulse, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(56, 189, 248, ${0.15 + (r/350)*0.2})`;
          ctx.lineWidth = 2;
          ctx.stroke();
        }
        // Glowing Data Nodes Sucked In
        const count = 16;
        for (let i = 0; i < count; i++) {
          const angle = (i / count) * Math.PI * 2 + t * 1.5;
          const dist = (350 * (1 - p)) + (i % 3) * 20;
          const x = cx + Math.cos(angle) * dist;
          const y = cy + Math.sin(angle) * dist;
          ctx.beginPath();
          ctx.arc(x, y, 6, 0, Math.PI * 2);
          ctx.fillStyle = i % 2 === 0 ? '#38BDF8' : '#F59E0B';
          ctx.shadowColor = ctx.fillStyle;
          ctx.shadowBlur = 15;
          ctx.fill();
        }
        break;
      }
      case 1: {
        // Linear Thinking Crash against Glass Wall
        const arrowX = -100 + p * (cx + 40 - (-100));
        // Arrow
        ctx.beginPath();
        ctx.moveTo(arrowX - 120, cy);
        ctx.lineTo(arrowX, cy);
        ctx.strokeStyle = '#FFFFFF';
        ctx.lineWidth = 8;
        ctx.lineCap = 'round';
        ctx.shadowColor = '#38BDF8';
        ctx.shadowBlur = 20;
        ctx.stroke();

        // Arrowhead
        ctx.beginPath();
        ctx.moveTo(arrowX, cy);
        ctx.lineTo(arrowX - 30, cy - 20);
        ctx.lineTo(arrowX - 30, cy + 20);
        ctx.closePath();
        ctx.fillStyle = '#FFFFFF';
        ctx.fill();

        // Glass Block Barrier
        ctx.fillStyle = 'rgba(245, 158, 11, 0.2)';
        ctx.strokeStyle = '#F59E0B';
        ctx.lineWidth = 4;
        ctx.fillRect(cx + 40, cy - 160, 40, 320);
        ctx.strokeRect(cx + 40, cy - 160, 40, 320);

        // Crash Particles if p > 0.5
        if (p > 0.5) {
          const cp = (p - 0.5) * 2;
          for (let i = 0; i < 20; i++) {
            const ang = (i / 20) * Math.PI * 2;
            const dist = cp * 180;
            const px = cx + 60 + Math.cos(ang) * dist;
            const py = cy + Math.sin(ang) * dist;
            ctx.beginPath();
            ctx.arc(px, py, 4, 0, Math.PI * 2);
            ctx.fillStyle = '#F59E0B';
            ctx.shadowBlur = 10;
            ctx.fill();
          }
        }
        break;
      }
      case 2: {
        // Mental Models Prism Card
        const scale = easeOutBack(p);
        ctx.save();
        ctx.translate(cx, cy);
        ctx.scale(scale, scale);
        
        ctx.fillStyle = 'rgba(15, 23, 42, 0.9)';
        ctx.strokeStyle = '#38BDF8';
        ctx.lineWidth = 3;
        ctx.shadowColor = '#38BDF8';
        ctx.shadowBlur = 30;
        ctx.beginPath();
        ctx.roundRect(-180, -140, 360, 280, 20);
        ctx.fill();
        ctx.stroke();

        // Highlighter Sweep
        ctx.fillStyle = 'rgba(245, 158, 11, 0.25)';
        ctx.fillRect(-140, -40, 280 * Math.min(1, p * 1.5), 60);

        // Neon Light Beams refracted
        ctx.beginPath();
        ctx.moveTo(-180, 0);
        ctx.lineTo(180, -60);
        ctx.strokeStyle = '#38BDF8';
        ctx.lineWidth = 4;
        ctx.stroke();

        ctx.restore();
        break;
      }
      case 3: {
        // Expand Your View (Grid / Scale back)
        const gridScale = 0.5 + p * 0.5;
        ctx.save();
        ctx.translate(cx, cy);
        ctx.scale(gridScale, gridScale);

        const rows = 5;
        const cols = 5;
        const spacing = 80;
        for (let r = 0; r < rows; r++) {
          for (let c = 0; c < cols; c++) {
            const x = (c - cols/2 + 0.5) * spacing;
            const y = (r - rows/2 + 0.5) * spacing;
            ctx.fillStyle = (r === 2 && c === 2) ? '#F59E0B' : 'rgba(56, 189, 248, 0.3)';
            ctx.beginPath();
            ctx.roundRect(x - 25, y - 25, 50, 50, 10);
            ctx.fill();
          }
        }
        ctx.restore();
        break;
      }
      case 4: {
        // Smart Leverage Fulcrum & Pivot
        const angle = Math.sin(p * Math.PI * 1.5) * 0.35;
        ctx.save();
        ctx.translate(cx, cy + 80);

        // Fulcrum triangle
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(-40, 80);
        ctx.lineTo(40, 80);
        ctx.closePath();
        ctx.fillStyle = '#38BDF8';
        ctx.fill();

        // Rotating Bar
        ctx.rotate(angle);
        ctx.fillStyle = '#F59E0B';
        ctx.shadowColor = '#F59E0B';
        ctx.shadowBlur = 20;
        ctx.beginPath();
        ctx.roundRect(-260, -25, 520, 50, 12);
        ctx.fill();

        ctx.restore();
        break;
      }
      case 5: {
        // Pure Momentum Wave Flow
        ctx.beginPath();
        ctx.moveTo(-100, cy);
        for (let x = -100; x <= cw + 100; x += 10) {
          const freq = 0.015;
          const amp = 80 * (1 - p) + 20;
          const y = cy + Math.sin(x * freq + t * 4) * amp;
          ctx.lineTo(x, y);
        }
        ctx.strokeStyle = '#38BDF8';
        ctx.lineWidth = 6;
        ctx.shadowColor = '#38BDF8';
        ctx.shadowBlur = 25;
        ctx.stroke();

        // Beacon gliding
        const bx = -100 + p * (cw + 200);
        const by = cy + Math.sin(bx * 0.015 + t * 4) * (80 * (1 - p) + 20);
        ctx.beginPath();
        ctx.arc(bx, by, 14, 0, Math.PI * 2);
        ctx.fillStyle = '#F59E0B';
        ctx.shadowColor = '#F59E0B';
        ctx.shadowBlur = 30;
        ctx.fill();
        break;
      }
      case 6: {
        // Clarity Defeats Complexity (Geometric assembly)
        const ap = easeOutCubic(p);
        const nodes = [
          {x: -200, y: -150}, {x: 200, y: -150},
          {x: -200, y: 150}, {x: 200, y: 150},
          {x: 0, y: 0}
        ];
        
        // Draw connecting wireframes
        ctx.strokeStyle = 'rgba(56, 189, 248, 0.4)';
        ctx.lineWidth = 3;
        nodes.forEach((n1, i) => {
          nodes.forEach((n2, j) => {
            if (i < j) {
              const startX = cx + n1.x * (2 - ap);
              const startY = cy + n1.y * (2 - ap);
              const endX = cx + n2.x * (2 - ap);
              const endY = cy + n2.y * (2 - ap);
              ctx.beginPath();
              ctx.moveTo(startX, startY);
              ctx.lineTo(endX, endY);
              ctx.stroke();
            }
          });
        });

        // Draw nodes
        nodes.forEach(n => {
          const nx = cx + n.x * (2 - ap);
          const ny = cy + n.y * (2 - ap);
          ctx.beginPath();
          ctx.arc(nx, ny, 16, 0, Math.PI * 2);
          ctx.fillStyle = '#38BDF8';
          ctx.shadowColor = '#38BDF8';
          ctx.shadowBlur = 20;
          ctx.fill();
        });
        break;
      }
      case 7: {
        // Transform Every Obstacle -> Soaring Arrow Ascent
        const ascentY = cy + 150 - p * 400;
        
        ctx.save();
        ctx.translate(cx, ascentY);

        // Glowing Trail Particles
        for (let i = 0; i < 15; i++) {
          const ty = i * 25;
          ctx.beginPath();
          ctx.arc(0, ty, Math.max(2, 10 - i * 0.6), 0, Math.PI * 2);
          ctx.fillStyle = `rgba(245, 158, 11, ${Math.max(0, 1 - i * 0.07)})`;
          ctx.shadowColor = '#F59E0B';
          ctx.shadowBlur = 15;
          ctx.fill();
        }

        // Soaring Vertical Arrow
        ctx.beginPath();
        ctx.moveTo(0, 60);
        ctx.lineTo(0, -60);
        ctx.strokeStyle = '#FFFFFF';
        ctx.lineWidth = 10;
        ctx.lineCap = 'round';
        ctx.shadowColor = '#38BDF8';
        ctx.shadowBlur = 25;
        ctx.stroke();

        ctx.beginPath();
        ctx.moveTo(0, -60);
        ctx.lineTo(-25, -25);
        ctx.lineTo(25, -25);
        ctx.closePath();
        ctx.fillStyle = '#38BDF8';
        ctx.fill();

        ctx.restore();
        break;
      }
    }
    ctx.restore();
  }
</script>
</body>
</html>
"""

async def main():
    print("[TARI] Loading timeline from:", TIMELINE_PATH)
    with open(TIMELINE_PATH, "r") as f:
        timeline_data = json.load(f)

    html_content = HTML_TEMPLATE.replace("__TIMELINE_JSON__", json.dumps(timeline_data))
    html_path = os.path.abspath("stage_fb.html")
    with open(html_path, "w") as f:
        f.write(html_content)

    print("[TARI] Launching Playwright browser...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path}")
        await page.wait_for_load_state("networkidle")

        print("[TARI] Running Preflight Visual Sanity Check at t = 5.0s...")
        await page.evaluate("window.renderAtTime(5.0)")
        test_bytes = await page.screenshot(type="jpeg", quality=85)
        assert len(test_bytes) > 25000, f"Preflight failed! Screenshot size too small: {len(test_bytes)} bytes"
        print(f"[TARI] Preflight passed successfully! Screenshot size: {len(test_bytes)} bytes")

        os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
        
        ffmpeg_cmd = [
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

        print("[TARI] Starting FFmpeg process & rendering frames...")
        process = await asyncio.create_subprocess_exec(
            *ffmpeg_cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        total_frames = int(TOTAL_DUR * FPS)
        for frame_idx in range(total_frames):
            t = frame_idx / FPS
            await page.evaluate(f"window.renderAtTime({t})")
            frame_bytes = await page.screenshot(type="jpeg", quality=90, animations="disabled")
            
            try:
                process.stdin.write(frame_bytes)
                await process.stdin.drain()
            except Exception as e:
                print(f"[TARI] Error writing frame {frame_idx} at t={t}: {e}")
                break

            if frame_idx % 60 == 0:
                print(f"[TARI] Progress: frame {frame_idx}/{total_frames} (t={t:.2f}s)")

        process.stdin.close()
        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            print(f"[TARI] FFmpeg error output:\n{stderr.decode('utf-8', errors='ignore')}")
            raise RuntimeError(f"FFmpeg failed with exit code {process.returncode}")

        print(f"[TARI] Render complete! Successfully generated reel at: {OUTPUT_MP4}")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())