import os
import sys
import json
import math
import wave
import struct
import asyncio
import subprocess
import numpy as np
import edge_tts
from playwright.async_api import async_playwright

OUTPUT_DIR = "studio_3d/output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Contoh 1 Adegan Uji Dongeng + Lagu (sekitar 45-60 detik)
# Nantinya JSON ini dihasilkan otomatis oleh Nana (Gemini) untuk 5-6 babak (30-45 menit)
SCENARIO_UJI = {
    "episode_title": "Petualangan Rimba & Kiko di Lembah Kunang-Kunang",
    "chapter_number": 1,
    "chapter_title": "Babak 1: Melangkah ke Hutan Pagi",
    "setting": "forest_morning",
    "segments": [
        {
            "type": "narration",
            "speaker": "narrator",
            "camera": "wide_establishing",
            "rimba_action": "walk",
            "kiko_action": "hop",
            "text": "Di tepi hutan yang disinari cahaya matahari pagi, hiduplah seorang anak penjelajah bernama Rimba bersama sahabat kecilnya, Kiko si rubah bersyal emas."
        },
        {
            "type": "dialogue",
            "speaker": "rimba",
            "camera": "closeup_rimba",
            "rimba_action": "talk_excited",
            "kiko_action": "listen",
            "text": "Lihat Kiko! Peta tua kakek menunjuk ke arah Lembah Kunang-Kunang. Ayo kita berangkat sebelum kabut turun!"
        },
        {
            "type": "dialogue",
            "speaker": "kiko",
            "camera": "closeup_kiko",
            "rimba_action": "smile_nod",
            "kiko_action": "talk_happy",
            "text": "Aku siap Rimba! Ekor dan langkahku sudah tidak sabar menyanyikan lagu petualangan kita!"
        },
        {
            "type": "song",
            "speaker": "singing",
            "camera": "orbit_musical",
            "rimba_action": "sing_dance",
            "kiko_action": "sing_dance",
            "lyrics": [
                "Ayo melangkah menyusuri hutan hijau,",
                "Burung bernyanyi menyambut mentari pagi,",
                "Bersama sahabat semua rintangan ringan,",
                "Lembah cahaya menanti di ujung jalan!"
            ]
        },
        {
            "type": "narration",
            "speaker": "narrator",
            "camera": "pan_river",
            "rimba_action": "walk",
            "kiko_action": "walk",
            "text": "Dengan hati gembira, Rimba dan Kiko pun melintasi jembatan kayu di atas sungai jernih untuk memulai petualangan besar mereka."
        }
    ]
}

HTML_3D_STAGE = r"""<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body { overflow: hidden; background: #0b1320; font-family: 'Segoe UI', system-ui, sans-serif; }
    canvas { display: block; width: 100vw; height: 100vh; }

    /* Overlay Judul Babak & Subtitel Sinematik */
    #chapter-banner {
      position: absolute; top: 28px; left: 36px;
      background: linear-gradient(135deg, rgba(15, 23, 42, 0.82), rgba(30, 41, 59, 0.72));
      border-left: 5px solid #f59e0b; color: #f8fafc;
      padding: 10px 20px; border-radius: 8px; backdrop-filter: blur(6px);
      font-size: 20px; font-weight: 700; letter-spacing: 0.4px;
      box-shadow: 0 8px 24px rgba(0,0,0,0.35);
      opacity: 0; transition: opacity 0.4s;
    }

    #subtitle-wrap {
      position: absolute; bottom: 42px; left: 50%; transform: translateX(-50%);
      width: 82%; text-align: center; pointer-events: none;
    }
    #speaker-tag {
      display: inline-block; background: #f59e0b; color: #0f172a;
      font-weight: 800; font-size: 15px; padding: 3px 14px; border-radius: 20px;
      margin-bottom: 8px; text-transform: uppercase; letter-spacing: 0.8px;
      box-shadow: 0 4px 12px rgba(0,0,0,0.3);
    }
    #subtitle-text {
      background: rgba(9, 13, 22, 0.84); color: #ffffff;
      border: 1px solid rgba(255, 255, 255, 0.16);
      padding: 14px 26px; border-radius: 14px;
      font-size: 25px; font-weight: 600; line-height: 1.4;
      text-shadow: 0 2px 6px rgba(0,0,0,0.8);
      box-shadow: 0 10px 30px rgba(0,0,0,0.5);
    }
    .song-mode #subtitle-text {
      background: linear-gradient(135deg, rgba(30, 27, 75, 0.9), rgba(88, 28, 135, 0.85));
      border-color: #facc15; color: #fef08a; font-size: 27px;
    }
  </style>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
</head>
<body>
  <div id="chapter-banner"></div>
  <div id="subtitle-wrap">
    <div id="speaker-tag">Narator</div>
    <div id="subtitle-text">Memuat panggung 3D...</div>
  </div>

  <script>
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x87ceeb);
    scene.fog = new THREE.FogExp2(0x9bd6ee, 0.018);

    const camera = new THREE.PerspectiveCamera(40, window.innerWidth / window.innerHeight, 0.1, 200);
    camera.position.set(0, 3.2, 9.5);

    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.12;
    document.body.appendChild(renderer.domElement);

    // 1. PENCAHAYAAN SINEMATIK 3 TITIK (THREE-POINT + HEMISPHERE)
    const hemiLight = new THREE.HemisphereLight(0xdbeafe, 0x3f6212, 0.78);
    scene.add(hemiLight);

    const sunLight = new THREE.DirectionalLight(0xfffbeb, 1.35);
    sunLight.position.set(10, 18, 12);
    sunLight.castShadow = true;
    sunLight.shadow.mapSize.width = 2048;
    sunLight.shadow.mapSize.height = 2048;
    sunLight.shadow.camera.near = 1;
    sunLight.shadow.camera.far = 45;
    const d = 14;
    sunLight.shadow.camera.left = -d;
    sunLight.shadow.camera.right = d;
    sunLight.shadow.camera.top = d;
    sunLight.shadow.camera.bottom = -d;
    sunLight.shadow.bias = -0.0005;
    scene.add(sunLight);

    const rimLight = new THREE.DirectionalLight(0x38bdf8, 0.55);
    rimLight.position.set(-10, 7, -10);
    scene.add(rimLight);

    // 2. TEKSTUR PROSEDURAL ALAM (RUMPUT & KAYU)
    function createGrassTexture() {
      const c = document.createElement('canvas');
      c.width = 512; c.height = 512;
      const ctx = c.getContext('2d');
      ctx.fillStyle = '#3f7d20';
      ctx.fillRect(0, 0, 512, 512);
      for (let i = 0; i < 6500; i++) {
        ctx.fillStyle = (i % 3 === 0) ? '#4d9427' : ((i % 3 === 1) ? '#326619' : '#65a30d');
        ctx.fillRect(Math.random() * 512, Math.random() * 512, 3, 7);
      }
      const tex = new THREE.CanvasTexture(c);
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(14, 14);
      return tex;
    }

    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(90, 90),
      new THREE.MeshStandardMaterial({ map: createGrassTexture(), roughness: 0.88 })
    );
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    scene.add(ground);

    // Jalan setapak tanah hangat
    const pathMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(2.6, 50),
      new THREE.MeshStandardMaterial({ color: 0xb48456, roughness: 0.92 })
    );
    pathMesh.rotation.x = -Math.PI / 2;
    pathMesh.position.set(0, 0.015, 0);
    pathMesh.receiveShadow = true;
    scene.add(pathMesh);

    // Sungai berkilau di sisi kanan
    const riverMat = new THREE.MeshStandardMaterial({
      color: 0x0ea5e9, roughness: 0.15, metalness: 0.35
    });
    const river = new THREE.Mesh(new THREE.PlaneGeometry(4.2, 60), riverMat);
    river.rotation.x = -Math.PI / 2;
    river.position.set(5.6, 0.01, 0);
    scene.add(river);

    // Jembatan kayu melintasi sungai
    const bridgeGroup = new THREE.Group();
    bridgeGroup.position.set(5.6, 0.12, -2.5);
    for (let i = -4; i <= 4; i++) {
      const plank = new THREE.Mesh(
        new THREE.BoxGeometry(0.46, 0.12, 2.2),
        new THREE.MeshStandardMaterial({ color: 0x78350f, roughness: 0.75 })
      );
      plank.position.set(i * 0.52, Math.cos(i * 0.25) * 0.18, 0);
      plank.castShadow = true;
      plank.receiveShadow = true;
      bridgeGroup.add(plank);
    }
    scene.add(bridgeGroup);

    // Pepohonan Hutan Rimbun & Bunga
    const trees = [];
    function spawnTree(x, z, scale) {
      const g = new THREE.Group();
      g.position.set(x, 0, z);
      g.scale.setScalar(scale);

      const trunk = new THREE.Mesh(
        new THREE.CylinderGeometry(0.22, 0.36, 2.6, 12),
        new THREE.MeshStandardMaterial({ color: 0x5c3a21, roughness: 0.9 })
      );
      trunk.position.y = 1.3;
      trunk.castShadow = true;
      g.add(trunk);

      const leafColors = [0x15803d, 0x166534, 0x22c55e];
      [[0, 3.1, 1.45], [-0.65, 2.65, 1.05], [0.65, 2.75, 1.1], [0, 4.1, 0.95]].forEach(([lx, ly, lr], idx) => {
        const crown = new THREE.Mesh(
          new THREE.DodecahedronGeometry(lr, 2),
          new THREE.MeshStandardMaterial({ color: leafColors[idx % leafColors.length], roughness: 0.78 })
        );
        crown.position.set(lx, ly, (idx % 2 === 0 ? 0.15 : -0.15));
        crown.castShadow = true;
        g.add(crown);
      });

      scene.add(g);
      trees.push(g);
    }

    [
      [-5.5, -5.0, 1.25], [-8.2, -1.5, 1.4], [-4.8, 3.2, 1.05], [-7.5, 6.0, 1.3],
      [-2.8, -8.5, 1.35], [2.4, -9.2, 1.25], [9.5, -6.5, 1.45], [10.2, 1.5, 1.2], [9.0, 6.2, 1.35]
    ].forEach(([x, z, s]) => spawnTree(x, z, s));

    // Partikel Cahaya / Kunang-kunang Magis
    const fireflyCount = 90;
    const fireflyGeo = new THREE.BufferGeometry();
    const fireflyPos = new Float32Array(fireflyCount * 3);
    for (let i = 0; i < fireflyCount; i++) {
      fireflyPos[i * 3] = (Math.random() - 0.5) * 22;
      fireflyPos[i * 3 + 1] = 0.5 + Math.random() * 4.5;
      fireflyPos[i * 3 + 2] = (Math.random() - 0.5) * 20;
    }
    fireflyGeo.setAttribute('position', new THREE.BufferAttribute(fireflyPos, 3));
    const fireflies = new THREE.Points(
      fireflyGeo,
      new THREE.PointsMaterial({ color: 0xfef08a, size: 0.14, transparent: true, opacity: 0.85 })
    );
    scene.add(fireflies);

    // 3. KARAKTER 3D BERSENDI HALUS: RIMBA (ANAK PENJELAJAH)
    function buildRimba() {
      const root = new THREE.Group();
      const skinMat = new THREE.MeshStandardMaterial({ color: 0xf5cba7, roughness: 0.55 });
      const tunicMat = new THREE.MeshStandardMaterial({ color: 0x2563eb, roughness: 0.72 });
      const scarfMat = new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.65 });
      const pantsMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.8 });
      const hairMat = new THREE.MeshStandardMaterial({ color: 0x291d18, roughness: 0.85 });

      const hipPivot = new THREE.Group();
      hipPivot.position.y = 0.82;
      root.add(hipPivot);

      // Badan & Kerah Syal
      const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.28, 0.66, 20), tunicMat);
      torso.position.y = 0.33;
      torso.castShadow = true;
      hipPivot.add(torso);

      const scarf = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.065, 12, 24), scarfMat);
      scarf.rotation.x = Math.PI / 2;
      scarf.position.y = 0.65;
      hipPivot.add(scarf);

      // Ransel Petualang
      const backpack = new THREE.Mesh(
        new THREE.BoxGeometry(0.36, 0.44, 0.22),
        new THREE.MeshStandardMaterial({ color: 0x92400e, roughness: 0.75 })
      );
      backpack.position.set(0, 0.36, -0.26);
      backpack.castShadow = true;
      hipPivot.add(backpack);

      // Kepala & Wajah Ekspresif
      const headPivot = new THREE.Group();
      headPivot.position.y = 0.72;
      hipPivot.add(headPivot);

      const head = new THREE.Mesh(new THREE.SphereGeometry(0.27, 28, 28), skinMat);
      head.position.y = 0.25;
      head.castShadow = true;
      headPivot.add(head);

      // Rambut & Topi Rimba
      const hair = new THREE.Mesh(
        new THREE.SphereGeometry(0.282, 24, 24, 0, Math.PI * 2, 0, Math.PI * 0.56),
        hairMat
      );
      hair.position.set(0, 0.27, -0.02);
      headPivot.add(hair);

      const hatBrim = new THREE.Mesh(
        new THREE.CylinderGeometry(0.42, 0.44, 0.04, 24),
        new THREE.MeshStandardMaterial({ color: 0xd97706, roughness: 0.75 })
      );
      hatBrim.position.set(0, 0.43, 0.02);
      hatBrim.rotation.x = -0.12;
      headPivot.add(hatBrim);

      const hatCrown = new THREE.Mesh(
        new THREE.CylinderGeometry(0.22, 0.26, 0.18, 20),
        new THREE.MeshStandardMaterial({ color: 0xb45309, roughness: 0.75 })
      );
      hatCrown.position.set(0, 0.52, 0.01);
      hatCrown.rotation.x = -0.12;
      headPivot.add(hatCrown);

      // Mata Berkedip + Pupil Berkilau
      const eyeL = new THREE.Group();
      eyeL.position.set(-0.095, 0.27, 0.235);
      const scleraL = new THREE.Mesh(new THREE.SphereGeometry(0.048, 16, 16), new THREE.MeshBasicMaterial({ color: 0xffffff }));
      const pupilL = new THREE.Mesh(new THREE.SphereGeometry(0.028, 16, 16), new THREE.MeshBasicMaterial({ color: 0x0f172a }));
      pupilL.position.z = 0.032;
      eyeL.add(scleraL, pupilL);
      headPivot.add(eyeL);

      const eyeR = eyeL.clone();
      eyeR.position.x = 0.095;
      headPivot.add(eyeR);

      // Mulut Lip-Sync
      const mouth = new THREE.Mesh(
        new THREE.SphereGeometry(0.048, 16, 16),
        new THREE.MeshBasicMaterial({ color: 0x991b1b })
      );
      mouth.scale.set(1.2, 0.35, 0.6);
      mouth.position.set(0, 0.14, 0.245);
      headPivot.add(mouth);

      // Lengan Kiri & Kanan
      function makeArm(side) {
        const shoulder = new THREE.Group();
        shoulder.position.set(side * 0.31, 0.58, 0);
        const upper = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.058, 0.46, 14), tunicMat);
        upper.position.y = -0.22;
        upper.castShadow = true;
        const hand = new THREE.Mesh(new THREE.SphereGeometry(0.065, 14, 14), skinMat);
        hand.position.y = -0.46;
        shoulder.add(upper, hand);
        hipPivot.add(shoulder);
        return shoulder;
      }
      const armL = makeArm(-1);
      const armR = makeArm(1);

      // Kaki Kiri & Kanan
      function makeLeg(side) {
        const hip = new THREE.Group();
        hip.position.set(side * 0.13, 0.82, 0);
        const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.072, 0.72, 14), pantsMat);
        leg.position.y = -0.36;
        leg.castShadow = true;
        const boot = new THREE.Mesh(
          new THREE.BoxGeometry(0.16, 0.12, 0.25),
          new THREE.MeshStandardMaterial({ color: 0x78350f, roughness: 0.7 })
        );
        boot.position.set(0, -0.74, 0.04);
        hip.add(leg, boot);
        root.add(hip);
        return hip;
      }
      const legL = makeLeg(-1);
      const legR = makeLeg(1);

      return { root, hipPivot, headPivot, eyeL, eyeR, mouth, armL, armR, legL, legR };
    }

    // 4. KARAKTER 3D BERSENDI HALUS: KIKO (RUBAH HUTAN BERSYAL EMAS)
    function buildKiko() {
      const root = new THREE.Group();
      const furOrange = new THREE.MeshStandardMaterial({ color: 0xea580c, roughness: 0.78 });
      const furCream = new THREE.MeshStandardMaterial({ color: 0xffedd5, roughness: 0.75 });
      const goldScarf = new THREE.MeshStandardMaterial({ color: 0xfacc15, roughness: 0.6 });

      const bodyPivot = new THREE.Group();
      bodyPivot.position.y = 0.46;
      root.add(bodyPivot);

      const torso = new THREE.Mesh(new THREE.SphereGeometry(0.24, 22, 22), furOrange);
      torso.scale.set(0.95, 1.25, 0.92);
      torso.position.y = 0.24;
      torso.castShadow = true;
      bodyPivot.add(torso);

      const belly = new THREE.Mesh(new THREE.SphereGeometry(0.18, 18, 18), furCream);
      belly.position.set(0, 0.22, 0.12);
      bodyPivot.add(belly);

      const scarf = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.05, 10, 20), goldScarf);
      scarf.rotation.x = Math.PI / 2;
      scarf.position.y = 0.48;
      bodyPivot.add(scarf);

      // Ekor Lebat Berayun
      const tailPivot = new THREE.Group();
      tailPivot.position.set(0, 0.14, -0.18);
      const tailMain = new THREE.Mesh(new THREE.SphereGeometry(0.17, 18, 18), furOrange);
      tailMain.scale.set(0.85, 0.85, 1.9);
      tailMain.position.set(0, 0.14, -0.24);
      tailMain.rotation.x = 0.45;
      const tailTip = new THREE.Mesh(new THREE.SphereGeometry(0.11, 14, 14), furCream);
      tailTip.position.set(0, 0.28, -0.46);
      tailPivot.add(tailMain, tailTip);
      bodyPivot.add(tailPivot);

      // Kepala Rubah & Telinga Runcing
      const headPivot = new THREE.Group();
      headPivot.position.y = 0.54;
      bodyPivot.add(headPivot);

      const head = new THREE.Mesh(new THREE.SphereGeometry(0.24, 24, 24), furOrange);
      head.scale.set(1.12, 0.96, 1.0);
      head.position.y = 0.20;
      head.castShadow = true;
      headPivot.add(head);

      const snout = new THREE.Mesh(new THREE.ConeGeometry(0.10, 0.22, 16), furCream);
      snout.rotation.x = Math.PI / 2;
      snout.position.set(0, 0.15, 0.25);
      headPivot.add(snout);

      const nose = new THREE.Mesh(new THREE.SphereGeometry(0.032, 12, 12), new THREE.MeshBasicMaterial({ color: 0x0f172a }));
      nose.position.set(0, 0.16, 0.36);
      headPivot.add(nose);

      function makeEar(side) {
        const ear = new THREE.Mesh(new THREE.ConeGeometry(0.085, 0.24, 14), furOrange);
        ear.position.set(side * 0.14, 0.44, 0);
        ear.rotation.z = -side * 0.22;
        headPivot.add(ear);
        return ear;
      }
      const earL = makeEar(-1);
      const earR = makeEar(1);

      const eyeL = new THREE.Mesh(new THREE.SphereGeometry(0.038, 14, 14), new THREE.MeshBasicMaterial({ color: 0x0f172a }));
      eyeL.position.set(-0.095, 0.23, 0.20);
      const eyeR = eyeL.clone();
      eyeR.position.x = 0.095;
      headPivot.add(eyeL, eyeR);

      const mouth = new THREE.Mesh(new THREE.SphereGeometry(0.036, 12, 12), new THREE.MeshBasicMaterial({ color: 0x991b1b }));
      mouth.scale.set(1.1, 0.3, 0.6);
      mouth.position.set(0, 0.10, 0.24);
      headPivot.add(mouth);

      function makePaw(side) {
        const arm = new THREE.Group();
        arm.position.set(side * 0.22, 0.42, 0.04);
        const mesh = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.04, 0.30, 12), furOrange);
        mesh.position.y = -0.14;
        arm.add(mesh);
        bodyPivot.add(arm);
        return arm;
      }
      const armL = makePaw(-1);
      const armR = makePaw(1);

      function makeFoot(side) {
        const leg = new THREE.Group();
        leg.position.set(side * 0.11, 0.46, 0);
        const mesh = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.05, 0.42, 12), furOrange);
        mesh.position.y = -0.21;
        leg.add(mesh);
        root.add(leg);
        return leg;
      }
      const legL = makeFoot(-1);
      const legR = makeFoot(1);

      return { root, bodyPivot, headPivot, tailPivot, earL, earR, eyeL, eyeR, mouth, armL, armR, legL, legR };
    }

    const rimba = buildRimba();
    rimba.root.position.set(-0.75, 0, 0.2);
    scene.add(rimba.root);

    const kiko = buildKiko();
    kiko.root.position.set(0.85, 0, 0.45);
    scene.add(kiko.root);

    // State timeline dikontrol deterministik dari Python saat rendering frame
    window.STAGE_STATE = {
      time: 0,
      chapterTitle: "",
      speakerLabel: "Narator",
      subtitleText: "",
      isSong: false,
      cameraMode: "wide_establishing",
      rimbaAction: "idle",
      kikoAction: "idle",
      isSpeaking: false
    };

    window.setStageFrame = function(stateObj) {
      Object.assign(window.STAGE_STATE, stateObj);
      const st = window.STAGE_STATE;
      const t = st.time;

      const banner = document.getElementById('chapter-banner');
      if (st.chapterTitle) {
        banner.innerText = st.chapterTitle;
        banner.style.opacity = "1";
      }

      const subWrap = document.getElementById('subtitle-wrap');
      subWrap.className = st.isSong ? 'song-mode' : '';
      document.getElementById('speaker-tag').innerText = st.speakerLabel;
      document.getElementById('subtitle-text').innerText = st.subtitleText;

      // Gerakan angin pohon & sungai & kunang-kunang
      trees.forEach((tr, i) => {
        tr.rotation.z = Math.sin(t * 1.4 + i) * 0.018;
      });
      const ff = fireflyGeo.attributes.position.array;
      for (let i = 0; i < fireflyCount; i++) {
        ff[i * 3 + 1] = 0.6 + Math.abs(Math.sin(t * 1.3 + i)) * 3.6;
      }
      fireflyGeo.attributes.position.needsUpdate = true;

      // Kedipan mata alami setiap ~3.5 detik
      const blink = (Math.sin(t * 1.8) > 0.985) ? 0.12 : 1.0;
      rimba.eyeL.scale.y = blink;
      rimba.eyeR.scale.y = blink;
      kiko.eyeL.scale.y = blink;
      kiko.eyeR.scale.y = blink;

      // Lip-sync mulut
      const mouthOpen = st.isSpeaking ? (0.35 + Math.abs(Math.sin(t * 16.5)) * 0.95) : 0.3;
      rimba.mouth.scale.y = (st.rimbaAction.includes('talk') || st.rimbaAction.includes('sing')) ? mouthOpen : 0.3;
      kiko.mouth.scale.y = (st.kikoAction.includes('talk') || st.kikoAction.includes('sing')) ? mouthOpen : 0.3;

      // Animasi tubuh Rimba
      if (st.rimbaAction === 'walk') {
        rimba.hipPivot.position.y = 0.82 + Math.abs(Math.sin(t * 7)) * 0.04;
        rimba.legL.rotation.x = Math.sin(t * 7) * 0.45;
        rimba.legR.rotation.x = -Math.sin(t * 7) * 0.45;
        rimba.armL.rotation.x = -Math.sin(t * 7) * 0.38;
        rimba.armR.rotation.x = Math.sin(t * 7) * 0.38;
        rimba.headPivot.rotation.y = Math.sin(t * 2) * 0.12;
      } else if (st.rimbaAction === 'sing_dance') {
        rimba.hipPivot.position.y = 0.82 + Math.abs(Math.sin(t * 6)) * 0.08;
        rimba.hipPivot.rotation.z = Math.sin(t * 3) * 0.08;
        rimba.armL.rotation.z = -0.55 + Math.sin(t * 6) * 0.35;
        rimba.armR.rotation.z = 0.55 - Math.sin(t * 6) * 0.35;
        rimba.armL.rotation.x = -0.4;
        rimba.armR.rotation.x = -0.4;
        rimba.legL.rotation.x = Math.sin(t * 6) * 0.22;
        rimba.legR.rotation.x = -Math.sin(t * 6) * 0.22;
      } else if (st.rimbaAction === 'talk_excited') {
        rimba.hipPivot.position.y = 0.82 + Math.sin(t * 4) * 0.02;
        rimba.headPivot.rotation.y = 0.28 + Math.sin(t * 5) * 0.1;
        rimba.armR.rotation.x = -0.9 + Math.sin(t * 8) * 0.25;
        rimba.armR.rotation.z = 0.25;
      } else {
        rimba.hipPivot.position.y = 0.82 + Math.sin(t * 2.5) * 0.015;
        rimba.hipPivot.rotation.z = 0;
        rimba.legL.rotation.x = 0;
        rimba.legR.rotation.x = 0;
        rimba.armL.rotation.set(0, 0, -0.08);
        rimba.armR.rotation.set(0, 0, 0.08);
        rimba.headPivot.rotation.y = 0.18 + Math.sin(t * 1.5) * 0.08;
      }

      // Animasi tubuh Kiko
      kiko.tailPivot.rotation.y = Math.sin(t * 5.5) * 0.42;
      kiko.earL.rotation.x = Math.sin(t * 4) * 0.08;
      kiko.earR.rotation.x = -Math.sin(t * 4) * 0.08;

      if (st.kikoAction === 'hop' || st.kikoAction === 'sing_dance') {
        kiko.root.position.y = Math.abs(Math.sin(t * 6.5)) * 0.22;
        kiko.armL.rotation.z = -0.6 + Math.sin(t * 6.5) * 0.3;
        kiko.armR.rotation.z = 0.6 - Math.sin(t * 6.5) * 0.3;
        kiko.headPivot.rotation.z = Math.sin(t * 3.2) * 0.12;
      } else if (st.kikoAction === 'walk') {
        kiko.root.position.y = Math.abs(Math.sin(t * 7.5)) * 0.05;
        kiko.legL.rotation.x = Math.sin(t * 7.5) * 0.45;
        kiko.legR.rotation.x = -Math.sin(t * 7.5) * 0.45;
      } else {
        kiko.root.position.y = 0;
        kiko.bodyPivot.position.y = 0.46 + Math.sin(t * 3) * 0.015;
        kiko.headPivot.rotation.y = -0.25 + Math.sin(t * 2.2) * 0.1;
      }

      // Kamera Sinematik Otomatis
      if (st.cameraMode === 'closeup_rimba') {
        camera.position.set(-0.35 + Math.sin(t * 0.6) * 0.25, 1.65, 3.6);
        camera.lookAt(-0.7, 1.45, 0.2);
      } else if (st.cameraMode === 'closeup_kiko') {
        camera.position.set(0.45 + Math.cos(t * 0.6) * 0.25, 1.15, 3.3);
        camera.lookAt(0.85, 0.92, 0.45);
      } else if (st.cameraMode === 'orbit_musical') {
        const angle = Math.sin(t * 0.55) * 0.52;
        camera.position.set(Math.sin(angle) * 6.2, 2.35 + Math.sin(t * 1.1) * 0.18, Math.cos(angle) * 6.2);
        camera.lookAt(0.05, 1.15, 0.3);
      } else if (st.cameraMode === 'pan_river') {
        camera.position.set(1.2 + Math.sin(t * 0.4) * 1.5, 2.8, 7.8);
        camera.lookAt(2.2, 1.0, -0.8);
      } else {
        camera.position.set(Math.sin(t * 0.35) * 1.1, 2.55, 6.8);
        camera.lookAt(0.05, 1.15, 0.2);
      }

      renderer.render(scene, camera);
    };

    window.setStageFrame(window.STAGE_STATE);
  </script>
</body>
</html>
"""

def generate_melody_wav(filepath, duration_sec, is_song=False, sample_rate=44100):
    """Membangkitkan musik pengiring & melodi lagu anak ceria secara matematis (tanpa API berbayar)."""
    t = np.linspace(0, duration_sec, int(sample_rate * duration_sec), endpoint=False)
    audio = np.zeros_like(t)

    # Tangga nada C Mayor ceria (C5, D5, E5, G5, A5, C6)
    notes_song = [523.25, 587.33, 659.25, 783.99, 880.00, 783.99, 659.25, 587.33]
    notes_bgm = [261.63, 329.63, 392.00, 329.63, 293.66, 349.23, 440.00, 392.00]
    seq = notes_song if is_song else notes_bgm
    beat_len = 0.42 if is_song else 0.75

    total_beats = int(duration_sec / beat_len) + 1
    for b in range(total_beats):
        start_idx = int(b * beat_len * sample_rate)
        end_idx = min(len(t), int((b + 1) * beat_len * sample_rate))
        if start_idx >= len(t):
            break
        seg_t = t[start_idx:end_idx] - (b * beat_len)
        freq = seq[b % len(seq)]

        # Envelope lembut (attack + decay) ala marimba/bell anak
        env = np.exp(-seg_t * (4.2 if is_song else 2.8)) * (1.0 - np.exp(-seg_t * 60.0))
        wave_note = (
            0.65 * np.sin(2 * np.pi * freq * seg_t)
            + 0.25 * np.sin(2 * np.pi * (freq * 2.0) * seg_t)
            + 0.10 * np.sin(2 * np.pi * (freq * 0.5) * seg_t)
        ) * env

        # Tambah ketukan bass lembut tiap 2 ketukan saat bagian lagu
        if is_song and (b % 2 == 0):
            bass_env = np.exp(-seg_t * 6.0)
            wave_note += 0.35 * np.sin(2 * np.pi * 130.81 * seg_t) * bass_env

        audio[start_idx:end_idx] += wave_note

    gain = 0.26 if is_song else 0.085
    audio = np.clip(audio * gain, -0.95, 0.95)
    pcm = (audio * 32767).astype(np.int16)

    with wave.open(filepath, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())

async def synthesize_voice(text, speaker, out_mp3):
    voice_map = {
        "narrator": ("id-ID-GadisNeural", "+0%", "+0Hz"),
        "rimba": ("id-ID-ArdiNeural", "+6%", "+28Hz"),
        "kiko": ("id-ID-GadisNeural", "+10%", "+38Hz"),
        "singing": ("id-ID-GadisNeural", "-4%", "+24Hz")
    }
    voice, rate, pitch = voice_map.get(speaker, ("id-ID-GadisNeural", "+0%", "+0Hz"))
    comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(out_mp3)

def get_audio_duration(filepath):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", filepath
    ], text=True).strip()
    return float(out)

async def build_prototype_episode(scenario):
    stage_html_path = os.path.abspath(os.path.join(OUTPUT_DIR, "stage_3d.html"))
    with open(stage_html_path, "w", encoding="utf-8") as f:
        f.write(HTML_3D_STAGE)

    timeline = []
    audio_clips = []
    cursor_time = 0.0

    print("[1/3] Membuat suara narasi, dialog karakter & musik lagu...")
    for idx, seg in enumerate(scenario["segments"]):
        is_song = (seg["type"] == "song")
        full_text = " ".join(seg["lyrics"]) if is_song else seg["text"]
        voice_mp3 = os.path.join(OUTPUT_DIR, f"seg_{idx}_voice.mp3")
        bgm_wav = os.path.join(OUTPUT_DIR, f"seg_{idx}_bgm.wav")
        mixed_wav = os.path.join(OUTPUT_DIR, f"seg_{idx}_mix.wav")

        await synthesize_voice(full_text, seg["speaker"], voice_mp3)
        dur = get_audio_duration(voice_mp3) + 0.65
        generate_melody_wav(bgm_wav, dur, is_song=is_song)

        # Gabungkan vokal + musik latar dengan ffmpeg
        subprocess.run([
            "ffmpeg", "-y", "-i", voice_mp3, "-i", bgm_wav,
            "-filter_complex", "[0:a]apad=pad_dur=0.65[v];[v][1:a]amix=inputs=2:duration=first:dropout_transition=2[a]",
            "-map", "[a]", "-ar", "44100", "-ac", "2", mixed_wav
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        audio_clips.append(mixed_wav)
        speaker_label = {
            "narrator": "📖 Narator Dongeng",
            "rimba": "👦 Rimba",
            "kiko": "🦊 Kiko",
            "singing": "🎵 Lagu Petualangan"
        }.get(seg["speaker"], "📖 Narator")

        timeline.append({
            "start": cursor_time,
            "end": cursor_time + dur,
            "chapterTitle": scenario["chapter_title"],
            "speakerLabel": speaker_label,
            "subtitleText": " ♪ ".join(seg["lyrics"]) if is_song else seg["text"],
            "isSong": is_song,
            "cameraMode": seg["camera"],
            "rimbaAction": seg["rimba_action"],
            "kikoAction": seg["kiko_action"]
        })
        cursor_time += dur

    # Gabungkan seluruh segmen audio menjadi satu master audio
    concat_txt = os.path.join(OUTPUT_DIR, "audio_list.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for clip in audio_clips:
            f.write(f"file '{os.path.abspath(clip)}'\n")

    master_audio = os.path.join(OUTPUT_DIR, "master_audio.wav")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-c", "copy", master_audio
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    total_duration = cursor_time
    fps = 24
    total_frames = int(math.ceil(total_duration * fps))
    raw_video = os.path.join(OUTPUT_DIR, "raw_3d.mp4")

    print(f"[2/3] Merender {total_frames} frame 3D sinematik ({total_duration:.1f} detik @ {fps}fps)...")
    ffmpeg_proc = subprocess.Popen([
        "ffmpeg", "-y",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(fps), "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "20",
        raw_video
    ], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"]
        )
        page = await browser.new_page(viewport={"width": 1280, "height": 720})
        await page.goto(f"file://{stage_html_path}", wait_until="networkidle")

        for frame_idx in range(total_frames):
            t_sec = frame_idx / fps
            active_seg = timeline[-1]
            for item in timeline:
                if item["start"] <= t_sec < item["end"]:
                    active_seg = item
                    break

            payload = {
                "time": t_sec,
                "chapterTitle": active_seg["chapterTitle"],
                "speakerLabel": active_seg["speakerLabel"],
                "subtitleText": active_seg["subtitleText"],
                "isSong": active_seg["isSong"],
                "cameraMode": active_seg["cameraMode"],
                "rimbaAction": active_seg["rimbaAction"],
                "kikoAction": active_seg["kikoAction"],
                "isSpeaking": (t_sec < active_seg["end"] - 0.55)
            }
            await page.evaluate("window.setStageFrame", payload)
            png_bytes = await page.screenshot(type="png")
            ffmpeg_proc.stdin.write(png_bytes)

            if frame_idx % (fps * 5) == 0:
                print(f"   Progress render: {t_sec:.0f}s / {total_duration:.0f}s")

        await browser.close()

    ffmpeg_proc.stdin.close()
    ffmpeg_proc.wait()

    final_mp4 = os.path.join(OUTPUT_DIR, "prototipe_dongeng_3d.mp4")
    print("[3/3] Menggabungkan video 3D & audio master menjadi MP4 HD...")
    subprocess.run([
        "ffmpeg", "-y", "-i", raw_video, "-i", master_audio,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", final_mp4
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print(f"SELESAI! Video 3D berhasil dibuat: {final_mp4}")

if __name__ == "__main__":
    asyncio.run(build_prototype_episode(SCENARIO_UJI))
