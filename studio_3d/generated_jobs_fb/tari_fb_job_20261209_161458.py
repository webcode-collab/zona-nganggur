import os
import json
import asyncio
import subprocess
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_timeline_20261209_161458.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_audio_20261209_161458.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output_fb/motion_pulse_reel_20261209_161458.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 20
TOTAL_DUR = 50.352

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700;900&family=JetBrains+Mono:wght@700&display=swap');
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: #0D1117;
    font-family: 'Space Grotesk', sans-serif;
    color: #F0F6FC;
  }}
  canvas {{
    position: absolute;
    top: 0;
    left: 0;
    width: 1080px;
    height: 1920px;
  }}
  .hud {{
    position: absolute;
    top: 0; left: 0; width: 1080px; height: 1920px;
    pointer-events: none;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 60px 50px 130px 50px;
  }}
  .top-bar {{
    display: flex;
    flex-direction: column;
    gap: 16px;
  }}
  .progress-container {{
    display: flex;
    gap: 8px;
    width: 100%;
  }}
  .progress-segment {{
    flex: 1;
    height: 6px;
    background: rgba(255, 255, 255, 0.15);
    border-radius: 3px;
    overflow: hidden;
    position: relative;
  }}
  .progress-fill {{
    position: absolute;
    top: 0; left: 0; bottom: 0;
    width: 0%;
    background: linear-gradient(90deg, #F59E0B, #818CF8);
    border-radius: 3px;
  }}
  .header-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .tag-pill {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 24px;
    font-weight: 700;
    color: #F59E0B;
    background: rgba(245, 158, 11, 0.12);
    border: 1px solid rgba(245, 158, 11, 0.3);
    padding: 10px 24px;
    border-radius: 30px;
    letter-spacing: 2px;
    text-transform: uppercase;
  }}
  .brand {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 22px;
    font-weight: 700;
    color: rgba(255, 255, 255, 0.4);
    letter-spacing: 3px;
  }}
  .content-box {{
    margin-top: 100px;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }}
  .headline {{
    font-size: 64px;
    font-weight: 900;
    line-height: 1.1;
    text-transform: uppercase;
    letter-spacing: -1px;
    color: #FFFFFF;
    text-shadow: 0 10px 30px rgba(0,0,0,0.8);
  }}
  .watermark {{
    align-self: center;
    font-family: 'JetBrains Mono', monospace;
    font-size: 26px;
    color: rgba(245, 158, 11, 0.7);
    letter-spacing: 4px;
    text-transform: uppercase;
  }}
</style>
</head>
<body>
  <canvas id="stage" width="1080" height="1920"></canvas>
  <div class="hud">
    <div class="top-bar">
      <div class="progress-container" id="progressContainer"></div>
      <div class="header-row">
        <div class="tag-pill" id="tagPill">01 STUCK</div>
        <div class="brand">MOTION PULSE</div>
      </div>
    </div>
    <div class="content-box">
      <div class="headline" id="headlineText">THE IMMOVABLE WALL</div>
    </div>
    <div class="watermark">@MotionPulse</div>
  </div>

<script>
  const timeline = TIMELINE_JSON_PLACEHOLDER;
  const canvas = document.getElementById('stage');
  const ctx = canvas.getContext('2d');

  const progressContainer = document.getElementById('progressContainer');
  timeline.forEach((seg, i) => {{
    const segDiv = document.createElement('div');
    segDiv.className = 'progress-segment';
    segDiv.innerHTML = '<div class="progress-fill" id="prog-' + i + '"></div>';
    progressContainer.appendChild(segDiv);
  }});

  function renderAtTime(t) {{
    let activeSeg = timeline[0];
    let segIdx = 0;
    for (let i = 0; i < timeline.length; i++) {{
      if (t >= timeline[i].start && t <= timeline[i].end) {{
        activeSeg = timeline[i];
        segIdx = i;
        break;
      }}
      if (t > timeline[i].end) {{
        activeSeg = timeline[i];
        segIdx = i;
      }}
    }}

    document.getElementById('tagPill').innerText = activeSeg.tag;
    document.getElementById('headlineText').innerText = activeSeg.headline;

    for (let i = 0; i < timeline.length; i++) {{
      const fill = document.getElementById('prog-' + i);
      const s = timeline[i];
      const dur = s.end - s.start;
      if (t < s.start) {{
        fill.style.width = '0%';
      }} else if (t > s.end) {{
        fill.style.width = '100%';
      }} else {{
        let pct = ((t - s.start) / dur) * 100;
        fill.style.width = pct + '%';
      }}
    }}

    ctx.fillStyle = '#0D1117';
    ctx.fillRect(0, 0, 1080, 1920);

    const localT = t - activeSeg.start;
    const dur = activeSeg.end - activeSeg.start;
    const progress = Math.max(0, Math.min(1, localT / dur));

    ctx.save();
    
    // Background Grid & Atmosphere
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.03)';
    ctx.lineWidth = 2;
    for (let x = 0; x < 1080; x += 60) {{
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1920); ctx.stroke();
    }}
    for (let y = 0; y < 1920; y += 60) {{
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1080, y); ctx.stroke();
    }}

    // Ambient Sparks & Particles
    for (let i = 0; i < 30; i++) {{
      let px = (Math.sin(i * 99 + t * 0.5) * 500 + 540) % 1080;
      let py = (Math.cos(i * 33 + t * 0.8) * 900 + 960) % 1920;
      let pSize = (i % 3) + 2;
      ctx.fillStyle = (i % 2 === 0) ? 'rgba(245, 158, 11, 0.6)' : 'rgba(129, 140, 248, 0.6)';
      ctx.beginPath();
      ctx.arc(px, py, pSize, 0, Math.PI * 2);
      ctx.fill();
    }}

    // Scene Specific Visual Metaphors based on segIdx
    const cx = 540;
    const cy = 1150;

    if (segIdx === 0) {{
      // Scene 0: The Immovable Wall (Character pushing steel barrier, energy draining)
      let pushOffset = Math.sin(progress * Math.PI * 6) * 8;
      
      // Steel Barrier
      ctx.fillStyle = '#1E293B';
      ctx.fillRect(cx - 200 + pushOffset, cy - 350, 400, 700);
      ctx.strokeStyle = '#F59E0B';
      ctx.lineWidth = 4;
      ctx.strokeRect(cx - 200 + pushOffset, cy - 350, 400, 700);

      // Energy Bar indicator above wall
      ctx.fillStyle = 'rgba(255,255,255,0.1)';
      ctx.fillRect(cx - 150, cy - 420, 300, 20);
      let energyWidth = 300 * (1 - progress * 0.7);
      ctx.fillStyle = '#F59E0B';
      ctx.fillRect(cx - 150, cy - 420, energyWidth, 20);

      // Minimalist Character
      drawCharacter(cx - 120 + pushOffset * 0.5, cy, 1, '#818CF8', true);

    }} else if (segIdx === 1) {{
      // Scene 1: Forcing the Wrong Angle (Sparks flying, red warning aura)
      let shake = (Math.random() - 0.5) * 12;
      
      // Red Warning Frame
      ctx.strokeStyle = 'rgba(239, 68, 68, ' + (0.3 + Math.sin(t * 10) * 0.3) + ')';
      ctx.lineWidth = 16;
      ctx.strokeRect(40, 40, 1000, 1840);

      // Fritted Barrier
      ctx.fillStyle = '#331C1C';
      ctx.fillRect(cx - 180 + shake, cy - 350, 360, 700);
      ctx.strokeStyle = '#EF4444';
      ctx.lineWidth = 6;
      ctx.strokeRect(cx - 180 + shake, cy - 350, 360, 700);

      // Sparks flying
      for (let s = 0; s < 12; s++) {{
        let sx = cx + (Math.sin(s * 50 + t * 20) * 150);
        let sy = cy - 100 + (Math.cos(s * 30 + t * 15) * 150);
        ctx.fillStyle = '#F59E0B';
        ctx.fillRect(sx, sy, 6, 6);
      }}

      drawCharacter(cx - 100 + shake, cy, 1, '#EF4444', true);

    }} else if (segIdx === 2) {{
      // Scene 2: Flip The Polarity (Character taps badge, indigo pulse)
      let pulseR = progress * 600;
      
      ctx.strokeStyle = 'rgba(129, 140, 248, ' + (1 - progress) + ')';
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.arc(cx, cy, pulseR, 0, Math.PI * 2);
      ctx.stroke();

      // Environment shifting color
      ctx.fillStyle = 'rgba(129, 140, 248, ' + (0.15 * (1 - progress)) + ')';
      ctx.fillRect(0, 0, 1080, 1920);

      drawCharacter(cx, cy, 0, '#818CF8', false);

    }} else if (segIdx === 3) {{
      // Scene 3: Attract The Solution (Wall splits apart magnetically, glowing indigo paths)
      let splitDist = progress * 250;

      // Left Wall Part
      ctx.fillStyle = '#1E1B4B';
      ctx.fillRect(cx - 220 - splitDist, cy - 350, 180, 700);
      ctx.strokeStyle = '#818CF8';
      ctx.lineWidth = 4;
      ctx.strokeRect(cx - 220 - splitDist, cy - 350, 180, 700);

      // Right Wall Part
      ctx.fillStyle = '#1E1B4B';
      ctx.fillRect(cx + 40 + splitDist, cy - 350, 180, 700);
      ctx.strokeRect(cx + 40 + splitDist, cy - 350, 180, 700);

      // Magnetic Path beam in center
      ctx.fillStyle = 'rgba(129, 140, 248, 0.4)';
      ctx.fillRect(cx - 15, cy - 350, 30, 700);

      drawCharacter(cx, cy + 50, 0, '#F59E0B', false);

    }} else if (segIdx === 4) {{
      // Scene 4: Aligning Rotating Rings (Geometric rings aligning smoothly)
      let angle = progress * Math.PI * 2;
      
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(angle * 0.5);
      ctx.strokeStyle = '#F59E0B';
      ctx.lineWidth = 8;
      ctx.beginPath(); ctx.arc(0, 0, 220, 0, Math.PI * 1.5); ctx.stroke();
      ctx.restore();

      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(-angle);
      ctx.strokeStyle = '#818CF8';
      ctx.lineWidth = 8;
      ctx.beginPath(); ctx.arc(0, 0, 140, 0, Math.PI * 1.5); ctx.stroke();
      ctx.restore();

      drawCharacter(cx, cy, 0, '#FFFFFF', false);

    }} else if (segIdx === 5) {{
      // Scene 5: Climbing Fractured Steps (Ascending platform steps)
      let stepOffset = progress * 100;
      
      for (let i = 0; i < 4; i++) {{
        let stepY = cy + 200 - (i * 120);
        let stepX = cx - 150 + (i * 70);
        ctx.fillStyle = '#1E293B';
        ctx.fillRect(stepX, stepY, 220, 30);
        ctx.strokeStyle = '#818CF8';
        ctx.lineWidth = 3;
        ctx.strokeRect(stepX, stepY, 220, 30);
      }}

      let charStepX = cx - 80 + (progress * 210);
      let charStepY = cy - 60 - (progress * 180);
      drawCharacter(charStepX, charStepY, 0, '#F59E0B', false);

    }} else if (segIdx === 6) {{
      // Scene 6: Crossing The Bridge of Light (Photon bridge forming across chasm)
      let bridgeWidth = progress * 600;

      // Chasm edges
      ctx.fillStyle = '#090D12';
      ctx.fillRect(cx - 350, cy - 100, 150, 400);
      ctx.fillRect(cx + 200, cy - 100, 150, 400);

      // Glowing Bridge
      ctx.fillStyle = '#818CF8';
      ctx.fillRect(cx - 200, cy + 100, bridgeWidth, 16);
      ctx.shadowColor = '#818CF8';
      ctx.shadowBlur = 25;
      ctx.fillRect(cx - 200, cy + 100, bridgeWidth, 16);
      ctx.shadowBlur = 0;

      let charBridgeX = cx - 200 + bridgeWidth * 0.8;
      drawCharacter(charBridgeX, cy + 60, 0, '#F59E0B', false);

    }} else {{
      // Scene 7: The Master Blueprint (Unified core pulsing with cosmic energy)
      let coreScale = 1 + Math.sin(progress * Math.PI * 4) * 0.1;

      ctx.save();
      ctx.translate(cx, cy);
      ctx.scale(coreScale, coreScale);
      
      // Outer ring
      ctx.strokeStyle = '#F59E0B';
      ctx.lineWidth = 10;
      ctx.beginPath(); ctx.arc(0, 0, 250, 0, Math.PI * 2); ctx.stroke();

      // Inner electric ring
      ctx.strokeStyle = '#818CF8';
      ctx.lineWidth = 14;
      ctx.beginPath(); ctx.arc(0, 0, 160, 0, Math.PI * 2); ctx.stroke();

      // Core center
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath(); ctx.arc(0, 0, 60, 0, Math.PI * 2); ctx.fill();

      ctx.restore();

      drawCharacter(cx, cy + 350, 0, '#818CF8', false);
    }}

    ctx.restore();
  }}

  function drawCharacter(x, y, posture, accentColor, isPushing) {{
    ctx.save();
    ctx.translate(x, y);

    // Head
    ctx.fillStyle = '#F0F6FC';
    ctx.beginPath();
    ctx.arc(0, -110, 32, 0, Math.PI * 2);
    ctx.fill();

    // Torso (Casual t-shirt styling)
    ctx.fillStyle = accentColor;
    ctx.beginPath();
    ctx.roundRect(-30, -70, 60, 110, 12);
    ctx.fill();

    // Limbs / Arms
    ctx.strokeStyle = '#F0F6FC';
    ctx.lineWidth = 12;
    ctx.lineCap = 'round';

    if (isPushing) {{
      // Pushing arms forward
      ctx.beginPath();
      ctx.moveTo(-25, -40);
      ctx.lineTo(-90, -20);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(25, -40);
      ctx.lineTo(90, -20);
      ctx.stroke();
    }} else {{
      // Relaxed arms
      ctx.beginPath();
      ctx.moveTo(-25, -40);
      ctx.lineTo(-50, 20);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(25, -40);
      ctx.lineTo(50, 20);
      ctx.stroke();
    }}

    // Legs
    ctx.beginPath();
    ctx.moveTo(-15, 40);
    ctx.lineTo(-25, 130);
    ctx.stroke();

    ctx.beginPath();
    ctx.moveTo(15, 40);
    ctx.lineTo(25, 130);
    ctx.stroke();

    ctx.restore();
  }}
</script>
</body>
</html>
"""

async def main():
    print("-> Loading Timeline from JSON...")
    with open(TIMELINE_PATH, "r") as f:
        timeline_data = json.load(f)

    print(f"-> Loaded {len(timeline_data)} timeline segments.")

    html_content = HTML_TEMPLATE.replace("TIMELINE_JSON_PLACEHOLDER", json.dumps(timeline_data))
    
    html_path = Path("/tmp/stage_fb.html")
    html_path.write_text(html_content, encoding="utf-8")

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    print("-> Launching FFmpeg subprocess...")
    ffmpeg_cmd = [
        FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS),
        "-i", "-", "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.018:d={TOTAL_DUR+1:.2f}",
        "-filter_complex", "[2:a]lowpass=f=340,volume=0.32[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    print("-> Launching Playwright browser...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path.absolute()}")

        total_frames = int(TOTAL_DUR * FPS)
        print(f"-> Rendering {total_frames} frames at {FPS} FPS...")

        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"renderAtTime({t:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)
            if i % 50 == 0:
                print(f"   Rendered frame {i}/{total_frames} (t={t:.2f}s)")

        await browser.close()

    proc.stdin.close()
    proc.wait()
    print(f"-> Rendering complete! Output saved to: {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())