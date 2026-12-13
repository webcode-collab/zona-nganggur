import asyncio
import json
import os
import subprocess
import sys
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261214_055230.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261214_055230.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261214_055230.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 18
TOTAL_DUR = 110.808

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      width: __WIDTH__px;
      height: __HEIGHT__px;
      overflow: hidden;
      background: #F8FAFC;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }
    #stage {
      width: __WIDTH__px;
      height: __HEIGHT__px;
      position: relative;
    }
    canvas {
      display: block;
      width: __WIDTH__px;
      height: __HEIGHT__px;
    }
  </style>
</head>
<body>
  <div id="stage">
    <canvas id="c" width="__WIDTH__" height="__HEIGHT__"></canvas>
  </div>
  <script>
    const timeline = __TIMELINE_JSON__;
    const canvas = document.getElementById('c');
    const ctx = canvas.getContext('2d');
    const W = __WIDTH__;
    const H = __HEIGHT__;

    function easeOutCubic(t) { return 1 - Math.pow(1 - t, 3); }
    function easeInOutQuad(t) { return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }

    function drawRoundedRect(ctx, x, y, w, h, r, fill, stroke, strokeWidth) {
      ctx.beginPath();
      ctx.roundRect(x, y, w, h, r);
      if (fill) { ctx.fillStyle = fill; ctx.fill(); }
      if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = strokeWidth || 2; ctx.stroke(); }
    }

    function renderScene(idx, t, localProgress, seg) {
      ctx.save();

      // Corporate Background Grid
      ctx.strokeStyle = "rgba(226, 232, 240, 0.8)";
      ctx.lineWidth = 1;
      const gridSize = 80;
      for (let x = 0; x < W; x += gridSize) {
        ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
      }
      for (let y = 0; y < H; y += gridSize) {
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
      }

      // Top Corporate Header Card
      drawRoundedRect(ctx, 60, 90, W - 120, 100, 20, "#FFFFFF", "#E2E8F0", 2);
      ctx.fillStyle = "#1E3A8A";
      ctx.font = "bold 26px sans-serif";
      ctx.textAlign = "left";
      ctx.fillText("EXECUTIVE BRIEF // ARCHITECTURE", 90, 150);

      // Status Pill
      drawRoundedRect(ctx, W - 280, 115, 190, 48, 24, "#EFF6FF", "#BFDBFE", 1.5);
      ctx.fillStyle = "#2563EB";
      ctx.font = "bold 18px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(seg.tag || "EFFICIENCY CORE", W - 185, 146);

      // Hero Content Box
      const heroY = 220;
      const heroH = 1200;
      drawRoundedRect(ctx, 60, heroY, W - 120, heroH, 32, "#FFFFFF", "#CBD5E1", 2);

      // Accent top line on hero card
      ctx.fillStyle = "#2563EB";
      ctx.beginPath();
      ctx.roundRect(60, heroY, W - 120, 8, [32, 32, 0, 0]);
      ctx.fill();

      // Dynamic scene rendering based on scene index
      const anim = easeOutCubic(Math.min(1, localProgress * 2.2));
      const phase = idx % 6;

      if (phase === 0) {
        // Densely packed corporate calendar grid
        ctx.fillStyle = "#0F172A";
        ctx.font = "bold 34px sans-serif";
        ctx.textAlign = "left";
        ctx.fillText("SCHEDULE UTILIZATION MATRIX", 100, heroY + 80);

        const days = ["MON", "TUE", "WED", "THU", "FRI"];
        const colW = 160;
        days.forEach((d, i) => {
          ctx.fillStyle = "#64748B";
          ctx.font = "bold 20px sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(d, 160 + i * 180, heroY + 150);
        });

        // 5 columns, 7 rows of meetings
        for (let c = 0; c < 5; c++) {
          for (let r = 0; r < 7; r++) {
            const blockX = 85 + c * 182;
            const blockY = heroY + 180 + r * 135;
            const delay = (c * 7 + r) * 0.02;
            const blockAnim = Math.min(1, Math.max(0, (localProgress - delay) * 3));
            if (blockAnim > 0) {
              const fill = (r === 6 && c === 4) ? "#EF4444" : (r % 2 === 0 ? "#1E3A8A" : "#2563EB");
              drawRoundedRect(ctx, blockX, blockY, 165, 115 * blockAnim, 14, fill, null, 0);
              ctx.fillStyle = "rgba(255,255,255,0.95)";
              ctx.font = "bold 18px sans-serif";
              ctx.textAlign = "left";
              ctx.fillText("SYNC // Q" + (r + 1), blockX + 14, blockY + 38);
              ctx.font = "14px sans-serif";
              ctx.fillStyle = "rgba(255,255,255,0.7)";
              ctx.fillText("100% BLOCKED", blockX + 14, blockY + 68);
            }
          }
        }
      } else if (phase === 1) {
        // Mental Clarity Drop KPI Gauge
        ctx.fillStyle = "#0F172A";
        ctx.font = "bold 34px sans-serif";
        ctx.textAlign = "left";
        ctx.fillText("COGNITIVE DECISION BANDWIDTH", 100, heroY + 80);

        const curVal = Math.round(100 - (100 - 24) * anim);
        const cardColor = curVal < 40 ? "#FEF2F2" : "#EFF6FF";
        const strokeColor = curVal < 40 ? "#F87171" : "#93C5FD";
        drawRoundedRect(ctx, 120, heroY + 180, W - 240, 480, 28, cardColor, strokeColor, 3);

        ctx.fillStyle = curVal < 40 ? "#DC2626" : "#2563EB";
        ctx.font = "bold 140px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(curVal + "%", W / 2, heroY + 450);

        ctx.font = "bold 28px sans-serif";
        ctx.fillStyle = "#475569";
        ctx.fillText("EXECUTIVE CLARITY INDEX", W / 2, heroY + 540);

        // Warning Badge
        drawRoundedRect(ctx, 160, heroY + 720, W - 320, 160, 20, "#DC2626", null, 0);
        ctx.fillStyle = "#FFFFFF";
        ctx.font = "bold 26px sans-serif";
        ctx.fillText("HIGH LATENCY DECISION TRAP", W / 2, heroY + 790);
        ctx.font = "20px sans-serif";
        ctx.fillText("Recovery buffer reduced below critical safety floor", W / 2, heroY + 830);

      } else if (phase === 2) {
        // Sleek Blue Bar Chart + Flashing Alert
        ctx.fillStyle = "#0F172A";
        ctx.font = "bold 34px sans-serif";
        ctx.textAlign = "left";
        ctx.fillText("CAPACITY UTILIZATION VS QUALITY", 100, heroY + 80);

        const bars = [
          { label: "08:00", val: 80, color: "#2563EB" },
          { label: "10:00", val: 92, color: "#2563EB" },
          { label: "12:00", val: 98, color: "#1E3A8A" },
          { label: "14:00", val: 100, color: "#DC2626" },
          { label: "16:00", val: 100, color: "#DC2626" },
        ];

        bars.forEach((b, i) => {
          const barH = 500 * (b.val / 100) * anim;
          const bx = 140 + i * 165;
          const by = heroY + 780 - barH;
          drawRoundedRect(ctx, bx, by, 110, barH, 16, b.color, null, 0);

          ctx.fillStyle = "#0F172A";
          ctx.font = "bold 22px sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(b.val + "%", bx + 55, by - 15);
          ctx.fillStyle = "#64748B";
          ctx.fillText(b.label, bx + 55, heroY + 830);
        });

        // Threshold indicator line
        ctx.strokeStyle = "#DC2626";
        ctx.lineWidth = 3;
        ctx.setLineDash([12, 8]);
        ctx.beginPath();
        ctx.moveTo(100, heroY + 780 - 500 * 0.85);
        ctx.lineTo(W - 100, heroY + 780 - 500 * 0.85);
        ctx.stroke();
        ctx.setLineDash([]);

        ctx.fillStyle = "#DC2626";
        ctx.font = "bold 20px sans-serif";
        ctx.textAlign = "right";
        ctx.fillText("BREAKDOWN THRESHOLD (85%)", W - 120, heroY + 780 - 500 * 0.85 - 12);

      } else if (phase === 3) {
        // Minimalist Network Diagram with Overloaded Nodes
        ctx.fillStyle = "#0F172A";
        ctx.font = "bold 34px sans-serif";
        ctx.textAlign = "left";
        ctx.fillText("ORGANIZATIONAL THROUGHPUT GRID", 100, heroY + 80);

        const nodes = [
          { x: 300, y: heroY + 300, label: "Core Ops", color: "#1E3A8A" },
          { x: 780, y: heroY + 300, label: "Strategy", color: "#2563EB" },
          { x: 540, y: heroY + 540, label: "Executive Bottleneck", color: "#DC2626" },
          { x: 300, y: heroY + 780, label: "Execution", color: "#64748B" },
          { x: 780, y: heroY + 780, label: "Audit", color: "#64748B" },
        ];

        // Draw connections
        ctx.lineWidth = 4;
        ctx.strokeStyle = "#CBD5E1";
        for (let i = 0; i < nodes.length; i++) {
          for (let j = i + 1; j < nodes.length; j++) {
            ctx.beginPath();
            ctx.moveTo(nodes[i].x, nodes[i].y);
            ctx.lineTo(nodes[j].x, nodes[j].y);
            ctx.stroke();
          }
        }

        // Draw Nodes
        nodes.forEach((n, i) => {
          const pulse = (i === 2) ? 8 * Math.sin(localProgress * 15) : 0;
          ctx.beginPath();
          ctx.arc(n.x, n.y, 65 + pulse, 0, Math.PI * 2);
          ctx.fillStyle = n.color;
          ctx.fill();
          ctx.strokeStyle = "#FFFFFF";
          ctx.lineWidth = 6;
          ctx.stroke();

          ctx.fillStyle = "#0F172A";
          ctx.font = "bold 22px sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(n.label, n.x, n.y + 105);
        });

      } else if (phase === 4) {
        // Zero-Buffer Velocity Collapse Line Chart
        ctx.fillStyle = "#0F172A";
        ctx.font = "bold 34px sans-serif";
        ctx.textAlign = "left";
        ctx.fillText("SYSTEMIC LATENCY ACCELERATION", 100, heroY + 80);

        drawRoundedRect(ctx, 100, heroY + 160, W - 200, 720, 24, "#F8FAFC", "#E2E8F0", 2);

        // Chart line
        ctx.beginPath();
        const startX = 160;
        const endX = W - 160;
        ctx.moveTo(startX, heroY + 740);

        for (let p = 0; p <= 100; p += 5) {
          const curX = startX + (endX - startX) * (p / 100);
          const ratio = p / 100;
          const curve = Math.pow(ratio, 4) * anim;
          const curY = heroY + 740 - curve * 520;
          ctx.lineTo(curX, curY);
        }
        ctx.strokeStyle = "#DC2626";
        ctx.lineWidth = 8;
        ctx.stroke();

        // High alert box
        drawRoundedRect(ctx, W / 2 - 200, heroY + 240, 400, 100, 16, "#FEF2F2", "#FCA5A5", 2);
        ctx.fillStyle = "#991B1B";
        ctx.font = "bold 24px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("LATENCY -> INFINITY", W / 2, heroY + 285);
        ctx.font = "18px sans-serif";
        ctx.fillText("At 100% capacity queuing halts output", W / 2, heroY + 315);

      } else {
        // Milestone Cards & Solution Architecture
        ctx.fillStyle = "#0F172A";
        ctx.font = "bold 34px sans-serif";
        ctx.textAlign = "left";
        ctx.fillText("THE STRATEGIC SLACK MANDATE", 100, heroY + 80);

        const steps = [
          { num: "01", title: "20% Buffer Preservation", sub: "Unscheduled time reserved for high-stakes analysis" },
          { num: "02", title: "Asynchronous Filtering", sub: "Eliminating shallow status alignment meetings" },
          { num: "03", title: "Decoupled Escalation", sub: "Isolating emergency triage from long-term strategy" },
        ];

        steps.forEach((s, idx) => {
          const sy = heroY + 180 + idx * 240;
          const cardAnim = Math.min(1, Math.max(0, (localProgress - idx * 0.15) * 2.5));
          const offset = (1 - easeOutCubic(cardAnim)) * 40;

          drawRoundedRect(ctx, 120, sy + offset, W - 240, 190, 20, "#FFFFFF", "#93C5FD", 2);

          // Number Circle
          ctx.beginPath();
          ctx.arc(200, sy + offset + 95, 45, 0, Math.PI * 2);
          ctx.fillStyle = "#2563EB";
          ctx.fill();

          ctx.fillStyle = "#FFFFFF";
          ctx.font = "bold 32px sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(s.num, 200, sy + offset + 107);

          ctx.textAlign = "left";
          ctx.fillStyle = "#0F172A";
          ctx.font = "bold 28px sans-serif";
          ctx.fillText(s.title, 280, sy + offset + 80);

          ctx.fillStyle = "#64748B";
          ctx.font = "20px sans-serif";
          ctx.fillText(s.sub, 280, sy + offset + 125);
        });
      }

      // LOWER SAFE ZONE: Headline & Subtitle Card
      const safeY = H - 380;
      drawRoundedRect(ctx, 60, safeY, W - 120, 240, 28, "#0F172A", null, 0);

      // Card Accent Pill
      drawRoundedRect(ctx, 90, safeY + 30, 160, 36, 18, "#2563EB", null, 0);
      ctx.fillStyle = "#FFFFFF";
      ctx.font = "bold 16px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("KEY DIRECTIVE", 170, safeY + 54);

      // Scene Headline
      ctx.fillStyle = "#FFFFFF";
      ctx.font = "bold 44px sans-serif";
      ctx.textAlign = "left";
      ctx.fillText(seg.headline, 90, safeY + 125);

      // Context Scene Direction Subtitle
      ctx.fillStyle = "#94A3B8";
      ctx.font = "24px sans-serif";
      ctx.fillText(seg.scene_direction.length > 56 ? seg.scene_direction.slice(0, 56) + "..." : seg.scene_direction, 90, safeY + 175);

      // TOP SEGMENTED PROGRESS BARS (18 segments)
      const topBarY = 40;
      const totalSegs = timeline.length;
      const barSpacing = 6;
      const totalWidth = W - 120;
      const segWidth = (totalWidth - (totalSegs - 1) * barSpacing) / totalSegs;

      for (let i = 0; i < totalSegs; i++) {
        const bx = 60 + i * (segWidth + barSpacing);
        let fillAmt = 0;
        if (i < idx) fillAmt = 1;
        else if (i === idx) fillAmt = Math.min(1, Math.max(0, localProgress));

        // Background slot
        drawRoundedRect(ctx, bx, topBarY, segWidth, 8, 4, "#E2E8F0", null, 0);
        // Active fill
        if (fillAmt > 0) {
          drawRoundedRect(ctx, bx, topBarY, segWidth * fillAmt, 8, 4, "#2563EB", null, 0);
        }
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
        if (t >= timeline[timeline.length - 1].end) {
          curIdx = timeline.length - 1;
        }
      }

      const seg = timeline[curIdx];
      const dur = Math.max(0.001, seg.end - seg.start);
      const localProgress = Math.min(1, Math.max(0, (t - seg.start) / dur));

      ctx.clearRect(0, 0, W, H);
      renderScene(curIdx, t, localProgress, seg);
    };
  </script>
</body>
</html>
'''

async def main():
  print("[BIMO] Loading timeline configuration...")
  if not os.path.isfile(TIMELINE_PATH):
    raise FileNotFoundError(f"Timeline not found at {TIMELINE_PATH}")
  
  with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
    timeline_data = json.load(f)

  os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
  stage_html = HTML_TEMPLATE.replace("__WIDTH__", str(WIDTH)).replace("__HEIGHT__", str(HEIGHT)).replace("__TIMELINE_JSON__", json.dumps(timeline_data))
  
  html_path = "/tmp/yak_stage.html"
  with open(html_path, "w", encoding="utf-8") as f:
    f.write(stage_html)

  print(f"[BIMO] Launching FFmpeg encoder pipe to {OUTPUT_MP4}...")
  ffmpeg_cmd = [
    FFMPEG_BIN, "-y",
    "-f", "image2pipe",
    "-vcodec", "mjpeg",
    "-r", str(FPS),
    "-i", "-",
    "-i", AUDIO_PATH,
    "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.02:d={TOTAL_DUR+1:.2f}",
    "-filter_complex", "[2:a]lowpass=f=360,volume=0.35[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
    "-map", "0:v", "-map", "[aout]",
    "-c:v", "libx264",
    "-pix_fmt", "yuv420p",
    "-preset", "ultrafast",
    "-crf", "22",
    "-c:a", "aac",
    "-b:a", "160k",
    "-shortest",
    OUTPUT_MP4
  ]

  proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

  print("[BIMO] Starting Chromium headless via Playwright...")
  total_frames = int(TOTAL_DUR * FPS)
  async with async_playwright() as p:
    browser = await p.chromium.launch(
      headless=True,
      args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    )
    page = await browser.new_page(
      viewport={"width": WIDTH, "height": HEIGHT},
      device_scale_factor=1
    )
    await page.goto(f"file://{html_path}")

    print(f"[BIMO] Rendering {total_frames} frames ({TOTAL_DUR}s at {FPS}fps)...")
    for frame_idx in range(total_frames):
      sim_time = frame_idx / FPS
      await page.evaluate(f"window.renderAtTime({sim_time:.4f})")
      jpeg_bytes = await page.screenshot(type="jpeg", quality=88, animations="disabled")
      proc.stdin.write(jpeg_bytes)

      if frame_idx % (FPS * 10) == 0:
        pct = (frame_idx / total_frames) * 100
        print(f"[BIMO] Progress: {pct:.1f}% ({frame_idx}/{total_frames} frames)")

    await browser.close()

  print("[BIMO] Finalizing FFmpeg stream...")
  proc.stdin.close()
  stderr = proc.stderr.read()
  proc.wait()

  if proc.returncode != 0:
    print(f"[BIMO] FFmpeg error: {stderr.decode('utf-8', errors='ignore')}")
    sys.exit(proc.returncode)

  print(f"[BIMO] Successfully generated Corporate video: {OUTPUT_MP4}")

if __name__ == "__main__":
  asyncio.run(main())