import os
import json
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261206_055356.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261206_055356.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261206_055356.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 102.336

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body, html {
    margin: 0; padding: 0; width: 1080px; height: 1920px;
    background: #05020a; overflow: hidden;
    font-family: system-ui, -apple-system, sans-serif;
  }
  canvas {
    display: block; width: 1080px; height: 1920px;
  }
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script>
const timeline = TIMELINE_JSON_PLACEHOLDER;
const totalDuration = TOTAL_DUR_PLACEHOLDER;
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');

// Pre-generate background particles
const particles = [];
for(let i=0; i<60; i++) {
  particles.push({
    x: Math.random() * 1080,
    y: Math.random() * 1920,
    r: Math.random() * 2.5 + 0.5,
    speed: Math.random() * 0.8 + 0.2,
    opacity: Math.random() * 0.7 + 0.3
  });
}

function getSegment(time) {
  for (let s of timeline) {
    if (time >= s.start && time <= s.end) return s;
  }
  return timeline[timeline.length - 1] || timeline[0];
}

window.renderAtTime = function(t) {
  ctx.save();
  ctx.fillStyle = '#05020a';
  ctx.fillRect(0, 0, 1080, 1920);

  // Background particles & ambient glow
  ctx.fillStyle = '#100820';
  ctx.fillRect(0,0,1080,1920);

  for (let p of particles) {
    let py = (p.y - t * p.speed * 40) % 1920;
    if (py < 0) py += 1920;
    ctx.fillStyle = 'rgba(57, 255, 20, ' + (p.opacity * 0.4) + ')';
    ctx.beginPath();
    ctx.arc(p.x, py, p.r, 0, Math.PI * 2);
    ctx.fill();
  }

  const seg = getSegment(t);
  const segDuration = Math.max(0.1, seg.end - seg.start);
  const segProgress = Math.min(1, Math.max(0, (t - seg.start) / segDuration));
  const idx = seg.index % 10;

  // Scene specific visual rendering based on segment index
  ctx.save();
  if (idx === 0) {
    // Cosmic horizon & thinker silhouette
    ctx.fillStyle = '#1a0b2e';
    ctx.beginPath(); ctx.arc(540, 1200, 350 + segProgress * 50, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = '#39ff14'; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(540, 1200, 360 + segProgress * 50, 0, Math.PI * 2); ctx.stroke();
    // Silhouette head/shoulder
    ctx.fillStyle = '#0d0518';
    ctx.beginPath(); ctx.arc(540, 1250, 120, Math.PI, 0, false); ctx.fill();
    ctx.fillRect(400, 1250, 280, 300);
  } else if (idx === 1) {
    // Cracking digital brain / warning
    ctx.strokeStyle = '#ff0055'; ctx.lineWidth = 6;
    let wave = Math.sin(t * 15) * 15;
    ctx.strokeRect(340 + wave, 800, 400, 400);
    ctx.fillStyle = 'rgba(255, 0, 85, 0.15)';
    ctx.fillRect(340 + wave, 800, 400, 400);
    // Warning lines
    ctx.strokeStyle = '#39ff14'; ctx.lineWidth = 2;
    for(let i=0; i<5; i++) {
      ctx.beginPath(); ctx.moveTo(200, 700 + i*100); ctx.lineTo(880, 700 + i*100 + (i%2===0?20:-20)); ctx.stroke();
    }
  } else if (idx === 2) {
    // Transparent glass wall / block
    ctx.fillStyle = 'rgba(57, 255, 20, 0.1)';
    ctx.strokeStyle = '#39ff14'; ctx.lineWidth = 4;
    ctx.fillRect(500, 600, 80, 700);
    ctx.strokeRect(500, 600, 80, 700);
    // Runner silhouette bouncing
    let rx = 300 + segProgress * 150;
    ctx.fillStyle = '#bf00ff';
    ctx.beginPath(); ctx.arc(rx, 950, 40, 0, Math.PI*2); ctx.fill();
    ctx.fillRect(rx-25, 990, 50, 120);
  } else if (idx === 3) {
    // Heart rate monitor / trophy
    ctx.strokeStyle = '#ff0055'; ctx.lineWidth = 5;
    ctx.beginPath();
    let startX = 100, yBase = 900;
    ctx.moveTo(startX, yBase);
    for(let x=0; x<880; x+=20) {
      let yOffset = (Math.sin(x * 0.05 + t * 10) * 40) + ((x > 400 && x < 500) ? -150 * Math.sin((x-400)*0.03) : 0);
      ctx.lineTo(startX + x, yBase + yOffset);
    }
    ctx.stroke();
  } else if (idx === 4) {
    // Stormy cave wilderness
    ctx.fillStyle = '#0a1a0f';
    ctx.beginPath(); ctx.arc(540, 1000, 450, Math.PI, 0, true); ctx.fill();
    ctx.strokeStyle = '#39ff14'; ctx.lineWidth = 4; ctx.stroke();
    // Lightning
    if (Math.floor(t * 5) % 2 === 0) {
      ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(540, 200); ctx.lineTo(480, 600); ctx.lineTo(580, 700); ctx.lineTo(500, 1100); ctx.stroke();
    }
  } else if (idx === 5) {
    // Rotating clockwork gears
    ctx.save();
    ctx.translate(540, 950);
    ctx.rotate(t * 2);
    ctx.strokeStyle = '#bf00ff'; ctx.lineWidth = 8;
    ctx.beginPath(); ctx.arc(0, 0, 200, 0, Math.PI*2); ctx.stroke();
    for(let i=0; i<8; i++) {
      ctx.rotate(Math.PI / 4);
      ctx.fillRect(-20, -230, 40, 60);
    }
    ctx.restore();
  } else if (idx === 6) {
    // Ascending light staircase
    ctx.strokeStyle = '#39ff14'; ctx.lineWidth = 4;
    for(let i=0; i<8; i++) {
      let sx = 240 + i * 70;
      let sy = 1200 - i * 80;
      ctx.strokeRect(sx, sy, 70, 20);
      ctx.fillStyle = 'rgba(57, 255, 20, 0.2)';
      ctx.fillRect(sx, sy, 70, 20);
    }
  } else if (idx === 7) {
    // Orbit shield
    ctx.strokeStyle = '#bf00ff'; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(540, 950, 250, 0, Math.PI*2); ctx.stroke();
    ctx.strokeStyle = '#39ff14'; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.arc(540, 950, 250, t, t + Math.PI/2); ctx.stroke();
    ctx.fillStyle = '#ffffff';
    ctx.beginPath(); ctx.arc(540, 950, 80, 0, Math.PI*2); ctx.fill();
  } else if (idx === 8) {
    // Hourglass particles
    ctx.strokeStyle = '#39ff14'; ctx.lineWidth = 4;
    ctx.strokeRect(440, 750, 200, 350);
    ctx.beginPath(); ctx.moveTo(440, 750); ctx.lineTo(640, 1100); ctx.moveTo(640, 750); ctx.lineTo(440, 1100); ctx.stroke();
  } else {
    // Expanding focus rings
    for(let i=0; i<5; i++) {
      let r = ((t * 100 + i * 80) % 500);
      ctx.strokeStyle = i % 2 === 0 ? '#39ff14' : '#bf00ff';
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(540, 950, r, 0, Math.PI*2); ctx.stroke();
    }
  }
  ctx.restore();

  // Top segmented progress bars
  const totalSegs = timeline.length;
  const barWidth = (1080 - 80 - (totalSegs - 1) * 8) / totalSegs;
  for (let i = 0; i < totalSegs; i++) {
    let bx = 40 + i * (barWidth + 8);
    let by = 60;
    ctx.fillStyle = 'rgba(255,255,255,0.2)';
    ctx.fillRect(bx, by, barWidth, 8);
    
    if (i < seg.index) {
      ctx.fillStyle = '#39ff14';
      ctx.fillRect(bx, by, barWidth, 8);
    } else if (i === seg.index) {
      ctx.fillStyle = '#39ff14';
      ctx.fillRect(bx, by, barWidth * segProgress, 8);
    }
  }

  // Yak Bayak pill badge
  ctx.fillStyle = 'rgba(191, 0, 255, 0.25)';
  ctx.strokeStyle = '#bf00ff';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(40, 95, 200, 50, 25);
  ctx.fill(); ctx.stroke();
  
  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 22px system-ui';
  ctx.textAlign = 'center';
  ctx.fillText('YAK BAYAK', 140, 127);

  // Tag badge
  ctx.fillStyle = 'rgba(57, 255, 20, 0.2)';
  ctx.strokeStyle = '#39ff14';
  ctx.beginPath();
  ctx.roundRect(260, 95, 220, 50, 25);
  ctx.fill(); ctx.stroke();

  ctx.fillStyle = '#39ff14';
  ctx.font = 'bold 20px system-ui';
  ctx.fillText((seg.tag || 'YAK BAYAK').toUpperCase(), 370, 127);

  // Headline in safe zone (bottom: 290px)
  ctx.fillStyle = '#05020a';
  ctx.fillRect(40, 1500, 1000, 220);
  ctx.strokeStyle = '#bf00ff';
  ctx.lineWidth = 3;
  ctx.strokeRect(40, 1500, 1000, 220);

  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 52px system-ui';
  ctx.textAlign = 'center';
  
  // Word wrap headline
  const words = seg.headline.split(' ');
  let line = '';
  let lines = [];
  for(let n = 0; n < words.length; n++) {
    let testLine = line + words[n] + ' ';
    let metrics = ctx.measureText(testLine);
    if (metrics.width > 900 && n > 0) {
      lines.push(line);
      line = words[n] + ' ';
    } else {
      line = testLine;
    }
  }
  lines.push(line);

  let startY = 1570;
  if (lines.length > 1) startY = 1545;
  for (let l = 0; l < lines.length; l++) {
    ctx.fillText(lines[l], 540, startY + l * 65);
  }

  ctx.restore();
};
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        print(f"Error: TIMELINE_PATH not found at {TIMELINE_PATH}")
        return

    with open(TIMELINE_PATH, "r") as f:
        timeline_data = json.load(f)

    html_content = (
        HTML_TEMPLATE
        .replace("TIMELINE_JSON_PLACEHOLDER", json.dumps(timeline_data))
        .replace("TOTAL_DUR_PLACEHOLDER", str(TOTAL_DUR))
    )

    html_path = Path("/tmp/yak_bayak_render.html")
    html_path.write_text(html_content, encoding="utf-8")

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    cmd = [
        FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS),
        "-i", "-", "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.02:d={TOTAL_DUR+1:.2f}",
        "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-preset", "ultrafast", "-crf", "22", "-c:a", "aac", "-b:a", "160k",
        "-shortest", OUTPUT_MP4
    ]

    import subprocess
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
    print(f"Successfully rendered Yak Bayak short to {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())