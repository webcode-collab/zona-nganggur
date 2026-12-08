import asyncio
import json
import os
import subprocess
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261208_184421.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261208_184421.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261208_184421.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 114.720

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@700;800;900&display=swap');
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1080px;
    height: 1920px;
    background: #0d1117;
    font-family: 'Plus Jakarta Sans', sans-serif;
    overflow: hidden;
  }}
  canvas {{
    display: block;
    width: 1080px;
    height: 1920px;
  }}
</style>
</head>
<body>
<canvas id="stage" width="1080" height="1920"></canvas>
<script>
  const timeline = __TIMELINE_JSON__;
  const canvas = document.getElementById('stage');
  const ctx = canvas.getContext('2d');

  function drawCharacter(ctx, x, y, scale, headTilt, blink, armAngle, mood) {{
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(scale, scale);

    // Body/Torso
    ctx.fillStyle = '#ffcc00';
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.roundRect(-70, -20, 140, 180, 30);
    ctx.fill();
    ctx.stroke();

    // Head with tilt
    ctx.save();
    ctx.translate(0, -100);
    ctx.rotate(headTilt);
    ctx.fillStyle = '#ffdbac';
    ctx.beginPath();
    ctx.arc(0, 0, 85, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Eyes
    if (!blink) {{
      ctx.fillStyle = '#111111';
      ctx.beginPath();
      ctx.arc(-25, -10, 12, 0, Math.PI * 2);
      ctx.arc(25, -10, 12, 0, Math.PI * 2);
      ctx.fill();

      // Eye highlights
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(-22, -13, 4, 0, Math.PI * 2);
      ctx.arc(28, -13, 4, 0, Math.PI * 2);
      ctx.fill();
    }} else {{
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(-35, -10); ctx.lineTo(-15, -10);
      ctx.moveTo(15, -10); ctx.lineTo(35, -10);
      ctx.stroke();
    }}

    // Mouth
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 6;
    ctx.beginPath();
    if (mood === 'frustrated') {{
      ctx.arc(0, 30, 20, Math.PI, 0, false);
    }} else if (mood === 'think') {{
      ctx.arc(0, 35, 12, 0, Math.PI);
    }} else {{
      ctx.arc(0, 25, 20, 0, Math.PI, false);
    }}
    ctx.stroke();
    ctx.restore();

    // Arms
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 10;
    ctx.lineCap = 'round';
    
    // Left Arm
    ctx.save();
    ctx.translate(-70, 0);
    ctx.rotate(armAngle);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(-60, 40);
    ctx.stroke();
    ctx.restore();

    // Right Arm
    ctx.save();
    ctx.translate(70, 0);
    ctx.rotate(-armAngle);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(60, 40);
    ctx.stroke();
    ctx.restore();

    ctx.restore();
  }}

  function renderAtTime(t) {{
    ctx.clearRect(0, 0, 1080, 1920);

    // Find current segment
    let seg = timeline[0];
    for (let i = 0; i < timeline.length; i++) {{
      if (t >= timeline[i].start && t <= timeline[i].end) {{
        seg = timeline[i];
        break;
      }}
    }}
    let segDuration = seg.end - seg.start;
    let localT = t - seg.start;
    let progress = Math.max(0, Math.min(1, localT / segDuration));

    // Background Gradient
    let bgGrad = ctx.createLinearGradient(0, 0, 0, 1920);
    bgGrad.addColorStop(0, '#1a1f2c');
    bgGrad.addColorStop(1, '#0d1117');
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, 1080, 1920);

    // Decorative grid pattern
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.03)';
    ctx.lineWidth = 2;
    for (let x = 0; x < 1080; x += 60) {{
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1920); ctx.stroke();
    }}
    for (let y = 0; y < 1920; y += 60) {{
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1080, y); ctx.stroke();
    }}

    // Top Brand & Segment Progress Bars
    ctx.fillStyle = 'rgba(255,255,255,0.1)';
    ctx.roundRect(80, 80, 920, 12, 6);
    ctx.fill();

    let barWidth = 920 / timeline.length;
    for (let i = 0; i < timeline.length; i++) {{
      let bx = 80 + i * barWidth;
      if (i < seg.index) {{
        ctx.fillStyle = '#ffcc00';
        ctx.fillRect(bx, 80, barWidth - 4, 12);
      }} else if (i === seg.index) {{
        ctx.fillStyle = '#ffcc00';
        ctx.fillRect(bx, 80, (barWidth - 4) * progress, 12);
      }}
    }}

    // Badge
    ctx.fillStyle = '#ffcc00';
    ctx.roundRect(80, 120, 240, 50, 25);
    ctx.fill();
    ctx.fillStyle = '#111111';
    ctx.font = '900 22px "Plus Jakarta Sans"';
    ctx.fillText('YAK BAYAK', 110, 153);

    // Scene Animations & Metaphors based on seg.index
    let cx = 540;
    let cy = 850;
    let headTilt = Math.sin(t * 4) * 0.1;
    let blink = (Math.floor(t * 3) % 7 === 0);
    let armAngle = Math.sin(t * 6) * 0.3;
    let mood = (seg.index % 2 === 0) ? 'frustrated' : 'think';

    ctx.save();
    // Floating icons or visual elements
    if (seg.index === 0) {{
      // Broken gears floating
      ctx.font = '80px sans-serif';
      ctx.fillText('⚙️', cx - 200 + Math.sin(t*3)*20, cy - 300 + Math.cos(t*4)*15);
      ctx.fillText('⚠️', cx + 150 + Math.cos(t*3)*20, cy - 250 + Math.sin(t*4)*15);
    }} else if (seg.index === 1) {{
      // Anchor icon
      ctx.font = '90px sans-serif';
      ctx.fillText('⚓', cx + 180, cy - 200 + Math.sin(t*5)*30);
    }} else if (seg.index === 2) {{
      // Shadow ghost
      ctx.fillStyle = 'rgba(255, 255, 255, 0.15)';
      ctx.beginPath();
      ctx.arc(cx - 150, cy, 90, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#ffffff';
      ctx.font = '700 24px "Plus Jakarta Sans"';
      ctx.fillText('PAST SELF', cx - 210, cy + 120);
    }} else {{
      // Floating weights / generic symbols
      ctx.font = '80px sans-serif';
      ctx.fillText('🏋️‍♂️', cx + 160, cy - 220 + Math.sin(t*4)*25);
    }}

    drawCharacter(ctx, cx, cy, 1.8, headTilt, blink, armAngle, mood);
    ctx.restore();

    // Kinetic Typography Card (Bottom Safe Zone)
    ctx.fillStyle = 'rgba(17, 17, 17, 0.85)';
    ctx.strokeStyle = '#ffcc00';
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.roundRect(80, 1400, 920, 280, 36);
    ctx.fill();
    ctx.stroke();

    // Tag
    ctx.fillStyle = '#ffcc00';
    ctx.roundRect(130, 1440, 220, 48, 24);
    ctx.fill();
    ctx.fillStyle = '#111111';
    ctx.font = '900 20px "Plus Jakarta Sans"';
    ctx.fillText(seg.tag, 160, 1472);

    // Headline
    ctx.fillStyle = '#ffffff';
    ctx.font = '900 48px "Plus Jakarta Sans"';
    let words = seg.headline.split(' ');
    let line1 = words.slice(0, 3).join(' ');
    let line2 = words.slice(3).join(' ');
    ctx.fillText(line1, 130, 1560);
    if (line2) {{
      ctx.fillText(line2, 130, 1620);
    }}
  }}
</script>
</body>
</html>
"""

async def main():
    timeline_path = Path(TIMELINE_PATH)
    if not timeline_path.exists():
        raise FileNotFoundError(f"Timeline JSON not found at {TIMELINE_PATH}")
    
    with open(timeline_path, "r") as f:
        timeline_data = json.load(f)

    html_content = HTML_TEMPLATE.replace("__TIMELINE_JSON__", json.dumps(timeline_data))
    html_path = Path("/tmp/yak_bayak_stage.html")
    html_path.write_text(html_content, encoding="utf-8")

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    cmd = [
        FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS),
        "-i", "-", "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.02:d={TOTAL_DUR+1:.2f}",
        "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path.absolute()}")

        total_frames = int(TOTAL_DUR * FPS)
        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"window.renderAtTime({t:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)

        await browser.close()

    proc.stdin.close()
    proc.wait()
    print(f"Successfully rendered Yak Bayak video to {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())