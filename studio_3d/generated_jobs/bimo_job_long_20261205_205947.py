import os
import sys
import json
import asyncio
import subprocess
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_long_20261205_205947.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_long_20261205_205947.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_long_20261205_205947.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1920
HEIGHT = 1080
FPS = 24
TOTAL_DUR = 111.168

SEGMENTS = [
  {
    "index": 0,
    "start": 0.0,
    "end": 5.529,
    "headline": "Why We Sabotage Success",
    "tag": "Hidden Sabotage",
    "scene_direction": "A lone silhouette stands on a glowing glass platform as emerald cracks suddenly spiderweb beneath their feet."
  },
  {
    "index": 1,
    "start": 5.529,
    "end": 10.84,
    "headline": "The Sudden Pullback",
    "tag": "Behavioral Loop",
    "scene_direction": "A glowing mechanical clock spins wildly backward while shattered clock gears float in mid-air with green neon trim."
  },
  {
    "index": 2,
    "start": 10.84,
    "end": 16.952,
    "headline": "The Upper Limit",
    "tag": "Mental Ceiling",
    "scene_direction": "An isometric room with a glowing green laser ceiling that lowers toward a tiny animated figure."
  },
  {
    "index": 3,
    "start": 16.952,
    "end": 23.354,
    "headline": "Your Mental Thermostat",
    "tag": "Brain Setting",
    "scene_direction": "A sleek futuristic thermostat dial glows emerald red before clicking firmly into a locked middle position."
  },
  {
    "index": 4,
    "start": 23.354,
    "end": 29.684,
    "headline": "The Panic Button",
    "tag": "Subconscious Fear",
    "scene_direction": "A pulsing red warning light flashes against dark obsidian walls while metallic geometric barriers drop down instantly."
  },
  {
    "index": 5,
    "start": 29.684,
    "end": 35.649,
    "headline": "Evolutionary Safety",
    "tag": "Ancient Survival",
    "scene_direction": "A primitive cave painting outline of glowing green hands transforms into sleek digital lines in a dark void."
  },
  {
    "index": 6,
    "start": 35.649,
    "end": 41.761,
    "headline": "Banished From Tribe",
    "tag": "Deep Roots",
    "scene_direction": "A single glowing figure steps away from a cluster of abstract glowing dots into deep shadows."
  },
  {
    "index": 7,
    "start": 41.761,
    "end": 48.818,
    "headline": "Fear Of Greatness",
    "tag": "Modern Anxiety",
    "scene_direction": "A human silhouette looks up at a massive, towering staircase ascending endlessly into a misty emerald fog."
  },
  {
    "index": 8,
    "start": 48.818,
    "end": 55.948,
    "headline": "Success Equals Danger",
    "tag": "Hidden Belief",
    "scene_direction": "Glowing golden trophy icons crack open to reveal sharp neon thorns growing rapidly from the center."
  },
  {
    "index": 9,
    "start": 55.948,
    "end": 62.787,
    "headline": "Mind Manufactures Drama",
    "tag": "Self Defense",
    "scene_direction": "Swirling vortex of dark smoke and sharp glass shards spinning chaotically around a centered pulsing brain graphic."
  },
  {
    "index": 10,
    "start": 62.787,
    "end": 68.68,
    "headline": "Sudden Conflicts",
    "tag": "Physical Toll",
    "scene_direction": "Two abstract geometric avatars flash red and move abruptly away from each other across a cracked floor."
  },
  {
    "index": 11,
    "start": 68.68,
    "end": 75.446,
    "headline": "Back Below The Line",
    "tag": "Safety Zone",
    "scene_direction": "A glowing green barrier sweeps downward across the screen, pushing a rising digital coin graph back down."
  },
  {
    "index": 12,
    "start": 75.446,
    "end": 82.357,
    "headline": "Recognize The Boundary",
    "tag": "First Step",
    "scene_direction": "A dark screen where a bright emerald flashlight beam sweeps across to reveal hidden text on the wall."
  },
  {
    "index": 13,
    "start": 82.357,
    "end": 88.105,
    "headline": "Pause And Breathe",
    "tag": "Mindful Pause",
    "scene_direction": "A glowing minimalist lung graphic expands and contracts rhythmically, surrounded by calm floating particles of light."
  },
  {
    "index": 14,
    "start": 88.105,
    "end": 93.489,
    "headline": "Ask The Real Fear",
    "tag": "Self Inquiry",
    "scene_direction": "A stylized question mark made of glowing green neon pulses slowly against a textured black chalkboard."
  },
  {
    "index": 15,
    "start": 93.489,
    "end": 99.309,
    "headline": "Shine A Light",
    "tag": "Pure Logic",
    "scene_direction": "A powerful beam of emerald light cuts through a thick maze of dark geometric walls and shadows."
  },
  {
    "index": 16,
    "start": 99.309,
    "end": 105.93,
    "headline": "Expand Your Capacity",
    "tag": "Inner Growth",
    "scene_direction": "A small glowing box slowly transforms into a vast, intricate crystal structure radiating bright green energy."
  },
  {
    "index": 17,
    "start": 105.93,
    "end": 111.168,
    "headline": "Claim Your Potential",
    "tag": "Total Mastery",
    "scene_direction": "A sleek metallic bird silhouette breaks through a glass ceiling into an endless field of glowing stars."
  }
]

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body, html {
    margin: 0;
    padding: 0;
    width: 1920px;
    height: 1080px;
    overflow: hidden;
    background-color: #050705;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  }
  canvas {
    display: block;
    width: 1920px;
    height: 1080px;
  }
</style>
</head>
<body>
<canvas id="canvas" width="1920" height="1080"></canvas>
<script>
  const segments = __SEGMENTS_JSON__;
  const canvas = document.getElementById('canvas');
  const ctx = canvas.getContext('2d');

  function renderAtTime(t) {
    ctx.clearRect(0, 0, 1920, 1080);

    // Find current segment
    let seg = segments[0];
    for (let i = 0; i < segments.length; i++) {
      if (t >= segments[i].start && t <= segments[i].end) {
        seg = segments[i];
        break;
      }
      if (t > segments[segments.length - 1].end) {
        seg = segments[segments.length - 1];
      }
    }

    const localT = t - seg.start;
    const dur = seg.end - seg.start;
    const progress = Math.max(0, Math.min(1, localT / dur));

    // Background gradient obsidian
    let bgGrad = ctx.createRadialGradient(960, 540, 100, 960, 540, 1200);
    bgGrad.addColorStop(0, '#0a120a');
    bgGrad.addColorStop(1, '#020302');
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, 1920, 1080);

    // Draw grid lines & particles
    ctx.strokeStyle = 'rgba(0, 255, 100, 0.04)';
    ctx.lineWidth = 1;
    for (let x = 0; x < 1920; x += 80) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, 1080);
      ctx.stroke();
    }
    for (let y = 0; y < 1080; y += 80) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(1920, y);
      ctx.stroke();
    }

    // Render Scene-specific visuals based on seg.index
    ctx.save();
    switch(seg.index) {
      case 0: // Lone silhouette on glass platform, emerald cracks
        drawScene0(ctx, progress, localT);
        break;
      case 1: // Mechanical clock spinning backward, shattered gears
        drawScene1(ctx, progress, localT);
        break;
      case 2: // Isometric room with lowering green laser ceiling
        drawScene2(ctx, progress, localT);
        break;
      case 3: // Futuristic thermostat dial
        drawScene3(ctx, progress, localT);
        break;
      case 4: // Panic button, red warning light, metallic barriers
        drawScene4(ctx, progress, localT);
        break;
      case 5: // Cave painting hands to digital lines
        drawScene5(ctx, progress, localT);
        break;
      case 6: // Banished from tribe (glowing figure stepping into shadows)
        drawScene6(ctx, progress, localT);
        break;
      case 7: // Towering staircase in emerald fog
        drawScene7(ctx, progress, localT);
        break;
      case 8: // Golden trophy cracking open with neon thorns
        drawScene8(ctx, progress, localT);
        break;
      case 9: // Swirling vortex of dark smoke and sharp glass around pulsing brain
        drawScene9(ctx, progress, localT);
        break;
      case 10: // Two abstract geometric avatars flashing red, moving apart
        drawScene10(ctx, progress, localT);
        break;
      case 11: // Green barrier sweeping downward, pushing digital coin graph
        drawScene11(ctx, progress, localT);
        break;
      case 12: // Flashlight beam across dark wall
        drawScene12(ctx, progress, localT);
        break;
      case 13: // Minimalist lung graphic expanding and contracting
        drawScene13(ctx, progress, localT);
        break;
      case 14: // Stylized question mark on chalkboard
        drawScene14(ctx, progress, localT);
        break;
      case 15: // Emerald beam cutting through maze of walls
        drawScene15(ctx, progress, localT);
        break;
      case 16: // Small box transforming into crystal structure
        drawScene16(ctx, progress, localT);
        break;
      case 17: // Metallic bird breaking glass ceiling into stars
        drawScene17(ctx, progress, localT);
        break;
    }
    ctx.restore();

    // HUD / UI Overlay
    drawHUD(ctx, seg, progress, t);
  }

  // --- SCENE DRAWING FUNCTIONS ---

  function drawScene0(ctx, p, t) {
    // Platform
    ctx.fillStyle = '#0f1a14';
    ctx.beginPath();
    ctx.moveTo(700, 750); ctx.lineTo(1220, 750); ctx.lineTo(1420, 900); ctx.lineTo(500, 900);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = '#00ff66';
    ctx.lineWidth = 3;
    ctx.stroke();

    // Cracks spiderwebbing
    if (p > 0.3) {
      ctx.strokeStyle = '#00ff88';
      ctx.lineWidth = 2;
      ctx.beginPath();
      let cp = Math.min(1, (p - 0.3) / 0.7);
      ctx.moveTo(960, 820);
      ctx.lineTo(960 + 150 * cp, 820 + 40 * cp);
      ctx.moveTo(960, 820);
      ctx.lineTo(960 - 200 * cp, 820 + 60 * cp);
      ctx.moveTo(960, 820);
      ctx.lineTo(960 + 50 * cp, 820 - 50 * cp);
      ctx.stroke();
    }

    // Silhouette
    ctx.fillStyle = '#050a07';
    ctx.beginPath();
    ctx.arc(960, 650, 35, 0, Math.PI * 2); // head
    ctx.fill();
    ctx.fillRect(940, 685, 40, 90); // body
  }

  function drawScene1(ctx, p, t) {
    ctx.save();
    ctx.translate(960, 540);
    // Clock body
    ctx.strokeStyle = '#00ff66';
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.arc(0, 0, 220, 0, Math.PI * 2);
    ctx.stroke();

    // Spinning backward hands
    let angle = -t * 5;
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(Math.cos(angle) * 140, Math.sin(angle) * 140);
    ctx.stroke();

    // Floating gears
    for (let i = 0; i < 5; i++) {
      let gx = Math.sin(i + t) * 350;
      let gy = Math.cos(i * 1.5 - t) * 250;
      ctx.strokeStyle = '#00ff88';
      ctx.lineWidth = 3;
      ctx.strokeRect(gx - 30, gy - 30, 60, 60);
    }
    ctx.restore();
  }

  function drawScene2(ctx, p, t) {
    // Isometric room floor
    ctx.strokeStyle = '#00ff66';
    ctx.lineWidth = 2;
    ctx.strokeRect(560, 300, 800, 500);

    // Lowering laser ceiling
    let laserY = 300 + p * 350;
    ctx.strokeStyle = '#ff3366';
    ctx.shadowColor = '#ff3366';
    ctx.shadowBlur = 20;
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.moveTo(560, laserY);
    ctx.lineTo(1360, laserY);
    ctx.stroke();
    ctx.shadowBlur = 0;

    // Tiny figure
    ctx.fillStyle = '#00ff66';
    ctx.fillRect(950, 720, 20, 60);
  }

  function drawScene3(ctx, p, t) {
    ctx.save();
    ctx.translate(960, 540);
    ctx.strokeStyle = '#1a3322';
    ctx.lineWidth = 30;
    ctx.beginPath();
    ctx.arc(0, 0, 200, Math.PI * 0.75, Math.PI * 2.25);
    ctx.stroke();

    let dialAngle = Math.PI * 0.75 + p * Math.PI * 1.5;
    ctx.strokeStyle = '#ff3344';
    ctx.lineWidth = 30;
    ctx.beginPath();
    ctx.arc(0, 0, 200, Math.PI * 0.75, dialAngle);
    ctx.stroke();

    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 48px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('LOCKED: 50%', 0, 50);
    ctx.restore();
  }

  function drawScene4(ctx, p, t) {
    let flash = Math.floor(t * 6) % 2 === 0;
    if (flash) {
      ctx.fillStyle = 'rgba(255, 50, 50, 0.15)';
      ctx.fillRect(0, 0, 1920, 1080);
    }

    // Barriers dropping
    let dropY = Math.min(1080, p * 1200);
    ctx.fillStyle = '#111';
    ctx.fillRect(400, 0, 120, dropY);
    ctx.fillRect(1400, 0, 120, dropY);
    ctx.strokeStyle = '#ff3344';
    ctx.lineWidth = 6;
    ctx.strokeRect(400, 0, 120, dropY);
    ctx.strokeRect(1400, 0, 120, dropY);
  }

  function drawScene5(ctx, p, t) {
    ctx.save();
    ctx.translate(960, 540);
    // Cave hands outline turning into digital lines
    ctx.strokeStyle = p < 0.5 ? '#00ff66' : '#00ffff';
    ctx.lineWidth = 4;
    ctx.beginPath();
    for (let i = 0; i < 20; i++) {
      let x = Math.sin(i + t * 2) * (100 + i * 10);
      let y = Math.cos(i * 0.8) * (100 + i * 5);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.restore();
  }

  function drawScene6(ctx, p, t) {
    // Cluster of dots
    for (let i = 0; i < 30; i++) {
      ctx.fillStyle = '#00ff66';
      ctx.fillRect(600 + (i % 6) * 40, 400 + Math.floor(i / 6) * 40, 10, 10);
    }
    // Figure stepping away into shadows
    let figX = 900 + p * 400;
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.arc(figX, 500, 25, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillRect(figX - 12, 530, 24, 80);
  }

  function drawScene7(ctx, p, t) {
    // Massive staircase ascending into emerald fog
    ctx.strokeStyle = '#00ff66';
    ctx.lineWidth = 5;
    for (let i = 0; i < 15; i++) {
      let sx = 600 + i * 50;
      let sy = 800 - i * 40;
      ctx.strokeRect(sx, sy, 80, 20);
    }
    // Silhouette looking up
    ctx.fillStyle = '#fff';
    ctx.fillRect(520, 740, 25, 70);
  }

  function drawScene8(ctx, p, t) {
    ctx.save();
    ctx.translate(960, 540);
    // Trophy crack
    ctx.strokeStyle = '#ffd700';
    ctx.lineWidth = 6;
    ctx.strokeRect(-80, -100, 160, 200);

    if (p > 0.4) {
      let tp = (p - 0.4) / 0.6;
      ctx.strokeStyle = '#00ff66';
      ctx.lineWidth = 4;
      ctx.beginPath();
      for (let i = 0; i < 6; i++) {
        let angle = i * (Math.PI / 3);
        ctx.moveTo(0, 0);
        ctx.lineTo(Math.cos(angle) * 150 * tp, Math.sin(angle) * 150 * tp);
      }
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawScene9(ctx, p, t) {
    ctx.save();
    ctx.translate(960, 540);
    // Pulsing brain
    ctx.strokeStyle = '#00ff88';
    ctx.lineWidth = 4;
    let scale = 1 + Math.sin(t * 10) * 0.05;
    ctx.scale(scale, scale);
    ctx.beginPath();
    ctx.arc(0, 0, 100, 0, Math.PI * 2);
    ctx.stroke();

    // Glass shards swirling
    for (let i = 0; i < 12; i++) {
      let angle = t * 3 + i * (Math.PI / 6);
      let dist = 200 + Math.sin(i + t) * 50;
      ctx.save();
      ctx.rotate(angle);
      ctx.strokeStyle = '#ffffff';
      ctx.strokeRect(dist, 0, 30, 10);
      ctx.restore();
    }
    ctx.restore();
  }

  function drawScene10(ctx, p, t) {
    let sep = p * 300;
    // Avatar 1
    ctx.fillStyle = '#ff3344';
    ctx.fillRect(800 - sep, 500, 80, 120);
    // Avatar 2
    ctx.fillStyle = '#00ff66';
    ctx.fillRect(1040 + sep, 500, 80, 120);

    // Cracked floor
    ctx.strokeStyle = '#555';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(960, 620);
    ctx.lineTo(960 + Math.sin(t*20)*10, 800);
    ctx.stroke();
  }

  function drawScene11(ctx, p, t) {
    // Coin graph rising then pushed down
    ctx.strokeStyle = '#00ff66';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(400, 800);
    ctx.lineTo(800, 500 - p * 200);
    ctx.lineTo(1200, 700 + p * 200);
    ctx.lineTo(1500, 600);
    ctx.stroke();

    // Green barrier sweeping down
    let barY = p * 1080;
    ctx.fillStyle = 'rgba(0, 255, 100, 0.2)';
    ctx.fillRect(0, 0, 1920, barY);
  }

  function drawScene12(ctx, p, t) {
    // Flashlight beam
    ctx.save();
    let bx = 960 + Math.sin(t * 3) * 300;
    let by = 540 + Math.cos(t * 2) * 200;
    let beamGrad = ctx.createRadialGradient(bx, by, 20, bx, by, 400);
    beamGrad.addColorStop(0, 'rgba(0, 255, 100, 0.8)');
    beamGrad.addColorStop(1, 'rgba(0, 0, 0, 0)');
    ctx.fillStyle = beamGrad;
    ctx.fillRect(0, 0, 1920, 1080);

    ctx.fillStyle = '#00ff66';
    ctx.font = 'bold 64px sans-serif';
    ctx.fillText('RECOGNIZE THE BOUNDARY', 550, 540);
    ctx.restore();
  }

  function drawScene13(ctx, p, t) {
    ctx.save();
    ctx.translate(960, 540);
    let lungScale = 1 + Math.sin(t * 4) * 0.2;
    ctx.scale(lungScale, lungScale);
    ctx.strokeStyle = '#00ff88';
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.arc(-80, 0, 80, 0, Math.PI * 2);
    ctx.arc(80, 0, 80, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  function drawScene14(ctx, p, t) {
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 220px sans-serif';
    ctx.textAlign = 'center';
    ctx.shadowColor = '#00ff66';
    ctx.shadowBlur = 30 * Math.sin(t * 5);
    ctx.fillText('?', 960, 640);
    ctx.shadowBlur = 0;
  }

  function drawScene15(ctx, p, t) {
    // Maze walls
    ctx.strokeStyle = '#222';
    ctx.lineWidth = 20;
    ctx.strokeRect(400, 200, 1120, 680);

    // Emerald beam cutting through
    ctx.strokeStyle = '#00ff66';
    ctx.lineWidth = 10;
    ctx.shadowColor = '#00ff66';
    ctx.shadowBlur = 25;
    ctx.beginPath();
    ctx.moveTo(400, 200 + p * 680);
    ctx.lineTo(1520, 880 - p * 680);
    ctx.stroke();
    ctx.shadowBlur = 0;
  }

  function drawScene16(ctx, p, t) {
    ctx.save();
    ctx.translate(960, 540);
    let boxSize = 60 + p * 200;
    ctx.strokeStyle = '#00ff66';
    ctx.lineWidth = 4;
    ctx.rotate(t);
    ctx.strokeRect(-boxSize/2, -boxSize/2, boxSize, boxSize);
    ctx.strokeRect(-boxSize/3, -boxSize/3, boxSize*1.5, boxSize*1.5);
    ctx.restore();
  }

  function drawScene17(ctx, p, t) {
    // Glass ceiling break & metallic bird
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(600, 300); ctx.lineTo(1320, 300);
    ctx.stroke();

    // Bird flying up
    let birdY = 700 - p * 400;
    ctx.fillStyle = '#00ff88';
    ctx.beginPath();
    ctx.moveTo(960, birdY);
    ctx.lineTo(940, birdY + 40);
    ctx.lineTo(980, birdY + 40);
    ctx.closePath();
    ctx.fill();
  }

  // --- HUD OVERLAY ---
  function drawHUD(ctx, seg, progress, t) {
    // Top segment progress bars
    const totalSegs = segments.length;
    const barWidth = (1920 - 100 - (totalSegs * 10)) / totalSegs;
    
    for (let i = 0; i < totalSegs; i++) {
      let bx = 50 + i * (barWidth + 10);
      ctx.fillStyle = i < seg.index ? '#00ff66' : (i === seg.index ? 'rgba(0,255,100,0.8)' : 'rgba(255,255,255,0.15)');
      ctx.fillRect(bx, 40, barWidth, 6);
      if (i === seg.index) {
        ctx.fillStyle = '#00ff66';
        ctx.fillRect(bx, 40, barWidth * progress, 6);
      }
    }

    // Yak Bayak badge & Tag
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 20px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('YAK BAYAK // STUDIO', 50, 90);

    ctx.fillStyle = '#00ff66';
    ctx.font = 'bold 18px sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText('[' + seg.tag.toUpperCase() + ']', 1870, 90);

    // Headline at bottom
    ctx.fillStyle = '#050705';
    ctx.fillRect(0, 900, 1920, 180);

    ctx.strokeStyle = '#00ff66';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(50, 900);
    ctx.lineTo(1870, 900);
    ctx.stroke();

    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 54px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(seg.headline.toUpperCase(), 960, 995);
  }
</script>
</body>
</html>
'''

async def main():
    os.makedirs(os.path.dirname(OUTPUT_MP4), exist_ok=True)
    
    html_content = HTML_TEMPLATE.replace("__SEGMENTS_JSON__", json.dumps(SEGMENTS))
    html_path = "/tmp/yak_bayak_scene.html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    total_frames = int(TOTAL_DUR * FPS)
    print(f"BIMO Studio: Rendering {total_frames} frames at {FPS} FPS...")

    # Start ffmpeg process
    cmd = [
        FFMPEG_BIN, "-y",
        "-f", "image2pipe",
        "-r", str(FPS),
        "-i", "-",
        "-i", AUDIO_PATH,
        "-filter_complex", "anoisesrc=color=brown:amplitude=0.02[noise];[1:a][noise]amix=inputs=2:duration=first[a]",
        "-map", "0:v",
        "-map", "[a]",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "medium",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        OUTPUT_MP4
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        await page.goto(f"file://{html_path}")

        for frame_idx in range(total_frames):
            t =