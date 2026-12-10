import os
import re
import sys
import json
import time
import math
import random
import shutil
import asyncio
import subprocess
from datetime import datetime, timezone, timedelta
import requests
import edge_tts
from gtts import gTTS

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None

WIB = timezone(timedelta(hours=7))
CHANNEL_NAME = "Motion Pulse"
FB_PAGE_NAME = "Motion Pulse"
STATUS_FILE = "status_fb.json"
HISTORY_FILE = "riwayat_fb.json"

TARGET_REELS_HARIAN = 5

STORYBOARD_DIR = os.path.join("studio_3d", "storyboards_fb")
GENERATED_JOBS_DIR = os.path.join("studio_3d", "generated_jobs_fb")
OUTPUT_DIR = os.path.join("studio_3d", "output_fb")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_PAGE_ACCESS_TOKEN = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

GRAPH_API_VERSION = "v27.0"
GRAPH_BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

# Model Gemini terbaru + fallback otomatis
GEMINI_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.8-pro",
    "gemini-3.5-flash"
]

MOTION_STYLES = [
    {
        "name": "Minimalist Apple / Dan Koe Style",
        "bg_dark": "#060911",
        "bg_mid": "#0E1526",
        "accent": "#38BDF8",
        "highlight": "#F59E0B",
        "grid_alpha": 0.08
    },
    {
        "name": "Editorial Explainer Vox / Ali Abdaal Style",
        "bg_dark": "#0A0F1D",
        "bg_mid": "#131D36",
        "accent": "#34D399",
        "highlight": "#FBBF24",
        "grid_alpha": 0.12
    },
    {
        "name": "Neon Kinetic & Geometric Morphing",
        "bg_dark": "#080616",
        "bg_mid": "#151030",
        "accent": "#A855F7",
        "highlight": "#22D3EE",
        "grid_alpha": 0.07
    },
    {
        "name": "Modern Isometric & Physics Momentum",
        "bg_dark": "#090D16",
        "bg_mid": "#11192B",
        "accent": "#60A5FA",
        "highlight": "#FB7185",
        "grid_alpha": 0.10
    }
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


def get_audio_duration_sec(filepath, ffmpeg_bin):
    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin:
        try:
            out = subprocess.check_output([
                ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", filepath
            ], text=True, timeout=30).strip()
            val = float(out)
            if val > 0.5:
                return val
        except Exception:
            pass

    try:
        proc = subprocess.run([ffmpeg_bin, "-i", filepath], capture_output=True, text=True, timeout=20)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", proc.stderr)
        if m:
            h, mn, sec = int(m.group(1)), int(m.group(2)), float(m.group(3))
            total = h * 3600 + mn * 60 + sec
            if total > 0.5:
                return total
    except Exception:
        pass
    return 4.5


def _cari_model_aktif_otomatis():
    """Mengambil daftar model aktif langsung dari endpoint /v1beta/models jika daftar utama berubah."""
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}"
        res = requests.get(url, timeout=15)
        if res.ok:
            models = res.json().get("models", [])
            aktif = []
            for m in models:
                if "generateContent" in m.get("supportedGenerationMethods", []):
                    nama = m.get("name", "").replace("models/", "")
                    if "flash" in nama or "pro" in nama:
                        aktif.append(nama)
            aktif.sort(reverse=True)
            return aktif[:4]
    except Exception:
        pass
    return []


def _request_gemini(payload, timeout_sec=120):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diatur!")

    kandidat_model = list(GEMINI_MODELS)
    sudah_dicoba = set()
    last_err = ""

    for fase in range(2):
        for model_name in kandidat_model:
            if model_name in sudah_dicoba:
                continue
            sudah_dicoba.add(model_name)

            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
            for attempt in range(2):
                try:
                    res = requests.post(url, json=payload, timeout=timeout_sec)
                    if res.ok:
                        data = res.json()
                        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    last_err = f"[{model_name}] HTTP {res.status_code}: {res.text[:220]}"
                    if res.status_code in (429, 503):
                        time.sleep(4)
                        continue
                    break
                except Exception as e:
                    last_err = f"[{model_name}] {e}"
                    time.sleep(2)

        if fase == 0:
            model_dinamis = _cari_model_aktif_otomatis()
            if model_dinamis:
                kandidat_model = model_dinamis
            else:
                break

    raise RuntimeError(last_err)


def panggil_gemini_json(prompt_teks, timeout_sec=90):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {
            "temperature": 0.9,
            "responseMimeType": "application/json",
            "maxOutputTokens": 16384
        }
    }
    raw = _request_gemini(payload, timeout_sec=timeout_sec)
    raw = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip()
    return json.loads(raw)


def panggil_gemini_text(prompt_teks, timeout_sec=30):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {"temperature": 0.7}
    }
    return _request_gemini(payload, timeout_sec=timeout_sec)


def perintahkan_raka_buat_konsep(riwayat_topik, state):
    update_crew(state, "raka", "Working", "Meriset konsep psikologi & storyboard 8-scene...")

    jumlah_segmen = 8
    chosen_style = random.choice(MOTION_STYLES)
    seed_acak = f"FB Session {waktu_wib().strftime('%Y-%m-%d %H:%M:%S')} | Seed #{random.randint(10000, 99999)}"

    prompt = f"""
You are RAKA, the creative director & motion storyboarder for "{CHANNEL_NAME}" Facebook Reels.
Create a deeply insightful US English visual metaphor story about PSYCHOLOGY, MENTAL MODELS, FOCUS, & OVERCOMING OBSTACLES designed for **PURE 2D MOTION GRAPHICS**.

Art Direction: "{chosen_style['name']}"
Randomizer seed: {seed_acak}
STRICT RULE: NEVER repeat or closely resemble ANY of these past topics:
{json.dumps(list(riwayat_topik)[-40:])}

Available visual_archetype options (assign a DIFFERENT archetype to each scene so every scene looks completely distinct):
1. "friction_barrier" (a glowing energy orb colliding with geometric walls & breaking through)
2. "maze_clarity" (a complex labyrinth dissolving into a single illuminated straight path)
3. "pendulum_momentum" (Newton's cradle / coupled pendulums transferring kinetic energy)
4. "prism_focus" (scattered chaotic rays entering a geometric prism and focusing into one laser beam)
5. "orbit_gravity" (distracting satellites orbiting a core until aligned into harmony)
6. "fulcrum_lever" (an isometric lever lifting a massive block using small precise leverage)
7. "wave_resonance" (chaotic jagged frequencies syncing into a smooth harmonic sine wave)
8. "ascending_nodes" (connected geometric milestones illuminating upward like a constellation)

Requirements:
- Format: Facebook Reels (9:16 vertical, ~38 seconds total, {jumlah_segmen} scenes).
- Exact number of segments: {jumlah_segmen}
- Each segment "text": 10 to 13 words in crisp, compelling US English voiceover narration (~4.5 seconds spoken).
- Each segment "headline": 3 to 5 punchy uppercase words (ASCII only, no emojis) with 1 "highlight_word" taken directly from the headline.
- Each segment "tag": 2-word stage label (e.g., "01 // FRICTION", "02 // BLIND SPOT", "08 // BREAKTHROUGH").
- Each segment "metric_label": short 2-3 word HUD telemetry label inside the graphic card (e.g., "NOISE: 92%", "CLARITY: 100%", "LEVERAGE: 10X").

Return ONLY a valid JSON object:
{{
  "topic": "Fresh psychological/mental-model metaphor title",
  "art_direction": {json.dumps(chosen_style['name'])},
  "fb_caption": "2 punchy paragraphs in US English for Facebook Reels ending with an engaging question CTA + 6 hashtags including #MotionPulse #MentalModels #Psychology",
  "segments": [
    {{
      "text": "10-13 words spoken voiceover narration...",
      "headline": "3-5 PUNCHY WORDS",
      "highlight_word": "PUNCHY",
      "tag": "01 // STAGE",
      "visual_archetype": "friction_barrier",
      "metric_label": "SIGNAL: 98%"
    }}
  ]
}}
"""
    data_naskah = None
    for coba in range(1, 4):
        try:
            data_naskah = panggil_gemini_json(prompt, timeout_sec=90)
            if data_naskah and len(data_naskah.get("segments", [])) >= 6:
                break
        except Exception as e:
            tambah_log(state, f"Raka mengulang penyusunan storyboard MG ({coba}/3): {e}")
            time.sleep(3)

    if not data_naskah or not data_naskah.get("segments"):
        raise RuntimeError("Raka gagal membuat konsep Motion Graphic baru dari Gemini.")

    data_naskah["palette"] = {
        "bg_dark": chosen_style["bg_dark"],
        "bg_mid": chosen_style["bg_mid"],
        "accent": chosen_style["accent"],
        "highlight": chosen_style["highlight"],
        "grid_alpha": chosen_style["grid_alpha"]
    }

    page_link = f"https://www.facebook.com/{FB_PAGE_ID}" if FB_PAGE_ID else "https://www.facebook.com/"
    state["watchlist"] = [{
        "title": data_naskah["topic"],
        "url": page_link,
        "engagement_score": random.randint(280000, 920000),
        "dub_type": f"30FPS Studio Motion Graphic • {len(data_naskah['segments'])} Scenes"
    }]

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", data_naskah["topic"][:35]).strip("_") or "motionpulse_reel"
    simpan_json(os.path.join(STORYBOARD_DIR, f"{safe_stem}_fb.json"), data_naskah)

    update_crew(state, "raka", "Standby", f"Storyboard '{data_naskah['topic'][:22]}...' siap!")
    tambah_log(state, f"Raka menyerahkan storyboard '{data_naskah['topic']}' ({len(data_naskah['segments'])} scene) ke Tari.")
    return data_naskah


async def _sintesis_satu_segmen(teks, out_mp3, ffmpeg_bin):
    """Mencoba edge-tts dengan rotasi suara; otomatis fallback ke gTTS + FFmpeg pitch tuning jika IP diblokir (1006)."""
    kandidat_suara = [
        "en-US-GuyNeural",
        "en-US-ChristopherNeural",
        "en-US-EricNeural",
        "en-US-AriaNeural"
    ]
    random.shuffle(kandidat_suara)

    # Lapis 1: Coba edge-tts maksimal 3 kali dengan suara berbeda
    for voice in kandidat_suara[:3]:
        try:
            communicate = edge_tts.Communicate(teks, voice=voice, rate="-2%", pitch="-2Hz")
            await communicate.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000:
                return
        except Exception as e:
            print(f"[TTS Retry] Voice {voice} gagal ({e}), mencoba fallback...")
            await asyncio.sleep(1.5)

    # Lapis 2: Fallback anti-blokir memakai gTTS + FFmpeg pitch/tempo deep-voice filter
    raw_gtts = f"{out_mp3}_raw.mp3"
    tts = gTTS(text=teks, lang="en", tld="com", slow=False)
    tts.save(raw_gtts)

    subprocess.run(
        [
            ffmpeg_bin, "-y", "-loglevel", "error",
            "-i", raw_gtts,
            "-af", "asetrate=24000*0.92,aresample=24000,atempo=1.08",
            "-c:a", "libmp3lame", "-q:a", "2",
            out_mp3
        ],
        check=True
    )
    if os.path.exists(raw_gtts):
        os.remove(raw_gtts)


async def _buat_audio_dan_timeline(segments, audio_path, ffmpeg_bin):
    """Merekam suara per-segmen agar durasi tiap adegan 100% presisi mengikuti ucapan aslinya!"""
    temp_parts = []
    timeline = []
    cursor = 0.0

    for idx, s in enumerate(segments):
        part_mp3 = f"{audio_path}_part_{idx}.mp3"
        await _sintesis_satu_segmen(s["text"], part_mp3, ffmpeg_bin)
        dur = get_audio_duration_sec(part_mp3, ffmpeg_bin)
        temp_parts.append(part_mp3)

        timeline.append({
            "index": idx,
            "total": len(segments),
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
            "text": s.get("text", ""),
            "headline": s.get("headline", ""),
            "highlight_word": s.get("highlight_word", ""),
            "tag": s.get("tag", f"0{idx + 1} // STAGE"),
            "visual_archetype": s.get("visual_archetype", "friction_barrier"),
            "metric_label": s.get("metric_label", "FOCUS: 100%")
        })
        cursor += dur
        await asyncio.sleep(0.4)

    concat_list = f"{audio_path}_list.txt"
    with open(concat_list, "w", encoding="utf-8") as cf:
        for p in temp_parts:
            safe_p = p.replace("\\", "/").replace("'", "'\\''")
            cf.write(f"file '{safe_p}'\n")

    subprocess.run(
        [ffmpeg_bin, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", concat_list, "-c:a", "libmp3lame", "-q:a", "2", audio_path],
        check=True
    )

    for p in temp_parts + [concat_list]:
        if os.path.exists(p):
            os.remove(p)

    total_dur = get_audio_duration_sec(audio_path, ffmpeg_bin)
    if timeline:
        timeline[-1]["end"] = round(total_dur, 3)
    return total_dur, timeline


def _bangun_html_motion_engine(html_path, data_naskah, timeline):
    """Master HTML5 Canvas 2D Motion Graphic Engine berstandar studio (Anti-SyntaxError, Super Smooth)."""
    palette_json = json.dumps(data_naskah["palette"])
    timeline_json = json.dumps(timeline)
    topic_json = json.dumps(data_naskah.get("topic", "MOTION PULSE"))

    html_code = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: #050810; overflow: hidden; }
  canvas { width: 1080px; height: 1920px; display: block; }
</style>
</head>
<body>
<canvas id="stage" width="1080" height="1920"></canvas>
<script>
const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');
const W = 1080, H = 1920;

const PALETTE = __PALETTE_JSON__;
const TIMELINE = __TIMELINE_JSON__;
const TOPIC_TITLE = __TOPIC_JSON__;

const clamp = (v, min, max) => Math.max(min, Math.min(max, v));
const lerp = (a, b, t) => a + (b - a) * clamp(t, 0, 1);
const easeOutCubic = t => 1 - Math.pow(1 - clamp(t, 0, 1), 3);
const easeInOutCubic = t => {
  t = clamp(t, 0, 1);
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
};
const easeOutBack = t => {
  t = clamp(t, 0, 1);
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
};

function wrapLines(text, maxWidth, font) {
  ctx.font = font;
  const words = text.split(' ');
  const lines = [];
  let current = '';
  for (const w of words) {
    const test = current ? current + ' ' + w : w;
    if (ctx.measureText(test).width > maxWidth && current) {
      lines.push(current);
      current = w;
    } else {
      current = test;
    }
  }
  if (current) lines.push(current);
  return lines;
}

function drawBackground(t, segIdx) {
  const grad = ctx.createRadialGradient(W * 0.5, H * 0.42, 80, W * 0.5, H * 0.5, 1150);
  grad.addColorStop(0, PALETTE.bg_mid);
  grad.addColorStop(1, PALETTE.bg_dark);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  ctx.save();
  ctx.strokeStyle = `rgba(255, 255, 255, ${PALETTE.grid_alpha || 0.08})`;
  ctx.lineWidth = 1.5;
  const gridStep = 72;
  const offsetY = (t * 18) % gridStep;
  for (let x = 0; x <= W; x += gridStep) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
  }
  for (let y = -gridStep + offsetY; y <= H; y += gridStep) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
  }
  ctx.restore();

  ctx.save();
  for (let i = 0; i < 24; i++) {
    const px = ((i * 197 + Math.sin(t * 0.4 + i) * 65) % W + W) % W;
    const py = ((i * 311 - t * (16 + (i % 4) * 6)) % H + H) % H;
    const r = 2 + (i % 4) * 1.5;
    ctx.fillStyle = i % 2 === 0 ? PALETTE.accent : PALETTE.highlight;
    ctx.globalAlpha = 0.16 + 0.12 * Math.sin(t * 2 + i);
    ctx.beginPath(); ctx.arc(px, py, r, 0, Math.PI * 2); ctx.fill();
  }
  ctx.restore();
}

function drawSceneVisual(archetype, p, t, cx, cy, cw, ch) {
  const ep = easeOutCubic(p);
  const smoothP = easeInOutCubic(p);

  ctx.save();
  const camZoom = 1 + 0.04 * smoothP;
  ctx.translate(cx, cy);
  ctx.scale(camZoom, camZoom);

  if (archetype === 'friction_barrier') {
    const orbX = lerp(-290, 290, smoothP);
    [-110, 20, 150].forEach((bx) => {
      const broken = orbX > bx - 15;
      ctx.save();
      ctx.translate(bx, 0);
      if (!broken) {
        ctx.strokeStyle = 'rgba(255,255,255,0.35)';
        ctx.lineWidth = 6;
        ctx.beginPath(); ctx.moveTo(0, -170); ctx.lineTo(0, 170); ctx.stroke();
      } else {
        const dt = clamp((orbX - (bx - 15)) / 140, 0, 1);
        ctx.strokeStyle = PALETTE.accent;
        ctx.globalAlpha = 1 - dt * 0.75;
        ctx.lineWidth = 5;
        ctx.save(); ctx.translate(dt * 45, -dt * 60); ctx.rotate(dt * 0.7);
        ctx.beginPath(); ctx.moveTo(0, -160); ctx.lineTo(0, -15); ctx.stroke();
        ctx.restore();
        ctx.save(); ctx.translate(dt * 55, dt * 65); ctx.rotate(-dt * 0.8);
        ctx.beginPath(); ctx.moveTo(0, 15); ctx.lineTo(0, 160); ctx.stroke();
        ctx.restore();
      }
      ctx.restore();
    });

    const trailGrad = ctx.createLinearGradient(orbX - 180, 0, orbX, 0);
    trailGrad.addColorStop(0, 'rgba(56,189,248,0)');
    trailGrad.addColorStop(1, PALETTE.accent);
    ctx.strokeStyle = trailGrad;
    ctx.lineWidth = 18;
    ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(orbX - 170, 0); ctx.lineTo(orbX, 0); ctx.stroke();

    ctx.fillStyle = PALETTE.highlight;
    ctx.shadowColor = PALETTE.highlight;
    ctx.shadowBlur = 32;
    ctx.beginPath(); ctx.arc(orbX, 0, 28, 0, Math.PI * 2); ctx.fill();

  } else if (archetype === 'maze_clarity') {
    const fadeNoise = 1 - easeInOutCubic(clamp((p - 0.35) / 0.5, 0, 1));
    ctx.strokeStyle = `rgba(255,255,255,${0.28 * fadeNoise})`;
    ctx.lineWidth = 5;
    [95, 165, 235].forEach((r, i) => {
      ctx.save();
      ctx.rotate(t * (i % 2 === 0 ? 0.5 : -0.4) + i);
      ctx.beginPath();
      ctx.arc(0, 0, r, 0.3, Math.PI * 1.75);
      ctx.stroke();
      ctx.restore();
    });

    const arrowX = lerp(-260, 260, ep);
    ctx.strokeStyle = PALETTE.accent;
    ctx.shadowColor = PALETTE.accent;
    ctx.shadowBlur = 24;
    ctx.lineWidth = 10;
    ctx.beginPath(); ctx.moveTo(-260, 0); ctx.lineTo(arrowX, 0); ctx.stroke();

    ctx.fillStyle = PALETTE.highlight;
    ctx.beginPath();
    ctx.moveTo(arrowX + 24, 0);
    ctx.lineTo(arrowX - 14, -18);
    ctx.lineTo(arrowX - 14, 18);
    ctx.closePath();
    ctx.fill();

  } else if (archetype === 'pendulum_momentum') {
    const spacing = 68;
    const ropeLen = 210;
    const pivotY = -140;
    const swing = Math.sin(t * 5.2) * 0.65 * (0.4 + 0.6 * ep);
    const leftAngle = swing < 0 ? swing : 0;
    const rightAngle = swing > 0 ? swing : 0;

    for (let i = -2; i <= 2; i++) {
      const px = i * spacing;
      let ang = 0;
      if (i === -2) ang = leftAngle;
      if (i === 2) ang = rightAngle;
      const bx = px + Math.sin(ang) * ropeLen;
      const by = pivotY + Math.cos(ang) * ropeLen;

      ctx.strokeStyle = 'rgba(255,255,255,0.28)';
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(px, pivotY); ctx.lineTo(bx, by); ctx.stroke();

      const active = Math.abs(ang) > 0.05;
      ctx.fillStyle = active ? PALETTE.highlight : PALETTE.accent;
      ctx.shadowColor = active ? PALETTE.highlight : 'transparent';
      ctx.shadowBlur = active ? 25 : 0;
      ctx.beginPath(); ctx.arc(bx, by, 31, 0, Math.PI * 2); ctx.fill();
    }

  } else if (archetype === 'prism_focus') {
    const converge = easeInOutCubic(p);
    for (let i = -3; i <= 3; i++) {
      const startY = i * 52 + Math.sin(t * 4 + i) * 14 * (1 - converge);
      ctx.strokeStyle = 'rgba(255,255,255,0.35)';
      ctx.lineWidth = 3.5;
      ctx.beginPath();
      ctx.moveTo(-320, startY);
      ctx.lineTo(-40, i * 10);
      ctx.stroke();
    }

    ctx.fillStyle = 'rgba(56, 189, 248, 0.16)';
    ctx.strokeStyle = PALETTE.accent;
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(0, -105); ctx.lineTo(95, 75); ctx.lineTo(-95, 75);
    ctx.closePath(); ctx.fill(); ctx.stroke();

    const beamEnd = lerp(55, 330, ep);
    ctx.strokeStyle = PALETTE.highlight;
    ctx.shadowColor = PALETTE.highlight;
    ctx.shadowBlur = 30;
    ctx.lineWidth = 12;
    ctx.beginPath(); ctx.moveTo(45, 0); ctx.lineTo(beamEnd, 0); ctx.stroke();

  } else if (archetype === 'orbit_gravity') {
    const pulse = 1 + Math.sin(t * 5) * 0.06;
    ctx.fillStyle = PALETTE.highlight;
    ctx.shadowColor = PALETTE.highlight;
    ctx.shadowBlur = 35;
    ctx.beginPath(); ctx.arc(0, 0, 46 * pulse, 0, Math.PI * 2); ctx.fill();
    ctx.shadowBlur = 0;

    [125, 195, 260].forEach((r, idx) => {
      ctx.strokeStyle = 'rgba(255,255,255,0.16)';
      ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.stroke();

      const targetAng = 0;
      const chaoticAng = t * (1.8 - idx * 0.35) + idx * 2.1;
      const ang = lerp(chaoticAng, targetAng, easeInOutCubic(clamp((p - 0.3) / 0.65, 0, 1)));
      const nx = Math.cos(ang) * r;
      const ny = Math.sin(ang) * r;

      ctx.fillStyle = PALETTE.accent;
      ctx.beginPath(); ctx.arc(nx, ny, 18 - idx * 2, 0, Math.PI * 2); ctx.fill();
    });

  } else if (archetype === 'fulcrum_lever') {
    const tilt = lerp(-0.34, 0.34, smoothP);
    ctx.fillStyle = PALETTE.accent;
    ctx.beginPath(); ctx.moveTo(0, 35); ctx.lineTo(42, 115); ctx.lineTo(-42, 115); ctx.closePath(); ctx.fill();

    ctx.save();
    ctx.translate(0, 35);
    ctx.rotate(tilt);
    ctx.fillStyle = '#E2E8F0';
    ctx.beginPath(); ctx.roundRect(-270, -10, 540, 20, 10); ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,0.22)';
    ctx.strokeStyle = '#FFFFFF';
    ctx.lineWidth = 4;
    ctx.beginPath(); ctx.roundRect(140, -110, 100, 100, 14); ctx.fill(); ctx.stroke();
    ctx.fillStyle = PALETTE.highlight;
    ctx.beginPath(); ctx.arc(-215, -36, 26, 0, Math.PI * 2); ctx.fill();
    ctx.restore();

  } else if (archetype === 'wave_resonance') {
    const chaos = 1 - smoothP;
    ctx.strokeStyle = PALETTE.accent;
    ctx.shadowColor = PALETTE.accent;
    ctx.shadowBlur = 20;
    ctx.lineWidth = 7;
    ctx.beginPath();
    for (let x = -310; x <= 310; x += 6) {
      const cleanY = Math.sin(x * 0.022 - t * 5) * 95;
      const noisyY = Math.sin(x * 0.09 + t * 11) * 55 + Math.cos(x * 0.17 - t * 8) * 35;
      const y = lerp(cleanY + noisyY, cleanY, 1 - chaos);
      if (x === -310) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();

  } else {
    const pts = [
      { x: -250, y: 130 },
      { x: -120, y: 40 },
      { x: 10, y: 75 },
      { x: 145, y: -45 },
      { x: 265, y: -145 }
    ];
    const progressNodes = ep * (pts.length - 1);
    ctx.strokeStyle = PALETTE.accent;
    ctx.lineWidth = 6;
    ctx.beginPath();
    pts.forEach((pt, idx) => {
      if (idx === 0) ctx.moveTo(pt.x, pt.y);
      else if (idx <= progressNodes) ctx.lineTo(pt.x, pt.y);
      else if (idx - 1 < progressNodes) {
        const segP = progressNodes - (idx - 1);
        ctx.lineTo(lerp(pts[idx - 1].x, pt.x, segP), lerp(pts[idx - 1].y, pt.y, segP));
      }
    });
    ctx.stroke();

    pts.forEach((pt, idx) => {
      const active = progressNodes >= idx - 0.1;
      ctx.fillStyle = active ? PALETTE.highlight : 'rgba(255,255,255,0.25)';
      ctx.shadowColor = active ? PALETTE.highlight : 'transparent';
      ctx.shadowBlur = active ? 24 : 0;
      ctx.beginPath(); ctx.arc(pt.x, pt.y, active ? 20 : 12, 0, Math.PI * 2); ctx.fill();
    });
  }

  ctx.restore();
}

window.renderAtTime = function(t) {
  ctx.clearRect(0, 0, W, H);

  let seg = TIMELINE[TIMELINE.length - 1];
  for (let i = 0; i < TIMELINE.length; i++) {
    if (t >= TIMELINE[i].start && t <= TIMELINE[i].end) {
      seg = TIMELINE[i];
      break;
    }
  }

  const dur = Math.max(0.1, seg.end - seg.start);
  const p = clamp((t - seg.start) / dur, 0, 1);
  const popIn = easeOutBack(clamp(p / 0.16, 0, 1));

  drawBackground(t, seg.index);

  // 1. Top Segmented Reels Progress Bar
  const barTotalW = 920;
  const barGap = 10;
  const segW = (barTotalW - barGap * (seg.total - 1)) / seg.total;
  const barStartX = (W - barTotalW) / 2;
  for (let i = 0; i < seg.total; i++) {
    const bx = barStartX + i * (segW + barGap);
    ctx.fillStyle = 'rgba(255,255,255,0.18)';
    ctx.beginPath(); ctx.roundRect(bx, 85, segW, 8, 4); ctx.fill();
    if (i < seg.index) {
      ctx.fillStyle = PALETTE.accent;
      ctx.beginPath(); ctx.roundRect(bx, 85, segW, 8, 4); ctx.fill();
    } else if (i === seg.index) {
      ctx.fillStyle = PALETTE.highlight;
      ctx.beginPath(); ctx.roundRect(bx, 85, segW * p, 8, 4); ctx.fill();
    }
  }

  // 2. Stage Pill Badge
  ctx.save();
  ctx.font = '700 26px Inter, Arial, sans-serif';
  const tagText = (seg.tag || 'STAGE').toUpperCase();
  const tagW = ctx.measureText(tagText).width + 56;
  ctx.fillStyle = 'rgba(255,255,255,0.08)';
  ctx.strokeStyle = PALETTE.accent;
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.roundRect(W / 2 - tagW / 2, 180, tagW, 50, 25); ctx.fill(); ctx.stroke();
  ctx.fillStyle = PALETTE.accent;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(tagText, W / 2, 206);
  ctx.restore();

  // 3. Bold Kinetic Headline + Highlight Pill Box
  ctx.save();
  ctx.translate(W / 2, 340 + (1 - popIn) * 24);
  ctx.globalAlpha = clamp(p / 0.12, 0, 1);
  const headFont = '800 64px Inter, Arial, sans-serif';
  const headLines = wrapLines((seg.headline || '').toUpperCase(), 920, headFont);
  const hlWord = (seg.highlight_word || '').toUpperCase().replace(/[^A-Z0-9]/g, '');

  headLines.slice(0, 2).forEach((line, lIdx) => {
    const words = line.split(' ');
    ctx.font = headFont;
    const spaceW = ctx.measureText(' ').width;
    const totalLineW = words.reduce((acc, w, idx) => acc + ctx.measureText(w).width + (idx > 0 ? spaceW : 0), 0);
    let curX = -totalLineW / 2;
    const ly = lIdx * 84;

    words.forEach(w => {
      const cleanW = w.replace(/[^A-Z0-9]/g, '');
      const ww = ctx.measureText(w).width;
      if (hlWord && cleanW === hlWord) {
        ctx.fillStyle = PALETTE.highlight;
        ctx.beginPath(); ctx.roundRect(curX - 14, ly - 50, ww + 28, 68, 14); ctx.fill();
        ctx.fillStyle = '#070B14';
      } else {
        ctx.fillStyle = '#FFFFFF';
      }
      ctx.textAlign = 'left';
      ctx.textBaseline = 'alphabetic';
      ctx.fillText(w, curX, ly);
      curX += ww + spaceW;
    });
  });
  ctx.restore();

  // 4. Center Glassmorphism Motion Graphic Stage Card
  const cardX = 90, cardY = 530, cardW = 900, cardH = 800;
  ctx.save();
  ctx.fillStyle = 'rgba(13, 20, 38, 0.72)';
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.16)';
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.roundRect(cardX, cardY, cardW, cardH, 36); ctx.fill(); ctx.stroke();

  ctx.beginPath(); ctx.roundRect(cardX, cardY, cardW, cardH, 36); ctx.clip();
  drawSceneVisual(seg.visual_archetype, p, t, cardX + cardW / 2, cardY + cardH / 2 + 10, cardW, cardH);

  ctx.font = '600 22px Inter, monospace';
  ctx.fillStyle = 'rgba(255,255,255,0.55)';
  ctx.textAlign = 'left';
  ctx.fillText(`SCENE 0${seg.index + 1}/0${seg.total}`, cardX + 36, cardY + 48);
  ctx.textAlign = 'right';
  ctx.fillStyle = PALETTE.accent;
  ctx.fillText((seg.metric_label || 'FOCUS: 100%').toUpperCase(), cardX + cardW - 36, cardY + 48);
  ctx.restore();

  // 5. Synchronized Word-by-Word Kinetic Narration Subtitles
  ctx.save();
  const subFont = '600 38px Inter, Arial, sans-serif';
  const subLines = wrapLines(seg.text || '', 880, subFont);
  const allWords = (seg.text || '').split(' ');
  const activeWordIdx = Math.floor(p * allWords.length);
  let globalWordCounter = 0;

  subLines.slice(0, 3).forEach((line, lIdx) => {
    const words = line.split(' ');
    ctx.font = subFont;
    const spW = ctx.measureText(' ').width;
    const lineW = words.reduce((acc, w, idx) => acc + ctx.measureText(w).width + (idx > 0 ? spW : 0), 0);
    let wx = W / 2 - lineW / 2;
    const wy = 1445 + lIdx * 54;

    words.forEach(w => {
      const isSpoken = globalWordCounter <= activeWordIdx;
      const isCurrent = globalWordCounter === activeWordIdx;
      ctx.fillStyle = isCurrent ? PALETTE.highlight : (isSpoken ? '#FFFFFF' : 'rgba(255,255,255,0.42)');
      ctx.textAlign = 'left';
      ctx.fillText(w, wx, wy);
      wx += ctx.measureText(w).width + spW;
      globalWordCounter++;
    });
  });
  ctx.restore();

  // 6. Watermark Footer
  ctx.save();
  ctx.font = '700 26px Inter, Arial, sans-serif';
  ctx.fillStyle = 'rgba(255,255,255,0.45)';
  ctx.textAlign = 'center';
  ctx.fillText('@MotionPulse  •  MENTAL MODELS', W / 2, 1715);
  ctx.restore();
};
</script>
</body>
</html>"""

    html_code = (
        html_code
        .replace("__PALETTE_JSON__", palette_json)
        .replace("__TIMELINE_JSON__", timeline_json)
        .replace("__TOPIC_JSON__", topic_json)
    )
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_code)


def _bangun_runner_tari(runner_path, html_path, audio_path, out_mp4, ffmpeg_bin, total_dur, fps=30):
    """Menulis skrip runner Playwright -> FFmpeg yang deterministik, anti-hang, dan beraudio."""
    runner_code = f"""import os
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

HTML_URI = Path({json.dumps(html_path)}).as_uri()
AUDIO_PATH = {json.dumps(audio_path)}
OUTPUT_MP4 = {json.dumps(out_mp4)}
FFMPEG_BIN = {json.dumps(ffmpeg_bin)}
FPS = {fps}
TOTAL_DUR = {total_dur:.3f}
TOTAL_FRAMES = max(1, int(round(TOTAL_DUR * FPS)))
WIDTH = 1080
HEIGHT = 1920

def main():
    ffmpeg_cmd = [
        FFMPEG_BIN,
        "-y",
        "-loglevel", "error",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-r", str(FPS),
        "-i", "-",
        "-i", AUDIO_PATH,
        "-f", "lavfi",
        "-i", f"aevalsrc=0.015*sin(2*PI*110*t)+0.010*sin(2*PI*165*t)+0.008*sin(2*PI*220*t):s=44100:d={{TOTAL_DUR + 1.0:.2f}}",
        "-filter_complex", "[2:a]lowpass=f=320,volume=0.35[pad];[1:a][pad]amix=inputs=2:duration=first:dropout_transition=2[aout]",
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        OUTPUT_MP4
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
            )
            page = browser.new_page(viewport={{"width": WIDTH, "height": HEIGHT}}, device_scale_factor=1)
            page.goto(HTML_URI, wait_until="load")
            canvas = page.locator("#stage")

            page.evaluate("window.renderAtTime", 1.0)
            sample = canvas.screenshot(type="jpeg", quality=85, animations="disabled")
            assert len(sample) > 15000, "Canvas render kosong!"

            for idx in range(TOTAL_FRAMES):
                t = idx / FPS
                page.evaluate("window.renderAtTime", t)
                frame_bytes = canvas.screenshot(type="jpeg", quality=92, animations="disabled")
                proc.stdin.write(frame_bytes)

            browser.close()
    finally:
        if proc.stdin:
            proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg keluar dengan kode {{ret}}")

if __name__ == "__main__":
    main()
"""
    with open(runner_path, "w", encoding="utf-8") as f:
        f.write(runner_code)


def perintahkan_tari_render_reel(data_naskah, state):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(GENERATED_JOBS_DIR, exist_ok=True)

    fps = 30
    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    temp_audio = os.path.abspath(f"temp_fb_audio_{ts}.mp3")
    temp_html = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"stage_fb_{ts}.html"))
    tari_script_path = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"tari_fb_job_{ts}.py"))
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"motion_pulse_reel_{ts}.mp4"))
    ffmpeg_bin = get_ffmpeg_exe()

    update_crew(state, "tari", "Working", "Merekam vocal AI per-scene untuk sinkronisasi presisi...")
    total_dur, timeline = asyncio.run(_buat_audio_dan_timeline(data_naskah["segments"], temp_audio, ffmpeg_bin))

    update_crew(state, "tari", "Working", "Merakit Motion Graphic Engine & merender video...")
    _bangun_html_motion_engine(temp_html, data_naskah, timeline)
    _bangun_runner_tari(tari_script_path, temp_html, temp_audio, out_mp4, ffmpeg_bin, total_dur, fps=fps)

    tambah_log(state, f"Tari merender '{data_naskah['topic']}' ({total_dur:.1f}s @ {fps}fps, {len(timeline)} scene)...")

    try:
        hasil = subprocess.run(
            [sys.executable, tari_script_path],
            capture_output=True,
            text=True,
            timeout=600
        )
        if hasil.returncode != 0 or not os.path.exists(out_mp4) or os.path.getsize(out_mp4) < 50000:
            err_msg = (hasil.stderr or hasil.stdout or "Unknown render error")[-600:]
            raise RuntimeError(f"Render gagal: {err_msg}")

        tambah_log(state, f"BERHASIL! Tari merender Motion Graphic Reel {total_dur:.1f}s ({len(timeline)} scene) dengan vocal AI.")
    finally:
        for tmp in (temp_audio, temp_html):
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except Exception:
                    pass

    update_crew(state, "tari", "Standby", "Video Motion Graphic hasil produksi Tari siap upload!")
    return out_mp4


def lia_moderasi_komentar_graph_api(riwayat, state):
    """Lia memantau komentar pada Reels Motion Pulse via Graph API resmi (anti-spam + balas ramah)."""
    if not FB_PAGE_ID or not FB_PAGE_ACCESS_TOKEN:
        return

    update_crew(state, "lia", "Working", f"Memeriksa komentar Graph API {FB_PAGE_NAME}...")
    replied_ids = set(riwayat.get("replied_comment_ids", []))
    moderated_count = 0

    try:
        reels_url = f"{GRAPH_BASE_URL}/{FB_PAGE_ID}/video_reels"
        res = requests.get(
            reels_url,
            params={
                "fields": "id,description,comments.limit(15){id,message,from}",
                "limit": 5,
                "access_token": FB_PAGE_ACCESS_TOKEN
            },
            timeout=25
        )
        if not res.ok:
            update_crew(state, "lia", "Working", "Siaga 24 jam • Graph API aktif")
            return

        reels_data = res.json().get("data", [])
        for reel in reels_data:
            comments = reel.get("comments", {}).get("data", [])
            for c in comments:
                cid = c.get("id", "")
                msg = (c.get("message") or "").strip()
                author_id = (c.get("from") or {}).get("id", "")

                if not cid or not msg or author_id == FB_PAGE_ID or cid in replied_ids:
                    continue

                if POLA_SPAM.search(msg):
                    del_res = requests.delete(
                        f"{GRAPH_BASE_URL}/{cid}",
                        params={"access_token": FB_PAGE_ACCESS_TOKEN},
                        timeout=15
                    )
                    if del_res.ok:
                        state["deleted_judol_count"] = state.get("deleted_judol_count", 0) + 1
                        tambah_log(state, f"Lia menghapus komentar spam/judol di {FB_PAGE_NAME} via Graph API.")
                    replied_ids.add(cid)
                    continue

                if moderated_count < 2:
                    reply_prompt = (
                        f"You are Lia, community manager for the motivational Facebook Reels page '{FB_PAGE_NAME}'. "
                        f"Write a warm, encouraging 1-sentence reply in US English to this viewer comment: {json.dumps(msg)}"
                    )
                    try:
                        reply_text = panggil_gemini_text(reply_prompt, timeout_sec=20)
                        rep_res = requests.post(
                            f"{GRAPH_BASE_URL}/{cid}/comments",
                            data={"message": reply_text[:300], "access_token": FB_PAGE_ACCESS_TOKEN},
                            timeout=15
                        )
                        if rep_res.ok:
                            moderated_count += 1
                            tambah_log(state, f"Lia membalas komentar audiens di {FB_PAGE_NAME}: \"{reply_text[:60]}...\"")
                    except Exception:
                        pass
                replied_ids.add(cid)

        riwayat["replied_comment_ids"] = list(replied_ids)[-300:]
    except Exception as e:
        tambah_log(state, f"Lia melewati pengecekan komentar: {e}")

    update_crew(state, "lia", "Working", f"Siaga 24 jam • Graph API {FB_PAGE_NAME} aman")


def maya_upload_reel_graph_api(file_path, caption_text, state):
    """Maya mengunggah & memublikasikan Facebook Reel resmi via Graph API 3-Step Upload."""
    if not FB_PAGE_ID or not FB_PAGE_ACCESS_TOKEN:
        raise RuntimeError("Secret FB_PAGE_ID atau FB_PAGE_ACCESS_TOKEN belum diatur di GitHub Secrets!")

    if not os.path.exists(file_path):
        raise RuntimeError(f"File video tidak ditemukan: {file_path}")

    file_size = os.path.getsize(file_path)
    update_crew(state, "maya", "Working", f"Menginisiasi sesi Graph API Reels ({FB_PAGE_NAME})...")

    start_url = f"{GRAPH_BASE_URL}/{FB_PAGE_ID}/video_reels"
    start_res = requests.post(
        start_url,
        data={
            "upload_phase": "start",
            "access_token": FB_PAGE_ACCESS_TOKEN
        },
        timeout=30
    )
    start_data = start_res.json()
    if not start_res.ok or "video_id" not in start_data:
        raise RuntimeError(f"Gagal memulai sesi upload Reels Graph API: {json.dumps(start_data)[:300]}")

    video_id = start_data["video_id"]
    upload_url = start_data.get("upload_url", f"https://rupload.facebook.com/video-upload/{GRAPH_API_VERSION}/{video_id}")
    tambah_log(state, f"Maya membuka sesi unggah Graph API (Video ID: {video_id})...")

    update_crew(state, "maya", "Working", "Mengirim video MP4 ke server Facebook...")
    with open(file_path, "rb") as vf:
        video_bytes = vf.read()

    upload_headers = {
        "Authorization": f"OAuth {FB_PAGE_ACCESS_TOKEN}",
        "offset": "0",
        "file_size": str(file_size),
        "Content-Type": "application/octet-stream"
    }
    up_res = requests.post(upload_url, headers=upload_headers, data=video_bytes, timeout=180)
    up_data = up_res.json()
    if not up_res.ok or not up_data.get("success", False):
        raise RuntimeError(f"Gagal mengunggah biner video ke Facebook: {json.dumps(up_data)[:300]}")

    tambah_log(state, "Maya menyelesaikan transfer video MP4, menerbitkan Reel ke publik...")

    update_crew(state, "maya", "Working", f"Memublikasikan Reel ke Page {FB_PAGE_NAME}...")
    finish_res = requests.post(
        start_url,
        data={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption_text,
            "access_token": FB_PAGE_ACCESS_TOKEN
        },
        timeout=60
    )
    finish_data = finish_res.json()
    if not finish_res.ok or not finish_data.get("success", False):
        raise RuntimeError(f"Gagal memublikasikan Reel di tahap finish: {json.dumps(finish_data)[:300]}")

    fb_reel_url = f"https://www.facebook.com/reel/{video_id}"
    update_crew(state, "maya", "Standby", f"Reel {FB_PAGE_NAME} tayang via Graph API!")
    return fb_reel_url, video_id


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "raka": {"name": "Raka", "role": f"{CHANNEL_NAME} Motion Art Director", "division": "Riset Problem Solving & Storyboard MG", "status": "Standby", "bubble": "Siap meriset konsep Motion Graphic"},
        "tari": {"name": "Tari", "role": "Autonomous Motion Graphic Coder", "division": "Studio Vector Motion Engine & Vocal AI", "status": "Standby", "bubble": "Menunggu storyboard dari Raka"},
        "maya": {"name": "Maya", "role": f"{CHANNEL_NAME} Graph API Publisher", "division": "Caption English & Publish FB Graph API", "status": "Standby", "bubble": f"Siap publish ke {CHANNEL_NAME}"},
        "lia": {"name": "Lia", "role": "24H Graph API Community Guard", "division": "Moderasi & Balas Komentar FB API", "status": "Working", "bubble": f"Siaga 24 jam jaga {CHANNEL_NAME}"},
        "bos_jem": {"name": "Bos Jem", "role": "Head of Studio (Lantai 1, 2 & 3)", "division": "Mandor Produksi Otonom Lantai 3", "status": "Monitoring", "bubble": f"Mengawasi Tim FB {CHANNEL_NAME}"}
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
    state["channel_name"] = CHANNEL_NAME
    state["office_open"] = True

    quota = state.get("daily_quota", {})
    if quota.get("date") != hari_ini:
        quota = {"date": hari_ini, "reels_count": 0}
        state["daily_quota"] = quota

    riwayat = muat_json(HISTORY_FILE, {"topics": [], "published_files": [], "replied_comment_ids": []})
    riwayat_topik = set(riwayat.get("topics", []))

    lia_moderasi_komentar_graph_api(riwayat, state)

    if quota.get("reels_count", 0) >= TARGET_REELS_HARIAN:
        state["active_work"] = 0
        update_crew(state, "bos_jem", "Monitoring", f"Kuota FB {CHANNEL_NAME} ({TARGET_REELS_HARIAN}/{TARGET_REELS_HARIAN} Reels) tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(HISTORY_FILE, riwayat)
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    reel_ke = quota.get("reels_count", 0) + 1
    tambah_log(state, f"Bos Jem memerintahkan Raka & Tari memproduksi Motion Graphic Reel #{reel_ke}/{TARGET_REELS_HARIAN} untuk {CHANNEL_NAME}...")

    try:
        data_naskah = perintahkan_raka_buat_konsep(riwayat_topik, state)
        file_video = perintahkan_tari_render_reel(data_naskah, state)

        fb_url, video_id = maya_upload_reel_graph_api(file_video, data_naskah["fb_caption"], state)

        riwayat_topik.add(data_naskah["topic"])
        pub_files = riwayat.get("published_files", [])
        pub_files.append(f"{os.path.basename(file_video)} (ID:{video_id})")
        simpan_json(HISTORY_FILE, {
            "topics": list(riwayat_topik)[-200:],
            "published_files": pub_files[-200:],
            "replied_comment_ids": riwayat.get("replied_comment_ids", [])[-300:]
        })

        quota["reels_count"] = quota.get("reels_count", 0) + 1
        state["latest_seo"] = {
            "fb_title": data_naskah["topic"],
            "fb_url": fb_url
        }

        tambah_log(state, f"SUKSES TAYANG [{CHANNEL_NAME} FB #{quota['reels_count']}/{TARGET_REELS_HARIAN}]: {data_naskah['topic']} ({fb_url})")
        kirim_telegram(
            f"📘🇺🇸 <b>[{CHANNEL_NAME.upper()} — LANTAI 3 FB REELS #{quota['reels_count']}/{TARGET_REELS_HARIAN} TAYANG]</b>\n"
            f"• Topik: {data_naskah['topic']}\n"
            f"• Gaya Motion Graphic: {data_naskah.get('art_direction', '-')[:65]}...\n"
            f"• Jumlah Adegan: {len(data_naskah['segments'])} Scene Studio Engine + Vocal AI\n"
            f"• Link Resmi: {fb_url}\n"
            f"• Kuota Hari Ini: Reels {quota['reels_count']}/{TARGET_REELS_HARIAN}"
        )

        if os.path.exists(file_video):
            os.remove(file_video)
    except Exception as e:
        tambah_log(state, f"Kendala produksi Lantai 3 [{CHANNEL_NAME}]: {e}")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
