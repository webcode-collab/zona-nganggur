import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261213_141511.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261213_141511.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261213_141511.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 120.384

HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
  body {
    width: 1080px; height: 1920px; overflow: hidden;
    background: #0D0F12; font-family: 'Impact', 'Arial Black', sans-serif;
  }
  #stage {
    position: relative; width: 1080px; height: 1920px;
    background: #14171A; overflow: hidden;
  }
  canvas { position: absolute; top: 0; left: 0; width: 1080px; height: 1920px; z-index: 1; }
  
  .ui-layer {
    position: absolute; top: 0; left: 0; width: 1080px; height: 1920px;
    z-index: 10; pointer-events: none;
  }
  .progress-wrap {
    position: absolute; top: 54px; left: 48px; right: 48px;
    display: flex; gap: 6px; height: 8px; z-index: 20;
  }
  .seg-bar {
    flex: 1; height: 100%; background: rgba(255,255,255,0.22);
    border-radius: 4px; overflow: hidden; position: relative;
  }
  .seg-fill {
    width: 0%; height: 100%; background: #FDE047;
    box-shadow: 0 0 10px #FDE047; border-radius: 4px;
  }
  .brand-badge {
    position: absolute; top: 82px; left: 52px;
    background: #111111; color: #FDE047; border: 3px solid #FDE047;
    padding: 8px 18px; font-size: 20px; letter-spacing: 2.5px;
    text-transform: uppercase; font-weight: 900;
    transform: rotate(-1.8deg); box-shadow: 6px 6px 0 #FB7185;
  }
  .tag-stamp {
    position: absolute; top: 82px; right: 52px;
    background: #38BDF8; color: #0D0F12; padding: 8px 20px;
    font-size: 22px; font-weight: 900; text-transform: uppercase;
    letter-spacing: 2px; transform: rotate(2.4deg);
    border: 3px solid #111; box-shadow: -5px 6px 0 #111;
  }
  .caption-zone {
    position: absolute; bottom: 260px; left: 50px; right: 50px;
    display: flex; flex-direction: column; align-items: center;
    justify-content: center; z-index: 30; pointer-events: none;
  }
  .sticker-card {
    background: #FDE047; color: #111111; border: 5px solid #111111;
    padding: 16px 36px; font-size: 48px; font-weight: 900;
    text-align: center; text-transform: uppercase; line-height: 1.15;
    transform: rotate(-1.5deg); box-shadow: 12px 14px 0 #FB7185, 14px 16px 0 #111;
    max-width: 980px; word-wrap: break-word;
  }
  .sticker-sub {
    margin-top: 14px; background: #FB7185; color: #FFFFFF;
    border: 4px solid #111; padding: 6px 24px; font-size: 26px;
    letter-spacing: 3px; font-weight: 800; transform: rotate(1.2deg);
    box-shadow: 6px 6px 0 #38BDF8;
  }
  .tape {
    position: absolute; width: 140px; height: 32px;
    background: rgba(254, 240, 138, 0.75); border: 1px dashed rgba(0,0,0,0.3);
    z-index: 35; box-shadow: 2px 3px 6px rgba(0,0,0,0.25);
  }
</style>
</head>
<body>
<div id="stage">
  <canvas id="c" width="1080" height="1920"></canvas>
  <div class="ui-layer">
    <div class="progress-wrap" id="pwrap"></div>
    <div class="brand-badge">Yak Bayak • TYPOGRAPHY KINETIC COLLAGE</div>
    <div class="tag-stamp" id="tagStamp">NEURAL GLUCOSE</div>
    <div class="tape" style="top:70px; left:300px; transform:rotate(-15deg);"></div>
    <div class="tape" style="top:74px; right:280px; transform:rotate(12deg);"></div>
    <div class="caption-zone">
      <div class="sticker-card" id="headlineCard">TIRED BEFORE STARTING?</div>
      <div class="sticker-sub" id="subCard">THE ANTICIPATORY DRAIN</div>
    </div>
  </div>
</div>

<script>
const timeline = __TIMELINE_DATA__;
const totalDur = __TOTAL_DUR__;
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');
const pwrap = document.getElementById('pwrap');
const tagStamp = document.getElementById('tagStamp');
const headlineCard = document.getElementById('headlineCard');
const subCard = document.getElementById('subCard');

// Build progress bars
timeline.forEach((seg, i) => {
  const bar = document.createElement('div');
  bar.className = 'seg-bar';
  const fill = document.createElement('div');
  fill.className = 'seg-fill';
  fill.id = 'bar_' + i;
  bar.appendChild(fill);
  pwrap.appendChild(bar);
});

// Seeded pseudo-random for stable collage textures
function srandom(seed) {
  let s = Math.sin(seed * 9999.123) * 10000;
  return s - Math.floor(s);
}

// Draw torn paper / collage sticker
function drawCollagePatch(x, y, w, h, col, rot, seed) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.fillStyle = "#111111";
  ctx.fillRect(-w/2 + 8, -h/2 + 8, w, h); // shadow
  ctx.fillStyle = col;
  ctx.beginPath();
  const step = 20;
  ctx.moveTo(-w/2, -h/2);
  for(let i = -w/2; i <= w/2; i += step) {
    let dy = (srandom(seed + i) - 0.5) * 6;
    ctx.lineTo(i, -h/2 + dy);
  }
  for(let j = -h/2; j <= h/2; j += step) {
    let dx = (srandom(seed + 100 + j) - 0.5) * 6;
    ctx.lineTo(w/2 + dx, j);
  }
  for(let i = w/2; i >= -w/2; i -= step) {
    let dy = (srandom(seed + 200 + i) - 0.5) * 6;
    ctx.lineTo(i, h/2 + dy);
  }
  for(let j = h/2; j >= -h/2; j -= step) {
    let dx = (srandom(seed + 300 + j) - 0.5) * 6;
    ctx.lineTo(-w/2 + dx, j);
  }
  ctx.closePath();
  ctx.fill();
  ctx.lineWidth = 4;
  ctx.strokeStyle = "#111111";
  ctx.stroke();

  // Tape on corner
  ctx.fillStyle = "rgba(255,255,255,0.4)";
  ctx.fillRect(-w/2 - 10, -h/2 + 10, 45, 18);
  ctx.restore();
}

function drawHalftoneDots(x, y, w, h, rad, spacing, col) {
  ctx.save();
  ctx.fillStyle = col;
  for(let r = y; r < y + h; r += spacing) {
    for(let c = x; c < x + w; c += spacing) {
      ctx.beginPath();
      ctx.arc(c, r, rad, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.restore();
}

function drawVectorSymbol(index, t, cx, cy) {
  ctx.save();
  ctx.translate(cx, cy);
  const pulse = 1 + 0.05 * Math.sin(t * 8);
  ctx.scale(pulse, pulse);

  const mode = index % 6;
  if(mode === 0) {
    // Slanted Alarm Clock / Timer
    ctx.lineWidth = 14;
    ctx.strokeStyle = "#FDE047";
    ctx.fillStyle = "#FB7185";
    ctx.beginPath();
    ctx.arc(0, 0, 140, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Clock bells
    ctx.fillStyle = "#38BDF8";
    ctx.beginPath(); ctx.arc(-110, -110, 45, 0, Math.PI*2); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.arc(110, -110, 45, 0, Math.PI*2); ctx.fill(); ctx.stroke();

    // Hands
    ctx.strokeStyle = "#111111";
    ctx.lineWidth = 12;
    ctx.beginPath();
    ctx.moveTo(0,0);
    ctx.lineTo(0, -80);
    ctx.moveTo(0,0);
    ctx.lineTo(55, 30);
    ctx.stroke();

  } else if(mode === 1) {
    // Lightning Spark / Neural Burst
    ctx.fillStyle = "#FDE047";
    ctx.strokeStyle = "#111";
    ctx.lineWidth = 10;
    ctx.beginPath();
    ctx.moveTo(-20, -160);
    ctx.lineTo(50, -30);
    ctx.lineTo(0, -20);
    ctx.lineTo(70, 150);
    ctx.lineTo(-40, 20);
    ctx.lineTo(10, 10);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();

  } else if(mode === 2) {
    // Brain Silhouette / Maze
    ctx.strokeStyle = "#38BDF8";
    ctx.lineWidth = 18;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.arc(-50, -40, 60, Math.PI*0.5, Math.PI*1.8);
    ctx.arc(50, -40, 60, Math.PI*1.2, Math.PI*0.5);
    ctx.stroke();

    ctx.strokeStyle = "#FDE047";
    ctx.lineWidth = 10;
    ctx.beginPath();
    ctx.arc(-40, 30, 40, 0, Math.PI*1.5);
    ctx.arc(40, 30, 40, -Math.PI*0.5, Math.PI);
    ctx.stroke();

    // Glowing energy sparks
    ctx.fillStyle = "#FB7185";
    for(let a=0; a<8; a++) {
      let ang = (a/8) * Math.PI*2 + t*2;
      ctx.fillRect(Math.cos(ang)*150 - 10, Math.sin(ang)*150 - 10, 20, 20);
    }

  } else if(mode === 3) {
    // Megaphone / Siren Warning
    ctx.rotate(Math.sin(t*10)*0.08);
    ctx.fillStyle = "#FB7185";
    ctx.strokeStyle = "#111";
    ctx.lineWidth = 12;
    ctx.beginPath();
    ctx.moveTo(-110, -40);
    ctx.lineTo(90, -120);
    ctx.lineTo(90, 120);
    ctx.lineTo(-110, 40);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    // Sound waves
    ctx.strokeStyle = "#FDE047";
    ctx.lineWidth = 10;
    ctx.beginPath();
    ctx.arc(120, 0, 40, -Math.PI*0.3, Math.PI*0.3);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(145, 0, 70, -Math.PI*0.3, Math.PI*0.3);
    ctx.stroke();

  } else if(mode === 4) {
    // Battery Drain / Meter
    ctx.strokeStyle = "#FFFFFF";
    ctx.lineWidth = 14;
    ctx.strokeRect(-90, -140, 180, 280);
    ctx.fillRect(-35, -170, 70, 30); // battery nib

    // Fill level depleted
    ctx.fillStyle = "#FB7185";
    ctx.fillRect(-75, 40, 150, 85);
    // Warning symbol
    ctx.fillStyle = "#111";
    ctx.font = "900 68px sans-serif";
    ctx.fillText("!", -12, 105);

  } else {
    // Phantom Gears / Clockwork
    ctx.rotate(t * 1.5);
    ctx.fillStyle = "#38BDF8";
    ctx.strokeStyle = "#111";
    ctx.lineWidth = 10;
    const teeth = 8;
    ctx.beginPath();
    for (let i = 0; i < teeth; i++) {
      let a1 = (i / teeth) * Math.PI * 2;
      let a2 = ((i + 0.5) / teeth) * Math.PI * 2;
      ctx.lineTo(Math.cos(a1) * 140, Math.sin(a1) * 140);
      ctx.lineTo(Math.cos(a2) * 110, Math.sin(a2) * 110);
    }
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.fillStyle = "#14171A";
    ctx.arc(0, 0, 45, 0, Math.PI*2);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();
}

window.renderAtTime = function(time) {
  // 1. Locate active segment
  let activeIndex = 0;
  for(let i=0; i<timeline.length; i++) {
    if(time >= timeline[i].start && time <= timeline[i].end) {
      activeIndex = i;
      break;
    }
    if(time > timeline[timeline.length - 1].end) {
      activeIndex = timeline.length - 1;
    }
  }
  const curSeg = timeline[activeIndex];
  const segDur = curSeg.end - curSeg.start;
  const segProgress = Math.max(0, Math.min(1, (time - curSeg.start) / (segDur || 1)));

  // 2. Update Story Progress Bars
  timeline.forEach((seg, i) => {
    const el = document.getElementById('bar_' + i);
    if(i < activeIndex) {
      el.style.width = '100%';
    } else if(i === activeIndex) {
      el.style.width = (segProgress * 100).toFixed(1) + '%';
    } else {
      el.style.width = '0%';
    }
  });

  // 3. Update DOM text & tags
  tagStamp.innerText = curSeg.tag || 'YAK BAYAK';
  headlineCard.innerText = curSeg.headline || 'ANTICIPATORY DRAIN';
  subCard.innerText = 'SCENE 0' + (activeIndex + 1) + ' • KINETIC NEURAL COLLAGE';

  // 4. Background Canvas Rendering (Typography Kinetic Collage)
  ctx.fillStyle = "#181A20";
  ctx.fillRect(0, 0, 1080, 1920);

  // Background halftone dots
  drawHalftoneDots(40, 160, 1000, 1600, 3, 44, "rgba(255,255,255,0.06)");

  // Diagonal collage backdrop bars
  ctx.save();
  ctx.translate(540, 960);
  ctx.rotate(-0.08);

  const colors = ["#FDE047", "#FB7185", "#38BDF8", "#F8FAFC"];
  const c1 = colors[activeIndex % colors.length];
  const c2 = colors[(activeIndex + 2) % colors.length];

  // Large background paper strips
  drawCollagePatch(-20, -180, 860, 260, c1, 0.05, activeIndex * 17);
  drawCollagePatch(40, 140, 820, 220, "#111111", -0.04, activeIndex * 31);
  drawCollagePatch(-60, 320, 780, 160, c2, 0.03, activeIndex * 47);

  // Giant cut-out kinetic typography behind symbol
  ctx.save();
  ctx.rotate(-0.06);
  ctx.font = "900 130px Impact";
  ctx.fillStyle = "rgba(255,255,255,0.09)";
  ctx.textAlign = "center";
  ctx.fillText(curSeg.headline.substring(0, 14), 0, -220);
  ctx.fillText(curSeg.tag || "BRAIN DRAIN", 0, 240);
  ctx.restore();

  // Central vector visual metaphor
  drawVectorSymbol(activeIndex, time, 0, -40);

  // Slapping collage sticker banners around center
  const slapOffset = Math.sin(time * 6) * 12;
  drawCollagePatch(-240, 20 + slapOffset, 380, 90, "#FDE047", -0.15, activeIndex * 5 + 3);
  ctx.font = "900 36px 'Arial Black', sans-serif";
  ctx.fillStyle = "#111111";
  ctx.textAlign = "center";
  ctx.fillText("OVERTHINKING", -240, 32 + slapOffset);

  drawCollagePatch(250, -100 - slapOffset, 360, 85, "#FB7185", 0.12, activeIndex * 7 + 9);
  ctx.font = "900 34px 'Arial Black', sans-serif";
  ctx.fillStyle = "#FFFFFF";
  ctx.fillText("BURNOUT LOOP", 250, -88 - slapOffset);

  ctx.restore();

  // Dynamic Camera / Film Grain Noise Overlay
  ctx.save();
  ctx.fillStyle = "rgba(0,0,0,0.12)";
  for(let n=0; n<180; n++) {
    let rx = (srandom(time * 50 + n) * 1080);
    let ry = (srandom(time * 80 + n * 2) * 1920);
    ctx.fillRect(rx, ry, 3, 3);
  }
  ctx.restore();

  // Border frame (Collage aesthetic tape borders)
  ctx.strokeStyle = "#111111";
  ctx.lineWidth = 16;
  ctx.strokeRect(8, 8, 1064, 1904);

  return true;
};
</script>
</body>
</html>
'''

async def main():
    print(f"BIMO Studio: Loading timeline from {TIMELINE_PATH}...")
    if not os.path.exists(TIMELINE_PATH):
        raise FileNotFoundError(f"Timeline not found: {TIMELINE_PATH}")
    if not os.path.exists(AUDIO_PATH):
        raise FileNotFoundError(f"Audio not found: {AUDIO_PATH}")

    with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
        timeline_data = json.load(f)

    out_dir = os.path.dirname(OUTPUT_MP4)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    html_content = HTML_TEMPLATE.replace("__TIMELINE_DATA__", json.dumps(timeline_data))
    html_content = html_content.replace("__TOTAL_DUR__", str(TOTAL_DUR))

    stage_path = Path("/tmp/stage_collage.html").resolve()
    with open(stage_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print("Launching Chromium via Playwright...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT},
            device_scale_factor=1
        )
        await page.goto(f"file://{stage_path}")
        await page.wait_for_timeout(500)

        total_frames = int(TOTAL_DUR * FPS)
        print(f"Rendering {total_frames} frames at {FPS} FPS ({TOTAL_DUR:.2f}s total)...")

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

        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

        for i in range(total_frames):
            cur_time = i / FPS
            await page.evaluate(f"window.renderAtTime({cur_time:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)
            if i % 150 == 0:
                print(f"Frame {i}/{total_frames} ({(i/total_frames)*100:.1f}%) rendered...")

        proc.stdin.close()
        proc.wait()
        await browser.close()

    print(f"Successfully generated video: {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())