import os
import sys
import json
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261217_093829.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261217_093829.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261217_093829.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 91.896

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&display=swap');
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background: #F8F6F0;
    font-family: 'Space Grotesk', sans-serif;
    overflow: hidden;
    color: #111111;
  }
  canvas {
    display: block;
    width: 1080px;
    height: 1920px;
  }
</style>
</head>
<body>
<canvas id="stage" width="1080" height="1920"></canvas>
<script>
  const timeline = TIMELINE_JSON_PLACEHOLDER;
  const canvas = document.getElementById('stage');
  const ctx = canvas.getContext('2d');

  function getSegment(t) {
    for (let s of timeline) {
      if (t >= s.start && t <= s.end) return s;
    }
    return timeline[timeline.length - 1] || timeline[0];
  }

  function renderAtTime(t) {
    ctx.clearRect(0, 0, 1080, 1920);
    
    // Background tint
    ctx.fillStyle = '#F8F6F0';
    ctx.fillRect(0, 0, 1080, 1920);

    // Subtle grid lines
    ctx.strokeStyle = 'rgba(17, 17, 17, 0.03)';
    ctx.lineWidth = 1;
    for(let x=100; x<1080; x+=100) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1920); ctx.stroke();
    }
    for(let y=100; y<1920; y+=100) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1080, y); ctx.stroke();
    }

    const seg = getSegment(t);
    const segDur = Math.max(0.1, seg.end - seg.start);
    const localT = Math.max(0, Math.min(1, (t - seg.start) / segDur));
    const idx = seg.index !== undefined ? seg.index : 0;

    // Top progress indicators
    const segWidth = (1080 - 120 - (timeline.length - 1) * 8) / timeline.length;
    for (let i = 0; i < timeline.length; i++) {
      let bx = 60 + i * (segWidth + 8);
      ctx.fillStyle = i < idx ? '#111111' : (i === idx ? '#FACC15' : 'rgba(17,17,17,0.15)');
      ctx.fillRect(bx, 80, segWidth, 6);
    }

    // Brand Badge
    ctx.fillStyle = '#111111';
    ctx.font = '500 24px "Space Grotesk"';
    ctx.fillText("YAK BAYAK • MINIMALIST", 60, 140);

    // Scene-specific visual rendering (all Minimalist style)
    ctx.save();
    ctx.translate(540, 900);

    if (idx % 6 === 0) {
      // Slump / Dip chart
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(-350, -200);
      ctx.bezierCurveTo(-150, -200, -100, 200, 0, 200);
      ctx.bezierCurveTo(150, 200, 250, -100, 350, -150);
      ctx.stroke();

      let dotX = -350 + localT * 700;
      let dotY = Math.sin(localT * Math.PI * 2) * 150 + (localT * 50);
      ctx.fillStyle = '#FACC15';
      ctx.beginPath();
      ctx.arc(dotX, dotY, 24, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 4;
      ctx.stroke();
    } else if (idx % 6 === 1) {
      // Starting Spike / Upward arrow
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(-300, 300);
      let targetX = 300 * localT;
      let targetY = 300 - 600 * localT;
      ctx.lineTo(targetX, targetY);
      ctx.stroke();

      ctx.fillStyle = '#FACC15';
      ctx.beginPath();
      ctx.arc(targetX, targetY, 32, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 4;
      ctx.stroke();
    } else if (idx % 6 === 2) {
      // Pendulum
      let angle = Math.sin(localT * Math.PI * 4) * 0.8 * (1 - localT * 0.5);
      ctx.rotate(angle);
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(0, -300);
      ctx.lineTo(0, 100);
      ctx.stroke();

      ctx.fillStyle = '#FACC15';
      ctx.beginPath();
      ctx.arc(0, 100, 45, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 6;
      ctx.stroke();
    } else if (idx % 6 === 3) {
      // Geometric box / Dotted border
      let scale = 0.8 + Math.sin(localT * Math.PI) * 0.2;
      ctx.scale(scale, scale);
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 4;
      ctx.setLineDash([12, 12]);
      ctx.strokeRect(-250, -250, 500, 500);

      ctx.fillStyle = '#FACC15';
      ctx.beginPath();
      ctx.arc(0, 0, 60 * localT, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 4;
      ctx.stroke();
    } else if (idx % 6 === 4) {
      // Concentric minimalist circles
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 4;
      for (let r = 100; r <= 400; r += 100) {
        ctx.beginPath();
        ctx.arc(0, 0, r * (0.5 + 0.5 * localT), 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.fillStyle = '#FACC15';
      ctx.beginPath();
      ctx.arc(0, 0, 40, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    } else {
      // Clean Minimalist Balance Scale / Lines
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(-350, 0);
      ctx.lineTo(350, 0);
      ctx.stroke();

      let tilt = Math.sin(localT * Math.PI * 2) * 20;
      ctx.beginPath();
      ctx.moveTo(0, -100);
      ctx.lineTo(0, 0);
      ctx.stroke();

      ctx.fillStyle = '#FACC15';
      ctx.fillRect(-350 + tilt, 10, 80, 80);
      ctx.strokeRect(-350 + tilt, 10, 80, 80);

      ctx.fillStyle = '#111111';
      ctx.fillRect(270 - tilt, 10, 80, 80);
      ctx.strokeRect(270 - tilt, 10, 80, 80);
    }
    ctx.restore();

    // Safe zone Typography & Caption Box at bottom
    ctx.fillStyle = 'rgba(255, 255, 255, 0.85)';
    ctx.fillRect(60, 1500, 960, 240);
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 4;
    ctx.strokeRect(60, 1500, 960, 240);

    ctx.fillStyle = '#FACC15';
    ctx.fillRect(90, 1530, 160, 40);
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 3;
    ctx.strokeRect(90, 1530, 160, 40);

    ctx.fillStyle = '#111111';
    ctx.font = '700 18px "Space Grotesk"';
    ctx.fillText((seg.tag || "MINIMALIST").toUpperCase(), 110, 1556);

    ctx.fillStyle = '#111111';
    ctx.font = '700 48px "Space Grotesk"';
    let headlineText = seg.headline || "";
    ctx.fillText(headlineText, 90, 1660);
  }
</script>
</body>
</html>
"""

async def main():
    if not os.path.exists(TIMELINE_PATH):
        print(f"Error: TIMELINE_PATH not found at {TIMELINE_PATH}")
        sys.exit(1)

    with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
        timeline_data = json.load(f)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    html_content = HTML_TEMPLATE.replace("TIMELINE_JSON_PLACEHOLDER", json.dumps(timeline_data))
    html_path = Path("/tmp/stage_minimalist.html")
    html_path.write_text(html_content, encoding="utf-8")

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
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path.absolute()}")

        total_frames = int(TOTAL_DUR * FPS)
        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"renderAtTime({t:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)

        await browser.close()

    proc.stdin.close()
    proc.wait()
    print(f"Successfully rendered Minimalist video to {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())