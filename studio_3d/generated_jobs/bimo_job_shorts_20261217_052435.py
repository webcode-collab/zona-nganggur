import asyncio
import json
import os
import sys
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261217_052435.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261217_052435.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261217_052435.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 108.600

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { background: #111; width: 1080px; height: 1920px; overflow: hidden; font-family: 'Arial Black', Impact, sans-serif; }
    canvas { width: 1080px; height: 1920px; display: block; }
  </style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script>
const timeline = __TIMELINE_DATA__;
const c = document.getElementById('c');
const ctx = c.getContext('2d');

function easeOutBack(x) {
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
}
function easeInOutQuad(x) {
  return x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2;
}

function drawGrid(step, color, lw) {
  ctx.strokeStyle = color;
  ctx.lineWidth = lw || 2;
  for (let x = 0; x < 1080; x += step) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 1920); ctx.stroke();
  }
  for (let y = 0; y < 1920; y += step) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1080, y); ctx.stroke();
  }
}

function drawDots(spacing, r, color) {
  ctx.fillStyle = color;
  for (let x = spacing / 2; x < 1080; x += spacing) {
    for (let y = spacing / 2; y < 1920; y += spacing) {
      ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill();
    }
  }
}

function drawSquiggle(x, y, len, amp, freq, angle, col, lw) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  ctx.strokeStyle = col;
  ctx.lineWidth = lw || 12;
  ctx.lineCap = 'round';
  ctx.beginPath();
  for (let i = 0; i <= len; i += 4) {
    const py = Math.sin(i * freq) * amp;
    if (i === 0) ctx.moveTo(i - len / 2, py);
    else ctx.lineTo(i - len / 2, py);
  }
  ctx.stroke();
  ctx.restore();
}

function drawZigZag(x, y, len, amp, steps, angle, col, lw) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  ctx.strokeStyle = col;
  ctx.lineWidth = lw || 12;
  ctx.lineJoin = 'miter';
  ctx.beginPath();
  const stepX = len / steps;
  for (let i = 0; i <= steps; i++) {
    const px = -len / 2 + i * stepX;
    const py = (i % 2 === 0 ? -1 : 1) * amp;
    if (i === 0) ctx.moveTo(px, py);
    else ctx.lineTo(px, py);
  }
  ctx.stroke();
  ctx.restore();
}

function drawStripedCircle(x, y, r, stripeW, angle, col1, col2) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  ctx.beginPath();
  ctx.arc(0, 0, r, 0, Math.PI * 2);
  ctx.clip();
  ctx.fillStyle = col1;
  ctx.fillRect(-r, -r, r * 2, r * 2);
  ctx.fillStyle = col2;
  for (let sx = -r; sx < r; sx += stripeW * 2) {
    ctx.fillRect(sx, -r, stripeW, r * 2);
  }
  ctx.restore();
  ctx.save();
  ctx.translate(x, y);
  ctx.strokeStyle = '#111111';
  ctx.lineWidth = 10;
  ctx.beginPath();
  ctx.arc(0, 0, r, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
}

function drawMemphisBlock(x, y, w, h, bg, borderCol, shadowOff) {
  ctx.save();
  ctx.fillStyle = '#111111';
  ctx.fillRect(x + shadowOff, y + shadowOff, w, h);
  ctx.fillStyle = bg;
  ctx.fillRect(x, y, w, h);
  ctx.strokeStyle = borderCol || '#111111';
  ctx.lineWidth = 8;
  ctx.strokeRect(x, y, w, h);
  ctx.restore();
}

function drawTriangle(x, y, size, angle, fill, shadow) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  if (shadow) {
    ctx.fillStyle = '#111111';
    ctx.beginPath();
    ctx.moveTo(16, -size / 2 + 16);
    ctx.lineTo(size / 2 + 16, size / 2 + 16);
    ctx.lineTo(-size / 2 + 16, size / 2 + 16);
    ctx.closePath();
    ctx.fill();
  }
  ctx.fillStyle = fill;
  ctx.beginPath();
  ctx.moveTo(0, -size / 2);
  ctx.lineTo(size / 2, size / 2);
  ctx.lineTo(-size / 2, size / 2);
  ctx.closePath();
  ctx.fill();
  ctx.strokeStyle = '#111111';
  ctx.lineWidth = 10;
  ctx.stroke();
  ctx.restore();
}

function renderSceneVisual(idx, u, t) {
  const cx = 540, cy = 820;
  ctx.save();
  switch (idx % 18) {
    case 0: { // Shattering red triangle on yellow polka dots
      const explode = Math.max(0, u - 0.45) * 800;
      for (let k = 0; k < 3; k++) {
        const ang = (k * Math.PI * 2) / 3 + t * 0.5;
        const dist = explode * (0.8 + k * 0.4);
        drawTriangle(cx + Math.cos(ang) * dist, cy + Math.sin(ang) * dist, 320 - explode * 0.2, ang, '#FF3B30', true);
      }
      drawSquiggle(220, 480 + Math.sin(t * 3) * 30, 220, 25, 0.08, 0.4, '#007AFF', 14);
      drawSquiggle(860, 1150 + Math.cos(t * 3) * 30, 260, 28, 0.06, -0.6, '#007AFF', 14);
      break;
    }
    case 1: { // Rotating striped circle revealing glowing black block
      drawStripedCircle(cx, cy, 280, 28, t * 1.5, '#FFCC00', '#FF3B30');
      const blkScale = easeOutBack(Math.min(1, u * 2));
      drawMemphisBlock(cx - 150 * blkScale, cy - 150 * blkScale, 300 * blkScale, 300 * blkScale, '#111111', '#007AFF', 20);
      drawZigZag(200, cy + Math.sin(t * 4) * 40, 300, 30, 6, Math.PI / 2, '#007AFF', 14);
      drawZigZag(880, cy - Math.sin(t * 4) * 40, 300, 30, 6, -Math.PI / 2, '#FFCC00', 14);
      break;
    }
    case 2: { // Geometric blocks collapsing inward, chaotic pink squiggles
      const colDist = (1 - easeInOutQuad(Math.min(1, u * 1.8))) * 420;
      const cols = ['#FF3B30', '#007AFF', '#FFCC00', '#FF2D55'];
      for (let i = 0; i < 4; i++) {
        const a = (i * Math.PI) / 2 + t * 0.3;
        drawMemphisBlock(cx + Math.cos(a) * colDist - 100, cy + Math.sin(a) * colDist - 100, 200, 200, cols[i], '#111111', 16);
      }
      drawSquiggle(cx, cy, 400, 45, 0.05, t * 2, '#FF2D55', 16);
      break;
    }
    case 3: { // Yellow zigzags vibrating violently, splitting red triangle
      const split = easeInOutQuad(Math.min(1, u * 2)) * 140;
      const vib = Math.sin(t * 35) * 15;
      drawZigZag(cx + vib, cy - 260, 600, 40, 10, 0, '#FFCC00', 16);
      drawZigZag(cx - vib, cy + 260, 600, 40, 10, 0, '#FFCC00', 16);
      ctx.save();
      ctx.translate(cx - split, cy);
      drawTriangle(0, 0, 320, 0, '#FF3B30', true);
      ctx.restore();
      ctx.save();
      ctx.translate(cx + split, cy);
      drawTriangle(0, 0, 320, Math.PI, '#007AFF', true);
      ctx.restore();
      break;
    }
    case 4: { // Mirage pyramid / staircase stack
      const steps = 5;
      for (let s = steps - 1; s >= 0; s--) {
        const sw = 180 + s * 110;
        const sh = 70;
        const sy = cy + 200 - s * 95 - Math.sin(t * 3 + s) * 15;
        const cVal = s % 2 === 0 ? '#FFCC00' : '#007AFF';
        drawMemphisBlock(cx - sw / 2, sy, sw, sh, cVal, '#111111', 14);
      }
      drawStripedCircle(cx, cy - 360 + Math.sin(t * 4) * 25, 90, 18, t * 2, '#FF3B30', '#FFFFFF');
      break;
    }
    case 5: { // Orbiting geometric satellite system
      drawStripedCircle(cx, cy, 180, 20, -t, '#007AFF', '#FFCC00');
      for (let i = 0; i < 6; i++) {
        const ang = (i * Math.PI) / 3 + t * 1.8;
        const orx = cx + Math.cos(ang) * 360;
        const ory = cy + Math.sin(ang) * 260;
        if (i % 2 === 0) drawTriangle(orx, ory, 110, ang + t, '#FF3B30', true);
        else drawMemphisBlock(orx - 45, ory - 45, 90, 90, '#FFCC00', '#111111', 12);
      }
      break;
    }
    case 6: { // Giant Memphis clock / radar pulse
      const rad = 280;
      ctx.strokeStyle = '#111111'; ctx.lineWidth = 14;
      ctx.beginPath(); ctx.arc(cx, cy, rad, 0, Math.PI * 2); ctx.stroke();
      const hAng = t * 3.5;
      ctx.fillStyle = '#FF3B30';
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.arc(cx, cy, rad - 10, hAng, hAng + 1.2); ctx.closePath(); ctx.fill();
      drawMemphisBlock(cx - 30, cy - 30, 60, 60, '#FFCC00', '#111111', 8);
      drawZigZag(cx, cy + 380, 520, 35, 8, 0, '#007AFF', 16);
      break;
    }
    case 7: { // Balancing scale / see-saw
      const tilt = Math.sin(t * 2.5) * 0.28;
      drawTriangle(cx, cy + 180, 180, 0, '#111111', true);
      ctx.save();
      ctx.translate(cx, cy + 90);
      ctx.rotate(tilt);
      drawMemphisBlock(-380, -20, 760, 40, '#FFCC00', '#111111', 12);
      drawTriangle(-280, -90, 130, 0, '#FF3B30', true);
      drawStripedCircle(280, -85, 75, 14, t * 2, '#007AFF', '#FFFFFF');
      ctx.restore();
      break;
    }
    case 8: { // Geometric conveyor belt
      const off = (t * 220) % 180;
      drawMemphisBlock(140, cy - 30, 800, 60, '#111111', '#007AFF', 16);
      for (let bx = 160 + off; bx < 920; bx += 180) {
        drawTriangle(bx, cy - 110, 120, 0, '#FF3B30', true);
        drawStripedCircle(bx + 90, cy + 120, 55, 12, t * 3, '#FFCC00', '#111111');
      }
      break;
    }
    case 9: { // Target rings illusion
      for (let r = 360; r >= 60; r -= 70) {
        const c1 = (r / 70) % 2 === 0 ? '#007AFF' : '#FFCC00';
        drawStripedCircle(cx, cy, r, 20, t * (r % 2 === 0 ? 1 : -1), c1, '#111111');
      }
      drawTriangle(cx, cy, 140, t * 2, '#FF3B30', true);
      break;
    }
    case 10: { // Dual opposing geometric pillars
      const push = Math.sin(t * 3) * 70;
      drawMemphisBlock(160 + push, cy - 320, 320, 640, '#FF3B30', '#111111', 22);
      drawStripedCircle(320 + push, cy, 120, 20, t, '#FFCC00', '#111111');
      drawMemphisBlock(600 - push, cy - 320, 320, 640, '#007AFF', '#111111', 22);
      drawZigZag(760 - push, cy, 260, 30, 5, Math.PI / 2, '#FFCC00', 14);
      break;
    }
    case 11: { // Concentric vortex triangles
      for (let k = 5; k >= 1; k--) {
        const sc = k * 85;
        const ang = t * 1.5 + k * 0.35;
        const cCol = k % 2 === 0 ? '#FFCC00' : '#FF3B30';
        drawTriangle(cx, cy, sc, ang, cCol, true);
      }
      drawSquiggle(cx, cy - 380, 480, 35, 0.05, 0, '#007AFF', 16);
      break;
    }
    case 12: { // Warning diamond & oscillating bars
      drawMemphisBlock(cx - 220, cy - 220, 440, 440, '#FFCC00', '#111111', 24);
      drawTriangle(cx, cy + 20, 260, 0, '#111111', false);
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(cx - 16, cy - 60, 32, 90);
      ctx.beginPath(); ctx.arc(cx, cy + 65, 18, 0, Math.PI * 2); ctx.fill();
      drawZigZag(cx, cy - 360, 620, 40, 10, 0, '#FF3B30', 16);
      drawZigZag(cx, cy + 360, 620, 40, 10, 0, '#007AFF', 16);
      break;
    }
    case 13: { // Memphis portal archway
      drawMemphisBlock(cx - 300, cy - 240, 600, 520, '#007AFF', '#111111', 20);
      ctx.fillStyle = '#FFCC00';
      ctx.beginPath();
      ctx.arc(cx, cy, 180, Math.PI, 0, false);
      ctx.lineTo(cx + 180, cy + 280);
      ctx.lineTo(cx - 180, cy + 280);
      ctx.closePath();
      ctx.fill();
      ctx.lineWidth = 10; ctx.strokeStyle = '#111111'; ctx.stroke();
      drawStripedCircle(cx, cy - 60, 90, 16, -t * 2, '#FF3B30', '#111111');
      break;
    }
    case 14: { // Ascending geometric stairs with runner ball
      for (let st = 0; st < 6; st++) {
        drawMemphisBlock(140 + st * 130, cy + 240 - st * 110, 140, 110 + st * 110, st % 2 === 0 ? '#FF3B30' : '#FFCC00', '#111111', 14);
      }
      const bPos = (t * 2.2) % 6;
      const bx = 210 + bPos * 130;
      const by = cy + 180 - bPos * 110 - Math.abs(Math.sin(bPos * Math.PI)) * 70;
      drawStripedCircle(bx, by, 50, 10, t * 4, '#007AFF', '#FFFFFF');
      break;
    }
    case 15: { // Splitting cells / biology of inertia
      const spread = Math.sin(t * 3) * 120 + 140;
      drawStripedCircle(cx - spread, cy, 160, 22, t, '#FF3B30', '#FFCC00');
      drawStripedCircle(cx + spread, cy, 160, 22, -t, '#007AFF', '#111111');
      drawSquiggle(cx, cy, spread * 2, 40, 0.08, 0, '#FF2D55', 18);
      break;
    }
    case 16: { // Memphis gear and mechanical rods
      drawStripedCircle(cx, cy, 240, 24, t * 1.2, '#FFCC00', '#111111');
      for (let g = 0; g < 8; g++) {
        const ga = (g * Math.PI) / 4 + t * 1.2;
        const gx = cx + Math.cos(ga) * 260;
        const gy = cy + Math.sin(ga) * 260;
        drawMemphisBlock(gx - 35, gy - 35, 70, 70, '#FF3B30', '#111111', 10);
      }
      drawTriangle(cx, cy, 160, -t * 2, '#007AFF', true);
      break;
    }
    case 17: { // Grand Synthesis: Pulsing starburst and finale blocks
      const burstScale = 1 + Math.sin(t * 5) * 0.12;
      ctx.save();
      ctx.translate(cx, cy);
      ctx.scale(burstScale, burstScale);
      for (let b = 0; b < 12; b++) {
        ctx.rotate(Math.PI / 6);
        drawTriangle(0, -280, 90, 0, b % 2 === 0 ? '#FF3B30' : '#FFCC00', true);
      }
      ctx.restore();
      drawStripedCircle(cx, cy, 170, 20, t * 2, '#007AFF', '#FFCC00');
      drawMemphisBlock(cx - 70, cy - 70, 140, 140, '#111111', '#FF3B30', 16);
      break;
    }
  }
  ctx.restore();
}

window.renderAtTime = function(curTime) {
  let segIdx = timeline.findIndex(s => curTime >= s.start && curTime < s.end);
  if (segIdx === -1) segIdx = timeline.length - 1;
  const seg = timeline[segIdx];
  const segDur = seg.end - seg.start;
  const t = curTime - seg.start;
  const u = Math.min(1, Math.max(0, t / segDur));

  // 1. Background (Bold alternating Memphis foundations)
  const bgColors = ['#FFF9E6', '#F0F4F8', '#FFF0F2', '#EBF5FF'];
  ctx.fillStyle = bgColors[segIdx % bgColors.length];
  ctx.fillRect(0, 0, 1080, 1920);

  // Background patterns
  if (segIdx % 2 === 0) {
    drawDots(70, 6, '#111111');
  } else {
    drawGrid(90, '#E2E8F0', 3);
    drawDots(90, 4, '#007AFF');
  }

  // 2. Animated Visual Metaphor
  renderSceneVisual(segIdx, u, t);

  // 3. Top Story Progress Bar (18 segments)
  const pad = 36;
  const totalW = 1080 - pad * 2;
  const barGap = 6;
  const barW = (totalW - (timeline.length - 1) * barGap) / timeline.length;
  const barY = 56;
  for (let i = 0; i < timeline.length; i++) {
    const bx = pad + i * (barW + barGap);
    ctx.fillStyle = '#CCCCCC';
    ctx.fillRect(bx, barY, barW, 10);
    if (i < segIdx) {
      ctx.fillStyle = '#FF3B30';
      ctx.fillRect(bx, barY, barW, 10);
    } else if (i === segIdx) {
      ctx.fillStyle = '#FF3B30';
      ctx.fillRect(bx, barY, barW * u, 10);
    }
  }

  // 4. Brand Top Badge
  ctx.save();
  drawMemphisBlock(pad, 96, 440, 56, '#111111', '#007AFF', 8);
  ctx.fillStyle = '#FFCC00';
  ctx.font = 'bold 22px Arial, sans-serif';
  ctx.fillText('YAK BAYAK', pad + 24, 133);
  ctx.fillStyle = '#FFFFFF';
  ctx.font = 'bold 18px Arial, sans-serif';
  ctx.fillText('• MEMPHIS DYNAMICS', pad + 175, 132);
  ctx.restore();

  // 5. Category Tag Pill
  ctx.save();
  const tagText = (seg.tag || 'DEEP BIAS').toUpperCase();
  ctx.font = '900 28px "Arial Black", sans-serif';
  const tagW = ctx.measureText(tagText).width + 50;
  drawMemphisBlock(pad, 1420, tagW, 64, '#FFCC00', '#111111', 10);
  ctx.fillStyle = '#111111';
  ctx.fillText(tagText, pad + 25, 1464);
  ctx.restore();

  // 6. Safe-Zone Kinetic Headline Card (bottom: ~290px -> y: 1510)
  ctx.save();
  const cardY = 1510;
  const cardH = 220;
  drawMemphisBlock(pad, cardY, 1080 - pad * 2, cardH, '#FFFFFF', '#111111', 14);

  // Decorative mini accents inside headline card
  drawZigZag(920, cardY + 50, 90, 14, 4, 0, '#FF3B30', 8);
  drawStripedCircle(920, cardY + 140, 36, 8, t * 2, '#007AFF', '#FFCC00');

  // Text inside Card
  ctx.fillStyle = '#111111';
  ctx.font = '900 52px "Arial Black", Impact, sans-serif';
  const headline = (seg.headline || '').toUpperCase();
  ctx.fillText(headline, pad + 32, cardY + 86, 780);

  ctx.fillStyle = '#FF3B30';
  ctx.font = 'bold 28px Arial, sans-serif';
  ctx.fillText('THE MIRAGE HORIZON BIAS', pad + 34, cardY + 140);

  ctx.fillStyle = '#555555';
  ctx.font = '500 24px Arial, sans-serif';
  ctx.fillText('Yak Bayak • Ep. 2026', pad + 34, cardY + 182);
  ctx.restore();
};
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        print(f"Error: Timeline file missing at {TIMELINE_PATH}")
        sys.exit(1)
    if not os.path.exists(AUDIO_PATH):
        print(f"Error: Audio file missing at {AUDIO_PATH}")
        sys.exit(1)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    with open(TIMELINE_PATH, 'r', encoding='utf-8') as f:
        timeline_data = json.load(f)

    html_content = HTML_TEMPLATE.replace('__TIMELINE_DATA__', json.dumps(timeline_data))
    stage_html_path = "/tmp/yak_bayak_memphis_stage.html"
    with open(stage_html_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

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

    proc = await asyncio.create_subprocess_exec(
        *ffmpeg_cmd,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL
    )

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT},
            device_scale_factor=1
        )
        await page.goto(f"file://{stage_html_path}")
        await page.wait_for_timeout(500)

        total_frames = int(TOTAL_DUR * FPS)
        for i in range(total_frames):
            cur_time = i / FPS
            await page.evaluate(f"window.renderAtTime({cur_time:.4f})")
            buf = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(buf)
            if i % 36 == 0:
                await proc.stdin.drain()

        await browser.close()

    try:
        proc.stdin.close()
        await proc.stdin.wait_closed()
    except Exception:
        pass
    await proc.wait()

    if os.path.exists(stage_html_path):
        os.remove(stage_html_path)

    print(f"Render completed successfully: {OUTPUT_MP4}")

if __name__ == '__main__':
    asyncio.run(main())