import os
import sys
import json
import asyncio
import subprocess
from pathlib import Path

TIMELINE_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_timeline_shorts_20261206_051916.json"
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_audio_shorts_20261206_051916.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output/yak_bayak_shorts_20261206_051916.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
WIDTH = 1080
HEIGHT = 1920
FPS = 24
TOTAL_DUR = 101.352

HTML_TEMPLATE = '''<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px;
    height: 1920px;
    background: #000000;
    overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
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
const segments = __SEGMENTS_JSON__;
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');
const W = 1080;
const H = 1920;

// Pre-generate stable random particles for deep parallax & ambiance
const particles = [];
for (let i = 0; i < 120; i++) {
  particles.push({
    x: Math.random() * W,
    y: Math.random() * H,
    radius: Math.random() * 3 + 1,
    speedY: (Math.random() - 0.5) * 1.5,
    speedX: (Math.random() - 0.5) * 1.5,
    alpha: Math.random() * 0.7 + 0.3,
    color: Math.random() > 0.5 ? '#00f0ff' : '#9d00ff'
  });
}

function getSegment(t) {
  for (let i = 0; i < segments.length; i++) {
    if (t >= segments[i].start && t <= segments[i].end) {
      return segments[i];
    }
  }
  return segments[segments.length - 1];
}

window.renderAtTime = function(t) {
  ctx.clearRect(0, 0, W, H);
  
  const seg = getSegment(t);
  const segDur = seg.end - seg.start;
  const segProg = Math.max(0, Math.min(1, (t - seg.start) / segDur));
  const globalFrame = Math.floor(t * 24);

  // Background gradient setup (Cyberpunk Neon Violet & Holographic Teal)
  const bgGrad = ctx.createLinearGradient(0, 0, 0, H);
  bgGrad.addColorStop(0, '#0a0015');
  bgGrad.addColorStop(0.5, '#05020a');
  bgGrad.addColorStop(1, '#000000');
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0, 0, W, H);

  // Floating background particles
  ctx.save();
  for (let p of particles) {
    let px = (p.x + p.speedX * t * 10) % W;
    if (px < 0) px += W;
    let py = (p.y + p.speedY * t * 10) % H;
    if (py < 0) py += H;
    
    ctx.beginPath();
    ctx.arc(px, py, p.radius, 0, Math.PI * 2);
    ctx.fillStyle = p.color;
    ctx.globalAlpha = p.alpha * (0.5 + 0.5 * Math.sin(t + p.x));
    ctx.fill();
  }
  ctx.restore();

  // Draw 18 Unique Scenes based on seg.index
  ctx.save();
  switch (seg.index) {
    case 0: // The Live Show: Glowing human silhouette & static frames
      drawGridFloor(t, '#9d00ff');
      drawSilhouette(W/2, H/2 + 50, 1.2, '#00f0ff', '#9d00ff');
      drawOrbitingStaticFrames(t, W/2, H/2 - 50);
      break;

    case 1: // Shower Rehearsals: Water droplets morphing into tiny glowing faces
      drawShowerScene(t, segProg);
      break;

    case 2: // Phantom Audience: Brain graphic with transparent phantom specters
      drawBrainSpecters(t, segProg);
      break;

    case 3: // Tribal Survival: Cave paintings glowing & turning into digital circuits
      drawTribalToCircuit(t, segProg);
      break;

    case 4: // Modern Strangers: Crowded city sidewalk turning to camera
      drawCitySidewalk(t, segProg);
      break;

    case 5: // Invisible Armor: Geometric shields assembling around avatar
      drawGeometricShields(t, segProg);
      break;

    case 6: // Mental Drain: Battery icon rapidly draining with crackling particles
      drawBatteryDrain(t, segProg);
      break;

    case 7: // The Brutal Truth: Two isolated avatars in giant glass spheres
      drawGlassSpheres(t, segProg);
      break;

    case 8: // Their Own Movie: Multiple projector beams across dark violet room
      drawProjectorBeams(t, segProg);
      break;

    case 9: // Total Freedom: Heavy iron chains snapping apart into neon dust
      drawChainsBreaking(t, segProg);
      break;

    case 10: // No Free Critics: Theater seats melting away into neon horizon
      drawTheaterMelting(t, segProg);
      break;

    case 11: // Turn It Off: Television screen smashing into glittering shards
      drawTvSmashing(t, segProg);
      break;

    case 12: // Power Down: Camera lens closing iris with peaceful star
      drawCameraLens(t, segProg);
      break;

    case 13: // Step Off Stage: Avatar stepping off circular stage onto calm ground
      drawStepOffStage(t, segProg);
      break;

    case 14: // The Illusion: Spotlight bending backward into warm amber rings
      drawSpotlightIllusion(t, segProg);
      break;

    case 15: // Glorious Anonymity: Millions of tiny dots connecting into constellation
      drawConstellation(t, segProg);
      break;

    case 16: // Drop The Mask: Digital mask peeling away from glowing face
      drawMaskPeeling(t, segProg);
      break;

    case 17: // Subscribe Now: Bold gold typography & subscribe button animation
      drawSubscribeScreen(t, segProg);
      break;
  }
  ctx.restore();

  // HUD & UI Overlay (Consistent editorial design across all scenes)
  drawHUD(seg, segProg, t);
};

// --- Helper Drawing Functions ---

function drawGridFloor(t, color) {
  ctx.save();
  ctx.strokeStyle = color;
  ctx.lineWidth = 2;
  ctx.globalAlpha = 0.3;
  let horizonY = H * 0.7;
  let offset = (t * 50) % 100;
  
  // Perspective lines
  for (let x = -W; x < W * 2; x += 120) {
    ctx.beginPath();
    ctx.moveTo(W/2, horizonY);
    ctx.lineTo(x + (W/2 - x)*0.1, H);
    ctx.stroke();
  }
  // Horizontal grid lines
  for (let y = horizonY; y < H; y += (y - horizonY) * 0.15 + 5) {
    let shiftedY = (y + offset) % (H - horizonY) + horizonY;
    ctx.beginPath();
    ctx.moveTo(0, shiftedY);
    ctx.lineTo(W, shiftedY);
    ctx.stroke();
  }
  ctx.restore();
}

function drawSilhouette(x, y, scale, glowColor, baseColor) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  
  // Outer glow
  ctx.shadowColor = glowColor;
  ctx.shadowBlur = 40;

  // Head
  ctx.beginPath();
  ctx.arc(0, -180, 70, 0, Math.PI * 2);
  ctx.fillStyle = baseColor;
  ctx.fill();

  // Torso / Shoulders
  ctx.beginPath();
  ctx.moveTo(-110, 150);
  ctx.quadraticCurveTo(-110, -50, -70, -80);
  ctx.lineTo(70, -80);
  ctx.quadraticCurveTo(110, -50, 110, 150);
  ctx.closePath();
  ctx.fillStyle = baseColor;
  ctx.fill();

  ctx.restore();
}

function drawOrbitingStaticFrames(t, cx, cy) {
  ctx.save();
  let count = 5;
  for (let i = 0; i < count; i++) {
    let angle = t * 1.5 + (i * Math.PI * 2 / count);
    let rx = cx + Math.cos(angle) * 220;
    let ry = cy + Math.sin(angle) * 120;
    
    ctx.save();
    ctx.translate(rx, ry);
    ctx.rotate(angle);
    ctx.strokeStyle = '#00f0ff';
    ctx.lineWidth = 2;
    ctx.fillStyle = 'rgba(0, 240, 255, 0.1)';
    ctx.shadowColor = '#00f0ff';
    ctx.shadowBlur = 15;
    ctx.fillRect(-60, -40, 120, 80);
    ctx.strokeRect(-60, -40, 120, 80);
    
    // Static noise lines inside frame
    ctx.fillStyle = '#ffffff';
    for (let j = 0; j < 4; j++) {
      let ny = -30 + j * 20 + (Math.sin(t * 20 + j) * 5);
      ctx.fillRect(-50, ny, 100, 2);
    }
    ctx.restore();
  }
  ctx.restore();
}

function drawShowerScene(t, p) {
  // Shower head
  ctx.save();
  ctx.strokeStyle = '#00f0ff';
  ctx.lineWidth = 8;
  ctx.beginPath();
  ctx.moveTo(W/2, 200);
  ctx.lineTo(W/2, 350);
  ctx.stroke();

  // Shower head nozzle
  ctx.fillStyle = '#9d00ff';
  ctx.fillRect(W/2 - 60, 350, 120, 30);

  // Water drops morphing into faces
  let dropCount = 30;
  for (let i = 0; i < dropCount; i++) {
    let dt = (t * 3 + i * 0.4) % 4;
    let dy = 380 + dt * 350;
    let dx = W/2 + Math.sin(i * 99 + t * 2) * 200;
    
    ctx.save();
    ctx.translate(dx, dy);
    let scale = Math.min(1, dt / 2);
    ctx.scale(scale, scale);
    
    // Glowing face node
    ctx.beginPath();
    ctx.arc(0, 0, 18, 0, Math.PI * 2);
    ctx.fillStyle = '#00f0ff';
    ctx.shadowColor = '#00f0ff';
    ctx.shadowBlur = 15;
    ctx.fill();

    // Eyes
    ctx.fillStyle = '#05020a';
    ctx.fillRect(-6, -4, 4, 4);
    ctx.fillRect(2, -4, 4, 4);
    ctx.restore();
  }
  
  // Solitary shower head avatar below
  drawSilhouette(W/2, H - 500, 1.0, '#9d00ff', '#1a0033');
  ctx.restore();
}

function drawBrainSpecters(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 100;

  // Glowing Brain
  ctx.strokeStyle = '#9d00ff';
  ctx.lineWidth = 4;
  ctx.shadowColor = '#9d00ff';
  ctx.shadowBlur = 30;
  ctx.beginPath();
  ctx.arc(cx, cy, 180, Math.PI, 0, false);
  ctx.quadraticCurveTo(cx + 200, cy + 150, cx, cy + 200);
  ctx.quadraticCurveTo(cx - 200, cy + 150, cx - 180, cy);
  ctx.stroke();

  // Neural network lines inside brain
  ctx.fillStyle = '#00f0ff';
  for (let i = 0; i < 15; i++) {
    let nx = cx + (Math.sin(i * 12 + t) * 120);
    let ny = cy + (Math.cos(i * 33 + t) * 100);
    ctx.beginPath();
    ctx.arc(nx, ny, 6, 0, Math.PI*2);
    ctx.fill();
  }

  // Transparent phantom specters fading around
  let specCount = 6;
  for (let i = 0; i < specCount; i++) {
    let angle = (i / specCount) * Math.PI * 2 + t * 0.5;
    let dist = 300 + Math.sin(t + i) * 50;
    let sx = cx + Math.cos(angle) * dist;
    let sy = cy + Math.sin(angle) * dist;
    
    ctx.save();
    ctx.translate(sx, sy);
    ctx.globalAlpha = 0.3 + 0.2 * Math.sin(t * 3 + i);
    drawSilhouette(0, 0, 0.6, '#00f0ff', '#00f0ff');
    ctx.restore();
  }
  ctx.restore();
}

function drawTribalToCircuit(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 50;

  // Cave painting style flaming sun / animal motifs turning into circuits
  ctx.strokeStyle = '#ff5500';
  ctx.lineWidth = 6;
  ctx.shadowColor = '#ff5500';
  ctx.shadowBlur = 25;

  let morph = Math.sin(p * Math.PI);

  // Outer circle / circuit ring
  ctx.beginPath();
  ctx.arc(cx, cy, 220, 0, Math.PI * 2);
  ctx.stroke();

  // Inner tribal hand / circuit nodes
  ctx.fillStyle = '#00f0ff';
  for (let i = 0; i < 8; i++) {
    let angle = i * Math.PI / 4 + t;
    let x1 = cx + Math.cos(angle) * 80;
    let y1 = cy + Math.sin(angle) * 80;
    let x2 = cx + Math.cos(angle) * 200;
    let y2 = cy + Math.sin(angle) * 200;
    
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.strokeStyle = p > 0.5 ? '#00f0ff' : '#ff5500';
    ctx.lineWidth = 4;
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(x2, y2, 10, 0, Math.PI*2);
    ctx.fill();
  }
  ctx.restore();
}

function drawCitySidewalk(t, p) {
  ctx.save();
  // City skyline background
  ctx.fillStyle = '#11052c';
  for (let i = 0; i < 10; i++) {
    let bw = 90;
    let bh = 400 + (i * 73) % 500;
    ctx.fillRect(i * 110, H - bh - 300, bw, bh);
  }

  // Pedestrians turning simultaneously toward camera
  let count = 5;
  for (let i = 0; i < count; i++) {
    let px = 150 + i * 200;
    let py = H - 400;
    drawSilhouette(px, py, 0.9, '#9d00ff', '#220044');
    
    // Glowing eyes looking at camera
    if (p > 0.4) {
      ctx.fillStyle = '#00f0ff';
      ctx.shadowColor = '#00f0ff';
      ctx.shadowBlur = 20;
      ctx.fillRect(px - 18, py - 200, 8, 8);
      ctx.fillRect(px + 10, py - 200, 8, 8);
    }
  }
  ctx.restore();
}

function drawGeometricShields(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 50;

  drawSilhouette(cx, cy, 1.2, '#00f0ff', '#110022');

  // Assembling geometric shield rings
  let ringCount = 4;
  for (let i = 0; i < ringCount; i++) {
    let radius = 150 + i * 60 + Math.sin(t * 3 + i) * 10;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(t * (i % 2 === 0 ? 1 : -1) * 0.8);
    ctx.strokeStyle = i % 2 === 0 ? '#00f0ff' : '#9d00ff';
    ctx.lineWidth = 3;
    ctx.shadowColor = ctx.strokeStyle;
    ctx.shadowBlur = 15;
    
    ctx.beginPath();
    ctx.arc(0, 0, radius, 0, Math.PI * 1.5);
    ctx.stroke();
    ctx.restore();
  }
  ctx.restore();
}

function drawBatteryDrain(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 100;

  // Battery Body
  ctx.strokeStyle = '#00f0ff';
  ctx.lineWidth = 8;
  ctx.strokeRect(cx - 150, cy - 250, 300, 500);
  
  // Battery Tip
  ctx.fillStyle = '#00f0ff';
  ctx.fillRect(cx - 50, cy - 290, 100, 40);

  // Draining fill level
  let fillHeight = 460 * (1 - p);
  let fillColor = p > 0.7 ? '#ff0055' : '#00f0ff';
  ctx.fillStyle = fillColor;
  ctx.shadowColor = fillColor;
  ctx.shadowBlur = 30;
  ctx.fillRect(cx - 135, cy + 235 - fillHeight, 270, fillHeight);

  // Crackling particle sparks
  if (p > 0.6) {
    ctx.fillStyle = '#ffffff';
    for (let i = 0; i < 10; i++) {
      ctx.fillRect(cx + (Math.random() - 0.5) * 200, cy + (Math.random() - 0.5) * 400, 6, 6);
    }
  }
  ctx.restore();
}

function drawGlassSpheres(t, p) {
  ctx.save();
  let cy = H/2 - 50;

  // Left Avatar in Sphere
  let leftX = W/2 - 220;
  drawGlassSphereWithAvatar(leftX, cy, t);

  // Right Avatar in Sphere
  let rightX = W/2 + 220;
  drawGlassSphereWithAvatar(rightX, cy, t + 2);
  ctx.restore();
}

function drawGlassSphereWithAvatar(cx, cy, t) {
  ctx.save();
  // Sphere Glass
  ctx.beginPath();
  ctx.arc(cx, cy, 180, 0, Math.PI * 2);
  ctx.strokeStyle = '#00f0ff';
  ctx.lineWidth = 4;
  ctx.fillStyle = 'rgba(0, 240, 255, 0.05)';
  ctx.shadowColor = '#00f0ff';
  ctx.shadowBlur = 20;
  ctx.fill();
  ctx.stroke();

  // Avatar inside
  drawSilhouette(cx, cy + 30, 0.8, '#9d00ff', '#1a0033');
  ctx.restore();
}

function drawProjectorBeams(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 50;

  // Multiple projector beams from top corners
  for (let i = 0; i < 3; i++) {
    let startX = i === 0 ? 0 : (i === 1 ? W : W/2);
    let startY = 0;
    
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(startX, startY);
    ctx.lineTo(cx - 200 + i * 200, cy - 200);
    ctx.lineTo(cx - 300 + i * 250, cy + 300);
    ctx.fillStyle = i % 2 === 0 ? 'rgba(0, 240, 255, 0.08)' : 'rgba(157, 0, 255, 0.08)';
    ctx.fill();
    ctx.restore();
  }

  drawSilhouette(cx, cy + 50, 1.0, '#00f0ff', '#220044');
  ctx.restore();
}

function drawChainsBreaking(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 50;

  drawSilhouette(cx, cy, 1.1, '#9d00ff', '#110022');

  // Heavy chains snapping
  ctx.strokeStyle = '#ff5500';
  ctx.lineWidth = 12;
  ctx.shadowColor = '#ff5500';
  ctx.shadowBlur = 25;

  let breakOffset = p * 300;

  // Left chain
  ctx.beginPath();
  ctx.moveTo(cx - 300 - breakOffset, cy);
  ctx.lineTo(cx - 100, cy);
  ctx.stroke();

  // Right chain
  ctx.beginPath();
  ctx.moveTo(cx + 300 + breakOffset, cy);
  ctx.lineTo(cx + 100, cy);
  ctx.stroke();

  // Neon dust explosion
  if (p > 0.3) {
    ctx.fillStyle = '#00f0ff';
    for (let i = 0; i < 30; i++) {
      let dx = cx + (Math.sin(i * 44) * 200 * p);
      let dy = cy + (Math.cos(i * 33) * 200 * p);
      ctx.fillRect(dx, dy, 8, 8);
    }
  }
  ctx.restore();
}

function drawTheaterMelting(t, p) {
  ctx.save();
  // Theater rows melting down into horizon
  let cx = W/2;
  let cy = H/2;

  ctx.fillStyle = '#110022';
  for (let i = 0; i < 5; i++) {
    let y = cy + i * 120 + (p * 200);
    ctx.fillRect(100, y, W - 200, 60 - (p * 40));
  }

  // Horizon neon stars appearing
  ctx.fillStyle = '#00f0ff';
  for (let i = 0; i < 40; i++) {
    let sx = (i * 77) % W;
    let sy = 200 + (i * 33) % 400;
    ctx.fillRect(sx, sy, 4, 4);
  }
  ctx.restore();
}

function drawTvSmashing(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 50;

  if (p < 0.5) {
    // Large TV Screen
    ctx.strokeStyle = '#00f0ff';
    ctx.lineWidth = 10;
    ctx.fillStyle = '#05020a';
    ctx.shadowColor = '#00f0ff';
    ctx.shadowBlur = 35;
    ctx.fillRect(cx - 300, cy - 350, 600, 700);
    ctx.strokeRect(cx - 300, cy - 350, 600, 700);
  } else {
    // Glass shards exploding
    ctx.fillStyle = '#00f0ff';
    ctx.shadowColor = '#00f0ff';
    ctx.shadowBlur = 25;
    for (let i = 0; i < 40; i++) {
      let angle = (i / 40) * Math.PI * 2;
      let dist = (p - 0.5) * 800;
      let sx = cx + Math.cos(angle) * dist;
      let sy = cy + Math.sin(angle) * dist;
      ctx.fillRect(sx, sy, 15, 15);
    }
  }
  ctx.restore();
}

function drawCameraLens(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 50;

  // Outer camera body ring
  ctx.strokeStyle = '#9d00ff';
  ctx.lineWidth = 16;
  ctx.beginPath();
  ctx.arc(cx, cy, 300, 0, Math.PI * 2);
  ctx.stroke();

  // Closing iris blades
  let bladeCount = 8;
  for (let i = 0; i < bladeCount; i++) {
    let angle = (i / bladeCount) * Math.PI * 2 + (p * Math.PI * 0.5);
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(angle);
    ctx.fillStyle = '#00f0ff';
    ctx.fillRect(50, -30, 200, 60);
    ctx.restore();
  }

  // Peaceful star in center
  ctx.fillStyle = '#ffffff';
  ctx.shadowColor = '#ffffff';
  ctx.shadowBlur = 30;
  ctx.beginPath();
  ctx.arc(cx, cy, 25, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawStepOffStage(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 + 200;

  // Circular glowing stage
  ctx.strokeStyle = '#00f0ff';
  ctx.lineWidth = 8;
  ctx.fillStyle = 'rgba(0, 240, 255, 0.1)';
  ctx.shadowColor = '#00f0ff';
  ctx.shadowBlur = 30;
  ctx.beginPath();
  ctx.ellipse(cx, cy, 350, 120, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Avatar stepping forward off stage
  let avatarY = cy - 150 - (p * 100);
  drawSilhouette(cx + (p * 150), avatarY, 1.0, '#9d00ff', '#1a0033');
  ctx.restore();
}

function drawSpotlightIllusion(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 100;

  // Harsh spotlight bending backward into soft amber rings
  ctx.beginPath();
  ctx.moveTo(cx, 0);
  ctx.lineTo(cx - 200 - p * 300, H);
  ctx.lineTo(cx + 200 + p * 300, H);
  ctx.fillStyle = 'rgba(255, 170, 0, 0.08)';
  ctx.fill();

  // Warm amber rings
  for (let i = 0; i < 5; i++) {
    ctx.strokeStyle = '#ffaa00';
    ctx.lineWidth = 4;
    ctx.shadowColor = '#ffaa00';
    ctx.shadowBlur = 20;
    ctx.beginPath();
    ctx.arc(cx, cy, 80 + i * 70, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.restore();
}

function drawConstellation(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 50;

  let dots = 60;
  ctx.fillStyle = '#00f0ff';
  ctx.strokeStyle = 'rgba(0, 240, 255, 0.3)';
  ctx.lineWidth = 1;

  for (let i = 0; i < dots; i++) {
    let dx = (i * 137) % W;
    let dy = 200 + (i * 91) % 1200;
    
    ctx.beginPath();
    ctx.arc(dx, dy, 4, 0, Math.PI * 2);
    ctx.fill();

    // Connect lines to nearby dots
    if (i % 3 === 0) {
      ctx.beginPath();
      ctx.moveTo(dx, dy);
      ctx.lineTo((i * 137 + 100) % W, 200 + ((i * 91 + 100) % 1200));
      ctx.stroke();
    }
  }
  ctx.restore();
}

function drawMaskPeeling(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 50;

  // Glowing face underneath
  drawSilhouette(cx, cy, 1.2, '#00f0ff', '#1a0033');

  // Digital mask peeling away to the side
  ctx.save();
  ctx.translate(cx + p * 300, cy - p * 100);
  ctx.rotate(p * 0.5);
  ctx.strokeStyle = '#9d00ff';
  ctx.lineWidth = 8;
  ctx.fillStyle = '#220044';
  ctx.shadowColor = '#9d00ff';
  ctx.shadowBlur = 30;
  ctx.beginPath();
  ctx.arc(0, 0, 90, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  ctx.restore();
  ctx.restore();
}

function drawSubscribeScreen(t, p) {
  ctx.save();
  let cx = W/2;
  let cy = H/2 - 100;

  // Bold Gold / Neon Typography "Yak Bayak"
  ctx.font = "900 85px sans-serif";
  ctx.textAlign = "center";
  ctx.fillStyle =