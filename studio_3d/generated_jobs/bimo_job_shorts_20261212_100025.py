import asyncio
import json
import os
import subprocess
import sys
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261212_100025.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261212_100025.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261212_100025.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 109.728

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
  body {
    width: 1080px; height: 1920px; background: #0c0f17;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", Roboto, sans-serif;
    overflow: hidden; position: relative; color: #f1f5f9;
  }
  #canvas { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; z-index: 1; }
  .ui-overlay { position: absolute; inset: 0; pointer-events: none; z-index: 10; display: flex; flex-direction: column; justify-content: space-between; }
  .status-bar {
    height: 84px; padding: 24px 52px 0 52px; display: flex; justify-content: space-between; align-items: center;
    font-size: 26px; font-weight: 600; letter-spacing: 0.5px; color: #94a3b8;
  }
  .status-right { display: flex; gap: 18px; align-items: center; font-size: 22px; }
  .story-bars {
    display: flex; gap: 6px; padding: 12px 48px; width: 100%; box-sizing: border-box;
  }
  .story-bar-bg {
    flex: 1; height: 5px; background: rgba(255,255,255,0.18); border-radius: 4px; overflow: hidden;
  }
  .story-bar-fill {
    width: 0%; height: 100%; background: #38bdf8; border-radius: 4px; transition: width 0.05s linear;
  }
  .brand-badge {
    position: absolute; top: 120px; left: 48px; display: flex; align-items: center; gap: 12px;
    background: rgba(30, 41, 59, 0.7); backdrop-filter: blur(16px);
    border: 1px solid rgba(255,255,255,0.1); border-radius: 30px; padding: 10px 24px;
    font-size: 22px; font-weight: 700; color: #e2e8f0; letter-spacing: 1px;
  }
  .brand-dot { width: 12px; height: 12px; border-radius: 50%; background: #10b981; box-shadow: 0 0 10px #10b981; }
  .tag-pill {
    position: absolute; top: 120px; right: 48px;
    background: rgba(56, 189, 248, 0.15); border: 1px solid #38bdf8;
    color: #38bdf8; font-size: 20px; font-weight: 800; text-transform: uppercase;
    letter-spacing: 2px; padding: 8px 22px; border-radius: 20px;
  }
  .hud-bottom {
    position: absolute; bottom: 270px; left: 48px; right: 48px;
    background: rgba(15, 23, 42, 0.88); backdrop-filter: blur(24px);
    border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 28px;
    padding: 34px 40px; box-shadow: 0 24px 60px rgba(0,0,0,0.6);
  }
  .caption-sub {
    font-size: 20px; font-weight: 700; color: #94a3b8; text-transform: uppercase;
    letter-spacing: 3px; margin-bottom: 8px; display: flex; align-items: center; gap: 8px;
  }
  .caption-title {
    font-size: 42px; font-weight: 900; line-height: 1.25; color: #ffffff;
    letter-spacing: -0.5px; text-shadow: 0 2px 10px rgba(0,0,0,0.4);
  }
  .scene-desc {
    margin-top: 14px; font-size: 24px; font-weight: 500; color: #cbd5e1; line-height: 1.4;
  }
</style>
</head>
<body>
<canvas id="canvas" width="1080" height="1920"></canvas>
<div class="ui-overlay">
  <div>
    <div class="status-bar">
      <span>9:41</span>
      <div class="status-right">
        <span>5G</span>
        <span>100%</span>
      </div>
    </div>
    <div class="story-bars" id="storyBars"></div>
    <div class="brand-badge"><div class="brand-dot"></div>Yak Bayak • UI/UX</div>
    <div class="tag-pill" id="tagPill">METRIC</div>
  </div>
  <div class="hud-bottom">
    <div class="caption-sub">STAGE ANALYSIS // <span id="segNum">01</span></div>
    <div class="caption-title" id="captionTitle">THE METRIC FALLACY</div>
    <div class="scene-desc" id="sceneDesc">System diagnostic initialized.</div>
  </div>
</div>

<script>
const timeline = __TIMELINE_DATA__;
const canvas = document.getElementById("canvas");
const ctx = canvas.getContext("2d");
const storyBarsContainer = document.getElementById("storyBars");

timeline.forEach((_, i) => {
  const bg = document.createElement("div");
  bg.className = "story-bar-bg";
  const fill = document.createElement("div");
  fill.className = "story-bar-fill";
  fill.id = "bar-" + i;
  bg.appendChild(fill);
  storyBarsContainer.appendChild(bg);
});

function drawGrid(t) {
  ctx.strokeStyle = "rgba(255, 255, 255, 0.035)";
  ctx.lineWidth = 1;
  const gridSize = 60;
  for (let x = 0; x <= 1080; x += gridSize) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, 1920);
    ctx.stroke();
  }
  for (let y = 0; y <= 1920; y += gridSize) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(1080, y);
    ctx.stroke();
  }
}

function drawCursorRipple(x, y, progress) {
  const r = (progress % 1) * 70;
  const alpha = Math.max(0, 1 - (progress % 1));
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.strokeStyle = `rgba(56, 189, 248, ${alpha})`;
  ctx.lineWidth = 3;
  ctx.stroke();

  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(x + 18, y + 26);
  ctx.lineTo(x + 7, y + 26);
  ctx.lineTo(x + 14, y + 42);
  ctx.lineTo(x + 4, y + 45);
  ctx.lineTo(x - 3, y + 30);
  ctx.lineTo(x - 12, y + 38);
  ctx.closePath();
  ctx.fillStyle = "#ffffff";
  ctx.fill();
  ctx.strokeStyle = "#0f172a";
  ctx.lineWidth = 2;
  ctx.stroke();
}

function drawCard(x, y, w, h, radius, fill, border) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, radius);
  ctx.fillStyle = fill;
  ctx.fill();
  if (border) {
    ctx.strokeStyle = border;
    ctx.lineWidth = 2;
    ctx.stroke();
  }
}

function renderScene(seg, localT, dur) {
  const p = Math.min(1, Math.max(0, localT / dur));
  const cy = 820;

  ctx.save();
  if (seg.index === 0) {
    const icons = ["🔥 STREAK", "⏱️ FOCUS", "📝 LOGS", "📊 GOALS", "🎯 HABIT"];
    icons.forEach((ic, idx) => {
      const iy = 500 + idx * 115;
      const pulse = Math.sin(localT * 8 + idx) * 0.5 + 0.5;
      drawCard(120, iy, 840, 92, 20, "rgba(30, 41, 59, 0.75)", "rgba(239, 68, 68, " + (0.4 + pulse * 0.6) + ")");
      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 32px sans-serif";
      ctx.fillText(ic, 160, iy + 58);
      drawCard(830, iy + 24, 90, 44, 22, "#ef4444");
      ctx.fillStyle = "#fff";
      ctx.font = "900 24px sans-serif";
      ctx.fillText("! " + (idx + 1), 852, iy + 55);
    });
  } else if (seg.index === 1) {
    drawCard(120, 560, 840, 520, 24, "rgba(255, 255, 255, 0.05)", "rgba(255, 255, 255, 0.1)");
    ctx.fillStyle = "rgba(148, 163, 184, 0.3)";
    ctx.fillRect(160, 620, 500, 24);
    ctx.fillRect(160, 670, 720, 18);
    ctx.fillRect(160, 710, 660, 18);
    ctx.fillRect(160, 750, 480, 18);
    ctx.fillStyle = "#f87171";
    ctx.font = "bold 26px sans-serif";
    ctx.fillText("[BLANK DOCUMENT CONTENT]", 160, 840);
    const fillW = Math.min(760, 760 * (p * 1.3));
    drawCard(160, 930, 760, 40, 20, "rgba(255,255,255,0.1)");
    drawCard(160, 930, fillW, 40, 20, "#10b981");
    ctx.fillStyle = "#10b981";
    ctx.font = "bold 30px monospace";
    ctx.fillText("TRACKER: " + Math.round((fillW / 760) * 100) + "% COMPLETE", 160, 1020);
  } else if (seg.index === 2) {
    const swOn = p > 0.3;
    drawCard(160, 650, 760, 320, 32, "rgba(30, 41, 59, 0.9)", "rgba(56, 189, 248, 0.4)");
    ctx.fillStyle = "#94a3b8";
    ctx.font = "600 28px sans-serif";
    ctx.fillText("SYNAPSE MICRO-REWARD TRIGGER", 210, 720);
    const swX = swOn ? 740 : 640;
    const bgCol = swOn ? "#10b981" : "#475569";
    drawCard(620, 780, 220, 100, 50, bgCol);
    ctx.beginPath();
    ctx.arc(swX, 830, 40, 0, Math.PI * 2);
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.font = "900 64px monospace";
    ctx.fillStyle = swOn ? "#10b981" : "#64748b";
    ctx.fillText(swOn ? "+500 DOPAMINE" : "+0 REWARD", 210, 850);
    drawCursorRipple(swX, 830, localT * 1.5);
  } else if (seg.index === 3) {
    drawCard(140, 520, 800, 90, 20, "rgba(56, 189, 248, 0.2)", "#38bdf8");
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 30px sans-serif";
    ctx.fillText("Action Item: Write Script", 180, 575);
    const items = [
      "└ ⚙️ Organize Trello Boards",
      "  └ 🎨 Color-code Priority Tags",
      "    └ 📐 Tune Notion Layouts",
      "      └ ⏳ Audit Timer Presets",
      "        └ ☕ Optimal Prep Session"
    ];
    const visibleCount = Math.min(items.length, Math.floor(p * 6));
    for (let k = 0; k < visibleCount; k++) {
      const iy = 630 + k * 86;
      drawCard(180, iy, 720, 70, 14, "rgba(30, 41, 59, 0.8)", "rgba(255,255,255,0.08)");
      ctx.fillStyle = "#facc15";
      ctx.font = "bold 26px monospace";
      ctx.fillText(items[k], 210, iy + 45);
    }
  } else {
    // Dynamic universal UX panel for all other segments
    drawCard(120, 500, 840, 620, 32, "rgba(15, 23, 42, 0.9)", "rgba(255, 255, 255, 0.12)");
    const metricVal = Math.floor((Math.sin(localT * 3 + seg.index) * 0.5 + 0.5) * 100);
    drawCard(160, 540, 80, 80, 20, "rgba(56, 189, 248, 0.2)");
    ctx.fillStyle = "#38bdf8";
    ctx.font = "900 36px monospace";
    ctx.fillText("#" + (seg.index + 1), 174, 595);

    ctx.fillStyle = "#f8fafc";
    ctx.font = "bold 36px sans-serif";
    ctx.fillText(seg.headline.slice(0, 26), 265, 595);

    // Dynamic Graph
    ctx.beginPath();
    ctx.moveTo(180, 880);
    for (let x = 0; x <= 720; x += 40) {
      const phase = x * 0.02 + localT * 3 + seg.index;
      const y = 840 - Math.sin(phase) * (40 + (seg.index % 4) * 20);
      ctx.lineTo(180 + x, y);
    }
    ctx.strokeStyle = seg.index % 2 === 0 ? "#38bdf8" : "#f43f5e";
    ctx.lineWidth = 6;
    ctx.stroke();

    // Metric display card
    drawCard(160, 940, 760, 130, 24, "rgba(30, 41, 59, 0.8)", "rgba(255, 255, 255, 0.08)");
    ctx.fillStyle = "#94a3b8";
    ctx.font = "600 24px sans-serif";
    ctx.fillText("ACTIVE SIGNAL COHERENCE", 200, 985);
    ctx.fillStyle = "#ffffff";
    ctx.font = "900 44px monospace";
    ctx.fillText(metricVal + "% DELTA", 200, 1040);

    const toggleX = 780 + Math.sin(localT * 4) * 15;
    drawCursorRipple(toggleX, 1005, localT * 2);
  }
  ctx.restore();
}

window.renderAtTime = function(t) {
  ctx.clearRect(0, 0, 1080, 1920);
  ctx.fillStyle = "#090d16";
  ctx.fillRect(0, 0, 1080, 1920);
  drawGrid(t);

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

  const curSeg = timeline[activeIndex];
  const dur = curSeg.end - curSeg.start;
  const localT = t - curSeg.start;

  timeline.forEach((seg, i) => {
    const bar = document.getElementById("bar-" + i);
    if (!bar) return;
    if (t >= seg.end) {
      bar.style.width = "100%";
      bar.style.background = "#38bdf8";
    } else if (t < seg.start) {
      bar.style.width = "0%";
    } else {
      const p = Math.max(0, Math.min(100, ((t - seg.start) / (seg.end - seg.start)) * 100));
      bar.style.width = p + "%";
      bar.style.background = "#38bdf8";
    }
  });

  document.getElementById("tagPill").innerText = curSeg.tag || "INSIGHT";
  document.getElementById("segNum").innerText = (curSeg.index + 1 < 10 ? "0" : "") + (curSeg.index + 1);
  document.getElementById("captionTitle").innerText = curSeg.headline || "UI TRACKER";
  document.getElementById("sceneDesc").innerText = curSeg.scene_direction || "";

  renderScene(curSeg, localT, dur);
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

    stage_html_content = HTML_TEMPLATE.replace("__TIMELINE_DATA__", json.dumps(timeline_data))
    stage_path = "/tmp/yak_bayak_uiux_stage.html"
    with open(stage_path, "w", encoding="utf-8") as f:
        f.write(stage_html_content)

    total_frames = int(TOTAL_DUR * FPS)
    print(f"[BIMO UI/UX] Rendering {total_frames} frames ({TOTAL_DUR}s @ {FPS}fps)...")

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
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
            headless=True
        )
        page = await browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT},
            device_scale_factor=1
        )
        await page.goto(f"file://{stage_path}")
        await page.wait_for_load_state("networkidle")

        for i in range(total_frames):
            cur_time = i / FPS
            await page.evaluate(f"window.renderAtTime({cur_time:.4f})")
            frame_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(frame_bytes)

            if i % (FPS * 5) == 0:
                print(f"[BIMO UI/UX] Rendered {i}/{total_frames} frames ({(i/total_frames)*100:.1f}%)")

        await browser.close()

    proc.stdin.close()
    proc.wait()
    print(f"[BIMO UI/UX] Render complete -> {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())