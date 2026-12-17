import os
import json
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_long_20261217_155644.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_long_20261217_155644.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_long_20261217_155644.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1920
HEIGHT = 1080
FPS = 15
TOTAL_DUR = 195.192

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;700;900&display=swap');
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1920px;
    height: 1080px;
    background: #0B0F19;
    font-family: 'Space Grotesk', sans-serif;
    overflow: hidden;
    color: #FACC15;
  }}
  canvas {{
    display: block;
    width: 1920px;
    height: 1080px;
  }}
</style>
</head>
<body>
<canvas id="stage" width="1920" height="1080"></canvas>
<script>
  const timeline = __TIMELINE_JSON__;
  const totalDur = __TOTAL_DUR__;
  const canvas = document.getElementById('stage');
  const ctx = canvas.getContext('2d');

  function getSegment(time) {
    for (let i = 0; i < timeline.length; i++) {
      if (time >= timeline[i].start && time <= timeline[i].end) {
        return { seg: timeline[i], index: i, progress: (time - timeline[i].start) / (timeline[i].end - timeline[i].start) };
      }
    }
    return { seg: timeline[timeline.length - 1], index: timeline.length - 1, progress: 1.0 };
  }

  function renderAtTime(time) {
    ctx.fillStyle = '#0B0F19';
    ctx.fillRect(0, 0, 1920, 1080);

    // Subtle background grid
    ctx.strokeStyle = 'rgba(250, 204, 21, 0.03)';
    ctx.lineWidth = 2;
    for(let x = 0; x < 1920; x += 80) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1080); ctx.stroke();
    }
    for(let y = 0; y < 1080; y += 80) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1920, y); ctx.stroke();
    }

    const { seg, index, progress } = getSegment(time);

    // Top progress bar segments
    const segWidth = 1920 / timeline.length;
    for(let i = 0; i < timeline.length; i++) {
      ctx.fillStyle = i < index ? '#FACC15' : (i === index ? 'rgba(250,204,21,0.6)' : 'rgba(250,204,21,0.1)');
      ctx.fillRect(i * segWidth + 4, 20, segWidth - 8, 6);
    }

    // Badge
    ctx.fillStyle = '#1E293B';
    ctx.fillRect(80, 50, 320, 44);
    ctx.fillStyle = '#FACC15';
    ctx.font = '700 16px "Space Grotesk"';
    ctx.fillText("YAK BAYAK • KINETIC TYPOGRAPHY", 105, 78);

    // Dynamic Kinetic Typography Scene Layout based on index
    ctx.save();
    const bounce = Math.sin(progress * Math.PI * 4) * 10 * (1 - progress);
    
    // Tag pill
    ctx.fillStyle = 'rgba(250, 204, 21, 0.15)';
    ctx.fillRect(80, 140, 260, 48);
    ctx.fillStyle = '#FACC15';
    ctx.font = '700 20px "Space Grotesk"';
    ctx.fillText(seg.tag || "NEURAL DEFENSE", 105, 172);

    // Giant Headline
    ctx.font = '900 84px "Space Grotesk"';
    ctx.fillStyle = '#FFFFFF';
    
    const words = seg.headline.split(" ");
    let yPos = 320;
    
    words.forEach((word, wIdx) => {
      let xOffset = 0;
      if (index % 3 === 0) {
        xOffset = Math.sin(progress * Math.PI + wIdx) * 30;
      } else if (index % 3 === 1) {
        xOffset = (1 - progress) * (wIdx % 2 === 0 ? -200 : 200);
      } else {
        xOffset = 0;
      }
      ctx.fillText(word, 80 + xOffset, yPos + (wIdx * 100));
    });

    // Scene direction visual metaphors
    ctx.strokeStyle = '#FACC15';
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.arc(1500, 450, 180 + (progress * 40), 0, Math.PI * 2);
    ctx.stroke();

    ctx.fillStyle = 'rgba(250, 204, 21, 0.08)';
    ctx.beginPath();
    ctx.arc(1500, 450, 120, 0, Math.PI * 2);
    ctx.fill();

    // Bottom Ticker Band
    ctx.fillStyle = '#111827';
    ctx.fillRect(0, 940, 1920, 100);
    ctx.strokeStyle = '#FACC15';
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(0, 940); ctx.lineTo(1920, 940); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, 1040); ctx.lineTo(1920, 1040); ctx.stroke();

    ctx.fillStyle = '#FACC15';
    ctx.font = '700 24px "Space Grotesk"';
    const tickerText = "SYSTEM WARNING: UNFAMILIAR PRAISE DETECTED // REJECTING ANOMALY // SHIELDING EGO // RECURRING ECHO PATTERN ACTIVE // ";
    const tickerX = 1920 - ((time * 150) % 2500);
    ctx.fillText(tickerText.repeat(4), tickerX, 1002);

    ctx.restore();
  }
</script>
</body>
</html>
'''

async def main():
    with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
        timeline_data = json.load(f)

    html_content = (
        HTML_TEMPLATE
        .replace("__TIMELINE_JSON__", json.dumps(timeline_data))
        .replace("__TOTAL_DUR__", str(TOTAL_DUR))
    )

    html_path = Path("/tmp/stage.html")
    html_path.write_text(html_content, encoding="utf-8")

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    cmd = [
        FFMPEG_BIN, "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-r", str(FPS),
        "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi",
        "-i", f"anoisesrc=color=brown:amplitude=0.02:d={TOTAL_DUR+1:.2f}",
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
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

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
            jpeg_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(jpeg_bytes)

        await browser.close()

    proc.stdin.close()
    proc.wait()

if __name__ == "__main__":
    asyncio.run(main())