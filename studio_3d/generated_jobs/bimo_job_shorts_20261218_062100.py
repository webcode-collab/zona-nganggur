import os
import json
import asyncio
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261218_062100.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261218_062100.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261218_062100.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 120.672

HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;800&family=JetBrains+Mono:wght@500;700&display=swap');
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background: #FFFFFF;
    font-family: 'Plus Jakarta Sans', sans-serif;
    overflow: hidden;
    color: #1E3A8A;
    position: relative;
  }
  .grid-bg {
    position: absolute;
    top: 0; left: 0; width: 100%; height: 100%;
    background-image: 
      linear-gradient(to right, rgba(37, 99, 235, 0.05) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(37, 99, 235, 0.05) 1px, transparent 1px);
    background-size: 60px 60px;
    z-index: 1;
  }
  canvas {
    position: absolute;
    top: 0; left: 0;
    width: 1080px;
    height: 1920px;
    z-index: 2;
  }
  .ui-overlay {
    position: absolute;
    top: 0; left: 0; width: 100%; height: 100%;
    z-index: 10;
    pointer-events: none;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 60px 50px;
  }
  .header {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .progress-bars {
    display: flex;
    gap: 6px;
    width: 100%;
  }
  .progress-bar-wrap {
    flex: 1;
    height: 6px;
    background: rgba(30, 58, 138, 0.1);
    border-radius: 3px;
    overflow: hidden;
  }
  .progress-bar-fill {
    width: 0%;
    height: 100%;
    background: #2563EB;
    border-radius: 3px;
  }
  .top-badge {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .brand {
    font-family: 'JetBrains Mono', monospace;
    font-size: 18px;
    font-weight: 700;
    color: #1E3A8A;
    letter-spacing: 2px;
    background: rgba(37, 99, 235, 0.1);
    padding: 8px 16px;
    border-radius: 6px;
    border: 1px solid rgba(37, 99, 235, 0.2);
  }
  .tag-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 16px;
    font-weight: 700;
    color: #FFFFFF;
    background: #2563EB;
    padding: 8px 18px;
    border-radius: 6px;
    text-transform: uppercase;
    letter-spacing: 1px;
  }
  .footer-zone {
    position: absolute;
    bottom: 120px;
    left: 50px;
    right: 50px;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    z-index: 10;
  }
  .headline {
    font-size: 56px;
    font-weight: 800;
    color: #1E3A8A;
    line-height: 1.15;
    text-transform: uppercase;
    letter-spacing: -1px;
    max-width: 900px;
    text-shadow: 0 4px 12px rgba(30, 58, 138, 0.08);
  }
  .scene-desc {
    margin-top: 16px;
    font-size: 22px;
    font-weight: 600;
    color: #2563EB;
    background: rgba(255, 255, 255, 0.9);
    padding: 10px 24px;
    border-radius: 30px;
    border: 1px solid rgba(37, 99, 235, 0.2);
  }
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <canvas id="stage" width="1080" height="1920"></canvas>
  <div class="ui-overlay">
    <div class="header">
      <div class="progress-bars" id="progressBars"></div>
      <div class="top-badge">
        <div class="brand">YAK BAYAK • CORPORATE</div>
        <div class="tag-pill" id="tagPill">METRIC TRAP</div>
      </div>
    </div>
    <div class="footer-zone">
      <div class="headline" id="headlineText">THE METRIC TRAP</div>
      <div class="scene-desc" id="sceneDescText">Clean white slide featuring a pulsing blue KPI card.</div>
    </div>
  </div>

<script>
  const timeline = TIMELINE_DATA_PLACEHOLDER;
  const canvas = document.getElementById('stage');
  const ctx = canvas.getContext('2d');
  
  const progressBarsContainer = document.getElementById('progressBars');
  timeline.forEach((seg, idx) => {
    const wrap = document.createElement('div');
    wrap.className = 'progress-bar-wrap';
    const fill = document.createElement('div');
    fill.className = 'progress-bar-fill';
    fill.id = 'pfill-' + idx;
    wrap.appendChild(fill);
    progressBarsContainer.appendChild(wrap);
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

    const segDuration = currentSeg.end - currentSeg.start;
    const segElapsed = Math.max(0, Math.min(segDuration, t - currentSeg.start));
    const segProgress = segDuration > 0 ? segElapsed / segDuration : 0;

    for (let i = 0; i < timeline.length; i++) {
      const fillEl = document.getElementById('pfill-' + i);
      if (fillEl) {
        if (i < segIdx) {
          fillEl.style.width = '100%';
        } else if (i === segIdx) {
          fillEl.style.width = (segProgress * 100) + '%';
        } else {
          fillEl.style.width = '0%';
        }
      }
    }

    document.getElementById('tagPill').innerText = currentSeg.tag || 'CORPORATE';
    document.getElementById('headlineText').innerText = currentSeg.headline || '';
    document.getElementById('sceneDescText').innerText = currentSeg.scene_direction || '';

    ctx.clearRect(0, 0, 1080, 1920);
    
    ctx.save();
    
    const cx = 540;
    const cy = 900;
    
    ctx.shadowColor = 'rgba(30, 58, 138, 0.12)';
    ctx.shadowBlur = 40;
    ctx.shadowOffsetY = 15;

    ctx.fillStyle = '#FFFFFF';
    ctx.strokeStyle = '#2563EB';
    ctx.lineWidth = 3;
    
    const cardW = 760;
    const cardH = 820;
    const cardX = cx - cardW / 2;
    const cardY = cy - cardH / 2 - 40;
    
    ctx.beginPath();
    ctx.roundRect(cardX, cardY, cardW, cardH, 32);
    ctx.fill();
    ctx.stroke();

    ctx.shadowColor = 'transparent';

    ctx.fillStyle = '#1E3A8A';
    ctx.font = '700 28px "JetBrains Mono", monospace';
    ctx.textAlign = 'left';
    ctx.fillText("EXECUTIVE DASHBOARD // MODULE 0" + (segIdx + 1), cardX + 50, cardY + 70);

    ctx.fillStyle = 'rgba(37, 99, 235, 0.1)';
    ctx.beginPath();
    ctx.roundRect(cardX + 50, cardY + 110, cardW - 100, 2, 1);
    ctx.fill();

    const pulse = Math.sin(segElapsed * 4) * 10;
    
    if (segIdx % 4 === 0) {
      ctx.fillStyle = '#2563EB';
      ctx.beginPath();
      ctx.roundRect(cardX + 60, cardY + 150, cardW - 120, 180, 16);
      ctx.fill();

      ctx.fillStyle = '#FFFFFF';
      ctx.font = '800 64px "Plus Jakarta Sans", sans-serif';
      ctx.fillText("+$" + Math.floor(48200 + segProgress * 15300), cardX + 90, cardY + 260);

      ctx.fillStyle = 'rgba(255, 255, 255, 0.8)';
      ctx.font = '600 20px "JetBrains Mono", monospace';
      ctx.fillText("REAL-TIME PERFORMANCE INDEX", cardX + 90, cardY + 200);

      ctx.strokeStyle = '#FFFFFF';
      ctx.lineWidth = 4;
      ctx.beginPath();
      let prevY = cardY + 550;
      for (let x = 0; x < cardW - 120; x += 40) {
        let py = cardY + 550 - Math.sin((x + segElapsed * 100) * 0.02) * 80 - (x * 0.2);
        if (x === 0) ctx.moveTo(cardX + 60 + x, py);
        else ctx.lineTo(cardX + 60 + x, py);
      }
      ctx.stroke();

    } else if (segIdx % 4 === 1) {
      ctx.fillStyle = '#1E3A8A';
      ctx.font = '800 36px "Plus Jakarta Sans", sans-serif';
      ctx.fillText("SPREADSHEET CONVERSION", cardX + 60, cardY + 180);

      for (let i = 0; i < 5; i++) {
        let rowY = cardY + 240 + i * 90;
        ctx.fillStyle = i % 2 === 0 ? 'rgba(37, 99, 235, 0.04)' : 'rgba(30, 58, 138, 0.08)';
        ctx.beginPath();
        ctx.roundRect(cardX + 60, rowY, cardW - 120, 70, 12);
        ctx.fill();

        ctx.fillStyle = '#1E3A8A';
        ctx.font = '700 22px "JetBrains Mono", monospace';
        ctx.fillText("METRIC_NODE_0" + (i + 1), cardX + 90, rowY + 42);

        ctx.fillStyle = '#2563EB';
        ctx.fillText("ACTIVE", cardX + cardW - 200, rowY + 42);
      }

    } else if (segIdx % 4 === 2) {
      ctx.fillStyle = '#DC2626';
      ctx.font = '800 40px "Plus Jakarta Sans", sans-serif';
      ctx.fillText("⚠️ EXHAUSTION LOOP DETECTED", cardX + 60, cardY + 180);

      ctx.fillStyle = 'rgba(220, 38, 38, 0.1)';
      ctx.beginPath();
      ctx.roundRect(cardX + 60, cardY + 230, cardW - 120, 200, 16);
      ctx.fill();

      ctx.fillStyle = '#DC2626';
      ctx.font = '700 24px "JetBrains Mono", monospace';
      ctx.fillText("WARNING: HIGH BURNRATE IN PROGRESS", cardX + 90, cardY + 290);
      ctx.font = '600 20px "Plus Jakarta Sans", sans-serif';
      ctx.fillText("Performance tracking has exceeded sustainable cognitive load.", cardX + 90, cardY + 340);

    } else {
      ctx.fillStyle = '#2563EB';
      ctx.font = '800 40px "Plus Jakarta Sans", sans-serif';
      ctx.fillText("INVISIBLE GLASS CEILING", cardX + 60, cardY + 180);

      ctx.strokeStyle = '#2563EB';
      ctx.lineWidth = 6;
      ctx.setLineDash([12, 12]);
      ctx.beginPath();
      ctx.moveTo(cardX + 60, cardY + 500);
      ctx.lineTo(cardX + cardW - 60, cardY + 500);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.fillStyle = '#1E3A8A';
      ctx.font = '700 24px "JetBrains Mono", monospace';
      ctx.fillText("MAXIMUM VELOCITY REACHED", cardX + 60, cardY + 560);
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
    
    with open(TIMELINE_PATH, "r") as f:
        timeline_data = json.load(f)

    html_content = HTML_TEMPLATE.replace("TIMELINE_DATA_PLACEHOLDER", json.dumps(timeline_data))
    
    html_path = "/tmp/yak_bayak_stage.html"
    with open(html_path, "w") as f:
        f.write(html_content)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    cmd = [
        FFMPEG_BIN, "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-r", str(FPS),
        "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.02:d={TOTAL_DUR+1:.2f}",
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

    import subprocess
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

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
            await page.evaluate(f"renderAtTime({t:.4f})")
            jpeg_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(jpeg_bytes)

        await browser.close()

    proc.stdin.close()
    proc.wait()
    print(f"Successfully generated Corporate motion-graphics video: {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())