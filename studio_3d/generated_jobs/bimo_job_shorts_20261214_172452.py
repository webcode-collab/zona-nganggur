import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261214_172452.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261214_172452.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261214_172452.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 103.968

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      width: 1080px; height: 1920px;
      overflow: hidden;
      background: #111927;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    }
    #stage { position: relative; width: 1080px; height: 1920px; }
    canvas { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; }
    .ui-layer {
      position: absolute; left: 0; top: 0; width: 1080px; height: 1920px;
      pointer-events: none;
    }
    .top-bars {
      position: absolute; top: 44px; left: 60px; right: 60px;
      display: flex; gap: 8px; z-index: 10;
    }
    .bar-seg {
      flex: 1; height: 8px; border-radius: 4px;
      background: rgba(255, 255, 255, 0.22);
      overflow: hidden;
    }
    .bar-fill {
      height: 100%; width: 0%;
      background: #52DE97;
      border-radius: 4px;
    }
    .brand-pill {
      position: absolute; top: 80px; left: 60px;
      padding: 10px 22px; border-radius: 20px;
      background: #FF6F59; color: #FFFFFF;
      font-size: 19px; font-weight: 800;
      letter-spacing: 2px; text-transform: uppercase;
      display: flex; align-items: center; gap: 10px;
      box-shadow: 0 8px 0 #D44E39;
    }
    .tag-badge {
      position: absolute; top: 80px; right: 60px;
      padding: 10px 22px; border-radius: 20px;
      background: #43BCCD; color: #111927;
      font-size: 19px; font-weight: 900;
      letter-spacing: 1.5px; text-transform: uppercase;
      box-shadow: 0 8px 0 #2A93A2;
    }
    .caption-box {
      position: absolute; bottom: 270px; left: 60px; right: 60px;
      background: #1A2639;
      border-radius: 28px;
      padding: 42px 48px;
      box-shadow: 0 16px 0 #0E1522;
      border-left: 14px solid #52DE97;
    }
    .caption-topic {
      color: #F9C74F; font-size: 22px; font-weight: 800;
      letter-spacing: 3px; text-transform: uppercase; margin-bottom: 12px;
    }
    .caption-text {
      color: #FFFFFF; font-size: 46px; font-weight: 900;
      line-height: 1.25; letter-spacing: -0.5px;
    }
    .scene-stamp {
      position: absolute; bottom: 180px; left: 60px;
      color: rgba(255,255,255,0.45); font-size: 20px; font-weight: 700;
      letter-spacing: 2px; text-transform: uppercase;
    }
  </style>
</head>
<body>
  <div id="stage">
    <canvas id="c" width="1080" height="1920"></canvas>
    <div class="ui-layer">
      <div class="top-bars" id="bars"></div>
      <div class="brand-pill">
        <span style="display:inline-block;width:10px;height:10px;background:#fff;border-radius:50%;"></span>
        YAK BAYAK &bull; FLAT DESIGN
      </div>
      <div class="tag-badge" id="tagBadge">PHANTOM CLOCK</div>
      <div class="caption-box">
        <div class="caption-topic" id="capTopic">BRAIN MISJUDGMENT</div>
        <div class="caption-text" id="capText">Loading scene...</div>
      </div>
      <div class="scene-stamp" id="sceneStamp">SCENE 01 / 18</div>
    </div>
  </div>

  <script>
    const timeline = __TIMELINE_DATA__;
    const canvas = document.getElementById("c");
    const ctx = canvas.getContext("2d");
    const barsContainer = document.getElementById("bars");
    const tagBadge = document.getElementById("tagBadge");
    const capTopic = document.getElementById("capTopic");
    const capText = document.getElementById("capText");
    const sceneStamp = document.getElementById("sceneStamp");

    // Init segmented progress bars
    timeline.forEach((_, idx) => {
      const seg = document.createElement("div");
      seg.className = "bar-seg";
      seg.innerHTML = '<div class="bar-fill" id="bf-' + idx + '"></div>';
      barsContainer.appendChild(seg);
    });

    const C = {
      navy: "#131E2F",
      deepNavy: "#0B121D",
      cardNavy: "#1D2B40",
      sky: "#43BCCD",
      coral: "#FF6F59",
      mint: "#52DE97",
      yellow: "#F9C74F",
      cream: "#F4F7F6",
      lilac: "#8B9EB7"
    };

    function drawMountainLayer(offset, yBase, amp, color, freq) {
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.moveTo(-100, 1920);
      ctx.lineTo(-100, yBase);
      for (let x = -100; x <= 1180; x += 30) {
        let y = yBase - Math.sin((x + offset) * freq) * amp - Math.cos((x + offset * 0.5) * freq * 0.5) * (amp * 0.4);
        ctx.lineTo(x, y);
      }
      ctx.lineTo(1180, 1920);
      ctx.closePath();
      ctx.fill();
    }

    function drawFlatClock(cx, cy, r, progress, melt) {
      // Clock drop shape
      ctx.fillStyle = C.cardNavy;
      ctx.beginPath();
      ctx.arc(cx, cy + 18, r, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = C.cream;
      ctx.beginPath();
      if (!melt) {
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
      } else {
        ctx.moveTo(cx - r, cy);
        ctx.arc(cx, cy, r, Math.PI, 0, false);
        ctx.bezierCurveTo(cx + r, cy + r * 1.3, cx + 50, cy + r * 1.8, cx, cy + r * 1.9);
        ctx.bezierCurveTo(cx - 50, cy + r * 1.8, cx - r, cy + r * 1.3, cx - r, cy);
      }
      ctx.closePath();
      ctx.fill();

      // Flat dial rim
      ctx.fillStyle = C.sky;
      ctx.beginPath();
      ctx.arc(cx, cy, r * 0.82, 0, Math.PI * 2);
      ctx.fill();

      // Tick marks
      ctx.fillStyle = C.cream;
      for (let a = 0; a < 12; a++) {
        let rad = (a * Math.PI) / 6;
        let tx = cx + Math.cos(rad) * (r * 0.7);
        let ty = cy + Math.sin(rad) * (r * 0.7);
        ctx.beginPath();
        ctx.arc(tx, ty, a % 3 === 0 ? 8 : 4, 0, Math.PI * 2);
        ctx.fill();
      }

      // Hands
      const hrAngle = progress * Math.PI * 4;
      const minAngle = progress * Math.PI * 18;
      ctx.lineWidth = 10;
      ctx.strokeStyle = C.navy;
      ctx.lineCap = "round";

      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(hrAngle - Math.PI/2) * (r * 0.45), cy + Math.sin(hrAngle - Math.PI/2) * (r * 0.45));
      ctx.stroke();

      ctx.lineWidth = 6;
      ctx.strokeStyle = C.coral;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(minAngle - Math.PI/2) * (r * 0.65), cy + Math.sin(minAngle - Math.PI/2) * (r * 0.65));
      ctx.stroke();

      ctx.fillStyle = C.yellow;
      ctx.beginPath();
      ctx.arc(cx, cy, 14, 0, Math.PI * 2);
      ctx.fill();
    }

    function drawCalendar(cx, cy, size) {
      const w = size;
      const h = size * 1.05;
      // Shadow card
      ctx.fillStyle = C.cardNavy;
      ctx.fillRect(cx - w/2, cy - h/2 + 16, w, h);

      // Body card
      ctx.fillStyle = C.cream;
      ctx.fillRect(cx - w/2, cy - h/2, w, h);

      // Top header
      ctx.fillStyle = C.coral;
      ctx.fillRect(cx - w/2, cy - h/2, w, h * 0.28);

      // Binder rings
      ctx.fillStyle = C.deepNavy;
      for (let i = -1; i <= 1; i++) {
        ctx.fillRect(cx + i * (w * 0.28) - 10, cy - h/2 - 14, 20, 28);
      }

      // Calendar grid dots/boxes
      const rows = 4, cols = 5;
      const gw = (w * 0.76) / cols;
      const gh = (h * 0.5) / rows;
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          let bx = cx - (w * 0.38) + c * gw + 4;
          let by = cy - (h * 0.12) + r * gh + 4;
          ctx.fillStyle = (r === 2 && c === 3) ? C.mint : ((r + c) % 3 === 0 ? C.sky : "#DDE4EB");
          ctx.fillRect(bx, by, gw - 8, gh - 8);
        }
      }
    }

    function drawRobotFigure(cx, cy, scale, t) {
      ctx.save();
      ctx.translate(cx, cy);
      ctx.scale(scale, scale);

      // Head
      ctx.fillStyle = C.cardNavy;
      ctx.fillRect(-70, -180 + 10, 140, 120);
      ctx.fillStyle = C.navy;
      ctx.fillRect(-70, -180, 140, 120);

      // Eyes (visor)
      ctx.fillStyle = C.mint;
      ctx.fillRect(-50, -140, 100, 30);
      ctx.fillStyle = "#FFFFFF";
      ctx.fillRect(-40, -135, 30, 20);
      ctx.fillRect(10, -135, 30, 20);

      // Antenna
      ctx.fillStyle = C.yellow;
      ctx.fillRect(-8, -220, 16, 40);
      ctx.beginPath();
      ctx.arc(0, -225, 18, 0, Math.PI * 2);
      ctx.fill();

      // Torso
      ctx.fillStyle = C.sky;
      ctx.fillRect(-100, -40, 200, 180);
      ctx.fillStyle = C.navy;
      ctx.fillRect(-70, -10, 140, 120);

      // Glowing core graph
      ctx.fillStyle = C.coral;
      let pulse = Math.sin(t * 8) * 8;
      ctx.fillRect(-45, 15 - pulse/2, 90, 70 + pulse);
      ctx.fillStyle = C.yellow;
      ctx.fillRect(-25, 35 - pulse/2, 50, 30);

      // Arms
      ctx.fillStyle = C.cream;
      ctx.fillRect(-140, -30, 30, 140);
      ctx.fillRect(110, -30, 30, 140);

      ctx.restore();
    }

    function drawFloatingElements(t, count, color) {
      for (let i = 0; i < count; i++) {
        let x = (i * 197 + t * 45) % 1080;
        let y = 300 + ((i * 311 + t * 25) % 800);
        let s = 14 + (i % 4) * 8;
        ctx.fillStyle = color;
        if (i % 3 === 0) {
          ctx.fillRect(x, y, s, s);
        } else if (i % 3 === 1) {
          ctx.beginPath();
          ctx.arc(x, y, s * 0.6, 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.beginPath();
          ctx.moveTo(x, y - s);
          ctx.lineTo(x + s, y + s);
          ctx.lineTo(x - s, y + s);
          ctx.closePath();
          ctx.fill();
        }
      }
    }

    function drawIsometricGrid(t) {
      ctx.save();
      ctx.strokeStyle = "rgba(67, 188, 205, 0.18)";
      ctx.lineWidth = 3;
      let off = (t * 40) % 80;
      for (let x = -400; x < 1500; x += 80) {
        ctx.beginPath();
        ctx.moveTo(x - off, 1920);
        ctx.lineTo(x + 500 - off, 800);
        ctx.stroke();
      }
      for (let y = 800; y < 1920; y += 70) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(1080, y);
        ctx.stroke();
      }
      ctx.restore();
    }

    window.renderAtTime = function(t) {
      let curIdx = 0;
      for (let i = 0; i < timeline.length; i++) {
        if (t >= timeline[i].start && t < timeline[i].end) {
          curIdx = i;
          break;
        }
        if (i === timeline.length - 1 && t >= timeline[i].start) {
          curIdx = i;
        }
      }

      const seg = timeline[curIdx];
      const segStart = seg.start;
      const segEnd = seg.end;
      const segDur = Math.max(0.1, segEnd - segStart);
      const relT = Math.min(segDur, Math.max(0, t - segStart));
      const prog = relT / segDur;

      // Update Top Bars
      for (let i = 0; i < timeline.length; i++) {
        const fill = document.getElementById("bf-" + i);
        if (!fill) continue;
        if (i < curIdx) fill.style.width = "100%";
        else if (i === curIdx) fill.style.width = (prog * 100).toFixed(1) + "%";
        else fill.style.width = "0%";
      }

      // Update Overlay UI
      tagBadge.textContent = seg.tag || "FLAT DESIGN";
      capTopic.textContent = "CHAPTER " + (curIdx + 1) + " &bull; " + (seg.tag || "MIND ARCHITECTURE");
      capText.textContent = seg.headline;
      sceneStamp.textContent = "SCENE " + (curIdx < 9 ? "0" : "") + (curIdx + 1) + " / " + timeline.length;

      // Clear Canvas Background (Flat solid)
      ctx.fillStyle = curIdx % 2 === 0 ? C.navy : "#182436";
      ctx.fillRect(0, 0, 1080, 1920);

      // Subtle Flat Sun / Disc
      ctx.fillStyle = C.yellow;
      ctx.beginPath();
      ctx.arc(880, 360, 110, 0, Math.PI * 2);
      ctx.fill();

      // Parallax Mountains
      drawMountainLayer(relT * 35, 1120, 70, "#192E46", 0.0032);
      drawMountainLayer(relT * 60, 1220, 95, C.sky, 0.0044);
      drawMountainLayer(relT * 95, 1340, 120, C.cardNavy, 0.0055);
      drawMountainLayer(relT * 140, 1460, 130, C.mint, 0.0068);

      drawIsometricGrid(relT);

      // Dynamic Scene Visual Centerpiece (between Y 450 and 1150)
      const cx = 540;
      const cy = 760;

      switch(curIdx % 6) {
        case 0:
          // Parallax Infinite Horizons & Giant Flat Compass / Arrow
          drawFloatingElements(relT, 16, C.yellow);
          ctx.fillStyle = C.coral;
          ctx.beginPath();
          ctx.roundRect ? ctx.roundRect(cx - 260, cy - 140, 520, 280, 32) : ctx.fillRect(cx - 260, cy - 140, 520, 280);
          ctx.fill();
          // Speed vectors
          ctx.fillStyle = C.cream;
          for (let k = 0; k < 5; k++) {
            let vx = cx - 200 + ((relT * 220 + k * 90) % 400);
            ctx.fillRect(vx, cy - 80 + k * 35, 70, 12);
          }
          break;

        case 1:
          // Melting Phantom Clock
          drawFlatClock(cx, cy - 20, 190, prog, true);
          drawFloatingElements(relT, 14, C.mint);
          break;

        case 2:
          // Frictionless Floating Calendar & Tasks
          let floatY = Math.sin(relT * 4) * 25;
          drawCalendar(cx - 40, cy + floatY, 340);
          // Checkmark pill
          ctx.fillStyle = C.yellow;
          ctx.beginPath();
          ctx.arc(cx + 170, cy + floatY + 60, 48, 0, Math.PI*2);
          ctx.fill();
          ctx.strokeStyle = C.navy;
          ctx.lineWidth = 12;
          ctx.beginPath();
          ctx.moveTo(cx + 150, cy + floatY + 60);
          ctx.lineTo(cx + 165, cy + floatY + 75);
          ctx.lineTo(cx + 195, cy + floatY + 45);
          ctx.stroke();
          break;

        case 3:
          // The Flawless Machine (Robot silhouette)
          drawRobotFigure(cx, cy + 30, 1.25, relT);
          drawFloatingElements(relT, 12, C.sky);
          break;

        case 4:
          // Multi-layer flat bar chart illusion
          ctx.fillStyle = C.cardNavy;
          ctx.fillRect(cx - 300, cy - 180, 600, 360);
          const barH = [0.35, 0.65, 0.95, 0.45, 0.8];
          for (let b = 0; b < 5; b++) {
            let bx = cx - 240 + b * 105;
            let targetH = 220 * barH[b] * Math.min(1, prog * 1.6);
            ctx.fillStyle = (b % 2 === 0) ? C.mint : C.coral;
            ctx.fillRect(bx, cy + 130 - targetH, 68, targetH);
          }
          break;

        case 5:
          // Hourglass / Energy Battery Drain
          ctx.fillStyle = C.cream;
          ctx.fillRect(cx - 160, cy - 180, 320, 360);
          ctx.fillStyle = C.coral;
          ctx.fillRect(cx - 140, cy - 160, 280, 320);
          let energyLevel = Math.max(0.1, 1 - prog);
          ctx.fillStyle = C.mint;
          ctx.fillRect(cx - 130, cy + 150 - (290 * energyLevel), 260, 290 * energyLevel);
          // Battery tip
          ctx.fillStyle = C.yellow;
          ctx.fillRect(cx - 60, cy - 220, 120, 40);
          break;
      }
    };
  </script>
</body>
</html>
'''


async def main():
    print("[Yak Bayak Director] Starting Flat Design renderer...")
    if not os.path.exists(TIMELINE_PATH):
        raise FileNotFoundError(f"Timeline not found: {TIMELINE_PATH}")
    if not os.path.exists(AUDIO_PATH):
        raise FileNotFoundError(f"Audio not found: {AUDIO_PATH}")

    with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
        timeline = json.load(f)

    out_dir = Path(OUTPUT_MP4).parent
    out_dir.mkdir(parents=True, exist_ok=True)

    # Prepare injected HTML
    html_content = HTML_TEMPLATE.replace("__TIMELINE_DATA__", json.dumps(timeline))
    stage_path = out_dir / "stage_flat_design.html"
    with open(stage_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    total_frames = int(TOTAL_DUR * FPS)
    print(f"[Yak Bayak] Total duration: {TOTAL_DUR}s | Frames: {total_frames} @ {FPS} fps")

    # Start FFmpeg image2pipe process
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

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        page = await browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT},
            device_scale_factor=1
        )
        await page.goto(f"file://{stage_path.resolve()}", wait_until="networkidle")

        # Frame capture loop
        for i in range(total_frames):
            cur_time = i / FPS
            await page.evaluate(f"window.renderAtTime({cur_time:.4f})")
            buf = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(buf)

            if i % 180 == 0 or i == total_frames - 1:
                pct = (i + 1) / total_frames * 100
                print(f"[Render Progress] Frame {i+1}/{total_frames} ({pct:.1f}%) @ t={cur_time:.2f}s")

        await browser.close()

    proc.stdin.close()
    proc.wait()

    if stage_path.exists():
        stage_path.unlink()

    print(f"[Yak Bayak Success] Video rendered cleanly to: {OUTPUT_MP4}")


if __name__ == "__main__":
    asyncio.run(main())