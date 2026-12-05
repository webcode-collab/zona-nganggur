import os
import sys
import json
import asyncio
import subprocess
from pathlib import Path
from playwright.async_api import async_playwright

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261206_012550.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261206_012550.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261206_012550.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 24
TOTAL_DUR = 106.680

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body, html {
    margin: 0;
    padding: 0;
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: #05020a;
    font-family: monospace, sans-serif;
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
const scenes = __SCENES_JSON__;

const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');

function renderAtTime(t) {
  ctx.save();
  ctx.fillStyle = '#05020a';
  ctx.fillRect(0, 0, 1080, 1920);

  let currentScene = scenes[0];
  for (let s of scenes) {
    if (t >= s.start && t <= s.end) {
      currentScene = s;
      break;
    }
    if (t > s.end) {
      currentScene = s;
    }
  }

  const sTime = t - currentScene.start;
  const dur = currentScene.end - currentScene.start;
  const progress = Math.min(Math.max(sTime / dur, 0), 1);
  const idx = currentScene.index;

  // Global cyberpunk grid & scanlines
  drawCyberBackground(t, idx, progress);

  // Scene specific drawings
  ctx.save();
  switch(idx) {
    case 0: drawScene0(t, sTime, progress); break;
    case 1: drawScene1(t, sTime, progress); break;
    case 2: drawScene2(t, sTime, progress); break;
    case 3: drawScene3(t, sTime, progress); break;
    case 4: drawScene4(t, sTime, progress); break;
    case 5: drawScene5(t, sTime, progress); break;
    case 6: drawScene6(t, sTime, progress); break;
    case 7: drawScene7(t, sTime, progress); break;
    case 8: drawScene8(t, sTime, progress); break;
    case 9: drawScene9(t, sTime, progress); break;
    case 10: drawScene10(t, sTime, progress); break;
    case 11: drawScene11(t, sTime, progress); break;
    case 12: drawScene12(t, sTime, progress); break;
    case 13: drawScene13(t, sTime, progress); break;
    case 14: drawScene14(t, sTime, progress); break;
    case 15: drawScene15(t, sTime, progress); break;
    case 16: drawScene16(t, sTime, progress); break;
    case 17: drawScene17(t, sTime, progress); break;
    default: drawSceneDefault(t, sTime, progress); break;
  }
  ctx.restore();

  // CRT Scanlines & Vignette
  drawCRTOverlay();

  // HUD & Typography
  drawHUD(currentScene, progress, t);

  ctx.restore();
}

function drawCyberBackground(t, idx, p) {
  // Gradient background
  let bgGrad = ctx.createRadialGradient(540, 960, 100, 540, 960, 1200);
  bgGrad.addColorStop(0, '#120524');
  bgGrad.addColorStop(1, '#05020a');
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0, 0, 1080, 1920);

  // Perspective grid
  ctx.strokeStyle = 'rgba(180, 0, 255, 0.15)';
  ctx.lineWidth = 2;
  let offset = (t * 50) % 100;
  for (let y = 960; y < 1920; y += 40) {
    let py = y + offset;
    ctx.beginPath();
    ctx.moveTo(0, py);
    ctx.lineTo(1080, py);
    ctx.stroke();
  }
  for (let x = -540; x <= 1620; x += 120) {
    ctx.beginPath();
    ctx.moveTo(540, 960);
    let bottomX = x + offset * 2;
    ctx.lineTo(bottomX, 1920);
    ctx.stroke();
  }

  // Floating ambient particles
  ctx.fillStyle = '#b0ff00';
  for (let i = 0; i < 30; i++) {
    let px = (Math.sin(i * 99 + t * 0.5) * 540) + 540;
    let py = (Math.cos(i * 33 + t * 0.3) * 960) + 960;
    let size = (i % 3) + 1;
    ctx.globalAlpha = 0.3 + 0.3 * Math.sin(t * 3 + i);
    ctx.fillRect(px, py, size * 2, size * 2);
  }
  ctx.globalAlpha = 1.0;
}

function drawCRTOverlay() {
  ctx.fillStyle = 'rgba(0,0,0,0.15)';
  for (let y = 0; y < 1920; y += 4) {
    ctx.fillRect(0, y, 1080, 2);
  }
  let vig = ctx.createRadialGradient(540, 960, 800, 540, 960, 1200);
  vig.addColorStop(0, 'rgba(0,0,0,0)');
  vig.addColorStop(1, 'rgba(0,0,0,0.7)');
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, 1080, 1920);
}

function drawHUD(scene, p, t) {
  // Top progress segments
  const totalScenes = scenes.length;
  const segW = (1080 - 80 - (totalScenes - 1) * 6) / totalScenes;
  let startX = 40;
  for (let i = 0; i < totalScenes; i++) {
    ctx.fillStyle = i < scene.index ? '#b0ff00' : (i === scene.index ? '#ff0055' : 'rgba(255,255,255,0.2)');
    ctx.fillRect(startX, 60, segW, 8);
    if (i === scene.index) {
      ctx.fillStyle = '#b0ff00';
      ctx.fillRect(startX, 60, segW * p, 8);
    }
    startX += segW + 6;
  }

  // Yak Bayak Brand Badge
  ctx.fillStyle = 'rgba(18, 5, 36, 0.8)';
  ctx.strokeStyle = '#b0ff00';
  ctx.lineWidth = 2;
  ctx.fillRect(40, 90, 220, 50);
  ctx.strokeRect(40, 90, 220, 50);
  ctx.fillStyle = '#b0ff00';
  ctx.font = 'bold 20px monospace';
  ctx.fillText('YAK BAYAK // 2D', 60, 122);

  // Tag
  ctx.fillStyle = '#ff0055';
  ctx.fillRect(820, 90, 220, 50);
  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 20px monospace';
  ctx.fillText('[' + scene.tag + ']', 850, 122);

  // Bottom Headline Box & Kinetic Text
  ctx.fillStyle = 'rgba(10, 5, 20, 0.9)';
  ctx.strokeStyle = '#ff0055';
  ctx.lineWidth = 3;
  ctx.fillRect(60, 1550, 960, 240);
  ctx.strokeRect(60, 1550, 960, 240);

  // Accent corners
  ctx.fillStyle = '#b0ff00';
  ctx.fillRect(60, 1550, 20, 20);
  ctx.fillRect(1000, 1550, 20, 20);
  ctx.fillRect(60, 1770, 20, 20);
  ctx.fillRect(1000, 1770, 20, 20);

  ctx.fillStyle = '#b0ff00';
  ctx.font = 'bold 24px monospace';
  ctx.fillText('ACTIVE DIRECTIVE // SCENE ' + (scene.index + 1), 100, 1605);

  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 52px monospace';
  let words = scene.headline.split(' ');
  let wordIdx = Math.floor(p * words.length);
  let displayWords = words.slice(0, Math.min(wordIdx + 1, words.length)).join(' ');
  ctx.fillText(displayWords, 100, 1690);
}

// Scene specific animation functions
function drawScene0(t, s, p) {
  // Constant Exhaustion: Glowing human silhouette dissolving into red digital dust
  ctx.save();
  ctx.translate(540, 900);
  ctx.scale(1 + p * 0.1, 1 + p * 0.1);
  ctx.fillStyle = '#ff0055';
  ctx.shadowColor = '#ff0055';
  ctx.shadowBlur = 30;
  // Draw silhouette
  ctx.beginPath();
  ctx.arc(0, -150, 60, 0, Math.PI * 2); // Head
  ctx.fill();
  ctx.fillRect(-60, -70, 120, 200); // Body
  ctx.fillRect(-90, -50, 30, 160); // Arm L
  ctx.fillRect(60, -50, 30, 160); // Arm R
  ctx.fillRect(-50, 130, 40, 200); // Leg L
  ctx.fillRect(10, 130, 40, 200); // Leg R

  // Dissolving particles
  for(let i=0; i<100; i++) {
    let px = (Math.sin(i * 123) * 300) + (p * 200);
    let py = (Math.cos(i * 45) * 300) - (p * 300);
    ctx.fillStyle = i % 2 === 0 ? '#ff0055' : '#b0ff00';
    ctx.fillRect(px, py, 6, 6);
  }
  ctx.restore();
}

function drawScene1(t, s, p) {
  // The Illusion: spinning mechanical clock face morphs into neon cage
  ctx.save();
  ctx.translate(540, 900);
  ctx.rotate(s * 2);
  ctx.strokeStyle = '#b0ff00';
  ctx.lineWidth = 10;
  ctx.shadowColor = '#b0ff00';
  ctx.shadowBlur = 25;
  ctx.beginPath();
  ctx.arc(0, 0, 250, 0, Math.PI * 2);
  ctx.stroke();

  // Clock hands
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(0, -180);
  ctx.moveTo(0, 0);
  ctx.lineTo(150, 0);
  ctx.stroke();

  // Morphing cage bars
  if (p > 0.5) {
    ctx.strokeStyle = '#ff0055';
    ctx.shadowColor = '#ff0055';
    for (let i = 0; i < 8; i++) {
      let angle = (i / 8) * Math.PI * 2;
      ctx.beginPath();
      ctx.moveTo(Math.cos(angle)*100, Math.sin(angle)*100);
      ctx.lineTo(Math.cos(angle)*350, Math.sin(angle)*350);
      ctx.stroke();
    }
  }
  ctx.restore();
}

function drawScene2(t, s, p) {
  // Cheap Dopamine: molecules floating upward, hand tapping smartphone
  ctx.save();
  ctx.translate(540, 1000);
  // Smartphone
  ctx.fillStyle = '#111';
  ctx.strokeStyle = '#b0ff00';
  ctx.lineWidth = 6;
  ctx.fillRect(-120, -250, 240, 500);
  ctx.strokeRect(-120, -250, 240, 500);
  // Screen light
  ctx.fillStyle = 'rgba(176, 255, 0, ' + (0.2 + 0.1*Math.sin(t*10)) + ')';
  ctx.fillRect(-100, -220, 200, 440);

  // Finger tapping
  let tapY = 100 + Math.sin(p * 20) * 20;
  ctx.fillStyle = '#ff0055';
  ctx.beginPath();
  ctx.arc(0, tapY, 30, 0, Math.PI * 2);
  ctx.fill();

  // Floating dopamine bubbles
  for(let i=0; i<15; i++) {
    let bx = Math.sin(i * 55) * 300;
    let by = -200 - ((s * 200 + i * 40) % 800);
    ctx.fillStyle = '#b0ff00';
    ctx.shadowColor = '#b0ff00';
    ctx.shadowBlur = 15;
    ctx.beginPath();
    ctx.arc(bx, by, 12, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

function drawScene3(t, s, p) {
  // Fake Mountains: Tiny digital hikers walking up steep staircase of text bubbles
  ctx.save();
  ctx.translate(140, 1300);
  ctx.strokeStyle = '#ff0055';
  ctx.lineWidth = 4;
  ctx.shadowColor = '#ff0055';
  ctx.shadowBlur = 15;

  for (let i = 0; i < 6; i++) {
    let bx = i * 130;
    let by = -i * 120;
    ctx.fillStyle = 'rgba(255, 0, 85, 0.2)';
    ctx.fillRect(bx, by, 120, 60);
    ctx.strokeRect(bx, by, 120, 60);
  }

  // Hiker
  let hikerStep = Math.floor(p * 6);
  let hx = hikerStep * 130 + 50;
  let hy = -hikerStep * 120 - 40;
  ctx.fillStyle = '#b0ff00';
  ctx.beginPath();
  ctx.arc(hx, hy, 15, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawScene4(t, s, p) {
  // Zero Direction: compass spinning wildly, pink needle shattering
  ctx.save();
  ctx.translate(540, 900);
  ctx.strokeStyle = '#b0ff00';
  ctx.lineWidth = 8;
  ctx.shadowColor = '#b0ff00';
  ctx.shadowBlur = 20;
  ctx.beginPath();
  ctx.arc(0, 0, 220, 0, Math.PI * 2);
  ctx.stroke();

  // Spinning needle
  ctx.rotate(t * 15 * (1 - p * 0.5));
  ctx.fillStyle = '#ff0055';
  ctx.beginPath();
  ctx.moveTo(0, -180);
  ctx.lineTo(20, 0);
  ctx.lineTo(0, 180);
  ctx.lineTo(-20, 0);
  ctx.closePath();
  ctx.fill();

  if (p > 0.7) {
    ctx.strokeStyle = '#ff0055';
    for(let i=0; i<20; i++) {
      let angle = i * 18;
      ctx.beginPath();
      ctx.moveTo(0,0);
      ctx.lineTo(Math.cos(angle)*(100+p*200), Math.sin(angle)*(100+p*200));
      ctx.stroke();
    }
  }
  ctx.restore();
}

function drawScene5(t, s, p) {
  // Endless Planning: glowing digital sticky notes rapidly multiplying
  ctx.save();
  ctx.translate(140, 500);
  let count = Math.floor(p * 25) + 5;
  for (let i = 0; i < count; i++) {
    let nx = (i * 130) % 800;
    let ny = Math.floor(i / 6) * 160;
    ctx.fillStyle = i % 2 === 0 ? 'rgba(255, 100, 0, 0.8)' : 'rgba(176, 255, 0, 0.8)';
    ctx.shadowColor = ctx.fillStyle;
    ctx.shadowBlur = 10;
    ctx.fillRect(nx, ny, 110, 110);
    ctx.fillStyle = '#05020a';
    ctx.fillRect(nx + 15, ny + 20, 80, 10);
    ctx.fillRect(nx + 15, ny + 45, 60, 10);
  }
  ctx.restore();
}

function drawScene6(t, s, p) {
  // Masked Fear: sleek silver mask peeling back to reveal code
  ctx.save();
  ctx.translate(540, 900);
  ctx.strokeStyle = '#b0ff00';
  ctx.fillStyle = 'rgba(180, 255, 0, 0.1)';
  ctx.lineWidth = 6;
  ctx.shadowColor = '#b0ff00';
  ctx.shadowBlur = 25;

  ctx.beginPath();
  ctx.ellipse(0, 0, 160, 220, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Peeling effect
  let peelW = p * 200;
  ctx.fillStyle = '#ff0055';
  ctx.fillRect(-peelW, -150, peelW, 300);

  // Code lines underneath
  ctx.fillStyle = '#b0ff00';
  ctx.font = '20px monospace';
  ctx.fillText('01101001 01110011', -120, -50);
  ctx.fillText('ERROR_FEAR_DETECTED', -120, 0);
  ctx.fillText('OVERRIDE_ACTIVE', -120, 50);
  ctx.restore();
}

function drawScene7(t, s, p) {
  // True Growth: solitary figure in meditation surrounded by expanding blue/lime sphere
  ctx.save();
  ctx.translate(540, 950);
  // Expanding sphere
  let r = p * 350;
  let grad = ctx.createRadialGradient(0, 0, 10, 0, 0, r);
  grad.addColorStop(0, 'rgba(0, 200, 255, 0.6)');
  grad.addColorStop(1, 'rgba(176, 255, 0, 0.0)');
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.arc(0, 0, r, 0, Math.PI * 2);
  ctx.fill();

  // Figure
  ctx.fillStyle = '#b0ff00';
  ctx.shadowColor = '#b0ff00';
  ctx.shadowBlur = 20;
  ctx.beginPath();
  ctx.arc(0, -60, 40, 0, Math.PI * 2); // Head
  ctx.fill();
  ctx.fillRect(-70, 0, 140, 120); // Body
  ctx.restore();
}

function drawScene8(t, s, p) {
  // Loud Failure: giant neon megaphone crashing down onto glass pedestal
  ctx.save();
  ctx.translate(540, 900);
  // Pedestal
  ctx.fillStyle = 'rgba(255,255,255,0.2)';
  ctx.fillRect(-150, 200, 300, 40);

  // Megaphone crashing down
  let megaY = -400 + p * 550;
  if (megaY > 180) megaY = 180;
  ctx.translate(0, megaY);
  ctx.fillStyle = '#ff0055';
  ctx.shadowColor = '#ff0055';
  ctx.shadowBlur = 30;
  ctx.beginPath();
  ctx.moveTo(-60, -40);
  ctx.lineTo(100, -100);
  ctx.lineTo(100, 100);
  ctx.lineTo(-60, 40);
  ctx.closePath();
  ctx.fill();

  // Shatter fragments if crashed
  if (p > 0.6) {
    ctx.fillStyle = '#b0ff00';
    for (let i = 0; i < 20; i++) {
      let fx = (i - 10) * 35 * p;
      let fy = 50 + (i % 3) * 40 * p;
      ctx.fillRect(fx, fy, 15, 15);
    }
  }
  ctx.restore();
}

function drawScene9(t, s, p) {
  // Stop Counting: checklist burning away in violet flames
  ctx.save();
  ctx.translate(240, 400);
  ctx.strokeStyle = '#b0ff00';
  ctx.lineWidth = 4;
  for (let i = 0; i < 6; i++) {
    ctx.strokeRect(0, i * 120, 600, 80);
    ctx.fillStyle = '#ff0055';
    ctx.fillRect(30, i * 120 + 25, 30, 30);
  }
  // Flames overlay moving up
  let flameY = 800 - (p * 900);
  ctx.fillStyle = 'rgba(180, 0, 255, 0.7)';
  ctx.shadowColor = '#ff0055';
  ctx.shadowBlur = 40;
  ctx.fillRect(-50, flameY, 700, 400);
  ctx.restore();
}

function drawScene10(t, s, p) {
  // Ask Honestly: mechanical sewing needle threading glowing ray of golden light
  ctx.save();
  ctx.translate(540, 900);
  ctx.rotate(Math.sin(t) * 0.2);
  // Needle
  ctx.fillStyle = '#silver';
  ctx.strokeStyle = '#b0ff00';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(0, -300);
  ctx.lineTo(20, 300);
  ctx.lineTo(-20, 300);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Glowing ray
  ctx.strokeStyle = '#ffcc00';
  ctx.shadowColor = '#ffcc00';
  ctx.shadowBlur = 30;
  ctx.lineWidth = 10;
  ctx.beginPath();
  ctx.moveTo(-400, (p * 800) - 400);
  ctx.lineTo(400, (p * 800) - 400);
  ctx.stroke();
  ctx.restore();
}

function drawScene11(t, s, p) {
  // Sophisticated Shield: futuristic energy shield deflecting red laser beams
  ctx.save();
  ctx.translate(540, 900);
  // Shield hex
  ctx.strokeStyle = '#b0ff00';
  ctx.lineWidth = 8;
  ctx.shadowColor = '#b0ff00';
  ctx.shadowBlur = 25;
  ctx.beginPath();
  for (let i = 0; i < 6; i++) {
    let angle = (i / 6) * Math.PI * 2;
    let hx = Math.cos(angle) * 200;
    let hy = Math.sin(angle) * 200;
    if (i === 0) ctx.moveTo(hx, hy);
    else ctx.lineTo(hx, hy);
  }
  ctx.closePath();
  ctx.stroke();

  // Deflected lasers
  ctx.strokeStyle = '#ff0055';
  ctx.lineWidth = 6;
  let lx = -400 + (p * 500);
  let ly = -300 + (p * 300);
  ctx.beginPath();
  ctx.moveTo(lx, ly);
  ctx.lineTo(0, 0);
  ctx.lineTo(lx + 400, ly - 300);
  ctx.stroke();
  ctx.restore();
}

function drawScene12(t, s, p) {
  // Cut The Noise: glowing laser scissors slicing tangled neon cords
  ctx.save();
  ctx.translate(540, 900);
  // Tangled cords
  ctx.strokeStyle = '#b0ff00';
  ctx.lineWidth = 4;
  ctx.beginPath();
  for (let i = 0; i < 500; i += 10) {
    let cx = i - 250;
    let cy = Math.sin(i * 0.05 + t * 5) * 150;
    if (i === 0) ctx.moveTo(cx, cy);
    else ctx.lineTo(cx, cy);
  }
  ctx.stroke();

  // Scissors cutting down
  let scissorX = -250 + (p * 500);
  ctx.fillStyle = '#ff0055';
  ctx.shadowColor = '#ff0055';
  ctx.shadowBlur = 20;
  ctx.fillRect(scissorX, -200, 30, 400);
  ctx.restore();
}

function drawScene13(t, s, p) {
  // Embrace Stillness: calm ripples spreading outward across dark liquid mirror
  ctx.save();
  ctx.translate(540, 900);
  let maxR = p * 450;
  for (let i = 0; i < 4; i++) {
    let curR = (maxR + i * 80) % 500;
    ctx.strokeStyle = 'rgba(0, 200, 255, ' + (1 - curR / 500) + ')';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.ellipse(0, 0, curR, curR * 0.4, 0, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.restore();
}

function drawScene14(t, s, p) {
  // Treadmill Run: silhouette sprinting frantically on treadmill
  ctx.save();
  ctx.translate(540, 1000);
  // Treadmill base
  ctx.fillStyle = '#222';
  ctx.fillRect(-300, 100, 600, 60);
  ctx.strokeStyle = '#b0ff00';
  ctx.lineWidth = 4;
  ctx.strokeRect(-300, 100, 600, 60);

  // Runner silhouette
  let bounce = Math.sin(t * 20) * 15;
  ctx.fillStyle = '#ff0055';
  ctx.shadowColor = '#ff0055';
  ctx.shadowBlur = 20;
  ctx.beginPath();
  ctx.arc(0, -120 + bounce, 35, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillRect(-35, -80 + bounce, 70, 140);
  ctx.restore();
}

function drawScene15(t, s, p) {
  // Step Off: treadmill stops, massive glowing emerald power button
  ctx.save();
  ctx.translate(540, 900);
  ctx.fillStyle = '#b0ff00';
  ctx.shadowColor = '#b0ff00';
  ctx.shadowBlur = 40;
  ctx.beginPath();
  ctx.arc(0, 0, 180, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = '#05020a';
  ctx.beginPath();
  ctx.arc(0, 0, 130, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = '#b0ff00';
  ctx.fillRect(-20, -100, 40, 100);
  ctx.restore();
}

function drawScene16(t, s, p) {
  // Future Self: holographic figure pointing forward into bright horizon
  ctx.save();
  ctx.translate(540, 950);
  // Horizon line
  ctx.strokeStyle = '#00ffff';
  ctx.lineWidth = 4;
  ctx.shadowColor = '#00ffff';
  ctx.shadowBlur = 20;
  ctx.beginPath();
  ctx.moveTo(-540, 200);
  ctx.lineTo(540, 200);
  ctx.stroke();

  // Hologram figure pointing
  ctx.fillStyle = 'rgba(0, 255, 255, 0.7)';
  ctx.beginPath();
  ctx.arc(0, -100, 50, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillRect(-50, -40, 100, 220);
  // Pointing arm
  ctx.fillRect(50, -20, 150, 30);
  ctx.restore();
}

function drawScene17(t, s, p) {
  // Subscribe Now: channel logo pulsing with vibrant neon electric waves
  ctx.save();
  ctx.translate(540, 900);
  let pulse = 1 + Math.sin(t * 15) * 0.1;
  ctx.scale(pulse, pulse);

  ctx.fillStyle = '#ff0055';