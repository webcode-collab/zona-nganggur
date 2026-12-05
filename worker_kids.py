import os
import re
import json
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


def panggil_gemini(prompt_teks, timeout_sec=50):
    if not GEMINI_API_KEY:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt_teks}]}]}
    try:
        res = requests.post(url, json=payload, timeout=timeout_sec)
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
  "visual_metaphor": "Short description of a 3D visual metaphor matching this topic",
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
            "visual_metaphor": "Walking through midnight room, rainy city, and dawn horizon",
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


def bimo_tulis_kode_threejs(data_naskah, palet, is_shorts):
    """Bimo menulis kode JavaScript Three.js prosedural unik sesuai metafora topik."""
    topik = data_naskah.get("topic", "")
    metafora = data_naskah.get("visual_metaphor", "Cinematic 3D symbolic journey")
    segmen_ringkas = json.dumps(data_naskah.get("segments", [])[:6])
    aspect_hint = "vertical 9:16 portrait framing" if is_shorts else "wide 16:9 cinematic landscape framing"

    prompt_coder = f"""
You are an expert Three.js creative developer. Write custom procedural Three.js JavaScript code (compatible with Three.js r128) to visualize a symbolic 3D world for an American psychology/self-improvement video.
Topic: "{topik}"
Visual Metaphor: "{metafora}"
Camera Framing: {aspect_hint}
Sample segments: {segmen_ringkas}
Color palette hex: bg1={palet['bg1']}, bg2={palet['bg2']}, bg3={palet['bg3']}, accent={palet['accent']}, warm={palet['warm']}

Write ONLY valid raw JavaScript code (NO markdown fences, NO HTML tags, NO explanation) that defines TWO global functions:
1. `window.initCustomWorld(scene, camera)`:
   - Sets `scene.background = new THREE.Color({palet['bg1']})` and `scene.fog = new THREE.FogExp2({palet['bg1']}, 0.032)`.
   - Adds HemisphereLight, DirectionalLight, PointLights, and custom 3D meshes representing the visual metaphor (for example: glowing floating staircases, glass labyrinth pillars, lighthouse on a cliff, floating monoliths, glowing orbs, bridges, geometric trees, or reflective water planes).
   - Must NOT load external textures, fonts, or .glb files (strictly procedural THREE.BoxGeometry, SphereGeometry, CylinderGeometry, TorusGeometry, ConeGeometry, DodecahedronGeometry, PlaneGeometry, MeshStandardMaterial, MeshBasicMaterial).
   - Store created objects on `window._customState = {{ ... }}` so they can be animated smoothly.
2. `window.updateCustomWorld(t, progress, act, scene, camera)`:
   - Animates objects smoothly using `t` (elapsed seconds), `progress` (0.0 to 1.0), and `act` (1, 2, or 3).
   - Shifts atmosphere/lighting subtly across Act 1 (struggle/dark), Act 2 (insight/tension), and Act 3 (clarity/warmth using {palet['warm']}).
   - Smoothly moves `camera.position` and calls `camera.lookAt(...)` for cinematic motion.
   - Must never throw runtime errors.
"""
    kode_js = panggil_gemini(prompt_coder, timeout_sec=55)
    if not kode_js:
        return ""
    kode_js = re.sub(r"^```javascript|^```js|^```|```$", "", kode_js.strip(), flags=re.MULTILINE).strip()
    if "initCustomWorld" in kode_js and "updateCustomWorld" in kode_js:
        return kode_js
    return ""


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


def _bangun_html_threejs(html_path, width, height, total_dur, timeline, palet, is_shorts, custom_ai_js=""):
    timeline_json = json.dumps(timeline)
    font_size = 52 if is_shorts else 40
    bottom_pos = 250 if is_shorts else 72
    top_label_pos = 165 if is_shorts else 48
    cam_z = 6.8 if is_shorts else 6.4
    is_long_js = "false" if is_shorts else "true"

    html_code = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ overflow: hidden; background: #070b14; font-family: 'DejaVu Sans', 'Segoe UI', Arial, sans-serif; }}
  #wrap {{ width: {width}px; height: {height}px; position: relative; }}
  #hud-top {{
    position: absolute; top: {top_label_pos}px; left: 70px; right: 70px;
    display: flex; justify-content: space-between; align-items: center;
    color: #94a3b8; font-size: 22px; font-weight: 700; letter-spacing: 3px;
  }}
  #scene-tag {{
    background: rgba(15, 23, 42, 0.55); padding: 8px 18px; border-radius: 8px;
    border: 1px solid rgba(255,255,255,0.12); color: #e2e8f0;
  }}
  #battery-hud {{
    background: rgba(15, 23, 42, 0.55); padding: 8px 18px; border-radius: 8px;
    border: 1px solid rgba(255,255,255,0.12);
  }}
  #caption-wrap {{
    position: absolute; bottom: {bottom_pos}px; left: 90px; right: 90px; text-align: center;
  }}
  #caption {{
    display: inline-block; color: #f8fafc; font-size: {font_size}px; font-weight: 800;
    letter-spacing: 2px; line-height: 1.25; text-transform: uppercase;
    padding: 15px 30px; border-radius: 14px;
    background: rgba(15, 23, 42, 0.58);
    border: 1px solid rgba(255, 255, 255, 0.14);
    text-shadow: 0 4px 18px rgba(0, 0, 0, 0.88);
  }}
</style>
</head>
<body>
<div id="wrap">
  <div id="hud-top">
    <div id="scene-tag">CHAPTER I • REFLECTION</div>
    <div id="battery-hud">MENTAL ENERGY: <span id="pct">15%</span></div>
  </div>
  <div id="caption-wrap"><div id="caption">LOADING...</div></div>
</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script>
const TOTAL_DUR = {total_dur};
const TIMELINE = {timeline_json};
const IS_LONG_JOURNEY = {is_long_js};

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(42, {width} / {height}, 0.1, 140);
camera.position.set(0, 2.3, {cam_z});

const renderer = new THREE.WebGLRenderer({{ antialias: true, preserveDrawingBuffer: true }});
renderer.setSize({width}, {height});
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;
document.getElementById('wrap').appendChild(renderer.domElement);

// =========================================================
// MODE A: DUNIA 3D GENERATIF BUATAN AI (JIKA VALID)
// =========================================================
let useCustomAIWorld = false;
window.__aiWorldFailed = false;

try {{
{custom_ai_js}
  if (typeof window.initCustomWorld === 'function' && typeof window.updateCustomWorld === 'function') {{
    window.initCustomWorld(scene, camera);
    useCustomAIWorld = true;
  }}
}} catch (err) {{
  console.warn("AI custom world init failed, using built-in 3-environment world:", err);
  window.__aiWorldFailed = true;
  useCustomAIWorld = false;
}}

// =========================================================
// MODE B: FALLBACK 3 LINGKUNGAN (KAMAR -> KOTA HUJAN -> BUKIT FAJAR)
// =========================================================
const fallbackGroup = new THREE.Group();
fallbackGroup.visible = !useCustomAIWorld;
scene.add(fallbackGroup);

const cRoom = new THREE.Color({palet['bg1']});
const cCity = new THREE.Color(0x070b14);
const cDawn = new THREE.Color(0x2a1f3d);

const hemi = new THREE.HemisphereLight({palet['accent']}, 0x0f172a, 0.7);
fallbackGroup.add(hemi);

const keyLight = new THREE.DirectionalLight(0xffedd5, 1.5);
keyLight.position.set(5, 10, 6);
fallbackGroup.add(keyLight);

const rimLight = new THREE.DirectionalLight({palet['accent']}, 1.25);
rimLight.position.set(-5, 6, -6);
fallbackGroup.add(rimLight);

const character = new THREE.Group();
fallbackGroup.add(character);

const skinMat = new THREE.MeshStandardMaterial({{ color: 0xf1c27d, roughness: 0.5 }});
const coatMat = new THREE.MeshStandardMaterial({{ color: 0x334155, roughness: 0.6 }});
const pantsMat = new THREE.MeshStandardMaterial({{ color: 0x1e293b, roughness: 0.7 }});

const bodyPivot = new THREE.Group();
character.add(bodyPivot);

const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.30, 0.88, 20), coatMat);
torso.position.y = 1.28;
bodyPivot.add(torso);

const head = new THREE.Mesh(new THREE.SphereGeometry(0.32, 28, 28), skinMat);
head.position.y = 1.98;
bodyPivot.add(head);

const legLPivot = new THREE.Group();
legLPivot.position.set(-0.14, 0.85, 0);
const legLMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.08, 0.85, 14), pantsMat);
legLMesh.position.y = -0.425;
legLPivot.add(legLMesh);
bodyPivot.add(legLPivot);

const legRPivot = new THREE.Group();
legRPivot.position.set(0.14, 0.85, 0);
const legRMesh = legLMesh.clone();
legRPivot.add(legRMesh);
bodyPivot.add(legRPivot);

const armLPivot = new THREE.Group();
armLPivot.position.set(-0.34, 1.64, 0);
const armLMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.06, 0.72, 12), coatMat);
armLMesh.position.y = -0.34;
armLPivot.add(armLMesh);
bodyPivot.add(armLPivot);

const armRPivot = new THREE.Group();
armRPivot.position.set(0.34, 1.64, 0);
const armRMesh = armLMesh.clone();
armRPivot.add(armRMesh);
bodyPivot.add(armRPivot);

const phoneGroup = new THREE.Group();
const phoneMesh = new THREE.Mesh(
  new THREE.BoxGeometry(0.20, 0.36, 0.025),
  new THREE.MeshBasicMaterial({{ color: 0x38bdf8 }})
);
const phoneLight = new THREE.PointLight(0x38bdf8, 0, 4.0);
phoneLight.position.set(0, 0, 0.25);
phoneGroup.add(phoneMesh);
phoneGroup.add(phoneLight);
phoneGroup.position.set(-0.15, -0.58, 0.22);
phoneGroup.rotation.x = -0.7;
armRPivot.add(phoneGroup);

const batteryGroup = new THREE.Group();
batteryGroup.position.set(0, 2.75, 0);
fallbackGroup.add(batteryGroup);

const frameMat = new THREE.MeshStandardMaterial({{ color: 0x94a3b8, transparent: true, opacity: 0.38 }});
batteryGroup.add(new THREE.Mesh(new THREE.BoxGeometry(1.05, 0.46, 0.22), frameMat));
const cap = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.22, 0.18), frameMat);
cap.position.x = 0.58;
batteryGroup.add(cap);

const fillMat = new THREE.MeshStandardMaterial({{ color: 0xef4444, emissive: 0xef4444, emissiveIntensity: 0.85 }});
const batFill = new THREE.Mesh(new THREE.BoxGeometry(0.94, 0.35, 0.16), fillMat);
batteryGroup.add(batFill);

// Lingkungan 1: Kamar Malam
const envRoom = new THREE.Group();
fallbackGroup.add(envRoom);
const roomFloor = new THREE.Mesh(new THREE.BoxGeometry(40, 0.25, 8), new THREE.MeshStandardMaterial({{ color: 0x3b2618, roughness: 0.6 }}));
roomFloor.position.y = -0.125;
envRoom.add(roomFloor);
const roomBackWall = new THREE.Mesh(new THREE.BoxGeometry(40, 6.5, 0.25), new THREE.MeshStandardMaterial({{ color: 0x1e293b, roughness: 0.85 }}));
roomBackWall.position.set(0, 3.1, -3.5);
envRoom.add(roomBackWall);

const roomProps = [];
for (let x = -16; x <= 20; x += 9) {{
  const unit = new THREE.Group();
  unit.position.x = x;
  const winGlow = new THREE.Mesh(new THREE.PlaneGeometry(2.4, 2.6), new THREE.MeshBasicMaterial({{ color: 0x1d4ed8 }}));
  winGlow.position.set(0, 2.6, -3.35);
  unit.add(winGlow);
  const bedBase = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.55, 1.6), new THREE.MeshStandardMaterial({{ color: 0x0f172a }}));
  bedBase.position.set(3.2, 0.28, -2.3);
  unit.add(bedBase);
  const pillow = new THREE.Mesh(new THREE.BoxGeometry(0.65, 0.22, 1.1), new THREE.MeshStandardMaterial({{ color: 0xe2e8f0 }}));
  pillow.position.set(2.3, 0.62, -2.3);
  unit.add(pillow);
  envRoom.add(unit);
  roomProps.push(unit);
}}

// Lingkungan 2: Kota Hujan
const envCity = new THREE.Group();
envCity.visible = false;
fallbackGroup.add(envCity);
const road = new THREE.Mesh(new THREE.BoxGeometry(46, 0.25, 10), new THREE.MeshStandardMaterial({{ color: 0x111827, roughness: 0.35, metalness: 0.3 }}));
road.position.y = -0.125;
envCity.add(road);

const cityProps = [];
for (let x = -18; x <= 22; x += 5) {{
  const seg = new THREE.Group();
  seg.position.x = x;
  const dash = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.03, 0.22), new THREE.MeshBasicMaterial({{ color: 0xfacc15 }}));
  dash.position.set(0, 0.015, 1.4);
  seg.add(dash);
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.08, 4.4), new THREE.MeshStandardMaterial({{ color: 0x334155 }}));
  pole.position.set(0, 2.2, -2.6);
  seg.add(pole);
  const lampBulb = new THREE.Mesh(new THREE.SphereGeometry(0.18), new THREE.MeshBasicMaterial({{ color: 0xfef08a }}));
  lampBulb.position.set(0, 4.35, -2.1);
  seg.add(lampBulb);
  const bldgH = 6.5 + (Math.abs(x) % 4) * 2.2;
  const bldg = new THREE.Mesh(new THREE.BoxGeometry(3.8, bldgH, 2.5), new THREE.MeshStandardMaterial({{ color: 0x090d16 }}));
  bldg.position.set(0.8, bldgH / 2, -6.2);
  seg.add(bldg);
  envCity.add(seg);
  cityProps.push(seg);
}}

const rainCount = 420;
const rainGeo = new THREE.BufferGeometry();
const rainPos = new Float32Array(rainCount * 3);
for (let i = 0; i < rainCount; i++) {{
  rainPos[i * 3] = (Math.random() - 0.5) * 24;
  rainPos[i * 3 + 1] = Math.random() * 9;
  rainPos[i * 3 + 2] = (Math.random() - 0.5) * 10;
}}
rainGeo.setAttribute('position', new THREE.BufferAttribute(rainPos, 3));
const rainPoints = new THREE.Points(rainGeo, new THREE.PointsMaterial({{ color: 0x7dd3fc, size: 0.09, transparent: true, opacity: 0.75 }}));
envCity.add(rainPoints);

// Lingkungan 3: Bukit Fajar
const envHill = new THREE.Group();
envHill.visible = false;
fallbackGroup.add(envHill);
const meadow = new THREE.Mesh(new THREE.BoxGeometry(46, 0.3, 14), new THREE.MeshStandardMaterial({{ color: 0x166534, roughness: 0.85 }}));
meadow.position.y = -0.15;
envHill.add(meadow);
const pathTrail = new THREE.Mesh(new THREE.BoxGeometry(46, 0.04, 2.4), new THREE.MeshStandardMaterial({{ color: 0x78350f, roughness: 0.9 }}));
pathTrail.position.y = 0.01;
envHill.add(pathTrail);
const dawnSun = new THREE.Mesh(new THREE.SphereGeometry(2.6, 32, 32), new THREE.MeshBasicMaterial({{ color: 0xfde047 }}));
dawnSun.position.set(8.5, 2.2, -16);
envHill.add(dawnSun);

const hillProps = [];
for (let x = -18; x <= 22; x += 5.5) {{
  const item = new THREE.Group();
  item.position.x = x;
  const mound = new THREE.Mesh(new THREE.SphereGeometry(2.4, 20, 16), new THREE.MeshStandardMaterial({{ color: 0x15803d, roughness: 0.9 }}));
  mound.scale.set(1.5, 0.55, 1.2);
  mound.position.set(0, 0.2, -4.5);
  item.add(mound);
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.18, 1.4), new THREE.MeshStandardMaterial({{ color: 0x451a03 }}));
  trunk.position.set(1.5, 0.7, -2.5);
  item.add(trunk);
  const crown = new THREE.Mesh(new THREE.DodecahedronGeometry(0.95, 1), new THREE.MeshStandardMaterial({{ color: 0x22c55e, roughness: 0.7 }}));
  crown.position.set(1.5, 1.85, -2.5);
  item.add(crown);
  envHill.add(item);
  hillProps.push(item);
}}

// =========================================================
// RENDER LOOP DETERMINISTIK (DIPANGGIL PLAYWRIGHT PER FRAME)
// =========================================================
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

  // Jika kode AI aktif, jalankan updateCustomWorld(t, progress, act, scene, camera)
  if (useCustomAIWorld) {{
    try {{
      const actTitles = ["CHAPTER I • THE STRUGGLE", "CHAPTER II • THE INSIGHT", "CHAPTER III • THE RESET"];
      document.getElementById('scene-tag').innerText = actTitles[Math.min(2, Math.max(0, active.act - 1))];
      window.updateCustomWorld(t, progress, active.act, scene, camera);
      renderer.render(scene, camera);
      return;
    }} catch (err) {{
      console.warn("Runtime error in AI custom world, switching to fallback:", err);
      useCustomAIWorld = false;
      fallbackGroup.visible = true;
    }}
  }}

  // Fallback 3-Environment Journey
  fallbackGroup.visible = true;
  if (!scene.background) scene.background = cRoom.clone();
  if (!scene.fog) scene.fog = new THREE.FogExp2({palet['bg1']}, 0.036);

  const sx = Math.max(0.03, pct / 100);
  batFill.scale.x = sx;
  batFill.position.x = -0.47 * (1 - sx);
  if (pct <= 20) {{
    fillMat.color.setHex(0xef4444); fillMat.emissive.setHex(0xef4444);
  }} else if (pct < 70) {{
    fillMat.color.setHex(0xf59e0b); fillMat.emissive.setHex(0xf59e0b);
  }} else {{
    fillMat.color.setHex(0x22c55e); fillMat.emissive.setHex(0x22c55e);
  }}

  const walkSpeed = (active.act === 3) ? 4.8 : 3.6;
  const stride = Math.sin(t * walkSpeed);
  character.rotation.y = Math.PI / 2;
  bodyPivot.position.y = Math.abs(stride) * 0.055;
  legLPivot.rotation.x = stride * 0.55;
  legRPivot.rotation.x = -stride * 0.55;
  armLPivot.rotation.x = -stride * 0.45;

  batteryGroup.position.y = 2.75 + Math.sin(t * 2.5) * 0.06;
  batteryGroup.rotation.y = Math.sin(t * 0.8) * 0.25;

  const scrollSpeed = (active.act === 3) ? 1.8 : 1.4;
  const offset = (t * scrollSpeed);

  if (active.act === 1) {{
    document.getElementById('scene-tag').innerText = "CHAPTER I • MIDNIGHT ROOM";
    envRoom.visible = true; envCity.visible = false; envHill.visible = false;
    scene.background.lerp(cRoom, 0.15);
    scene.fog.color.copy(scene.background);
    keyLight.color.setHex(0x93c5fd); keyLight.intensity = 1.25;
    head.rotation.x = 0.22; phoneGroup.visible = false; phoneLight.intensity = 0;
    armRPivot.rotation.x = stride * 0.45;
    roomProps.forEach((u, idx) => {{ u.position.x = -16 + (((idx * 9 - offset) % 36 + 36) % 36); }});
  }} else if (active.act === 2) {{
    document.getElementById('scene-tag').innerText = "CHAPTER II • RAINY CITY";
    envRoom.visible = false; envCity.visible = true; envHill.visible = false;
    scene.background.lerp(cCity, 0.18);
    scene.fog.color.copy(scene.background);
    keyLight.color.setHex(0x60a5fa); keyLight.intensity = 0.75;
    head.rotation.x = 0.34; phoneGroup.visible = true;
    phoneLight.intensity = 2.4 + Math.sin(t * 10) * 0.35;
    armRPivot.rotation.x = -0.85 + Math.sin(t * 3) * 0.04;
    cityProps.forEach((seg, idx) => {{ seg.position.x = -18 + (((idx * 5 - offset) % 40 + 40) % 40); }});
    const rArr = rainGeo.attributes.position.array;
    for (let i = 0; i < rainCount; i++) {{
      rArr[i * 3 + 1] = ((9 - ((t * 9.5 + i * 0.37) % 9)));
      rArr[i * 3] = -12 + (((i * 0.73 - t * 2.5) % 24 + 24) % 24);
    }}
    rainGeo.attributes.position.needsUpdate = true;
  }} else {{
    document.getElementById('scene-tag').innerText = "CHAPTER III • DAWN HORIZON";
    envRoom.visible = false; envCity.visible = false; envHill.visible = true;
    scene.background.lerp(cDawn, 0.12);
    scene.fog.color.copy(scene.background);
    keyLight.color.setHex({palet['warm']}); keyLight.intensity = 2.15;
    const dawnProgress = Math.min(1, Math.max(0, (progress - 0.65) / 0.35));
    dawnSun.position.y = 1.6 + dawnProgress * 2.4;
    head.rotation.x = -0.06; phoneGroup.visible = false; phoneLight.intensity = 0;
    armRPivot.rotation.x = stride * 0.45;
    hillProps.forEach((item, idx) => {{ item.position.x = -18 + (((idx * 5.5 - offset) % 44 + 44) % 44); }});
  }}

  const camSway = Math.sin(t * 0.18) * 1.4;
  const camZoom = IS_LONG_JOURNEY ? ({cam_z} + Math.sin(t * 0.14) * 0.9) : {cam_z};
  camera.position.x = 0.6 + camSway;
  camera.position.y = 2.25 + Math.sin(t * 0.25) * 0.22;
  camera.position.z = camZoom;
  camera.lookAt(0.8, 1.55, 0);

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
    """Tahap 3 — Bimo menulis kode 3D Three.js custom & merender video dengan suara en-US."""
    label_mode = "Shorts 90s (9:16)" if mode_shorts else "YouTube Long 3.5m (16:9)"
    update_crew(state, "bimo", "Working", f"AI coding dunia 3D Three.js ({label_mode})...")
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    width = 1080 if mode_shorts else 1920
    height = 1920 if mode_shorts else 1080
    fps = 24

    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    tag = "shorts" if mode_shorts else "long"
    temp_audio = f"temp_us_{tag}_{ts}.mp3"
    temp_html = f"temp_us_{tag}_{ts}.html"
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"us_motivation_{tag}_{ts}.mp4"))

    palet = random.choice(PALET_ATMOSFER)
    custom_js = bimo_tulis_kode_threejs(data_naskah, palet, mode_shorts)
    mode_visual_info = "AI Custom 3D World" if custom_js else f"3-Env Journey [{palet['name']}]"
    update_crew(state, "bimo", "Working", f"Rendering {mode_visual_info}...")

    try:
        total_dur, timeline = asyncio.run(_buat_tts_dan_timeline(data_naskah["segments"], temp_audio))
        _bangun_html_threejs(temp_html, width, height, total_dur, timeline, palet, mode_shorts, custom_js)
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

    update_crew(state, "bimo", "Standby", f"Selesai render ({mode_visual_info})!")
    tambah_log(state, f"Bimo selesai merender video {label_mode} [{mode_visual_info}] ({total_dur:.1f}s).")
    return out_mp4


def dina_upload_youtube_us(youtube, file_path, data_naskah, mode_shorts, state):
    """Tahap 4 — Dina mengunggah video ke YouTube dengan target bahasa English (US)."""
    update_crew(state, "dina", "Working", "Mengunggah video ke pasar Amerika (en-US)...")
    body = {
        "snippet": {
            "title": data_naskah["youtube_title"][:95],
            "description": data_naskah["youtube_description"],
            "tags": data_naskah.get("tags", ["psychology", "selfimprovement", "motivation"]),
            "categoryId": "27",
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
        "bimo": {"name": "Bimo", "role": "AI Three.js Self-Coding Renderer", "division": "AI 3D World Generator & TTS en-US", "status": "Standby", "bubble": "Siap merakit dunia 3D Three.js"},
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

            if os.path.exists(file_video):
                os.remove(file_video)
    except Exception as e:
        tambah_log(state, f"Kendala produksi US Lantai 2: {e}")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
