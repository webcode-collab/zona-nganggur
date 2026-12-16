import asyncio
import json
import os
import subprocess
import sys
import tempfile
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261216_214403.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261216_214403.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261216_214403.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 107.400

HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px; height: 1920px;
    background-color: #F4F4F2;
    overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
  }
  #cvs { width: 1080px; height: 1920px; display: block; }
</style>
</head>
<body>
<canvas id="cvs" width="1080" height="1920"></canvas>
<script>
const timeline = __TIMELINE_DATA__;
const cvs = document.getElementById('cvs');
const ctx = cvs.getContext('2d');

function clamp(v, min, max) { return Math.max(min, Math.min(max, v)); }
function easeInOutCubic(x) {
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
}

window.renderAtTime = function(t) {
  ctx.fillStyle = '#F4F4F2';
  ctx.fillRect(0, 0, 1080, 1920);

  let activeIndex = 0;
  for (let i = 0; i < timeline.length; i++) {
    if (t >= timeline[i].start && t < timeline[i].end) {
      activeIndex = i;
      break;
    }
    if (i === timeline.length - 1 && t >= timeline[i].start) {
      activeIndex = i;
    }
  }

  const seg = timeline[activeIndex] || timeline[0];
  const segDur = Math.max(0.001, seg.end - seg.start);
  const rawP = clamp((t - seg.start) / segDur, 0, 1);
  const p = easeInOutCubic(rawP);

  // 1. Structural Swiss Grid Hairlines
  ctx.save();
  ctx.strokeStyle = 'rgba(26, 26, 26, 0.08)';
  ctx.lineWidth = 1.5;
  for (let x = 60; x <= 1020; x += 160) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1920); ctx.stroke();
  }
  for (let y = 80; y <= 1840; y += 160) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1080, y); ctx.stroke();
  }
  ctx.restore();

  // 2. Top Segmented Progress Bar (18 Segments)
  const pad = 60;
  const barW = (1080 - pad * 2) / timeline.length;
  for (let s = 0; s < timeline.length; s++) {
    const bx = pad + s * barW;
    ctx.fillStyle = (s < activeIndex) ? '#E11D48' : (s === activeIndex ? '#111111' : 'rgba(0,0,0,0.12)');
    ctx.fillRect(bx + 2, 70, barW - 4, 6);
    if (s === activeIndex) {
      ctx.fillStyle = '#E11D48';
      ctx.fillRect(bx + 2, 70, (barW - 4) * rawP, 6);
    }
  }

  // 3. Swiss Editorial Index Header
  ctx.fillStyle = '#111111';
  ctx.font = '700 24px -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif';
  ctx.letterSpacing = '3px';
  const figNum = String(activeIndex + 1).padStart(2, '0');
  ctx.fillText('FIG. ' + figNum + ' / 18', 60, 130);

  ctx.fillStyle = '#E11D48';
  ctx.font = '800 20px -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif';
  ctx.letterSpacing = '4px';
  ctx.fillText('YAK BAYAK • SWISS / EDITORIAL', 320, 130);

  ctx.fillStyle = 'rgba(17,17,17,0.45)';
  ctx.font = '600 16px monospace';
  ctx.fillText('REF 2026.ID-DEBT //' + (t).toFixed(2) + 's', 820, 130);

  ctx.strokeStyle = '#111111';
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(60, 150); ctx.lineTo(1020, 150); ctx.stroke();

  // 4. Central Visual Metaphor Engine (Specific per activeIndex 0..17)
  ctx.save();
  ctx.translate(540, 780);

  switch (activeIndex % 6) {
    case 0: { // Ledger Grid & Stamped Tally Debts
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 2;
      ctx.strokeRect(-420, -380, 840, 680);
      for (let r = -300; r < 300; r += 80) {
        ctx.strokeStyle = 'rgba(0,0,0,0.18)';
        ctx.beginPath(); ctx.moveTo(-420, r); ctx.lineTo(420, r); ctx.stroke();
      }
      ctx.strokeStyle = '#E11D48';
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(-120, -380); ctx.lineTo(-120, 300); ctx.stroke();
      
      const tallyCount = Math.floor(rawP * 14) + 1;
      for (let k = 0; k < tallyCount; k++) {
        const tx = -380 + (k % 4) * 60;
        const ty = -320 + Math.floor(k / 4) * 85;
        ctx.strokeStyle = '#E11D48';
        ctx.lineWidth = 4;
        ctx.beginPath(); ctx.moveTo(tx, ty); ctx.lineTo(tx, ty + 40); ctx.stroke();
        if (k % 5 === 4) {
          ctx.beginPath(); ctx.moveTo(tx - 40, ty + 35); ctx.lineTo(tx + 10, ty + 5); ctx.stroke();
        }
      }

      ctx.fillStyle = '#111111';
      ctx.font = '900 84px sans-serif';
      ctx.fillText('-' + (rawP * 340).toFixed(0) + ' PTS', 80, -40);
      ctx.font = '700 24px monospace';
      ctx.fillStyle = '#E11D48';
      ctx.fillText('BALANCE AUDIT: DEFICIT', 80, 20);
      break;
    }
    case 1: { // Minimalist Alarm Glyph Fractured Across Asymmetric Crimson Grid
      const splitOffset = p * 45;
      ctx.strokeStyle = '#E11D48';
      ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(-440, -180 + splitOffset); ctx.lineTo(440, 180 - splitOffset); ctx.stroke();

      // Top half of fractured clock
      ctx.save();
      ctx.beginPath(); ctx.rect(-440, -400, 880, 400); ctx.clip();
      ctx.translate(-splitOffset, -splitOffset * 0.4);
      ctx.lineWidth = 14; ctx.strokeStyle = '#111111';
      ctx.beginPath(); ctx.arc(0, 0, 220, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -140); ctx.stroke();
      ctx.restore();

      // Bottom half
      ctx.save();
      ctx.beginPath(); ctx.rect(-440, 0, 880, 420); ctx.clip();
      ctx.translate(splitOffset, splitOffset * 0.4);
      ctx.lineWidth = 14; ctx.strokeStyle = '#111111';
      ctx.beginPath(); ctx.arc(0, 0, 220, 0, Math.PI * 2); ctx.stroke();
      ctx.lineWidth = 8; ctx.strokeStyle = '#E11D48';
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(90, 70); ctx.stroke();
      ctx.restore();

      ctx.fillStyle = '#111111';
      ctx.font = '800 28px monospace';
      ctx.fillText('05:30:00 [SNOOZE OVERRIDE]', -210, 310);
      break;
    }
    case 2: { // Coordinate Axes & Steeply Declining Red Geometric Bars
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(-420, 240); ctx.lineTo(420, 240); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-400, -340); ctx.lineTo(-400, 240); ctx.stroke();

      const bars = [0.85, 0.72, 0.58, 0.41, 0.23, 0.08];
      const step = 130;
      for (let b = 0; b < bars.length; b++) {
        const val = bars[b] * (1 - p * 0.35);
        const bh = val * 500;
        const bx = -360 + b * step;
        ctx.fillStyle = (b >= 3) ? '#E11D48' : '#111111';
        ctx.fillRect(bx, 240 - bh, 80, bh);

        ctx.fillStyle = '#111111';
        ctx.font = '700 20px monospace';
        ctx.fillText('-' + Math.round((1 - val) * 100) + '%', bx + 10, 240 - bh - 15);
      }
      ctx.strokeStyle = '#E11D48';
      ctx.lineWidth = 3;
      ctx.setLineDash([8, 8]);
      ctx.beginPath(); ctx.moveTo(-320, -180); ctx.lineTo(380, 200); ctx.stroke();
      ctx.setLineDash([]);
      break;
    }
    case 3: { // Split Typographic Silhouette & Vibrating Tension Rules
      ctx.fillStyle = '#111111';
      // Construct geometric modern silhouette
      ctx.beginPath(); ctx.arc(0, -160, 90, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath();
      ctx.moveTo(-160, 180);
      ctx.quadraticCurveTo(0, -60, 160, 180);
      ctx.fill();

      const vibCount = 12;
      for (let v = 0; v < vibCount; v++) {
        const vy = -260 + v * 38;
        const amp = Math.sin(t * 18 + v) * (18 * (1 + p));
        ctx.strokeStyle = (v % 3 === 0) ? '#E11D48' : 'rgba(17,17,17,0.7)';
        ctx.lineWidth = (v % 3 === 0) ? 3.5 : 2;
        ctx.beginPath();
        ctx.moveTo(-420, vy - amp);
        ctx.lineTo(420, vy + amp);
        ctx.stroke();
      }
      ctx.fillStyle = '#E11D48';
      ctx.font = '800 22px monospace';
      ctx.fillText('NEURAL CONFLICT / DELAY > 2400MS', -200, 260);
      break;
    }
    case 4: { // Isometric Structural Integrity Blocks Collapsing
      const rot = 0.523; // 30 deg
      ctx.save();
      ctx.rotate(rot);
      for (let ix = -2; ix <= 2; ix++) {
        for (let iy = -2; iy <= 2; iy++) {
          const shift = (ix + iy > 0) ? p * 120 : 0;
          const cx = ix * 110 + shift;
          const cy = iy * 110 + shift * 0.8;
          ctx.fillStyle = (ix + iy > 0) ? '#E11D48' : '#111111';
          ctx.fillRect(cx - 40, cy - 40, 80, 80);
          ctx.strokeStyle = '#F4F4F2'; ctx.lineWidth = 3;
          ctx.strokeRect(cx - 40, cy - 40, 80, 80);
        }
      }
      ctx.restore();
      ctx.fillStyle = '#111111';
      ctx.font = '800 26px sans-serif';
      ctx.fillText('FOUNDATIONAL STABILITY: SHEAR FAILURE', -260, 310);
      break;
    }
    case 5: { // Radial Audit Dial & Precision Crosshairs
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(0, -20, 240, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, -20, 160, 0, Math.PI * 2); ctx.stroke();

      const sweepAngle = rawP * Math.PI * 2 - Math.PI / 2;
      ctx.fillStyle = 'rgba(225, 29, 72, 0.25)';
      ctx.beginPath();
      ctx.moveTo(0, -20);
      ctx.arc(0, -20, 240, -Math.PI / 2, sweepAngle);
      ctx.closePath();
      ctx.fill();

      ctx.strokeStyle = '#E11D48'; ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(0, -20);
      ctx.lineTo(Math.cos(sweepAngle) * 240, -20 + Math.sin(sweepAngle) * 240);
      ctx.stroke();

      // Precision Crosshair marks
      ctx.strokeStyle = '#111111'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(-280, -20); ctx.lineTo(280, -20); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, -300); ctx.lineTo(0, 260); ctx.stroke();

      ctx.fillStyle = '#111111';
      ctx.font = '900 32px monospace';
      ctx.fillText((rawP * 100).toFixed(1) + '% CORROSION', -120, 300);
      break;
    }
  }
  ctx.restore();

  // 5. Swiss Diagonal Accent & Technical Notation Mark
  ctx.save();
  ctx.fillStyle = '#E11D48';
  ctx.beginPath();
  ctx.moveTo(60, 1180);
  ctx.lineTo(260, 1180);
  ctx.lineTo(240, 1204);
  ctx.lineTo(60, 1204);
  ctx.fill();
  ctx.fillStyle = '#FFFFFF';
  ctx.font = '800 14px monospace';
  ctx.fillText('SECTION: ' + (seg.tag || 'SYSTEM AUDIT').toUpperCase(), 75, 1197);
  ctx.restore();

  // 6. Safe Zone Kinetic Swiss Typography (Bottom: 290px safe zone)
  ctx.save();
  ctx.translate(60, 1280);

  // Crimson framing bar
  ctx.fillStyle = '#E11D48';
  ctx.fillRect(0, 0, 12, 180);

  // Kinetic Tag
  ctx.fillStyle = '#111111';
  ctx.font = '700 22px -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif';
  ctx.letterSpacing = '5px';
  ctx.fillText((seg.tag || 'INTEGRITY PROTOCOL').toUpperCase(), 36, 32);

  // Main Kinetic Headline
  ctx.fillStyle = '#111111';
  ctx.font = '900 64px -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif';
  ctx.letterSpacing = '-1px';
  
  const words = (seg.headline || '').toUpperCase().split(' ');
  let line1 = words.slice(0, 2).join(' ');
  let line2 = words.slice(2).join(' ');

  // Kinetic slide-in offset
  const textOffset = (1 - p) * 30;
  ctx.fillText(line1, 36, 105 + textOffset * 0.5);
  if (line2) {
    ctx.fillText(line2, 36, 175 + textOffset * 0.5);
  }

  // Underline bar
  ctx.fillStyle = '#111111';
  ctx.fillRect(36, 215, 880, 4);

  // Footer Metadata
  ctx.font = '600 18px monospace';
  ctx.fillStyle = 'rgba(17,17,17,0.6)';
  ctx.fillText('SWISS EDITORIAL SYSTEM // YAK BAYAK // DEBT INDEX ' + (activeIndex + 1), 36, 255);
  ctx.restore();
};
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        print(f"Error: Timeline file {TIMELINE_PATH} does not exist.")
        sys.exit(1)

    with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
        timeline_data = json.load(f)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    html_content = HTML_TEMPLATE.replace('__TIMELINE_DATA__', json.dumps(timeline_data))
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html_content)
        stage_html_path = tf.name

    ffmpeg_cmd = [
        FFMPEG_BIN,
        "-y",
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

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    total_frames = int(TOTAL_DUR * FPS)
    print(f"[BIMO] Rendering {total_frames} frames at {FPS} FPS (~{TOTAL_DUR}s) -> {OUTPUT_MP4}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT},
            device_scale_factor=1
        )
        await page.goto(f"file://{stage_html_path}")
        await page.wait_for_function("typeof window.renderAtTime === 'function'")

        for i in range(total_frames):
            frame_time = i / FPS
            await page.evaluate(f"window.renderAtTime({frame_time:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)
            if i % 180 == 0:
                print(f"[BIMO] Progress: {i}/{total_frames} frames ({frame_time:.1f}s / {TOTAL_DUR:.1f}s)")

        await browser.close()

    proc.stdin.close()
    proc.wait()

    try:
        os.remove(stage_html_path)
    except OSError:
        pass

    if proc.returncode == 0:
        print(f"[BIMO] Complete! Successfully rendered: {OUTPUT_MP4}")
    else:
        print(f"[BIMO] FFmpeg failed with return code {proc.returncode}")
        sys.exit(proc.returncode)

if __name__ == "__main__":
    asyncio.run(main())