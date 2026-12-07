import os
import sys
import json
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_timeline_20261207_122450.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_audio_20261207_122450.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output_fb/motion_pulse_reel_20261207_122450.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 20
TOTAL_DUR = 39.456

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background: #020813;
    overflow: hidden;
    font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    color: #ffffff;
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
  const timelineData = TIMELINE_JSON_PLACEHOLDER;
  const canvas = document.getElementById('stage');
  const ctx = canvas.getContext('2d');

  const W = 1080;
  const H = 1920;

  // Pre-generate static background elements for performance
  const bubbles = [];
  for (let i = 0; i < 45; i++) {
    bubbles.push({
      x: Math.random() * W,
      y: Math.random() * H,
      r: Math.random() * 6 + 2,
      speed: Math.random() * 1.5 + 0.5,
      opacity: Math.random() * 0.5 + 0.1,
      sway: Math.random() * 20 - 10,
      swaySpeed: Math.random() * 0.02 + 0.01
    });
  }

  function renderAtTime(time) {
    ctx.clearRect(0, 0, W, H);

    // 1. Background gradient (Deep Abyssal Blue with Neon Teal Pressure Glares)
    const bgGrad = ctx.createLinearGradient(0, 0, 0, H);
    bgGrad.addColorStop(0, '#01040a');
    bgGrad.addColorStop(0.5, '#041428');
    bgGrad.addColorStop(1, '#020914');
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, W, H);

    // Background glowing teal pressure glare
    const glare = ctx.createRadialGradient(W * 0.5, H * 0.4, 50, W * 0.5, H * 0.4, 900);
    glare.addColorStop(0, 'rgba(0, 229, 255, 0.08)');
    glare.addColorStop(0.5, 'rgba(0, 150, 200, 0.03)');
    glare.addColorStop(1, 'transparent');
    ctx.fillStyle = glare;
    ctx.fillRect(0, 0, W, H);

    // Luminescent Gold Accent Bubbles drifting
    for (let b of bubbles) {
      let currentY = (b.y - time * b.speed * 40) % H;
      if (currentY < 0) currentY += H;
      let currentX = b.x + Math.sin(time * b.swaySpeed * 50 + b.y) * b.sway;
      
      ctx.beginPath();
      ctx.arc(currentX, currentY, b.r, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(255, 215, 0, ' + b.opacity + ')';
      ctx.shadowColor = 'rgba(255, 215, 0, 0.6)';
      ctx.shadowBlur = 8;
      ctx.fill();
      ctx.shadowBlur = 0;
    }

    // Find active segment
    let seg = timelineData[0];
    for (let s of timelineData) {
      if (time >= s.start && time <= s.end) {
        seg = s;
        break;
      }
      if (time > s.end) {
        seg = s;
      }
    }

    const segDuration = seg.end - seg.start;
    const segLocalTime = Math.max(0, Math.min(segDuration, time - seg.start));
    const progress = segDuration > 0 ? segLocalTime / segDuration : 0;

    // 2. Visual Metaphor / Character Rendering based on Segment Index
    ctx.save();
    const centerX = W / 2;
    const centerY = H / 2 + 100;

    // Camera zoom/pan effect per scene
    let zoom = 1.0 + Math.sin(progress * Math.PI) * 0.05;
    if (seg.index === 0) zoom = 1.0 + progress * 0.08;
    if (seg.index === 1) zoom = 1.05 - progress * 0.05;

    ctx.translate(centerX, centerY);
    ctx.scale(zoom, zoom);
    ctx.translate(-centerX, -centerY);

    // Minimalist Diver Character & Problem-Solving Metaphors
    drawSceneMetaphor(ctx, seg.index, segLocalTime, progress, centerX, centerY);
    ctx.restore();

    // 3. HUD / UI Elements (Progress bars, Tag pill, Headline, Watermark)
    drawUI(ctx, seg, progress, time);
  }

  function drawSceneMetaphor(ctx, index, localTime, progress, cx, cy) {
    // Shared rim lighting & energy aura
    ctx.shadowColor = 'rgba(0, 229, 255, 0.4)';
    ctx.shadowBlur = 20;

    if (index === 0) {
      // STOP FIGHTING THE WEIGHT: Diver struggling beneath heavy glowing boulder, red warning glow pulsing
      let pulse = Math.sin(localTime * 8) * 0.2 + 0.8;
      
      // Heavy Boulder
      ctx.beginPath();
      ctx.arc(cx, cy - 120, 160, 0, Math.PI * 2);
      let bGrad = ctx.createRadialGradient(cx - 40, cy - 160, 20, cx, cy - 120, 160);
      bGrad.addColorStop(0, '#ff4444');
      bGrad.addColorStop(0.7, '#331111');
      bGrad.addColorStop(1, '#110505');
      ctx.fillStyle = bGrad;
      ctx.fill();
      ctx.strokeStyle = 'rgba(255, 68, 68, ' + pulse + ')';
      ctx.lineWidth = 4;
      ctx.stroke();

      // Diver struggling (hunched body)
      ctx.beginPath();
      ctx.arc(cx, cy + 80, 45, 0, Math.PI * 2); // Head
      ctx.fillStyle = '#00e5ff';
      ctx.fill();

      // Torso & Limbs bent under pressure
      ctx.beginPath();
      ctx.moveTo(cx, cy + 125);
      ctx.lineTo(cx - 40, cy + 220);
      ctx.moveTo(cx, cy + 125);
      ctx.lineTo(cx + 40, cy + 220);
      ctx.moveTo(cx, cy + 130);
      ctx.lineTo(cx - 70, cy + 150);
      ctx.moveTo(cx, cy + 130);
      ctx.lineTo(cx + 70, cy + 150);
      ctx.strokeStyle = '#00e5ff';
      ctx.lineWidth = 14;
      ctx.lineCap = 'round';
      ctx.stroke();

    } else if (index === 1) {
      // CHECK YOUR GEAR: Diver floating neutral, glowing inventory checklist panel
      ctx.beginPath();
      ctx.arc(cx, cy + 40, 40, 0, Math.PI * 2); // Head
      ctx.fillStyle = '#00e5ff';
      ctx.fill();

      // Relaxed upright body
      ctx.beginPath();
      ctx.moveTo(cx, cy + 80);
      ctx.lineTo(cx, cy + 220); // Spine
      ctx.moveTo(cx, cy + 100);
      ctx.lineTo(cx - 60, cy + 140);
      ctx.moveTo(cx, cy + 100);
      ctx.lineTo(cx + 60, cy + 140);
      ctx.strokeStyle = '#00e5ff';
      ctx.lineWidth = 14;
      ctx.lineCap = 'round';
      ctx.stroke();

      // Glowing Checklist Panel
      let panelAlpha = Math.min(1, progress * 3);
      ctx.globalAlpha = panelAlpha;
      ctx.fillStyle = 'rgba(2, 20, 40, 0.85)';
      ctx.strokeStyle = '#00e5ff';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.roundRect(cx - 280, cy - 320, 560, 220, 16);
      ctx.fill();
      ctx.stroke();

      // Checklist items
      ctx.fillStyle = '#ffd700';
      ctx.font = 'bold 26px sans-serif';
      ctx.textAlign = 'left';
      ctx.fillText('✓ PRESSURE REGULATOR', cx - 240, cy - 250);
      ctx.fillText('✓ BUOYANCY COMPENSATOR', cx - 240, cy - 190);
      ctx.fillText('✓ GAS MIX VERIFIED', cx - 240, cy - 130);
      ctx.globalAlpha = 1.0;

    } else if (index === 2) {
      // UNTANGLE THE LINES: Glowing neon cables floating in current, cyan guidance arrows
      ctx.beginPath();
      ctx.arc(cx, cy + 60, 40, 0, Math.PI * 2);
      ctx.fillStyle = '#00e5ff';
      ctx.fill();

      // Tangled neon cables in zig-zags
      ctx.beginPath();
      ctx.moveTo(cx - 300, cy - 100);
      ctx.bezierCurveTo(cx - 100, cy - 250, cx + 100, cy + 50, cx + 300, cy - 100);
      ctx.moveTo(cx - 250, cy + 50);
      ctx.bezierCurveTo(cx - 50, cy - 100, cx + 50, cy + 200, cx + 250, cy + 50);
      ctx.strokeStyle = '#ff007f';
      ctx.lineWidth = 8;
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(cx - 280, cy - 50);
      ctx.bezierCurveTo(cx - 100, cy + 100, cx + 100, cy - 150, cx + 280, cy - 50);
      ctx.strokeStyle = '#00e5ff';
      ctx.lineWidth = 6;
      ctx.stroke();

      // Guidance arrows moving along path
      let arrowX = cx - 200 + progress * 400;
      let arrowY = cy + Math.sin(progress * Math.PI * 2) * 50;
      ctx.fillStyle = '#ffd700';
      ctx.beginPath();
      ctx.moveTo(arrowX, arrowY - 20);
      ctx.lineTo(arrowX + 30, arrowY);
      ctx.lineTo(arrowX, arrowY + 20);
      ctx.closePath();
      ctx.fill();

    } else if (index === 3) {
      // RIDE THE CURRENT: Diver tilting sideways into thermal updraft, motion lines
      ctx.save();
      ctx.translate(cx, cy + 100);
      ctx.rotate(-Math.PI / 6); // Tilting sideways

      ctx.beginPath();
      ctx.arc(0, -60, 40, 0, Math.PI * 2);
      ctx.fillStyle = '#00e5ff';
      ctx.fill();

      ctx.beginPath();
      ctx.moveTo(0, -20);
      ctx.lineTo(0, 120);
      ctx.strokeStyle = '#00e5ff';
      ctx.lineWidth = 14;
      ctx.lineCap = 'round';
      ctx.stroke();
      ctx.restore();

      // Updraft motion lines
      for (let i = 0; i < 6; i++) {
        let lx = cx - 200 + i * 80;
        let ly = cy + 300 - ((localTime * 400 + i * 50) % 600);
        ctx.beginPath();
        ctx.moveTo(lx, ly);
        ctx.lineTo(lx - 40, ly - 120);
        ctx.strokeStyle = 'rgba(0, 229, 255, 0.4)';
        ctx.lineWidth = 4;
        ctx.stroke();
      }

    } else {
      // Generic Abyssal Problem-Solving Metaphors for remaining scenes (4, 5, 6, 7)
      let angle = localTime * 2;
      ctx.beginPath();
      ctx.arc(cx, cy + 50, 45, 0, Math.PI * 2);
      ctx.fillStyle = '#00e5ff';
      ctx.fill();

      // Rotating alignment rings (metaphor for structural clarity)
      for (let r = 1; r <= 3; r++) {
        ctx.beginPath();
        ctx.arc(cx, cy + 50, 80 + r * 50, angle * (r % 2 === 0 ? 1 : -1), angle * (r % 2 === 0 ? 1 : -1) + Math.PI * 1.5);
        ctx.strokeStyle = r === 1 ? '#ffd700' : (r === 2 ? '#00e5ff' : '#ff007f');
        ctx.lineWidth = 6;
        ctx.stroke();
      }
    }
    ctx.shadowBlur = 0;
  }

  function drawUI(ctx, seg, progress, time) {
    // 1. Top Segmented Progress Bar across all scenes
    const totalScenes = timelineData.length;
    const barWidth = (W - 80 - (totalScenes - 1) * 10) / totalScenes;
    
    for (let i = 0; i < totalScenes; i++) {
      let bx = 40 + i * (barWidth + 10);
      let by = 60;
      
      // Background track
      ctx.fillStyle = 'rgba(255, 255, 255, 0.2)';
      ctx.beginPath();
      ctx.roundRect(bx, by, barWidth, 8, 4);
      ctx.fill();

      // Fill progress
      if (i < seg.index) {
        ctx.fillStyle = '#00e5ff';
        ctx.beginPath();
        ctx.roundRect(bx, by, barWidth, 8, 4);
        ctx.fill();
      } else if (i === seg.index) {
        ctx.fillStyle = '#00e5ff';
        ctx.beginPath();
        ctx.roundRect(bx, by, barWidth * progress, 8, 4);
        ctx.fill();
      }
    }

    // 2. Uppercase Tag Pill at top (around y = 180)
    ctx.fillStyle = 'rgba(0, 229, 255, 0.15)';
    ctx.strokeStyle = '#00e5ff';
    ctx.lineWidth = 2;
    ctx.font = 'bold 24px sans-serif';
    ctx.textAlign = 'center';
    
    let tagText = seg.tag || "CRITICAL FLUX";
    let textMetrics = ctx.measureText(tagText);
    let pillWidth = textMetrics.width + 60;
    let pillHeight = 50;
    let pillX = W / 2 - pillWidth / 2;
    let pillY = 130;

    ctx.beginPath();
    ctx.roundRect(pillX, pillY, pillWidth, pillHeight, 25);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#00e5ff';
    ctx.fillText(tagText, W / 2, pillY + 33);

    // 3. Bold Kinetic Headline in upper-middle safe zone (~ top: 290px)
    ctx.fillStyle = '#ffffff';
    ctx.font = '900 56px sans-serif';
    ctx.shadowColor = 'rgba(0, 0, 0, 0.8)';
    ctx.shadowBlur = 12;
    
    let headlineText = seg.headline || "MASTER THE DEPTH";
    // Wrap headline if too long
    drawWrappedText(ctx, headlineText, W / 2, 290, W - 120, 68);
    ctx.shadowBlur = 0;

    // 4. Watermark @MotionPulse at bottom: 130px
    ctx.fillStyle = 'rgba(255, 255, 255, 0.6)';
    ctx.font = 'bold 28px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('@MotionPulse', W / 2, H - 130);
  }

  function drawWrappedText(ctx, text, x, y, maxWidth, lineHeight) {
    let words = text.split(' ');
    let line = '';
    let lines = [];

    for(let n = 0; n < words.length; n++) {
      let testLine = line + words[n] + ' ';
      let metrics = ctx.measureText(testLine);
      let testWidth = metrics.width;
      if (testWidth > maxWidth && n > 0) {
        lines.push(line);
        line = words[n] + ' ';
      } else {
        line = testLine;
      }
    }
    lines.push(line);

    for(let k = 0; k < lines.length; k++) {
      ctx.fillText(lines[k].trim(), x, y + (k * lineHeight));
    }
  }
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        print(f"Error: Timeline path not found: {TIMELINE_PATH}", file=sys.stderr)
        sys.exit(1)

    with open(TIMELINE_PATH, 'r') as f:
        timeline_data = json.load(f)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    # Inject timeline JSON into HTML template via string replacement
    html_content = HTML_TEMPLATE.replace("TIMELINE_JSON_PLACEHOLDER", json.dumps(timeline_data))
    
    html_path = "/tmp/stage_fb.html"
    with open(html_path, "w") as f:
        f.write(html_content)

    import subprocess
    total_frames = int(TOTAL_DUR * FPS)

    ffmpeg_cmd = [
        FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.018:d={TOTAL_DUR+1:.2f}",
        "-filter_complex", "[2:a]lowpass=f=340,volume=0.32[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k", "-shortest", OUTPUT_MP4
    ]

    print("Launching FFmpeg & Playwright rendering engine...", flush=True)
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path}")

        for i in range(total_frames):
            current_time = i / FPS
            await page.evaluate(f"window.renderAtTime({current_time:.4f})")
            jpeg_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(jpeg_bytes)

        await browser.close()

    proc.stdin.close()
    proc.wait()

    if proc.returncode != 0:
        err = proc.stderr.read().decode('utf-8', errors='ignore')
        print(f"FFmpeg error: {err}", file=sys.stderr)
        sys.exit(1)

    print(f"Successfully rendered Motion Pulse Reel to: {OUTPUT_MP4}", flush=True)

if __name__ == "__main__":
    asyncio.run(main())