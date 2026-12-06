import os
import sys
import json
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261206_145650.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261206_145650.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261206_145650.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 103.848

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body, html {
    margin: 0;
    padding: 0;
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: #0d0221;
    font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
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
  const timeline = TIMELINE_DATA_PLACEHOLDER;
  const canvas = document.getElementById('stage');
  const ctx = canvas.getContext('2d');
  const W = 1080;
  const H = 1920;

  // Pre-generate pseudo-random particles for background ambiance
  const stars = [];
  for(let i=0; i<80; i++) {
    stars.push({
      x: Math.random() * W,
      y: Math.random() * H,
      r: Math.random() * 2.5 + 0.5,
      alpha: Math.random(),
      speed: Math.random() * 0.02 + 0.005
    });
  }

  function getSegment(time) {
    for (let seg of timeline) {
      if (time >= seg.start && time <= seg.end) return seg;
    }
    return timeline[timeline.length - 1] || timeline[0];
  }

  function renderAtTime(t) {
    ctx.clearRect(0, 0, W, H);
    
    // 1. Background gradient (Cyberpunk Neon Violet & Deep Void)
    let bgGrad = ctx.createLinearGradient(0, 0, 0, H);
    bgGrad.addColorStop(0, '#150529');
    bgGrad.addColorStop(0.5, '#090114');
    bgGrad.addColorStop(1, '#030008');
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, W, H);

    // Draw ambient stars / dust
    for(let s of stars) {
      s.alpha += s.speed;
      let a = (Math.sin(s.alpha) + 1) / 2 * 0.7 + 0.1;
      ctx.fillStyle = 'rgba(200, 255, 220, ' + a + ')';
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
      ctx.fill();
    }

    const seg = getSegment(t);
    const sTime = t - seg.start;
    const dur = seg.end - seg.start;
    const progress = Math.max(0, Math.min(1, sTime / (dur || 1)));
    const idx = seg.index % 10;

    ctx.save();
    // 2. Procedural Scene Graphics based on index
    if (idx === 0) {
      // Cosmic Wireframe Head & Lime Core
      ctx.save();
      ctx.translate(W/2, 750);
      let scale = 1 + Math.sin(t * 2) * 0.05;
      ctx.scale(scale, scale);
      
      // Outer glow
      let g = ctx.createRadialGradient(0, 0, 20, 0, 0, 300);
      g.addColorStop(0, 'rgba(57, 255, 20, 0.25)');
      g.addColorStop(1, 'rgba(138, 43, 226, 0)');
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.arc(0, 0, 300, 0, Math.PI*2); ctx.fill();

      // Wireframe head simulation
      ctx.strokeStyle = '#c084fc';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.ellipse(0, -50, 160, 200, 0, 0, Math.PI*2);
      ctx.stroke();

      // Splitting effect
      let splitOffset = progress * 80;
      ctx.fillStyle = '#39ff14';
      ctx.shadowColor = '#39ff14';
      ctx.shadowBlur = 30;
      ctx.beginPath();
      ctx.arc(-splitOffset, -20, 70, 0, Math.PI*2);
      ctx.arc(splitOffset, -20, 70, 0, Math.PI*2);
      ctx.fill();
      ctx.restore();
    } 
    else if (idx === 1) {
      // Acid green silhouette & holographic mask
      ctx.save();
      ctx.translate(W/2, 800);
      ctx.fillStyle = '#1e1035';
      ctx.beginPath();
      ctx.arc(0, -100, 140, 0, Math.PI*2);
      ctx.fill();
      ctx.fillRect(-180, 40, 360, 400);

      // Mask sliding in
      let maskY = -250 + (1 - Math.min(1, progress * 2)) * 300;
      ctx.fillStyle = '#39ff14';
      ctx.shadowColor = '#39ff14';
      ctx.shadowBlur = 40;
      ctx.beginPath();
      ctx.ellipse(0, maskY, 120, 150, 0, 0, Math.PI*2);
      ctx.fill();
      ctx.restore();
    }
    else if (idx === 2) {
      // Pulsing red warning rings & cracking brain
      ctx.save();
      ctx.translate(W/2, 750);
      let ringR = 150 + (progress * 300) % 300;
      ctx.strokeStyle = 'rgba(255, 50, 80, ' + (1 - (ringR/450)) + ')';
      ctx.lineWidth = 6;
      ctx.beginPath(); ctx.arc(0, 0, ringR, 0, Math.PI*2); ctx.stroke();

      ctx.strokeStyle = '#ff3355';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.arc(0, 0, 180, 0, Math.PI*2);
      ctx.stroke();

      // Cracks
      ctx.strokeStyle = '#39ff14';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(0, -180);
      ctx.lineTo(-40, -50);
      ctx.lineTo(30, 40);
      ctx.lineTo(-20, 180);
      ctx.stroke();
      ctx.restore();
    }
    else if (idx === 3) {
      // Geometric metallic armor plates
      ctx.save();
      ctx.translate(W/2, 780);
      for(let i=0; i<6; i++) {
        let pOffset = Math.max(0, progress * 6 - i);
        if (pOffset > 1) pOffset = 1;
        let yPos = (i * 80) - 200 + (1 - pOffset) * 150;
        let w = 240 - i * 20;
        
        ctx.fillStyle = '#c084fc';
        ctx.shadowColor = '#8a2be2';
        ctx.shadowBlur = 15;
        ctx.fillRect(-w/2, yPos, w, 65);
        
        ctx.strokeStyle = '#39ff14';
        ctx.lineWidth = 3;
        ctx.strokeRect(-w/2, yPos, w, 65);
      }
      ctx.restore();
    }
    else if (idx === 4) {
      // Glass mannequin & center crack
      ctx.save();
      ctx.translate(W/2, 780);
      let gGrad = ctx.createLinearGradient(-150, -250, 150, 250);
      gGrad.addColorStop(0, 'rgba(200, 220, 255, 0.15)');
      gGrad.addColorStop(1, 'rgba(100, 50, 180, 0.3)');
      ctx.fillStyle = gGrad;
      ctx.beginPath();
      ctx.roundRect(-140, -280, 280, 550, [100, 100, 40, 40]);
      ctx.fill();

      // Vertical crack lightning
      if (progress > 0.3) {
        ctx.strokeStyle = '#39ff14';
        ctx.shadowColor = '#39ff14';
        ctx.shadowBlur = 25;
        ctx.lineWidth = 5;
        ctx.beginPath();
        let cp = (progress - 0.3) / 0.7;
        ctx.moveTo(0, -280);
        ctx.lineTo(20 * Math.sin(t*10), -150);
        ctx.lineTo(-30 * Math.cos(t*8), 0);
        ctx.lineTo(15 * Math.sin(t*12), 150);
        if(cp > 0.8) ctx.lineTo(0, 270);
        ctx.stroke();
      }
      ctx.restore();
    }
    else if (idx === 5) {
      // Rotating clockwork gears / mind mechanics
      ctx.save();
      ctx.translate(W/2, 750);
      ctx.rotate(t * 1.5);
      ctx.strokeStyle = '#39ff14';
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.arc(0, 0, 160, 0, Math.PI*2);
      ctx.stroke();
      
      // Gear teeth
      for(let i=0; i<8; i++) {
        let angle = (i / 8) * Math.PI * 2;
        ctx.save();
        ctx.rotate(angle);
        ctx.fillStyle = '#39ff14';
        ctx.fillRect(150, -15, 30, 30);
        ctx.restore();
      }
      ctx.restore();
    }
    else if (idx === 6) {
      // Ascending light staircase / focus rings
      ctx.save();
      ctx.translate(W/2, 850);
      for(let i=0; i<5; i++) {
        let yDist = -i * 100 - (progress * 100) % 100;
        let scaleX = 1 - i * 0.15;
        ctx.strokeStyle = i === 0 ? '#39ff14' : '#c084fc';
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.ellipse(0, yDist, 250 * scaleX, 80 * scaleX, 0, 0, Math.PI*2);
        ctx.stroke();
      }
      ctx.restore();
    }
    else if (idx === 7) {
      // Hourglass / particle stream
      ctx.save();
      ctx.translate(W/2, 750);
      ctx.strokeStyle = '#c084fc';
      ctx.lineWidth = 6;
      // Top triangle
      ctx.beginPath();
      ctx.moveTo(-150, -200); ctx.lineTo(150, -200); ctx.lineTo(0, 0); ctx.closePath();
      // Bottom triangle
      ctx.moveTo(-150, 200); ctx.lineTo(150, 200); ctx.lineTo(0, 0); ctx.closePath();
      ctx.stroke();

      // Falling lime particles
      ctx.fillStyle = '#39ff14';
      for(let i=0; i<15; i++) {
        let py = ((t * 200 + i * 40) % 400) - 200;
        let px = (Math.sin(i + t*5) * 20) * (1 - Math.abs(py)/200);
        ctx.beginPath();
        ctx.arc(px, py, 5, 0, Math.PI*2);
        ctx.fill();
      }
      ctx.restore();
    }
    else if (idx === 8) {
      // Compass / light rays & focal point
      ctx.save();
      ctx.translate(W/2, 750);
      ctx.rotate(t * 0.8);
      ctx.strokeStyle = '#39ff14';
      ctx.lineWidth = 3;
      for(let i=0; i<4; i++) {
        ctx.rotate(Math.PI / 2);
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(0, -250);
        ctx.stroke();
      }
      ctx.restore();
      
      ctx.fillStyle = '#39ff14';
      ctx.shadowColor = '#39ff14';
      ctx.shadowBlur = 40;
      ctx.beginPath(); ctx.arc(W/2, 750, 30, 0, Math.PI*2); ctx.fill();
    }
    else {
      // Expanding focus / energy shockwave
      ctx.save();
      ctx.translate(W/2, 750);
      let rMax = progress * 400;
      ctx.strokeStyle = 'rgba(57, 255, 20, ' + (1 - progress) + ')';
      ctx.lineWidth = 10;
      ctx.beginPath(); ctx.arc(0, 0, rMax, 0, Math.PI*2); ctx.stroke();

      ctx.fillStyle = '#c084fc';
      ctx.beginPath(); ctx.arc(0, 0, 100, 0, Math.PI*2); ctx.fill();
      ctx.restore();
    }
    ctx.restore(); // restore global transform

    // 3. UI OVERLAYS & HUD (Top Progress Bar, Pill Badge, Headline)
    const totalSegments = timeline.length;
    const barW = (W - 80 - (totalSegments - 1) * 10) / totalSegments;
    
    for(let i=0; i<totalSegments; i++) {
      let bx = 40 + i * (barW + 10);
      let by = 80;
      ctx.fillStyle = 'rgba(255, 255, 255, 0.2)';
      ctx.fillRect(bx, by, barW, 8);

      if (i < seg.index) {
        ctx.fillStyle = '#39ff14';
        ctx.fillRect(bx, by, barW, 8);
      } else if (i === seg.index) {
        ctx.fillStyle = '#39ff14';
        ctx.fillRect(bx, by, barW * progress, 8);
      }
    }

    // Yak Bayak Pill Badge
    ctx.fillStyle = 'rgba(138, 43, 226, 0.4)';
    ctx.strokeStyle = '#c084fc';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.roundRect(40, 120, 180, 50, 25);
    ctx.fill(); ctx.stroke();

    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 22px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('YAK BAYAK', 130, 153);

    // Uppercase Tag Badge
    ctx.fillStyle = '#39ff14';
    ctx.font = 'bold 24px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('⚡ ' + (seg.tag || 'MIND HACK'), 240, 153);

    // Safe Zone Text Rendering (Bottom 290px area)
    ctx.save();
    ctx.translate(W / 2, H - 350);
    
    // Backdrop card for text
    ctx.fillStyle = 'rgba(10, 2, 25, 0.85)';
    ctx.strokeStyle = 'rgba(192, 132, 252, 0.4)';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.roundRect(-460, -80, 920, 220, 30);
    ctx.fill(); ctx.stroke();

    // Scene Direction Subtext
    ctx.fillStyle = '#c084fc';
    ctx.font = '22px sans-serif';
    ctx.textAlign = 'center';
    let dirText = seg.scene_direction || '';
    if (dirText.length > 70) dirText = dirText.substring(0, 67) + '...';
    ctx.fillText(dirText, 0, -30);

    // Kinetic Headline (Word by Word highlight)
    ctx.font = 'bold 52px sans-serif';
    let words = (seg.headline || '').split(' ');
    let activeWordIdx = Math.floor(progress * words.length);
    
    let totalW = 0;
    ctx.font = 'bold 52px sans-serif';
    for(let w of words) totalW += ctx.measureText(w + ' ').width;
    
    let startX = -totalW / 2;
    let currX = startX;
    
    for(let i=0; i<words.length; i++) {
      let w = words[i];
      if (i === activeWordIdx) {
        ctx.fillStyle = '#39ff14';
        ctx.shadowColor = '#39ff14';
        ctx.shadowBlur = 20;
      } else {
        ctx.fillStyle = '#ffffff';
        ctx.shadowBlur = 0;
      }
      ctx.textAlign = 'left';
      ctx.fillText(w + ' ', currX, 40);
      currX += ctx.measureText(w + ' ').width;
    }
    ctx.restore();
  }
</script>
</body>
</html>
'''

async def main():
    if not Path(TIMELINE_PATH).exists():
        print(f"Error: Timeline file not found at {TIMELINE_PATH}")
        sys.exit(1)

    with open(TIMELINE_PATH, 'r') as f:
        timeline_data = json.load(f)

    timeline_json_str = json.dumps(timeline_data)
    html_content = HTML_TEMPLATE.replace("TIMELINE_DATA_PLACEHOLDER", timeline_json_str)

    html_path = Path("/tmp/yak_bayak_stage.html")
    html_path.write_text(html_content, encoding="utf-8")

    # Start FFmpeg process
    import subprocess
    cmd = [
        FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS),
        "-i", "-", "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.02:d={TOTAL_DUR+1:.2f}",
        "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-preset", "ultrafast", "-crf", "22", "-c:a", "aac", "-b:a", "160k",
        "-shortest", OUTPUT_MP4
    ]

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path.absolute()}")

        total_frames = int(TOTAL_DUR * FPS)
        print(f"BIMO rendering {total_frames} frames via Playwright & JPEG pipe...")

        for i in range(total_frames):
            t = i / FPS
            await page.evaluate(f"renderAtTime({t:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)

        await browser.close()

    proc.stdin.close()
    proc.wait()
    print(f"BIMO rendering complete! Saved to {OUTPUT_MP4}")

if __name__ == '__main__':
    asyncio.run(main())