import os
import sys
import json
import asyncio
import subprocess
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_timeline_20261209_062633.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_audio_20261209_062633.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output_fb/motion_pulse_reel_20261209_062633.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 20
TOTAL_DUR = 44.016

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body {
    margin: 0;
    width: 1080px;
    height: 1920px;
    background: #111418;
    overflow: hidden;
    font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  canvas {
    display: block;
    width: 1080px;
    height: 1920px;
  }
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script>
  const timelineData = TIMELINE_JSON_PLACEHOLDER;
  const canvas = document.getElementById('c');
  const ctx = canvas.getContext('2d');

  // Pre-generate static atmospheric particles
  const particles = [];
  for (let i = 0; i < 60; i++) {
    particles.push({
      x: Math.random() * 1080,
      y: Math.random() * 1920,
      radius: Math.random() * 3 + 1,
      speedY: (Math.random() - 0.5) * 0.8,
      speedX: (Math.random() - 0.5) * 0.8,
      alpha: Math.random() * 0.5 + 0.1
    });
  }

  window.renderAtTime = function(t) {
    // 1. Find active segment
    let seg = timelineData[0];
    for (let i = 0; i < timelineData.length; i++) {
      if (t >= timelineData[i].start && t <= timelineData[i].end) {
        seg = timelineData[i];
        break;
      }
      if (t > timelineData[i].end) {
        seg = timelineData[i];
      }
    }

    const segDuration = Math.max(0.1, seg.end - seg.start);
    const segProgress = Math.min(1.0, Math.max(0.0, (t - seg.start) / segDuration));
    const totalProgress = Math.min(1.0, Math.max(0.0, t / 44.016));

    // Clear background
    ctx.fillStyle = '#111418';
    ctx.fillRect(0, 0, 1080, 1920);

    // Draw grid lines & ambient background patterns
    ctx.strokeStyle = 'rgba(245, 158, 11, 0.04)';
    ctx.lineWidth = 2;
    for (let x = 0; x < 1080; x += 60) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, 1920);
      ctx.stroke();
    }
    for (let y = 0; y < 1920; y += 60) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(1080, y);
      ctx.stroke();
    }

    // Atmospheric floating particles
    particles.forEach(p => {
      p.y += p.speedY;
      p.x += p.speedX;
      if (p.y < 0) p.y = 1920;
      if (p.y > 1920) p.y = 0;
      if (p.x < 0) p.x = 1080;
      if (p.x > 1080) p.x = 0;

      ctx.fillStyle = `rgba(34, 197, 94, ${p.alpha})`;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
      ctx.fill();
    });

    // Camera zoom/pan effect based on segment index
    ctx.save();
    const zoom = 1.0 + Math.sin(segProgress * Math.PI) * 0.05;
    ctx.translate(540, 960);
    ctx.scale(zoom, zoom);
    ctx.translate(-540, -960);

    // Draw Metaphor / Character illustration based on segment index (0 to 7)
    const index = seg.index !== undefined ? seg.index : 0;
    
    // Center stage glow
    const grad = ctx.createRadialGradient(540, 1000, 50, 540, 1000, 600);
    grad.addColorStop(0, 'rgba(245, 158, 11, 0.12)');
    grad.addColorStop(1, 'transparent');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 1080, 1920);

    // Minimalist Character silhouette (Head, Body, Limbs)
    const charX = 540 + Math.sin(t * 2) * 10;
    const charY = 1100 + Math.cos(t * 3) * 5;

    // Rim lighting aura
    ctx.shadowColor = '#22c55e';
    ctx.shadowBlur = 25;

    // Body
    ctx.fillStyle = '#1e293b';
    ctx.strokeStyle = '#22c55e';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.roundRect(charX - 45, charY, 90, 220, 20);
    ctx.fill();
    ctx.stroke();

    // Head
    ctx.beginPath();
    ctx.arc(charX, charY - 60, 45, 0, Math.PI * 2);
    ctx.fillStyle = '#1e293b';
    ctx.fill();
    ctx.stroke();

    // Visor / Face Glow Line
    ctx.strokeStyle = '#f59e0b';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(charX - 20, charY - 65);
    ctx.lineTo(charX + 20, charY - 65);
    ctx.stroke();

    ctx.shadowBlur = 0; // reset shadow

    // Scene-specific interactive problem-solving visual elements
    if (index === 0) {
      // Static Wall
      ctx.strokeStyle = 'rgba(239, 68, 68, 0.4)';
      ctx.lineWidth = 3;
      for (let i = 0; i < 12; i++) {
        let lx = 200 + i * 60;
        let ly = 600 + Math.sin(t * 10 + i) * 30;
        ctx.beginPath();
        ctx.moveTo(lx, ly);
        ctx.lineTo(lx + 30, ly + 100);
        ctx.stroke();
      }
    } else if (index === 1) {
      // Sledgehammer dropping & frequency dial
      ctx.strokeStyle = '#f59e0b';
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.arc(540, 750, 120, 0, Math.PI * 2);
      ctx.stroke();

      // Needle
      let angle = segProgress * Math.PI * 1.5 - Math.PI * 0.75;
      ctx.strokeStyle = '#22c55e';
      ctx.beginPath();
      ctx.moveTo(540, 750);
      ctx.lineTo(540 + Math.cos(angle) * 100, 750 + Math.sin(angle) * 100);
      ctx.stroke();
    } else if (index === 2) {
      // Slider knobs & smoothing jagged lines
      ctx.fillStyle = '#334155';
      ctx.fillRect(340, 700, 400, 20);
      
      let knobX = 340 + segProgress * 400;
      ctx.fillStyle = '#f59e0b';
      ctx.beginPath();
      ctx.arc(knobX, 710, 25, 0, Math.PI * 2);
      ctx.fill();

      // Smoothing wave
      ctx.strokeStyle = '#22c55e';
      ctx.lineWidth = 5;
      ctx.beginPath();
      for (let x = 200; x < 880; x += 10) {
        let waveY = 900 + Math.sin(x * 0.02 + t * 5) * (50 * (1 - segProgress));
        if (x === 200) ctx.moveTo(x, waveY);
        else ctx.lineTo(x, waveY);
      }
      ctx.stroke();
    } else if (index === 3) {
      // Clean harmonic emerald waves
      ctx.strokeStyle = '#22c55e';
      ctx.lineWidth = 6;
      ctx.beginPath();
      for (let x = 100; x < 980; x += 5) {
        let waveY = 800 + Math.sin(x * 0.015 + t * 6) * 80 * Math.sin(t * 2);
        if (x === 100) ctx.moveTo(x, waveY);
        else ctx.lineTo(x, waveY);
      }
      ctx.stroke();
    } else if (index === 4) {
      // Climbing fractured steps / ascending nodes
      for (let i = 0; i < 5; i++) {
        let stepY = 950 - i * 70;
        let stepX = 340 + i * 80;
        ctx.fillStyle = i <= segProgress * 5 ? '#22c55e' : '#334155';
        ctx.fillRect(stepX, stepY, 100, 20);
      }
    } else if (index === 5) {
      // Rotating alignment rings
      ctx.strokeStyle = '#f59e0b';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(540, 800, 140 + Math.sin(t*3)*10, 0, Math.PI * 2);
      ctx.stroke();

      ctx.strokeStyle = '#22c55e';
      ctx.beginPath();
      ctx.arc(540, 800, 100, 0, Math.PI * 2);
      ctx.stroke();
    } else if (index === 6) {
      // Bridge of light
      ctx.strokeStyle = '#22c55e';
      ctx.lineWidth = 10;
      ctx.shadowColor = '#22c55e';
      ctx.shadowBlur = 20;
      ctx.beginPath();
      ctx.moveTo(200, 900);
      ctx.lineTo(880, 900);
      ctx.stroke();
      ctx.shadowBlur = 0;
    } else {
      // Final resonance pulse
      let r = (segProgress * 300) % 300;
      ctx.strokeStyle = `rgba(34, 197, 94, ${1 - segProgress})`;
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.arc(540, 850, r, 0, Math.PI * 2);
      ctx.stroke();
    }

    ctx.restore();

    // UI OVERLAYS & TYPOGRAPHY
    // Top Progress Bar Segments
    const totalSegs = timelineData.length;
    const segWidth = (1080 - 80 - (totalSegs - 1) * 10) / totalSegs;
    for (let i = 0; i < totalSegs; i++) {
      let sx = 40 + i * (segWidth + 10);
      let sy = 60;
      ctx.fillStyle = 'rgba(255, 255, 255, 0.2)';
      ctx.fillRect(sx, sy, segWidth, 8);

      if (i < index) {
        ctx.fillStyle = '#22c55e';
        ctx.fillRect(sx, sy, segWidth, 8);
      } else if (i === index) {
        ctx.fillStyle = '#22c55e';
        ctx.fillRect(sx, sy, segWidth * segProgress, 8);
      }
    }

    // Tag Pill (Uppercase)
    const tagText = seg.tag ? seg.tag.toUpperCase() : "01 THE NOISE";
    ctx.font = 'bold 24px system-ui, sans-serif';
    ctx.textBaseline = 'top';
    let textMetric = ctx.measureText(tagText);
    let pillWidth = textMetric.width + 48;
    let pillHeight = 48;
    let pillX = 540 - pillWidth / 2;
    let pillY = 120;

    ctx.fillStyle = 'rgba(245, 158, 11, 0.15)';
    ctx.beginPath();
    ctx.roundRect(pillX, pillY, pillWidth, pillHeight, 24);
    ctx.fill();

    ctx.strokeStyle = '#f59e0b';
    ctx.lineWidth = 2;
    ctx.stroke();

    ctx.fillStyle = '#f59e0b';
    ctx.textAlign = 'center';
    ctx.fillText(tagText, 540, pillY + 12);

    // Headline in upper-middle safe zone (top: 290px)
    ctx.fillStyle = '#ffffff';
    ctx.font = '900 64px system-ui, sans-serif';
    ctx.textAlign = 'center';
    
    // Simple text wrapping for headline
    const headline = seg.headline || "";
    const words = headline.split(' ');
    let line = '';
    let lines = [];
    for (let n = 0; n < words.length; n++) {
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

    let startY = 220;
    for (let k = 0; k < lines.length; k++) {
      ctx.fillText(lines[k].trim(), 540, startY + (k * 75));
    }

    // Watermark at bottom (@MotionPulse)
    ctx.fillStyle = 'rgba(255, 255, 255, 0.4)';
    ctx.font = '600 24px system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('@MotionPulse', 540, 1920 - 130);
  };
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        print(f"Error: Timeline file not found at {TIMELINE_PATH}")
        sys.exit(1)

    with open(TIMELINE_PATH, 'r') as f:
        timeline_data = json.load(f)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    html_path = Path("/tmp/stage_fb.html")
    
    # Inject timeline JSON securely without f-string corruption
    final_html = HTML_TEMPLATE.replace("TIMELINE_JSON_PLACEHOLDER", json.dumps(timeline_data))
    html_path.write_text(final_html, encoding='utf-8')

    # Start FFmpeg subprocess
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

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path.resolve()}")

        total_frames = int(TOTAL_DUR * FPS)
        for i in range(total_frames):
            current_time = i / FPS
            await page.evaluate(f"window.renderAtTime({current_time:.4f})")
            jpeg_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(jpeg_bytes)

        await browser.close()

    proc.stdin.close()
    proc.wait()
    print(f"Successfully rendered Motion Pulse Reel to: {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())