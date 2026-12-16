import os
import sys
import json
import asyncio
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261216_102141.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261216_102141.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261216_102141.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 116.160

HTML_TEMPLATE = r'''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700;800&family=Inter:wght@400;600;900&display=swap');
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background: #0F172A;
    color: #F8FAFC;
    font-family: 'Inter', sans-serif;
    overflow: hidden;
    position: relative;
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
  const timeline = __TIMELINE_JSON__;
  const canvas = document.getElementById('stage');
  const ctx = canvas.getContext('2d');

  function renderAtTime(t) {
    ctx.clearRect(0, 0, 1080, 1920);

    // Find current segment
    let seg = timeline[0];
    for (let s of timeline) {
      if (t >= s.start && t < s.end) {
        seg = s;
        break;
      }
      if (t >= s.end) {
        seg = s;
      }
    }
    const segDur = Math.max(0.1, seg.end - seg.start);
    const localT = Math.max(0, Math.min(segDur, t - seg.start));
    const p = localT / segDur;

    // --- BACKGROUND GRID & DASHED AXES ---
    ctx.fillStyle = '#0F172A';
    ctx.fillRect(0, 0, 1080, 1920);

    ctx.strokeStyle = 'rgba(56, 189, 248, 0.05)';
    ctx.lineWidth = 2;
    for (let x = 0; x < 1080; x += 60) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1920); ctx.stroke();
    }
    for (let y = 0; y < 1920; y += 60) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1080, y); ctx.stroke();
    }

    // --- TOP HUD / PROGRESS BAR ---
    ctx.fillStyle = 'rgba(30, 41, 59, 0.8)';
    ctx.fillRect(60, 60, 960, 80);
    ctx.strokeStyle = '#38BDF8';
    ctx.lineWidth = 2;
    ctx.strokeRect(60, 60, 960, 80);

    // Segment progress blocks
    const totalSegs = timeline.length;
    const blockW = 940 / totalSegs;
    timeline.forEach((s, idx) => {
      let bx = 70 + idx * blockW;
      let by = 70;
      let bw = blockW - 6;
      let bh = 12;
      ctx.fillStyle = 'rgba(255,255,255,0.1)';
      ctx.fillRect(bx, by, bw, bh);
      if (t >= s.end) {
        ctx.fillStyle = '#22C55E';
        ctx.fillRect(bx, by, bw, bh);
      } else if (t >= s.start && t < s.end) {
        let subP = (t - s.start) / (s.end - s.start);
        ctx.fillStyle = '#38BDF8';
        ctx.fillRect(bx, by, bw * subP, bh);
      }
    });

    // Badge & Tag
    ctx.font = '700 20px "JetBrains Mono", monospace';
    ctx.fillStyle = '#38BDF8';
    ctx.fillText("YAK BAYAK • INFOGRAPHIC / DATAVIZ", 80, 115);
    
    ctx.fillStyle = '#22C55E';
    ctx.textAlign = 'right';
    ctx.fillText("[" + (seg.tag || "LIVE FEED") + "]", 1000, 115);
    ctx.textAlign = 'left';

    // --- DYNAMIC DATAVIZ PANELS PER SEG.INDEX ---
    ctx.save();
    let cx = 540, cy = 900;
    let animVal = Math.sin(p * Math.PI * 4);

    if (seg.index % 4 === 0) {
      // Glowing Cyan Wave & Oscillating Curves
      ctx.strokeStyle = '#38BDF8';
      ctx.lineWidth = 6;
      ctx.beginPath();
      for (let x = 100; x < 980; x += 10) {
        let ny = 900 + Math.sin(x * 0.01 + p * Math.PI * 6) * 150 * (0.5 + p);
        if (x === 100) ctx.moveTo(x, ny); else ctx.lineTo(x, ny);
      }
      ctx.stroke();

      // Floating data nodes
      for (let i = 0; i < 5; i++) {
        let nx = 200 + i * 160;
        let ny = 900 + Math.sin(nx + p * 10) * 100;
        ctx.fillStyle = '#22C55E';
        ctx.beginPath(); ctx.arc(nx, ny, 10, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = '#F8FAFC'; ctx.lineWidth = 3; ctx.stroke();
      }
    } else if (seg.index % 4 === 1) {
      // Emerald Bar Gauges & Warning Rings
      let barHeights = [300, 450, 200, 600, 350, 500];
      barHeights.forEach((bh, idx) => {
        let bx = 120 + idx * 140;
        let by = 1200 - bh * p;
        ctx.fillStyle = idx % 2 === 0 ? '#38BDF8' : '#22C55E';
        ctx.fillRect(bx, by, 100, bh * p);
        
        ctx.fillStyle = '#F8FAFC';
        ctx.font = '700 18px "JetBrains Mono"';
        ctx.fillText("M-" + (idx+1), bx + 20, 1230);
      });

      // Radar pulse ring
      ctx.strokeStyle = 'rgba(239, 68, 68, 0.8)';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(cx, 600, (p * 300) % 300, 0, Math.PI * 2);
      ctx.stroke();
    } else if (seg.index % 4 === 2) {
      // Expanding Radar Rings & Percentage counters
      for (let r = 1; r <= 4; r++) {
        ctx.strokeStyle = r % 2 === 0 ? 'rgba(56, 189, 248, 0.3)' : 'rgba(34, 197, 94, 0.3)';
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.arc(cx, 800, r * 120 * (0.5 + p * 0.5), 0, Math.PI * 2);
        ctx.stroke();
      }

      ctx.font = '800 90px "JetBrains Mono"';
      ctx.fillStyle = '#38BDF8';
      let pct = Math.floor(p * 100);
      ctx.fillText("-" + pct + "%", cx - 140, 830);
    } else {
      // Steep analytical grid & Rising performance peak
      ctx.strokeStyle = 'rgba(255,255,255,0.2)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(150, 1300); ctx.lineTo(930, 1300);
      ctx.moveTo(150, 1300); ctx.lineTo(150, 400);
      ctx.stroke();

      ctx.strokeStyle = '#22C55E';
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.moveTo(150, 1300);
      ctx.lineTo(150 + 780 * p, 1300 - 800 * p);
      ctx.stroke();
    }
    ctx.restore();

    // --- BOTTOM SAFE ZONE: KINETIC HEADLINE ---
    ctx.fillStyle = 'rgba(15, 23, 42, 0.9)';
    ctx.fillRect(60, 1500, 960, 280);
    ctx.strokeStyle = '#38BDF8';
    ctx.lineWidth = 4;
    ctx.strokeRect(60, 1500, 960, 280);

    ctx.font = '900 52px "Inter", sans-serif';
    ctx.fillStyle = '#F8FAFC';
    
    // Word wrap headline
    let words = (seg.headline || "").split(" ");
    let line1 = "";
    let line2 = "";
    words.forEach(w => {
      if ((line1 + " " + w).length < 22) {
        line1 += (line1 ? " " : "") + w;
      } else {
        line2 += (line2 ? " " : "") + w;
      }
    });

    ctx.fillText(line1, 100, 1590);
    if (line2) {
      ctx.fillStyle = '#38BDF8';
      ctx.fillText(line2, 100, 1660);
    }
  }
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        print(f"Error: Timeline path not found: {TIMELINE_PATH}")
        sys.exit(1)

    with open(TIMELINE_PATH, 'r') as f:
        timeline_data = json.load(f)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    html_content = HTML_TEMPLATE.replace('__TIMELINE_JSON__', json.dumps(timeline_data))
    html_path = "/tmp/yak_bayak_stage.html"
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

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

    proc = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path}")

        total_frames = int(TOTAL_DUR * FPS)
        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"renderAtTime({t:.4f})")
            jpeg_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(jpeg_bytes)
            await proc.stdin.drain()

        await browser.close()

    proc.stdin.close()
    await proc.wait()
    print(f"Render complete: {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())