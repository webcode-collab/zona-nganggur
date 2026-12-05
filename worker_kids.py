import os
import re
import json
import glob
import time
import random
import shutil
import asyncio
import subprocess
from datetime import datetime, timezone, timedelta
import requests
import edge_tts
from playwright.async_api import async_playwright
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None

WIB = timezone(timedelta(hours=7))
STATUS_FILE = "status_kids.json"
QUEUE_FILE = "antrean_kids.json"
HISTORY_FILE = "riwayat_kids.json"

STORYBOARD_DIR = os.path.join("studio_3d", "storyboards")
OUTPUT_DIR = os.path.join("studio_3d", "output")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
YOUTUBE_TOKEN_KIDS_JSON = os.environ.get("YOUTUBE_TOKEN_KIDS_JSON", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

MADE_FOR_KIDS = False

# Bank Topik Psikologi & Motivasi Pasar Amerika (Cadangan jika Gemini API limit)
TOPIK_MOTIVASI_US = [
    "Why You Wake Up Exhausted Even After 8 Hours of Sleep (The Mental Battery)",
    "The Psychology of Overthinking at Night and How to Quiet Your Mind",
    "Why High Achievers Feel Empty After Reaching Their Goals",
    "The 10-Minute Zero-Input Rule That Resets Your Nervous System",
    "Silent Habits That Slowly Drain Your Self-Respect Without You Noticing",
    "Why Motivation Always Fails You—And What Quiet Discipline Does Instead",
    "The Hidden Cost of Always Being the Strong Friend Everyone Relies On",
    "How Constant Scrolling Tricks Your Brain Into Feeling Burned Out",
    "Stoic Lessons on Letting Go of Things You Cannot Control",
    "Why Being Alone for 30 Minutes a Day Changes How You Think"
]

# Variasi Palet Warna Sinematik agar setiap video punya atmosfer unik
PALET_ATMOSFER = [
    {"name": "Midnight Slate", "bg1": "0x0b1120", "bg2": "0x09090b", "bg3": "0x1e293b", "accent": "0x38bdf8", "warm": "0xfde68a"},
    {"name": "Emerald Forest Mist", "bg1": "0x061a15", "bg2": "0x05110e", "bg3": "0x13382c", "accent": "0x34d399", "warm": "0xfef08a"},
    {"name": "Twilight Indigo", "bg1": "0x130d26", "bg2": "0x0b0716", "bg3": "0x271c47", "accent": "0xa78bfa", "warm": "0xfed7aa"},
    {"name": "Deep Ocean Abyss", "bg1": "0x071926", "bg2": "0x040f17", "bg3": "0x10324a", "accent": "0x22d3ee", "warm": "0xfde047"}
]

POLA_SPAM = re.compile(
    r"(slot|gacor|maxwin|zeus|scatter|togel|judi|depo|withdraw|situs\s*resmi|link\s*bio|crypto\s*signals|whatsapp\s*me|telegram\s*me|free\s*money|sugar\s*daddy)",
    re.IGNORECASE
)


def waktu_wib():
    return datetime.now(WIB)


def str_wib():
    return waktu_wib().strftime("%Y-%m-%d %H:%M:%S WIB")


def jam_wib_str():
    return waktu_wib().strftime("%H:%M:%S WIB")


def kirim_telegram(pesan):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": pesan, "parse_mode": "HTML"}, timeout=15)
    except Exception as e:
        print(f"[Telegram Error] {e}")


def muat_json(path, default_val):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default_val


def simpan_json(path, data):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def tambah_log(state, pesan):
    entri = f"[{jam_wib_str()}] {pesan}"
    print(entri)
    logs = state.get("logs", [])
    logs.insert(0, entri)
    state["logs"] = logs[:35]


def update_crew(state, member_id, status, bubble):
    if "crew" not in state:
        state["crew"] = {}
    if member_id in state["crew"]:
        state["crew"][member_id]["status"] = status
        state["crew"][member_id]["bubble"] = bubble


def get_ffmpeg_exe():
    found = shutil.which("ffmpeg")
    if found:
        return found
    if imageio_ffmpeg is not None:
        return imageio_ffmpeg.get_ffmpeg_exe()
    return "ffmpeg"


def get_audio_duration_sec(filepath):
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin:
        try:
            out = subprocess.check_output([
                ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", filepath
            ], text=True, timeout=30).strip()
            val = float(out)
            if val > 1.0:
                return val
        except Exception:
            pass
    return 90.0


def get_youtube_service():
    if not YOUTUBE_TOKEN_KIDS_JSON:
        raise RuntimeError("Secret YOUTUBE_TOKEN_KIDS_JSON belum diatur di GitHub Secrets!")
    info = json.loads(YOUTUBE_TOKEN_KIDS_JSON)
    creds = Credentials.from_authorized_user_info(info)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def panggil_gemini(prompt_teks):
    if not GEMINI_API_KEY:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt_teks}]}]}
    try:
        res = requests.post(url, json=payload, timeout=45)
        if res.ok:
            data = res.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[Gemini Error] {e}")
    return ""


def nana_riset_dan_naskah_us(mode_shorts, riwayat_topik, state):
    """Tahap 1 & 2 — Nana meriset topik psikologi US & menyusun naskah terstruktur."""
    label_mode = "Shorts 90s (9:16)" if mode_shorts else "YouTube Long 3.5m (16:9)"
    update_crew(state, "nana", "Working", f"Riset & tulis naskah US ({label_mode})...")

    # Cek apakah ada topik prioritas dari dashboard (antrean_kids.json)
    q_data = muat_json(QUEUE_FILE, {"queue": []})
    queue = q_data.get("queue", [])
    topik_terpilih = ""

    if queue:
        topik_terpilih = str(queue.pop(0)).strip()
        simpan_json(QUEUE_FILE, {"queue": queue})
        tambah_log(state, f"Nana mengambil topik prioritas dari antrean: {topik_terpilih}")

    if not topik_terpilih:
        kandidat_tersedia = [t for t in TOPIK_MOTIVASI_US if t not in riwayat_topik]
        if not kandidat_tersedia:
            kandidat_tersedia = TOPIK_MOTIVASI_US
        topik_seed = random.choice(kandidat_tersedia)

        prompt_ide = (
            f"Generate 1 viral, deeply relatable American psychology & self-improvement video topic inspired by: '{topik_seed}'. "
            f"Avoid repeating these past topics: {list(riwayat_topik)[-15:]}. "
            "Reply with ONLY the topic title in English (max 80 chars), no quotes."
        )
        ide_baru = panggil_gemini(prompt_ide)
        topik_terpilih = ide_baru.strip('"').strip() if ide_baru else topik_seed

    target_kata = "210 to 230 words (around 90 seconds spoken slowly)" if mode_shorts else "460 to 520 words (around 3 to 3.5 minutes spoken slowly)"
    jumlah_segmen = "10 to 12 segments" if mode_shorts else "20 to 24 segments"

    prompt_naskah = f"""
You are a top American psychology & self-improvement storyteller (like Ali Abdaal, Psych2Go, and Stoic reflection channels).
Write a compelling, calm, emotionally resonant voiceover script in natural US English for:
Topic: "{topik_terpilih}"
Format: {"YouTube Shorts / TikTok (90 seconds)" if mode_shorts else "YouTube Long-Form Video (3 to 3.5 minutes)"}
Target length: {target_kata}, split into {jumlah_segmen}.

Structure rules:
- Act 1 (first 30% of segments): Strong psychological hook & relatable daily struggle.
- Act 2 (middle 40% of segments): Deep insight, why common habits drain mental energy.
- Act 3 (final 30% of segments): Practical, calming reset protocol & memorable closing thought.
- Each segment has:
  1. "text": Spoken narration sentence(s) in natural US English.
  2. "caption": Short punchy on-screen kinetic text (3 to 6 words, ALL CAPS).
  3. "act": Integer 1, 2, or 3.

Reply ONLY with valid JSON (no markdown fences):
{{
  "topic": "{topik_terpilih}",
  "youtube_title": "High-CTR US English title (max 80 chars, add #Shorts ONLY if Shorts)",
  "youtube_description": "2 engaging paragraphs in US English + relevant hashtags",
  "tags": ["psychology", "selfimprovement", "mentalhealth", "mindset", "motivation"],
  "segments": [
    {{"text": "...", "caption": "...", "act": 1}}
  ]
}}
"""
    hasil = panggil_gemini(prompt_naskah)
    data_naskah = None
    if hasil:
        try:
            bersih = re.sub(r"^```json|```$", "", hasil.strip(), flags=re.MULTILINE).strip()
            data_naskah = json.loads(bersih)
        except Exception as e:
            print(f"[Parse Naskah Gemini Error] {e}")

    # Fallback naskah berkualitas tinggi jika API sedang limit
    if not data_naskah or not data_naskah.get("segments"):
        base_segments = [
            {"text": "Why do you wake up exhausted, even after eight full hours of sleep?", "caption": "EXHAUSTED AFTER 8 HOURS?", "act": 1},
            {"text": "You close your eyes at night hoping tomorrow will feel lighter. Yet the moment your alarm goes off, your chest already feels heavy.", "caption": "YOUR CHEST FEELS HEAVY.", "act": 1},
            {"text": "That is because you are not dealing with physical tiredness. You are dealing with a depleted mental battery.", "caption": "IT IS YOUR MENTAL BATTERY.", "act": 1},
            {"text": "Physical fatigue is simple. You rest your muscles, and by morning, you are recovered. Mental exhaustion comes from a thousand tiny leaks.", "caption": "A THOUSAND TINY LEAKS.", "act": 1},
            {"text": "Every unresolved worry takes one percent. Every forced smile takes two percent. Every micro-decision quietly drains your reserve.", "caption": "EVERY WORRY DRAINS 1%.", "act": 2},
            {"text": "By evening, you are running on five percent. And here is the trap: we try to recharge with the very things that drained us.", "caption": "RUNNING ON 5% BY NIGHT.", "act": 2},
            {"text": "We lie in bed scrolling through other people's lives, telling ourselves we are unwinding. But scrolling is not rest.", "caption": "SCROLLING IS NOT REST.", "act": 2},
            {"text": "To your nervous system, every video and every flash of light is incoming data. You are keeping the screen on while your power hits zero.", "caption": "SCREEN ON. POWER AT ZERO.", "act": 2},
            {"text": "Real recovery requires zero input. Ten minutes of complete silence. Put your phone in another room and let your mind be bored.", "caption": "10 MINUTES OF ZERO INPUT.", "act": 3},
            {"text": "Boredom is the exact moment your brain closes its background apps. Slowly, your energy stops leaking and returns to you.", "caption": "CLOSE BACKGROUND APPS.", "act": 3},
            {"text": "Protect your energy—because no one else can recharge it for you.", "caption": "PROTECT YOUR ENERGY.", "act": 3}
        ]
        if not mode_shorts:
            # Perpanjang untuk mode YouTube Long (~3 menit)
            extra_long = [
                {"text": "Think about the first ten minutes after you wake up. Before your feet even touch the floor, your brain has processed dozens of messages and quiet expectations.", "caption": "THE FIRST 10 MINUTES MATTER.", "act": 1},
                {"text": "We live in a culture that treats constant availability as a badge of honor. Yet the human brain was never designed to carry everyone else's urgency.", "caption": "NOT BUILT FOR CONSTANT NOISE.", "act": 2},
                {"text": "When you reach for caffeine to push through burnout, you are only borrowing energy from tomorrow at a high interest rate.", "caption": "CAFFEINE BORROWS TOMORROW.", "act": 2},
                {"text": "Try sitting near a window tonight with zero audio. At first, your mind will feel restless, searching for something to check or solve.", "caption": "LET YOUR MIND BE RESTLESS.", "act": 3},
                {"text": "Stay with that quiet stillness for just ten minutes. Your breathing deepens, your shoulders drop, and clarity slowly returns.", "caption": "STILLNESS BRINGS CLARITY.", "act": 3},
                {"text": "You do not need to fix your entire life tonight. You just need to unplug long enough to hear yourself think again.", "caption": "UNPLUG AND HEAR YOURSELF.", "act": 3}
            ]
            base_segments = base_segments[:4] + extra_long[:2] + base_segments[4:8] + extra_long[2:4] + base_segments[8:] + extra_long[4:]

        title_def = f"{topik_terpilih[:72]} #Shorts" if mode_shorts else topik_terpilih[:80]
        data_naskah = {
            "topic": topik_terpilih,
            "youtube_title": title_def,
            "youtube_description": (
                f"{topik_terpilih}\n\n"
                "Mental fatigue feels just like physical exhaustion—except sleep alone won't fix it. "
                "Take a quiet moment today to reset your nervous system and protect your energy.\n\n"
                "#psychology #selfimprovement #mentalhealth #mindset #motivation"
            ),
            "tags": ["psychology", "selfimprovement", "mentalhealth", "mindset", "motivation"],
            "segments": base_segments
        }

    if mode_shorts and "#shorts" not in data_naskah["youtube_title"].lower():
        data_naskah["youtube_title"] = (data_naskah["youtube_title"][:76] + " #Shorts").strip()

    # Update watchlist dashboard dengan topik yang diriset Nana
    state["watchlist"] = [{
        "title": data_naskah["youtube_title"],
        "url": "https://www.youtube.com/results?search_query=" + requests.utils.quote(topik_terpilih),
        "engagement_score": random.randint(85000, 420000),
        "dub_type": f"US English • {label_mode}"
    }]

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", topik_terpilih[:35]).strip("_") or "us_motivation"
    sb_path = os.path.join(STORYBOARD_DIR, f"{safe_stem}_{'shorts' if mode_shorts else 'long'}.json")
    simpan_json(sb_path, data_naskah)

    update_crew(state, "nana", "Standby", f"Naskah {len(data_naskah['segments'])} segmen siap!")
    tambah_log(state, f"Nana menyusun naskah US ({label_mode}): '{data_naskah['youtube_title']}'")
    return data_naskah, sb_path


async def _buat_tts_dan_timeline(segments, audio_path):
    full_text = " ".join([s["text"] for s in segments])
    voice = "en-US-AndrewMultilingualNeural"
    communicate = edge_tts.Communicate(full_text, voice=voice, rate="-8%", pitch="-3Hz")
    await communicate.save(audio_path)

    total_dur = get_audio_duration_sec(audio_path)
    total_chars = max(1, sum(len(s["text"]) for s in segments))
    timeline = []
    cursor = 0.0
    for s in segments:
        dur = (len(s["text"]) / total_chars) * total_dur
        timeline.append({
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
            "caption": s.get("caption", ""),
            "act": int(s.get("act", 1))
        })
        cursor += dur
    return total_dur, timeline


def _bangun_html_threejs(html_path, width, height, total_dur, timeline, palet, is_shorts):
    timeline_json = json.dumps(timeline)
    font_size = 52 if is_shorts else 44
    bottom_pos = 250 if is_shorts else 95
    top_label_pos = 165 if is_shorts else 65
    cam_z = 6.8 if is_shorts else 5.6

    html_code = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ overflow: hidden; background: #070b14; font-family: 'DejaVu Sans', 'Segoe UI', Arial, sans-serif; }}
  #wrap {{ width: {width}px; height: {height}px; position: relative; }}
  #battery-hud {{
    position: absolute; top: {top_label_pos}px; width: 100%; text-align: center;
    color: #94a3b8; font-size: 26px; font-weight: 700; letter-spacing: 4px;
  }}
  #caption-wrap {{
    position: absolute; bottom: {bottom_pos}px; left: 70px; right: 70px; text-align: center;
  }}
  #caption {{
    display: inline-block; color: #f8fafc; font-size: {font_size}px; font-weight: 800;
    letter-spacing: 2px; line-height: 1.25; text-transform: uppercase;
    padding: 16px 32px; border-radius: 14px;
    background: rgba(15, 23, 42, 0.55);
    border: 1px solid rgba(255, 255, 255, 0.14);
    text-shadow: 0 4px 18px rgba(0, 0, 0, 0.85);
  }}
</style>
</head>
<body>
<div id="wrap">
  <div id="battery-hud">MENTAL ENERGY: <span id="pct">15%</span></div>
  <div id="caption-wrap"><div id="caption">LOADING...</div></div>
</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script>
const TOTAL_DUR = {total_dur};
const TIMELINE = {timeline_json};

const scene = new THREE.Scene();
const cAct1 = new THREE.Color({palet['bg1']});
const cAct2 = new THREE.Color({palet['bg2']});
const cAct3 = new THREE.Color({palet['bg3']});
scene.background = cAct1.clone();
scene.fog = new THREE.FogExp2({palet['bg1']}, 0.042);

const camera = new THREE.PerspectiveCamera(42, {width} / {height}, 0.1, 100);
camera.position.set(0, 2.2, {cam_z});

const renderer = new THREE.WebGLRenderer({{ antialias: true, preserveDrawingBuffer: true }});
renderer.setSize({width}, {height});
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;
document.getElementById('wrap').appendChild(renderer.domElement);

const hemi = new THREE.HemisphereLight({palet['accent']}, 0x0f172a, 0.65);
scene.add(hemi);

const keyLight = new THREE.DirectionalLight(0xffedd5, 1.5);
keyLight.position.set(4, 9, 5);
scene.add(keyLight);

const rimLight = new THREE.DirectionalLight({palet['accent']}, 1.3);
rimLight.position.set(-4, 5, -5);
scene.add(rimLight);

// Platform & Environment Pillars (memberi kedalaman ruang saat kamera bergerak)
const floor = new THREE.Mesh(
  new THREE.CylinderGeometry(5.5, 5.5, 0.25, 64),
  new THREE.MeshStandardMaterial({{ color: 0x1e293b, roughness: 0.7, metalness: 0.2 }})
);
floor.position.y = -0.125;
scene.add(floor);

const ring = new THREE.Mesh(
  new THREE.TorusGeometry(3.4, 0.03, 16, 80),
  new THREE.MeshBasicMaterial({{ color: {palet['accent']}, transparent: true, opacity: 0.35 }})
);
ring.rotation.x = Math.PI / 2;
ring.position.y = 0.02;
scene.add(ring);

// Karakter 3D Stylized
const character = new THREE.Group();
scene.add(character);
const headMat = new THREE.MeshStandardMaterial({{ color: 0xf1f5f9, roughness: 0.35 }});
const torsoMat = new THREE.MeshStandardMaterial({{ color: 0x334155, roughness: 0.6 }});

const head = new THREE.Mesh(new THREE.SphereGeometry(0.42, 32, 32), headMat);
head.position.y = 2.05;
character.add(head);

const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.38, 1.05, 24), torsoMat);
torso.position.y = 1.25;
character.add(torso);

// Ponsel bercahaya untuk Act 2
const phoneGroup = new THREE.Group();
const phoneMesh = new THREE.Mesh(
  new THREE.BoxGeometry(0.24, 0.42, 0.03),
  new THREE.MeshBasicMaterial({{ color: {palet['accent']} }})
);
const phoneLight = new THREE.PointLight({palet['accent']}, 0, 3.8);
phoneLight.position.set(0, 0, 0.25);
phoneGroup.add(phoneMesh);
phoneGroup.add(phoneLight);
phoneGroup.position.set(0, 1.55, 0.52);
phoneGroup.rotation.x = -0.45;
character.add(phoneGroup);

// Baterai 3D di atas kepala
const batteryGroup = new THREE.Group();
batteryGroup.position.set(0, 3.05, 0);
scene.add(batteryGroup);

const frameMat = new THREE.MeshStandardMaterial({{ color: 0x94a3b8, transparent: true, opacity: 0.35 }});
batteryGroup.add(new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.5, 0.25), frameMat));
const cap = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.24, 0.2), frameMat);
cap.position.x = 0.61;
batteryGroup.add(cap);

const fillMat = new THREE.MeshStandardMaterial({{ color: 0xef4444, emissive: 0xef4444, emissiveIntensity: 0.85 }});
const batFill = new THREE.Mesh(new THREE.BoxGeometry(0.98, 0.38, 0.18), fillMat);
batteryGroup.add(batFill);

// Partikel Energi
const particles = [];
const pGeo = new THREE.SphereGeometry(0.045, 10, 10);
for (let i = 0; i < 42; i++) {{
  const pMat = new THREE.MeshBasicMaterial({{ color: {palet['accent']}, transparent: true, opacity: 0.7 }});
  const p = new THREE.Mesh(pGeo, pMat);
  p.userData = {{
    angle: (i / 42) * Math.PI * 2,
    radius: 0.85 + (i % 5) * 0.48,
    speed: 0.45 + (i % 4) * 0.22,
    yOff: (i % 7) * 0.45
  }};
  scene.add(p);
  particles.push(p);
}}

window.renderAtTime = function(t) {{
  const progress = Math.min(Math.max(t / TOTAL_DUR, 0), 1);
  let active = TIMELINE[TIMELINE.length - 1];
  for (let i = 0; i < TIMELINE.length; i++) {{
    if (t >= TIMELINE[i].start && t <= TIMELINE[i].end) {{
      active = TIMELINE[i];
      break;
    }}
  }}
  document.getElementById('caption').innerText = active.caption;

  let pct = 15;
  if (progress < 0.66) {{
    pct = Math.max(1, Math.round(15 - (progress / 0.66) * 14));
  }} else {{
    pct = Math.min(100, Math.round(1 + ((progress - 0.66) / 0.34) * 99));
  }}
  document.getElementById('pct').innerText = pct + "%";

  const sx = Math.max(0.03, pct / 100);
  batFill.scale.x = sx;
  batFill.position.x = -0.49 * (1 - sx);

  if (pct <= 20) {{
    fillMat.color.setHex(0xef4444); fillMat.emissive.setHex(0xef4444);
  }} else if (pct < 70) {{
    fillMat.color.setHex(0xf59e0b); fillMat.emissive.setHex(0xf59e0b);
  }} else {{
    fillMat.color.setHex(0x22c55e); fillMat.emissive.setHex(0x22c55e);
  }}

  const breathe = Math.sin(t * 2.1) * 0.04;
  batteryGroup.position.y = 3.05 + Math.sin(t * 2.4) * 0.08;
  batteryGroup.rotation.y = Math.sin(t * 0.7) * 0.25;

  if (active.act === 1) {{
    scene.background.lerp(cAct1, 0.12);
    scene.fog.color.copy(scene.background);
    head.rotation.x = 0.22 + breathe;
    phoneGroup.visible = false;
    phoneLight.intensity = 0;
    keyLight.color.setHex(0x93c5fd);
    keyLight.intensity = 1.15;
  }} else if (active.act === 2) {{
    scene.background.lerp(cAct2, 0.15);
    scene.fog.color.copy(scene.background);
    head.rotation.x = 0.34 + Math.sin(t * 6) * 0.02;
    phoneGroup.visible = true;
    phoneLight.intensity = 2.3 + Math.sin(t * 10) * 0.4;
    keyLight.intensity = 0.55;
  }} else {{
    scene.background.lerp(cAct3, 0.1);
    scene.fog.color.copy(scene.background);
    head.rotation.x = -0.08 + breathe * 0.5;
    phoneGroup.visible = false;
    phoneLight.intensity = 0;
    keyLight.color.setHex({palet['warm']});
    keyLight.intensity = 2.1;
  }}

  particles.forEach((p, idx) => {{
    const d = p.userData;
    const a = d.angle + t * d.speed;
    let r = d.radius;
    if (active.act === 2) {{
      r = d.radius + ((t * 0.8 + idx * 0.1) % 2.2);
      p.material.color.setHex({palet['accent']});
    }} else if (active.act === 3) {{
      r = Math.max(0.5, 2.5 - ((t * 0.7 + idx * 0.1) % 2.0));
      p.material.color.setHex(0x4ade80);
    }}
    p.position.set(Math.cos(a) * r, 0.6 + d.yOff + Math.sin(t * 2 + idx) * 0.15, Math.sin(a) * r);
  }});

  const camAngle = Math.sin(t * 0.16) * 0.6;
  const camDist = {cam_z} - Math.sin(progress * Math.PI) * 1.15;
  camera.position.x = Math.sin(camAngle) * camDist;
  camera.position.z = Math.cos(camAngle) * camDist;
  camera.position.y = 2.2 + Math.sin(t * 0.25) * 0.15;
  camera.lookAt(0, 1.85, 0);

  renderer.render(scene, camera);
}};
</script>
</body>
</html>"""
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_code)


async def _render_playwright_ffmpeg(html_path, audio_path, out_mp4, width, height, fps, total_dur):
    total_frames = int(total_dur * fps)
    ffmpeg_bin = get_ffmpeg_exe()
    ffmpeg_cmd = [
        ffmpeg_bin, "-y",
        "-f", "image2pipe", "-vcodec", "png", "-r", str(fps), "-i", "-",
        "-i", audio_path,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"]
        )
        page = await browser.new_page(viewport={"width": width, "height": height})
        file_url = "file://" + os.path.abspath(html_path).replace("\\", "/")
        await page.goto(file_url)
        await page.wait_for_function("typeof window.renderAtTime === 'function'", timeout=30000)

        for idx in range(total_frames):
            t = idx / fps
            await page.evaluate(f"window.renderAtTime({t})")
            png = await page.screenshot(type="png")
            proc.stdin.write(png)

        await browser.close()

    proc.stdin.close()
    proc.wait()


def bimo_render_video_us(data_naskah, mode_shorts, state):
    """Tahap 3 — Bimo merender video motivasi Three.js + suara en-US."""
    label_mode = "Shorts 90s (9:16)" if mode_shorts else "Long 3.5m (16:9)"
    update_crew(state, "bimo", "Working", f"Render Three.js US ({label_mode})...")
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    width = 1080 if mode_shorts else 1920
    height = 1920 if mode_shorts else 1080
    # 24 FPS di GitHub Actions CPU menjaga kualitas tetap halus sekaligus hemat waktu render
    fps = 24

    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    tag = "shorts" if mode_shorts else "long"
    temp_audio = f"temp_us_{tag}_{ts}.mp3"
    temp_html = f"temp_us_{tag}_{ts}.html"
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"us_motivation_{tag}_{ts}.mp4"))

    palet = random.choice(PALET_ATMOSFER)

    try:
        total_dur, timeline = asyncio.run(_buat_tts_dan_timeline(data_naskah["segments"], temp_audio))
        _bangun_html_threejs(temp_html, width, height, total_dur, timeline, palet, mode_shorts)
        asyncio.run(_render_playwright_ffmpeg(temp_html, temp_audio, out_mp4, width, height, fps, total_dur))
    except Exception as e:
        tambah_log(state, f"Bimo beralih ke fallback FFmpeg sinematik: {e}")
        ffmpeg_bin = get_ffmpeg_exe()
        total_dur = get_audio_duration_sec(temp_audio) if os.path.exists(temp_audio) else 90.0
        subprocess.run([
            ffmpeg_bin, "-y",
            "-f", "lavfi", "-i", f"color=c=0x0b1120:s={width}x{height}:r=24:d={total_dur:.2f}",
            "-i", temp_audio,
            "-vf", "drawbox=x=iw*0.2:y=ih*0.45:w=iw*0.6:h=16:color=0x38bdf8@0.8:t=fill",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4
        ], check=True)
    finally:
        for tmp in (temp_audio, temp_html):
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except Exception:
                    pass

    if not os.path.exists(out_mp4) or os.path.getsize(out_mp4) < 15000:
        return None

    update_crew(state, "bimo", "Standby", f"Selesai render Three.js ({palet['name']})!")
    tambah_log(state, f"Bimo selesai merender video {label_mode} [{palet['name']}] ({total_dur:.1f}s).")
    return out_mp4


def dina_upload_youtube_us(youtube, file_path, data_naskah, mode_shorts, state):
    """Tahap 4 — Dina mengunggah video ke YouTube dengan target bahasa English (US)."""
    update_crew(state, "dina", "Working", "Mengunggah video ke pasar Amerika (en-US)...")
    body = {
        "snippet": {
            "title": data_naskah["youtube_title"][:95],
            "description": data_naskah["youtube_description"],
            "tags": data_naskah.get("tags", ["psychology", "selfimprovement", "motivation"]),
            "categoryId": "27",  # Education (RPM tinggi di US)
            "defaultLanguage": "en-US",
            "defaultAudioLanguage": "en-US"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": MADE_FOR_KIDS
        }
    }
    media = MediaFileUpload(file_path, chunksize=1024 * 1024 * 8, resumable=True, mimetype="video/mp4")
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = req.next_chunk()

    vid_id = response["id"]
    yt_url = f"https://www.youtube.com/watch?v={vid_id}"
    state["latest_seo"] = {
        "youtube_title": data_naskah["youtube_title"],
        "youtube_url": yt_url
    }
    update_crew(state, "dina", "Standby", "Publikasi US sukses!")
    return vid_id, yt_url


def moderasi_dan_balas_komentar(youtube, state):
    """Indah Lantai 2: Hapus spam & balas komentar penonton Amerika dalam bahasa Inggris."""
    update_crew(state, "indah", "Working", "Memindai komentar US & menyapu spam...")
    try:
        ch_res = youtube.channels().list(part="id", mine=True).execute()
        items = ch_res.get("items", [])
        if not items:
            return
        channel_id = items[0]["id"]

        threads_res = youtube.commentThreads().list(
            part="snippet,replies",
            allThreadsRelatedToChannelId=channel_id,
            maxResults=25,
            order="time"
        ).execute()

        spam_terhapus = 0
        komentar_dibalas = 0

        for item in threads_res.get("items", []):
            top = item["snippet"]["topLevelComment"]
            comment_id = top["id"]
            c_snip = top["snippet"]
            author_channel = c_snip.get("authorChannelId", {}).get("value", "")
            teks_asli = c_snip.get("textOriginal", "")

            if author_channel == channel_id:
                continue

            if POLA_SPAM.search(teks_asli):
                try:
                    youtube.comments().setModerationStatus(
                        id=comment_id,
                        moderationStatus="rejected"
                    ).execute()
                    spam_terhapus += 1
                    continue
                except Exception as e:
                    print(f"[Gagal hapus spam] {e}")

            sudah_dibalas = any(
                rep["snippet"].get("authorChannelId", {}).get("value", "") == channel_id
                for rep in item.get("replies", {}).get("comments", [])
            )

            if not sudah_dibalas and komentar_dibalas < 5:
                prompt = (
                    "You are the thoughtful, warm community manager for an American psychology & self-improvement YouTube channel. "
                    "Reply to the viewer's comment below in natural, empathetic US English (max 20 words, no hashtags, no links):\n"
                    f"Viewer comment: \"{teks_asli}\""
                )
                balasan = panggil_gemini(prompt)
                if not balasan:
                    balasan = "Thank you for sharing this. Taking even ten quiet minutes for yourself makes a real difference."
                try:
                    youtube.comments().insert(
                        part="snippet",
                        body={
                            "snippet": {
                                "parentId": comment_id,
                                "textOriginal": balasan[:220]
                            }
                        }
                    ).execute()
                    komentar_dibalas += 1
                    time.sleep(random.uniform(2.0, 5.0))
                except Exception as e:
                    print(f"[Gagal balas komen] {e}")

        state["deleted_judol_count"] = state.get("deleted_judol_count", 0) + spam_terhapus
        if spam_terhapus > 0 or komentar_dibalas > 0:
            tambah_log(state, f"Indah (Lt.2): Menghapus {spam_terhapus} spam & membalas {komentar_dibalas} komentar US.")
            update_crew(state, "indah", "Working", f"Sapu {spam_terhapus} spam • Balas {komentar_dibalas} komen US")
        else:
            update_crew(state, "indah", "Working", "Siaga 23 jam • Komentar US bersih")
    except Exception as e:
        print(f"[Moderasi Lt.2 Error] {e}")


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")
    jam_sekarang = waktu_wib().hour

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "nana": {"name": "Nana", "role": "US Psychology & Script Lead", "division": "Riset & Naskah US (90s & Long)", "status": "Standby", "bubble": "Siap meriset topik psikologi US"},
        "bimo": {"name": "Bimo", "role": "Three.js Cinematic Renderer", "division": "Render 3D Sinematik & TTS en-US", "status": "Standby", "bubble": "Siap merender animasi Three.js"},
        "dina": {"name": "Dina", "role": "US YouTube & Shorts Publisher", "division": "SEO Bahasa Inggris & Publikasi", "status": "Standby", "bubble": "Siap upload ke pasar Amerika"},
        "indah": {"name": "Indah", "role": "23H US Community & Anti-Spam", "division": "Hapus Spam & Balas Komen Inggris", "status": "Working", "bubble": "Siaga 23 jam jaga komentar US"},
        "bos_jem": {"name": "Bos Jem", "role": "Head of Studio (Lantai 1 & 2)", "division": "Pengawasan Produksi Global", "status": "Monitoring", "bubble": "Mengawasi Studio US Lantai 2"}
    }
    if "crew" not in state or not isinstance(state["crew"], dict):
        state["crew"] = default_crew
    else:
        for k, v in default_crew.items():
            state["crew"].setdefault(k, v)
            state["crew"][k]["role"] = v["role"]
            state["crew"][k]["division"] = v["division"]

    state.setdefault("deleted_judol_count", 0)
    state.setdefault("watchlist", [])
    state.setdefault("latest_seo", {})
    state.setdefault("logs", [])
    state["made_for_kids"] = MADE_FOR_KIDS

    # Istirahat sistem pukul 05:00 - 06:00 WIB
    if jam_sekarang == 5:
        state["office_open"] = False
        state["active_work"] = 0
        state["last_updated"] = str_wib()
        simpan_json(STATUS_FILE, state)
        return

    state["office_open"] = True

    quota = state.get("daily_quota", {})
    if quota.get("date") != hari_ini:
        quota = {"date": hari_ini, "long_count": 0, "shorts_count": 0}
        state["daily_quota"] = quota

    riwayat = muat_json(HISTORY_FILE, {"uploaded_ids": [], "topics": []})
    uploaded_ids = set(riwayat.get("uploaded_ids", []))
    riwayat_topik = set(riwayat.get("topics", []))

    youtube = get_youtube_service()

    # 1. Indah memoderasi spam & membalas komentar penonton US setiap siklus
    moderasi_dan_balas_komentar(youtube, state)

    # 2. Cek kuota harian Lantai 2 (1 Shorts 90s + 1 YouTube Long 3.5m)
    target_mode = None
    if quota.get("shorts_count", 0) < 1:
        target_mode = "shorts"
    elif quota.get("long_count", 0) < 1:
        target_mode = "long"

    if target_mode is None:
        state["active_work"] = 0
        state["need_backup_link"] = False
        update_crew(state, "bos_jem", "Monitoring", "Kuota US (1 Long + 1 Shorts) tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    is_shorts = (target_mode == "shorts")
    label_mode = "Shorts 90s (9:16)" if is_shorts else "YouTube Long 3.5m (16:9)"
    tambah_log(state, f"Memulai shift produksi US Lantai 2 ({label_mode})...")

    try:
        data_naskah, _ = nana_riset_dan_naskah_us(is_shorts, riwayat_topik, state)
        file_video = bimo_render_video_us(data_naskah, is_shorts, state)

        if not file_video:
            tambah_log(state, "Bimo gagal menghasilkan file video.")
        else:
            vid_id, yt_url = dina_upload_youtube_us(youtube, file_video, data_naskah, is_shorts, state)
            uploaded_ids.add(vid_id)
            riwayat_topik.add(data_naskah["topic"])
            simpan_json(HISTORY_FILE, {
                "uploaded_ids": list(uploaded_ids)[-300:],
                "topics": list(riwayat_topik)[-200:]
            })

            if is_shorts:
                quota["shorts_count"] = quota.get("shorts_count", 0) + 1
            else:
                quota["long_count"] = quota.get("long_count", 0) + 1

            tambah_log(state, f"SUKSES TAYANG US: {data_naskah['youtube_title']} ({yt_url})")
            kirim_telegram(
                f"🇺🇸 <b>[LANTAI 2 — US MOTIVATION 3D TAYANG]</b>\n"
                f"• Format: {label_mode}\n"
                f"• Judul: {data_naskah['youtube_title']}\n"
                f"• Link: {yt_url}\n"
                f"• Kuota Hari Ini: Long {quota['long_count']}/1 • Shorts {quota['shorts_count']}/1"
            )

            # Hapus file mp4 lokal agar repo GitHub tidak bengkak ratusan MB
            if os.path.exists(file_video):
                os.remove(file_video)
    except Exception as e:
        tambah_log(state, f"Kendala produksi US Lantai 2: {e}")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
