import os
import json
import asyncio
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261219_030127.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261219_030127.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261219_030127.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 117.504

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Anton&family=Space+Grotesk:wght@400;700&display=swap');
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background: #0f1016;
    overflow: hidden;
    font-family: 'Space Grotesk', sans-serif;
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

    // Background noise and grid
    ctx.fillStyle = '#0f1016';
    ctx.fillRect(0, 0, 1080, 1920);

    ctx.strokeStyle = 'rgba(255, 255, 255, 0.03)';
    ctx.lineWidth = 2;
    for (let x = 0; x < 1080; x += 60) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1920); ctx.stroke();
    }
    for (let y = 0; y < 1920; y += 60) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1080, y); ctx.stroke();
    }

    const seg = getSegment(t);
    const segDur = seg.end - seg.start;
    const segT = Math.max(0, Math.min(1, (t - seg.start) / (segDur || 1)));
    const globalBeat = Math.sin(t * 4);

    // Dynamic Collage Colors
    const colors = ['#FDE047', '#FB7185', '#38BDF8', '#111111'];
    const accentColor = colors[seg.index % colors.length];
    const secColor = colors[(seg.index + 1) % colors.length];

    ctx.save();
    // Camera pan/zoom simulation
    const camZoom = 1 + Math.sin(t * 0.5) * 0.03;
    ctx.translate(540, 960);
    ctx.scale(camZoom, camZoom);
    ctx.translate(-540, -960);

    // 1. Tilted Paper Stickers / Background Collage Elements
    ctx.save();
    ctx.translate(540, 750);
    ctx.rotate((seg.index * 15 * Math.PI) / 180 + Math.sin(t) * 0.05);
    ctx.fillStyle = accentColor;
    ctx.fillRect(-380, -380, 760, 760);
    
    // Inner border stroke
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 12;
    ctx.strokeRect(-380, -380, 760, 760);
    ctx.restore();

    // Secondary sticker block
    ctx.save();
    ctx.translate(300 + Math.cos(t * 2) * 20, 1100 + Math.sin(t * 2) * 20);
    ctx.rotate((-10 * Math.PI) / 180);
    ctx.fillStyle = secColor;
    ctx.fillRect(-250, -120, 500, 240);
    ctx.strokeStyle = '#FFFFFF';
    ctx.lineWidth = 8;
    ctx.strokeRect(-250, -120, 500, 240);
    ctx.restore();

    // 2. Central Vector / Graphic Metaphor based on Segment Index
    ctx.save();
    ctx.translate(540, 750);
    
    if (seg.index % 4 === 0) {
      // Kettle / Pressure Symbol
      ctx.fillStyle = '#111111';
      ctx.beginPath();
      ctx.arc(0, 50, 180, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#FDE047';
      ctx.lineWidth = 16;
      ctx.stroke();

      // Steam lines
      ctx.strokeStyle = '#FFFFFF';
      ctx.lineWidth = 12;
      ctx.lineCap = 'round';
      for (let i = -2; i <= 2; i++) {
        ctx.beginPath();
        let ox = i * 50;
        let oy = -120 + Math.sin(t * 10 + i) * 15;
        ctx.moveTo(ox, -80);
        ctx.quadraticCurveTo(ox + Math.sin(t * 5 + i) * 30, oy, ox, oy - 80);
        ctx.stroke();
      }
    } else if (seg.index % 4 === 1) {
      // Brain / Neural Wiring
      ctx.fillStyle = '#111111';
      ctx.beginPath();
      ctx.ellipse(0, 0, 200, 150, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#38BDF8';
      ctx.lineWidth = 14;
      ctx.stroke();

      // Glowing nodes
      for (let i = 0; i < 6; i++) {
        let angle = (i / 6) * Math.PI * 2 + t;
        let nx = Math.cos(angle) * 120;
        let ny = Math.sin(angle) * 80;
        ctx.fillStyle = '#FDE047';
        ctx.beginPath();
        ctx.arc(nx, ny, 16, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = '#111111';
        ctx.lineWidth = 6;
        ctx.stroke();
      }
    } else if (seg.index % 4 === 2) {
      // Reset Button / Cross
      ctx.fillStyle = '#FB7185';
      ctx.beginPath();
      ctx.arc(0, 0, 160, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 16;
      ctx.stroke();

      ctx.fillStyle = '#111111';
      ctx.font = 'bold 120px "Anton", sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('NO', 0, 10);
    } else {
      // Lightning / Agony grooves
      ctx.fillStyle = '#111111';
      ctx.beginPath();
      ctx.moveTo(40, -180);
      ctx.lineTo(-60, -20);
      ctx.lineTo(20, -20);
      ctx.lineTo(-40, 180);
      ctx.lineTo(80, 0);
      ctx.lineTo(0, 0);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = '#FDE047';
      ctx.lineWidth = 12;
      ctx.stroke();
    }
    ctx.restore();

    // 3. Typography Kinetic Collage Cut-Out Words (Tag & Direction Hint)
    ctx.save();
    ctx.translate(540, 420);
    ctx.rotate((-3 * Math.PI) / 180);
    ctx.fillStyle = '#111111';
    ctx.fillRect(-450, -50, 900, 100);
    ctx.strokeStyle = '#FDE047';
    ctx.lineWidth = 6;
    ctx.strokeRect(-450, -50, 900, 100);

    ctx.fillStyle = '#FDE047';
    ctx.font = 'bold 44px "Anton", sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText((seg.tag || 'YAK BAYAK').toUpperCase(), 0, 4);
    ctx.restore();

    ctx.restore(); // restore camera zoom

    // 4. Top Segmented Progress Bar & Branding Header
    ctx.fillStyle = 'rgba(17, 17, 17, 0.85)';
    ctx.fillRect(0, 0, 1080, 160);

    ctx.fillStyle = '#FFFFFF';
    ctx.font = 'bold 24px "Space Grotesk", sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('YAK BAYAK • TYPOGRAPHY KINETIC COLLAGE', 60, 60);

    // Timeline bars
    const totalSegs = timeline.length;
    const barWidth = (1080 - 120 - (totalSegs - 1) * 8) / totalSegs;
    for (let i = 0; i < totalSegs; i++) {
      let bx = 60 + i * (barWidth + 8);
      let by = 90;
      ctx.fillStyle = 'rgba(255, 255, 255, 0.2)';
      ctx.fillRect(bx, by, barWidth, 12);

      if (i < seg.index) {
        ctx.fillStyle = '#38BDF8';
        ctx.fillRect(bx, by, barWidth, 12);
      } else if (i === seg.index) {
        ctx.fillStyle = '#FDE047';
        ctx.fillRect(bx, by, barWidth * segT, 12);
      }
    }

    // 5. Safe Zone Kinetic Headline & Sub-caption at Bottom
    ctx.fillStyle = 'rgba(15, 16, 22, 0.95)';
    ctx.fillRect(0, 1480, 1080, 440);

    // Decorative tape banner
    ctx.save();
    ctx.translate(540, 1540);
    ctx.rotate((1.5 * Math.PI) / 180);
    ctx.fillStyle = '#FDE047';
    ctx.fillRect(-500, -35, 1000, 70);
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 6;
    ctx.strokeRect(-500, -35, 1000, 70);

    ctx.fillStyle = '#111111';
    ctx.font = 'bold 36px "Anton", sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText((seg.scene_direction || '').toUpperCase(), 0, 2);
    ctx.restore();

    // Main headline
    ctx.fillStyle = '#FFFFFF';
    ctx.font = 'bold 64px "Anton", sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';
    
    // Word wrap / split text for safety
    const headlineText = seg.headline || '';
    ctx.fillText(headlineText, 540, 1760);
  }
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        raise FileNotFoundError(f"Timeline JSON not found at {TIMELINE_PATH}")
    
    with open(TIMELINE_PATH, 'r', encoding='utf-8') as f:
        timeline_data = json.load(f)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    html_content = HTML_TEMPLATE.replace("TIMELINE_JSON_PLACEHOLDER", json.dumps(timeline_data))
    html_path = "/tmp/yak_stage.html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"Loaded {len(timeline_data)} segments from timeline. Launching browser...")

    ffmpeg_cmd = [
        FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.02:d={TOTAL_DUR+1:.2f}",
        "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4
    ]

    import subprocess
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path}")

        total_frames = int(TOTAL_DUR * FPS)
        print(f"Rendering {total_frames} frames at {FPS} FPS...")

        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"renderAtTime({t:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)
            if i % (FPS * 5) == 0:
                print(f"Progress: {t:.2f}s / {TOTAL_DUR}s")

        await browser.close()

    proc.stdin.close()
    proc.wait()
    print(f"Successfully rendered video to {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())