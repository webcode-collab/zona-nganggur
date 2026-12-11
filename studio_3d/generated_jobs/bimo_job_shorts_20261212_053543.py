import os
import sys
import json
import asyncio
import subprocess

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261212_053543.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261212_053543.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261212_053543.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 105.696

with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
    timeline_data = json.load(f)

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px; height: 1920px; overflow: hidden;
    background-color: #FFF9E6;
    font-family: 'Trebuchet MS', 'Impact', sans-serif;
  }
  #cvs { position: absolute; top: 0; left: 0; width: 1080px; height: 1920px; }
  #ui {
    position: absolute; top: 0; left: 0; width: 1080px; height: 1920px;
    pointer-events: none; display: flex; flex-direction: column;
    justify-content: space-between; padding: 50px 48px 120px 48px;
  }
  .top-meta { display: flex; flex-direction: column; gap: 18px; }
  .bars-wrap { display: flex; gap: 6px; width: 100%; height: 12px; }
  .bar-seg {
    flex: 1; height: 100%; background: #E5DFC8;
    border: 2px solid #111; border-radius: 4px; overflow: hidden;
  }
  .bar-fill { width: 0%; height: 100%; background: #FF3B30; }
  .header-badge-row { display: flex; justify-content: space-between; align-items: center; }
  .pill-badge {
    display: inline-block; background: #FFCC00; color: #111;
    font-size: 24px; font-weight: 900; letter-spacing: 2px;
    padding: 10px 22px; border: 4px solid #111; border-radius: 100px;
    box-shadow: 6px 6px 0px #111; text-transform: uppercase;
  }
  .tag-badge {
    background: #007AFF; color: #FFF; font-size: 22px; font-weight: 900;
    padding: 8px 18px; border: 4px solid #111; border-radius: 8px;
    box-shadow: 5px 5px 0px #111; text-transform: uppercase;
  }
  .bottom-safe-zone {
    position: absolute; bottom: 270px; left: 48px; width: 984px;
    display: flex; flex-direction: column; gap: 14px;
  }
  .caption-box {
    background: #FFFFFF; border: 6px solid #111; padding: 24px 30px;
    border-radius: 18px; box-shadow: 10px 10px 0px #111;
    transform: rotate(-1deg);
  }
  .headline-text {
    font-size: 48px; line-height: 1.15; font-weight: 900;
    color: #111; text-transform: uppercase; letter-spacing: 0.5px;
  }
  .watermark {
    position: absolute; bottom: 170px; left: 0; width: 100%;
    text-align: center; font-size: 19px; font-weight: 900;
    color: #111; letter-spacing: 3px; opacity: 0.85;
  }
</style>
</head>
<body>
<canvas id="cvs" width="1080" height="1920"></canvas>
<div id="ui">
  <div class="top-meta">
    <div class="bars-wrap" id="barTrack"></div>
    <div class="header-badge-row">
      <div class="pill-badge">YAK BAYAK • MEMPHIS</div>
      <div class="tag-badge" id="tagEl">BIAS</div>
    </div>
  </div>
  <div class="bottom-safe-zone">
    <div class="caption-box" id="captionBox">
      <div class="headline-text" id="headlineEl">HEADLINE</div>
    </div>
  </div>
  <div class="watermark">● MEMPHIS / GEOMETRIC SERIES ●</div>
</div>
<script>
  const timeline = __TIMELINE_DATA__;
  const canvas = document.getElementById("cvs");
  const ctx = canvas.getContext("2d");
  const barTrack = document.getElementById("barTrack");
  const tagEl = document.getElementById("tagEl");
  const headlineEl = document.getElementById("headlineEl");
  const captionBox = document.getElementById("captionBox");

  timeline.forEach((_, idx) => {
    const d = document.createElement("div");
    d.className = "bar-seg";
    d.innerHTML = '<div class="bar-fill" id="fill-' + idx + '"></div>';
    barTrack.appendChild(d);
  });

  const PALETTE = ["#FF3B30", "#FFCC00", "#007AFF", "#111111", "#4CD964", "#FF2D55", "#FFFFFF"];

  function drawPolkaGrid(c, w, h, t) {
    const step = 60;
    c.fillStyle = "#E4DEC8";
    for(let x = 20; x < w; x += step) {
      for(let y = 20; y < h; y += step) {
        c.beginPath();
        c.arc(x, y, 4, 0, Math.PI * 2);
        c.fill();
      }
    }
  }

  function drawZigZag(c, sx, sy, len, count, amp, col, width) {
    c.save();
    c.beginPath();
    c.strokeStyle = col;
    c.lineWidth = width;
    c.lineJoin = "miter";
    c.moveTo(sx, sy);
    const step = len / count;
    for(let i = 0; i < count; i++) {
      const midX = sx + (i + 0.5) * step;
      const off = (i % 2 === 0) ? -amp : amp;
      c.lineTo(midX, sy + off);
      c.lineTo(sx + (i + 1) * step, sy);
    }
    c.stroke();
    c.restore();
  }

  function drawSquiggle(c, cx, cy, rad, freq, amp, col, width, rot) {
    c.save();
    c.translate(cx, cy);
    c.rotate(rot);
    c.beginPath();
    c.strokeStyle = col;
    c.lineWidth = width;
    c.lineCap = "round";
    for(let x = -rad; x <= rad; x += 4) {
      const y = Math.sin(x * freq) * amp;
      if (x === -rad) c.moveTo(x, y);
      else c.lineTo(x, y);
    }
    c.stroke();
    c.restore();
  }

  function drawStripedDisc(c, cx, cy, r, stripeW, rot, col1, col2) {
    c.save();
    c.translate(cx, cy);
    c.rotate(rot);
    c.beginPath();
    c.arc(0, 0, r, 0, Math.PI * 2);
    c.fillStyle = col1;
    c.fill();
    c.strokeStyle = "#111";
    c.lineWidth = 8;
    c.stroke();
    c.clip();
    c.fillStyle = col2;
    for(let x = -r * 2; x < r * 2; x += stripeW * 2) {
      c.fillRect(x, -r, stripeW, r * 2);
    }
    c.restore();
    // Shadow outline
    c.save();
    c.translate(cx + 8, cy + 8);
    c.beginPath();
    c.arc(0, 0, r, 0, Math.PI * 2);
    c.strokeStyle = "rgba(17,17,17,0.3)";
    c.lineWidth = 6;
    c.stroke();
    c.restore();
  }

  function drawMemphisBlock(c, x, y, w, h, fill, rot) {
    c.save();
    c.translate(x, y);
    c.rotate(rot);
    // Hard drop shadow
    c.fillStyle = "#111111";
    c.fillRect(12, 12, w, h);
    c.fillStyle = fill;
    c.fillRect(0, 0, w, h);
    c.lineWidth = 7;
    c.strokeStyle = "#111111";
    c.strokeRect(0, 0, w, h);
    c.restore();
  }

  function drawTriangle(c, cx, cy, size, fill, rot) {
    c.save();
    c.translate(cx, cy);
    c.rotate(rot);
    const h = size * 0.866;
    // Shadow
    c.beginPath();
    c.moveTo(12, -h / 2 + 12);
    c.lineTo(size / 2 + 12, h / 2 + 12);
    c.lineTo(-size / 2 + 12, h / 2 + 12);
    c.closePath();
    c.fillStyle = "#111";
    c.fill();
    // Body
    c.beginPath();
    c.moveTo(0, -h / 2);
    c.lineTo(size / 2, h / 2);
    c.lineTo(-size / 2, h / 2);
    c.closePath();
    c.fillStyle = fill;
    c.fill();
    c.lineWidth = 8;
    c.strokeStyle = "#111";
    c.stroke();
    c.restore();
  }

  function drawMemphisCross(c, cx, cy, size, col, rot) {
    c.save();
    c.translate(cx, cy);
    c.rotate(rot);
    c.lineWidth = 10;
    c.strokeStyle = col;
    c.lineCap = "square";
    c.beginPath();
    c.moveTo(-size, 0); c.lineTo(size, 0);
    c.moveTo(0, -size); c.lineTo(0, size);
    c.stroke();
    c.restore();
  }

  window.renderAtTime = function(t) {
    let segIdx = 0;
    for(let i = 0; i < timeline.length; i++) {
      if(t >= timeline[i].start && t <= timeline[i].end) {
        segIdx = i; break;
      }
      if(t > timeline[i].end) segIdx = i;
    }
    const curSeg = timeline[segIdx];
    const segDur = Math.max(0.001, curSeg.end - curSeg.start);
    const p = Math.min(1, Math.max(0, (t - curSeg.start) / segDur));

    timeline.forEach((s, idx) => {
      const f = document.getElementById("fill-" + idx);
      if(t >= s.end) f.style.width = "100%";
      else if(t >= s.start) f.style.width = ((t - s.start) / (s.end - s.start) * 100) + "%";
      else f.style.width = "0%";
    });

    tagEl.innerText = curSeg.tag || "MEMPHIS";
    headlineEl.innerText = curSeg.headline || "";
    captionBox.style.transform = "rotate(" + (-1.5 + Math.sin(t * 3) * 1.5) + "deg)";

    ctx.clearRect(0, 0, 1080, 1920);
    drawPolkaGrid(ctx, 1080, 1920, t);

    // Dynamic Memphis Floating Confetti & Accents
    for(let i = 0; i < 9; i++) {
      const fx = (i * 125 + (t * 40)) % 1080;
      const fy = (180 + i * 160 + Math.sin(t * 2 + i) * 35) % 1500;
      drawMemphisCross(ctx, fx, fy, 16, (i % 2 === 0) ? "#FF3B30" : "#007AFF", t + i);
    }
    drawZigZag(ctx, 60, 480 + Math.sin(t * 2) * 20, 360, 6, 24, "#111111", 8);
    drawZigZag(ctx, 640, 1260 + Math.cos(t * 2) * 20, 360, 6, 24, "#FFCC00", 10);
    drawSquiggle(ctx, 220, 1380, 140, 0.08, 22, "#FF2D55", 8, Math.sin(t) * 0.4);
    drawSquiggle(ctx, 880, 420, 120, 0.09, 20, "#007AFF", 8, -0.6 + Math.cos(t) * 0.3);

    // Centerpiece Metaphor Engine
    const mode = curSeg.index % 6;
    const cy = 880 + Math.sin(t * 2.5) * 25;
    const cx = 540;

    if (mode === 0) {
      // Scene 0 Style: Giant Floating Triangle over Striped Grid & Disc
      drawStripedDisc(ctx, cx, cy + 120, 220, 24, t * 0.4, "#FFCC00", "#111111");
      drawTriangle(ctx, cx, cy - 80 + Math.sin(t * 4) * 30, 320, "#FF3B30", Math.sin(t * 1.5) * 0.15);
      drawMemphisBlock(ctx, cx - 220, cy + 180, 120, 60, "#007AFF", 0.2);
      drawMemphisBlock(ctx, cx + 120, cy - 240, 90, 90, "#4CD964", -0.3);
    } else if (mode === 1) {
      // Scene 1: Striped Sphere Cracking / Scatter Cubes
      const spread = p * 110;
      drawStripedDisc(ctx, cx - spread, cy, 180, 20, -t * 0.5, "#007AFF", "#FFFFFF");
      drawStripedDisc(ctx, cx + spread, cy, 180, 20, t * 0.5, "#FF3B30", "#111111");
      drawMemphisBlock(ctx, cx - 280 - spread, cy - 180, 90, 90, "#FFCC00", t * 1.5);
      drawMemphisBlock(ctx, cx + 240 + spread, cy + 140, 110, 80, "#4CD964", -t * 1.2);
      drawTriangle(ctx, cx, cy - 260 - spread * 0.5, 140, "#FF2D55", t);
    } else if (mode === 2) {
      // Scene 2: Geometric Maze / Sharp Zig-Zags & Cones
      drawMemphisBlock(ctx, cx - 220, cy - 200, 440, 420, "#FFCC00", 0.05);
      drawZigZag(ctx, cx - 180, cy - 100, 360, 5, 30, "#111111", 12);
      drawZigZag(ctx, cx - 180, cy + 20, 360, 5, 30, "#007AFF", 12);
      drawZigZag(ctx, cx - 180, cy + 140, 360, 5, 30, "#FF3B30", 12);
      drawTriangle(ctx, cx + 180, cy - 240, 160, "#4CD964", t * 2);
      drawTriangle(ctx, cx - 180, cy + 260, 140, "#FF2D55", -t * 1.8);
    } else if (mode === 3) {
      // Scene 3: Red Monolith Towering Over Yellow Shapes
      drawMemphisBlock(ctx, cx - 130, cy - 260, 260, 540, "#FF3B30", Math.sin(t) * 0.06);
      drawStripedDisc(ctx, cx - 240, cy + 180, 90, 14, t, "#FFCC00", "#111111");
      drawStripedDisc(ctx, cx + 240, cy + 180, 90, 14, -t, "#007AFF", "#FFFFFF");
      drawTriangle(ctx, cx, cy - 310, 140, "#FFCC00", 0);
      drawSquiggle(ctx, cx, cy + 10, 180, 0.1, 16, "#FFFFFF", 8, Math.PI / 2);
    } else if (mode === 4) {
      // Scene 4: Orbiting Geometric System
      drawStripedDisc(ctx, cx, cy, 140, 18, t * 0.8, "#4CD964", "#111111");
      const orbitR = 260;
      const a1 = t * 2.2;
      const a2 = a1 + Math.PI;
      drawTriangle(ctx, cx + Math.cos(a1) * orbitR, cy + Math.sin(a1) * orbitR, 130, "#FF3B30", a1);
      drawMemphisBlock(ctx, cx + Math.cos(a2) * orbitR - 50, cy + Math.sin(a2) * orbitR - 50, 100, 100, "#007AFF", a2);
      drawMemphisCross(ctx, cx, cy - 280, 40, "#FFCC00", t * 3);
      drawMemphisCross(ctx, cx, cy + 280, 40, "#FF2D55", -t * 3);
    } else {
      // Scene 5: Cascading Memphis Pillars & Wedges
      drawMemphisBlock(ctx, cx - 260, cy - 140, 130, 360, "#007AFF", -0.08);
      drawMemphisBlock(ctx, cx - 70, cy - 220, 140, 460, "#FFCC00", 0.04);
      drawMemphisBlock(ctx, cx + 130, cy - 170, 130, 380, "#FF3B30", -0.05);
      drawStripedDisc(ctx, cx, cy - 270, 100, 16, t * 1.2, "#4CD964", "#111111");
      drawTriangle(ctx, cx, cy + 260, 180, "#FFFFFF", Math.PI);
    }
  };
</script>
</body>
</html>'''

async def main():
    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    html_content = HTML_TEMPLATE.replace("__TIMELINE_DATA__", json.dumps(timeline_data))
    stage_path = "/tmp/memphis_stage.html"
    with open(stage_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    ffmpeg_cmd = [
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

    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT},
            device_scale_factor=1
        )
        await page.goto(f"file://{stage_path}")
        await page.wait_for_selector("#cvs")

        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
        total_frames = int(TOTAL_DUR * FPS)

        for i in range(total_frames):
            cur_time = i / FPS
            await page.evaluate(f"window.renderAtTime({cur_time:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            try:
                proc.stdin.write(frame_bytes)
            except BrokenPipeError:
                break

        proc.stdin.close()
        proc.wait()
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
    print("SUCCESS")