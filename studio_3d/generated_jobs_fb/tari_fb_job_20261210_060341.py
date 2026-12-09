import json
import os
import subprocess
import asyncio
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_timeline_20261210_060341.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_audio_20261210_060341.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output_fb/motion_pulse_reel_20261210_060341.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 24
TOTAL_DUR = 43.560
ACCENT_HEX = "#F59E0B"

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1080px;
    height: 1920px;
    background: #0B0F19;
    overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  }}
  #canvas {{
    position: absolute;
    top: 0;
    left: 0;
    width: 1080px;
    height: 1920px;
  }}
  .hud-top {{
    position: absolute;
    top: 60px;
    left: 60px;
    right: 60px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    z-index: 10;
  }}
  .progress-bar-container {{
    width: 100%;
    height: 6px;
    background: rgba(255, 255, 255, 0.2);
    border-radius: 3px;
    overflow: hidden;
    display: flex;
    gap: 4px;
  }}
  .progress-segment {{
    height: 100%;
    background: rgba(255, 255, 255, 0.4);
    border-radius: 3px;
    position: relative;
    overflow: hidden;
  }}
  .progress-segment.active {{
    background: rgba(255, 255, 255, 0.6);
  }}
  .progress-fill {{
    position: absolute;
    top: 0;
    left: 0;
    height: 100%;
    width: 0%;
    background: ACCENT_PLACEHOLDER;
  }}
  .tag-pill {{
    align-self: flex-start;
    background: rgba(15, 23, 42, 0.8);
    border: 1px solid ACCENT_PLACEHOLDER;
    color: ACCENT_PLACEHOLDER;
    padding: 8px 20px;
    border-radius: 30px;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 2px;
    text-transform: uppercase;
    box-shadow: 0 4px 20px rgba(0,0,0,0.5);
  }}
  .headline-box {{
    position: absolute;
    top: 240px;
    left: 60px;
    right: 60px;
    z-index: 10;
    text-align: center;
  }}
  .headline {{
    font-size: 58px;
    font-weight: 900;
    color: #FFFFFF;
    line-height: 1.2;
    text-transform: uppercase;
    letter-spacing: 1px;
    text-shadow: 0 4px 30px rgba(0, 0, 0, 0.8), 0 2px 10px rgba(0,0,0,0.9);
  }}
  .watermark {{
    position: absolute;
    bottom: 100px;
    left: 0;
    right: 0;
    text-align: center;
    font-size: 24px;
    font-weight: 600;
    color: rgba(255, 255, 255, 0.5);
    letter-spacing: 3px;
    z-index: 10;
    text-transform: uppercase;
  }}
</style>
</head>
<body>
<canvas id="canvas" width="1080" height="1920"></canvas>
<div class="hud-top">
  <div class="progress-bar-container" id="progressBarContainer"></div>
  <div class="tag-pill" id="tagPill">INITIALIZING</div>
</div>
<div class="headline-box">
  <div class="headline" id="headlineText"></div>
</div>
<div class="watermark">@MotionPulse</div>

<script>
const timeline = TIMELINE_DATA_PLACEHOLDER;
const totalDuration = TOTAL_DUR_PLACEHOLDER;
const accentColor = "ACCENT_PLACEHOLDER";

const canvas = document.getElementById("canvas");
const ctx = canvas.getContext("2d");

const tagPill = document.getElementById("tagPill");
const headlineText = document.getElementById("headlineText");
const progressBarContainer = document.getElementById("progressBarContainer");

// Build progress bar segments
timeline.forEach((seg, idx) => {
  const segDiv = document.createElement("div");
  segDiv.className = "progress-segment";
  const fillDiv = document.createElement("div");
  fillDiv.className = "progress-fill";
  fillDiv.id = "prog-fill-" + idx;
  segDiv.appendChild(fillDiv);
  progressBarContainer.appendChild(segDiv);
});

// Preload images
const bgImages = {};
let imagesLoaded = 0;
timeline.forEach((seg, idx) => {
  if (seg.bg_uri && seg.bg_uri.length > 0) {
    const img = new Image();
    img.src = seg.bg_uri;
    img.onload = () => { imagesLoaded++; };
    img.onerror = () => { imagesLoaded++; };
    bgImages[idx] = img;
  } else {
    bgImages[idx] = null;
    imagesLoaded++;
  }
});

// Weather particles cache
const particles = [];
for (let i = 0; i < 60; i++) {
  particles.push({
    x: Math.random() * 1080,
    y: Math.random() * 1920,
    vx: (Math.random() - 0.5) * 2,
    vy: Math.random() * 4 + 2,
    size: Math.random() * 3 + 1,
    alpha: Math.random() * 0.7 + 0.3
  });
}

function renderFrame(currentTime) {
  // Find current segment
  let currentSegIndex = 0;
  for (let i = 0; i < timeline.length; i++) {
    if (currentTime >= timeline[i].start && currentTime <= timeline[i].end) {
      currentSegIndex = i;
      break;
    }
    if (currentTime > timeline[timeline.length - 1].end) {
      currentSegIndex = timeline.length - 1;
    }
  }
  const seg = timeline[currentSegIndex];
  const segDur = seg.end - seg.start;
  const segTime = Math.max(0, Math.min(segDur, currentTime - seg.start));
  const segProgress = segDur > 0 ? segTime / segDur : 0;

  // Update DOM HUD
  tagPill.innerText = seg.tag || "";
  headlineText.innerText = seg.headline || "";

  for (let i = 0; i < timeline.length; i++) {
    const fill = document.getElementById("prog-fill-" + i);
    if (!fill) continue;
    if (i < currentSegIndex) {
      fill.style.width = "100%";
    } else if (i === currentSegIndex) {
      fill.style.width = (segProgress * 100) + "%";
    } else {
      fill.style.width = "0%";
    }
  }

  ctx.clearRect(0, 0, 1080, 1920);

  // --- LAYER 1: Background & Ken Burns ---
  const img = bgImages[currentSegIndex];
  const zoom = 1.0 + segProgress * 0.08;
  const panX = Math.sin(segProgress * Math.PI) * 20;
  const panY = Math.cos(segProgress * Math.PI * 0.5) * 15;

  ctx.save();
  if (img && img.complete && img.naturalWidth > 0) {
    ctx.translate(540 + panX, 960 + panY);
    ctx.scale(zoom, zoom);
    ctx.drawImage(img, -img.naturalWidth/2, -img.naturalHeight/2, img.naturalWidth, img.naturalHeight);
  } else {
    // Procedural Lo-Fi Painterly Sky & Mountains
    const grad = ctx.createLinearGradient(0, 0, 0, 1920);
    grad.addColorStop(0, "#1E1B4B");
    grad.addColorStop(0.4, "#312E81");
    grad.addColorStop(0.7, "#4338CA");
    grad.addColorStop(1, "#1F2937");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 1080, 1920);

    // Distant Mountains
    ctx.fillStyle = "#111827";
    ctx.beginPath();
    ctx.moveTo(0, 1400);
    ctx.lineTo(250, 1000 + panY);
    ctx.lineTo(600, 1250);
    ctx.lineTo(900, 950 + panY);
    ctx.lineTo(1080, 1150);
    ctx.lineTo(1080, 1920);
    ctx.lineTo(0, 1920);
    ctx.fill();
  }
  ctx.restore();

  // Dark Vignette Gradients
  const topVig = ctx.createLinearGradient(0, 0, 0, 400);
  topVig.addColorStop(0, "rgba(11, 15, 25, 0.85)");
  topVig.addColorStop(1, "rgba(11, 15, 25, 0)");
  ctx.fillStyle = topVig;
  ctx.fillRect(0, 0, 1080, 400);

  const botVig = ctx.createLinearGradient(0, 1400, 0, 1920);
  botVig.addColorStop(0, "rgba(11, 15, 25, 0)");
  botVig.addColorStop(1, "rgba(11, 15, 25, 0.95)");
  ctx.fillStyle = botVig;
  ctx.fillRect(0, 1400, 1080, 520);

  // Ground plane line
  ctx.strokeStyle = accentColor;
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(0, 1600);
  ctx.lineTo(1080, 1600);
  ctx.stroke();

  // --- LAYER 2: Character Rig Animation ---
  const action = seg.character_action || "walk_heavy";
  const charX = 540 + Math.sin(segProgress * Math.PI * 2) * 30;
  const charY = 1600; // ground level

  ctx.save();
  ctx.translate(charX, charY);

  // Soft Contact Shadow
  ctx.fillStyle = "rgba(0,0,0,0.5)";
  ctx.beginPath();
  ctx.ellipse(0, 10, 45, 12, 0, 0, Math.PI * 2);
  ctx.fill();

  // Action-specific poses and procedural drawing
  if (action === "walk_heavy") {
    const bob = Math.sin(segTime * 8) * 10;
    ctx.translate(0, bob);
    // Hunched body
    ctx.fillStyle = "#374151"; // pants
    ctx.fillRect(-18, -120, 14, 120);
    ctx.fillRect(4, -120, 14, 120);

    ctx.fillStyle = "#1F2937"; // torso leaning forward
    ctx.save();
    ctx.rotate(0.15);
    ctx.fillRect(-22, -260, 44, 150);

    // Head
    ctx.fillStyle = "#FDE68A";
    ctx.beginPath();
    ctx.arc(0, -310, 30, 0, Math.PI * 2);
    ctx.fill();

    // Hair fluttering
    ctx.fillStyle = accentColor;
    ctx.beginPath();
    ctx.moveTo(-25, -330);
    ctx.lineTo(-45 + Math.sin(segTime*15)*8, -310);
    ctx.lineTo(-20, -300);
    ctx.fill();

    ctx.restore();
  } else if (action === "push_obstacle") {
    // Leaning forward pushing energy barrier
    ctx.fillStyle = "#374151";
    ctx.fillRect(-20, -130, 15, 130);
    ctx.fillRect(5, -110, 15, 110);

    ctx.fillStyle = "#1F2937";
    ctx.save();
    ctx.rotate(0.35);
    ctx.fillRect(-25, -250, 50, 140);

    // Head
    ctx.fillStyle = "#FDE68A";
    ctx.beginPath();
    ctx.arc(10, -290, 30, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    // Glowing Barrier & Ripple
    ctx.strokeStyle = accentColor;
    ctx.lineWidth = 4 + Math.sin(segTime*10)*2;
    ctx.shadowColor = accentColor;
    ctx.shadowBlur = 25;
    ctx.beginPath();
    ctx.moveTo(150, -350);
    ctx.lineTo(150, 50);
    ctx.stroke();

    // Ripple rings
    ctx.beginPath();
    ctx.arc(150, -150, 60 + (segTime*40)%100, 0, Math.PI*2);
    ctx.stroke();
    ctx.shadowBlur = 0;
  } else if (action === "step_back_think") {
    const lean = Math.sin(segTime * 4) * 0.05;
    ctx.fillStyle = "#374151";
    ctx.fillRect(-22, -130, 16, 130);
    ctx.fillRect(6, -130, 16, 130);

    ctx.fillStyle = "#1F2937";
    ctx.save();
    ctx.rotate(-0.1 + lean);
    ctx.fillRect(-22, -260, 44, 140);

    // Head with hand to chin
    ctx.fillStyle = "#FDE68A";
    ctx.beginPath();
    ctx.arc(0, -310, 30, 0, Math.PI * 2);
    ctx.fill();

    // Clarity Aura Lightbulb / Halo
    ctx.fillStyle = accentColor;
    ctx.shadowColor = accentColor;
    ctx.shadowBlur = 30;
    ctx.beginPath();
    ctx.arc(0, -400, 15 + Math.sin(segTime*8)*5, 0, Math.PI*2);
    ctx.fill();
    ctx.shadowBlur = 0;

    ctx.restore();
  } else {
    // Default confident stand
    ctx.fillStyle = "#374151";
    ctx.fillRect(-16, -140, 14, 140);
    ctx.fillRect(2, -140, 14, 140);

    ctx.fillStyle = "#1F2937";
    ctx.fillRect(-22, -280, 44, 150);

    ctx.fillStyle = "#FDE68A";
    ctx.beginPath();
    ctx.arc(0, -330, 30, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  // --- LAYER 3: Weather FX ---
  const weather = seg.weather_fx || "none";
  if (weather !== "none") {
    ctx.save();
    ctx.fillStyle = "rgba(255, 255, 255, 0.7)";
    ctx.strokeStyle = accentColor;
    particles.forEach(p => {
      p.y += p.vy;
      p.x += p.vx + (weather === "wind_streaks" ? 8 : 0);
      if (p.y > 1920) p.y = 0;
      if (p.x > 1080) p.x = 0;
      if (p.x < 0) p.x = 1080;

      if (weather === "dust_motes" || weather === "fireflies") {
        ctx.fillStyle = weather === "fireflies" ? accentColor : "rgba(255,255,255,0.6)";
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI*2);
        ctx.fill();
      } else if (weather === "wind_streaks" || weather === "light_rain") {
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
        ctx.lineTo(p.x - 15, p.y + 25);
        ctx.stroke();
      }
    });
    ctx.restore();
  }
}
</script>
</body>
</html>
'''

async def main():
    if not os.path.exists(TIMELINE_PATH):
        raise FileNotFoundError(f"Timeline path not found: {TIMELINE_PATH}")
    
    with open(TIMELINE_PATH, "r") as f:
        timeline_data = json.load(f)

    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)

    html_content = (
        HTML_TEMPLATE
        .replace("ACCENT_PLACEHOLDER", ACCENT_HEX)
        .replace("TIMELINE_DATA_PLACEHOLDER", json.dumps(timeline_data))
        .replace("TOTAL_DUR_PLACEHOLDER", str(TOTAL_DUR))
    )

    html_path = "/tmp/motion_pulse_render.html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    total_frames = int(TOTAL_DUR * FPS)
    print(f"Starting headless browser render: {total_frames} frames at {FPS} FPS...")

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        await page.goto(f"file://{html_path}")

        # Wait for images to load
        await page.wait_for_function("imagesLoaded >= Object.keys(bgImages).length", timeout=15000)

        # FFmpeg process setup
        ffmpeg_cmd = [
            FFMPEG_BIN, "-y",
            "-f", "image2pipe",
            "-vcodec", "mjpeg",
            "-r", str(FPS),
            "-i", "-",
            "-i", AUDIO_PATH,
            "-f", "lavfi",
            "-i", f"anoisesrc=color=brown:amplitude=0.016:d={TOTAL_DUR+1:.2f}",
            "-filter_complex", "[2:a]lowpass=f=320,volume=0.30[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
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

        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        for frame_idx in range(total_frames):
            current_time = frame_idx / float(FPS)
            await page.evaluate(f"renderFrame({current_time})")
            screenshot_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
            proc.stdin.write(screenshot_bytes)
            if frame_idx % 60 == 0:
                print(f"Rendered frame {frame_idx}/{total_frames} ({current_time:.2f}s)")

        proc.stdin.close()
        proc.wait()
        await browser.close()

    print(f"Successfully rendered Hybrid 2D Reel to: {OUTPUT_MP4}")

if __name__ == "__main__":
    asyncio.run(main())