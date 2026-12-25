import os
import json
import time
import math
import base64
import asyncio
import subprocess
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta
from playwright.async_api import async_playwright

# ==============================================================================
# KONFIGURASI UTAMA (720x1280 @ 30fps - Pure Visual Minimalist Storytelling)
# ==============================================================================
WIDTH = 720
HEIGHT = 1280
FPS = 30
WIB = timezone(timedelta(hours=7))

FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_ACCESS_TOKEN = os.environ.get("FB_ACCESS_TOKEN", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

HISTORY_FILE = "riwayat_nasihat.json"
STATUS_FILE = "status_nasihat.json"


def log(msg):
    print(msg, flush=True)


def build_url(*parts):
    return "/".join(p.strip("/") for p in parts)


# ==============================================================================
# 1. MANAJEMEN JADWAL PRIME TIME WIB & ANTI-DUPLIKAT
# ==============================================================================
def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def cek_jadwal_wib(now_wib):
    jam = now_wib.hour
    tgl = now_wib.strftime("%Y-%m-%d")

    if 5 <= jam < 10:
        return f"{tgl}_shift1_0700", "pagi_aktivitas", "07:00 WIB"
    elif 10 <= jam < 16:
        return f"{tgl}_shift2_1200", "siang_istirahat", "12:00 WIB"
    else:
        return f"{tgl}_shift3_1800", "sore_pulang", "18:00 WIB"


def deteksi_model_terupdate():
    ditemukan = []
    kata_terlarang = (
        "tts", "audio", "image", "vision", "embedding", "aqa",
        "imagen", "veo", "gemma", "robotics", "computer-use", "1.0", "1.5"
    )
    for api_ver in ("v1beta", "v1"):
        try:
            url = build_url("https://generativelanguage.googleapis.com", api_ver, f"models?key={GEMINI_API_KEY}")
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for m in data.get("models", []):
                    methods = m.get("supportedGenerationMethods", [])
                    name = m.get("name", "").replace("models/", "")
                    lower_name = name.lower()
                    if (
                        "generateContent" in methods
                        and "gemini" in lower_name
                        and not any(bad in lower_name for bad in kata_terlarang)
                    ):
                        item = (api_ver, name)
                        if item not in ditemukan:
                            ditemukan.append(item)
        except Exception:
            pass

    def skor_versi(item):
        ver, nama = item
        skor = 0
        if "gemini-3" in nama:
            skor += 100
        elif "gemini-2.5" in nama:
            skor += 80
        elif "gemini-2.0" in nama:
            skor += 50
        if "flash" in nama and "lite" not in nama:
            skor += 15
        elif "pro" in nama:
            skor += 12
        if ver == "v1beta":
            skor += 2
        return -skor

    ditemukan.sort(key=skor_versi)
    if ditemukan:
        log(f"[AI Discovery] Model terupdate aktif: {[f'{v}/{m}' for v, m in ditemukan[:6]]}")
    return ditemukan


def call_gemini(prompt, temperature=0.98):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diset di GitHub Secrets!")

    daftar_kandidat = [
        ("v1beta", "gemini-3-flash-preview"),
        ("v1beta", "gemini-2.5-flash"),
        ("v1", "gemini-2.5-flash"),
        ("v1beta", "gemini-2.5-pro"),
        ("v1beta", "gemini-2.5-flash-lite"),
        ("v1beta", "gemini-2.0-flash"),
    ]

    last_err = None
    sudah_discovery = False
    idx = 0

    while idx < len(daftar_kandidat):
        api_ver, model = daftar_kandidat[idx]
        idx += 1
        url = build_url("https://generativelanguage.googleapis.com", api_ver, "models", f"{model}:generateContent?key={GEMINI_API_KEY}")
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature}
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})

        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                log(f"[Gemini Brain] Menggunakan model: {api_ver}/{model}")
                return res["candidates"][0]["content"]["parts"][0]["text"].strip()
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code} ({api_ver}/{model})"
            if e.code in (429, 503):
                time.sleep(2)
        except Exception as e:
            last_err = str(e)

        if idx == len(daftar_kandidat) and not sudah_discovery:
            sudah_discovery = True
            for item in deteksi_model_terupdate():
                if item not in daftar_kandidat:
                    daftar_kandidat.append(item)

    raise RuntimeError(f"Semua model Gemini gagal dipanggil. Error terakhir: {last_err}")


# ==============================================================================
# 2. SELF-RISET FYP (ZERO TEMPLATE) + FULL SELF-CODING ANIMASI SMOOTH
# ==============================================================================
def riset_ide_dan_storyboard(slot_tema, history):
    riwayat_judul = history.get("used_titles", [])[-60:]
    riwayat_topik = history.get("recent_topics", [])[-30:]
    riwayat_metafora = history.get("recent_metaphors", [])[-25:]

    konteks_waktu = {
        "pagi_aktivitas": "audiens Indonesia yang baru bangun atau sedang bersiap berangkat kerja/kuliah di pagi hari",
        "siang_istirahat": "audiens Indonesia yang sedang istirahat siang dan butuh jeda refleksi singkat",
        "sore_pulang": "audiens Indonesia yang baru selesai bekerja/kuliah di sore hari dan sedang lelah atau merenung"
    }[slot_tema]

    prompt = f"""Kamu adalah Penulis Storytelling Viral (FYP) sekaligus Senior Creative Coder HTML5 Canvas 2D Indonesia.

KONSEP VIDEO:
- Video **TANPA SUARA MANUSIA** (hanya musik piano/ambient pelan). Visual, teks singkat di layar, dan gerakan animasi yang bercerita.
- Durasi total ideal: **36 sampai 46 detik**, *slow-paced*, emosional, menenangkan, dan bikin orang berhenti scroll / merasa relate / ingin share.
- Gaya visual: Minimalist 2D Storytelling di kanvas vertikal 720x1280. Karakter cukup **stick-figure putih/bersih** dengan gerakan smooth.

TUGAS 1 — RISET MANDIRI (ZERO TEMPLATE, CARI YANG PALING FYP):
Target penonton saat ini: {konteks_waktu}.
Lakukan riset mandiri di dalam pikiranmu untuk menemukan **1 insight/fenomena kehidupan nyata yang sunyi, jarang dibahas, tapi sangat menampar hati dan berpotensi FYP**.
Bebas pilih sudut pandang apa saja (hubungan, keluarga, orang tua, pertemanan, uang, lelah bekerja, ekspektasi diri, waktu, dll.).
- DILARANG mengulang atau memparafrase judul ini: {json.dumps(riwayat_judul, ensure_ascii=False)}.
- DILARANG mengulang topik ini: {json.dumps(riwayat_topik, ensure_ascii=False)}.
- DILARANG mengulang metafora visual ini: {json.dumps(riwayat_metafora, ensure_ascii=False)}.

TUGAS 2 — STRUKTUR ADEGAN (5 sampai 7 scene, durasi per scene 5.5 - 8.0 detik):
- Tiap scene punya `teks_atas`: **1 kalimat pendek yang tajam & mudah dibaca** (maksimal 8-12 kata).
- Gunakan `highlight_words` (1-2 kata kunci) untuk diwarnai aksen hangat.
- Adegan terakhir harus meninggalkan kesan mendalam + ajakan halus di `cta_bawah` (misal: "Kirim ke orang yang sedang kamu ingat." atau kosongkan jika lebih cocok diam).

TUGAS 3 — FULL SELF-CODING `scene_js` (WAJIB SMOOTH & BEDA SETIAP VIDEO):
- Ukuran kanvas: `W = 720`, `H = 1280`.
- Area aman teks atas: `y < 330` (biarkan relatif gelap/bersih).
- Area utama animasi: `y = 350` sampai `y = 1120`.
- Untuk SETIAP scene, tulis **18 - 40 baris JavaScript Canvas 2D murni** yang melukis seluruh latar, metafora visual, perubahan atmosfer, dan karakter stick-figure.
- **WAJIB SMOOTH & TIDAK KAKU**:
  - Gunakan `easeInOut(localP)` atau `lerp(a, b, easeInOut(localP))` untuk perpindahan posisi/skala.
  - Gunakan `Math.sin(t * ...)` dan `Math.cos(t * ...)` untuk gerakan organik (mengambang, bernapas, angin, awan, ombak, cahaya berdenyut).
- Variabel tersedia: `ctx`, `W`, `H`, `t` (detik global), `localP` (0.0 sampai 1.0), `ACCENT` (hex warna).
- Helper bawaan yang siap kamu panggil di dalam `scene_js`:
  - `lerp(a, b, p)`, `easeInOut(p)`
  - `drawStickFigure(ctx, x, y, scale, pose, color, t, label)` -> pose: `'stand' | 'walk' | 'sit' | 'hold' | 'tired' | 'wave' | 'reach'` (gerakan tangan, kepala, dan langkah sudah otomatis smooth pakai `t`)
  - `drawSpeechBubble(ctx, x, y, text, align, alpha)` -> align: `'left' | 'right' | 'center'`
  - `drawLabelTag(ctx, x, y, text, bgColor, textColor, alpha)` -> tag beban/objek (contoh: `'TAGIHAN'`, `'LELAH'`, `'MIMPI'`)
  - `drawRain(ctx, t, count, color)`
  - `drawStars(ctx, t, count)`
  - `drawSoftGlow(ctx, x, y, radius, rgbaColor)`
- DILARANG menulis tag HTML, markdown, atau deklarasi `function`. Tulis perintah gambar langsung saja.

Balas HANYA JSON valid (tanpa ```json):
{{
  "judul": "Judul puitis 3-5 kata",
  "topik_riset": "Ringkasan 1 kalimat insight kehidupan nyata yang ditemukan",
  "metafora_utama": "nama singkat metafora visual unik (2-4 kata)",
  "accent_color": "#F4C95D",
  "cta_bawah": "Ajakan share singkat di akhir atau string kosong",
  "caption_fb": "Caption Facebook Reels 2 baris yang hangat + 4 hashtag relevan",
  "scenes": [
    {{
      "durasi": 6.5,
      "teks_atas": "1 kalimat pendek yang tajam dan emosional.",
      "highlight_words": ["kata kunci"],
      "scene_js": "18-40 baris JS Canvas 2D murni yang smooth"
    }}
  ]
}}"""

    raw = call_gemini(prompt, temperature=0.98)
    raw = raw.replace("```json", "").replace("```", "").strip()
    s_idx, e_idx = raw.find("{"), raw.rfind("}")
    if s_idx != -1 and e_idx != -1:
        raw = raw[s_idx:e_idx + 1]
    data = json.loads(raw)
    data.setdefault("topik_riset", data.get("judul", ""))
    data.setdefault("metafora_utama", "metafora_bebas")
    data.setdefault("accent_color", "#F4C95D")
    data.setdefault("cta_bawah", "")

    scenes = data.get("scenes", [])
    if len(scenes) < 4:
        raise RuntimeError("Jumlah scene dari Gemini terlalu sedikit.")

    # Hitung timeline otomatis dari durasi tiap scene
    cur_t = 0.0
    scene_timings = []
    for idx, sc in enumerate(scenes):
        dur = float(sc.get("durasi", 6.5))
        dur = max(4.5, min(9.5, dur))
        scene_timings.append({
            "index": idx,
            "start": cur_t,
            "end": cur_t + dur,
            "durasi": dur,
            "teks_atas": str(sc.get("teks_atas", "")).strip(),
            "highlights": [h.lower() for h in sc.get("highlight_words", []) if h],
            "scene_js": str(sc.get("scene_js", "") or "")
        })
        cur_t += dur

    log(f"[Self-Riset AI] '{data['judul']}' | Metafora: {data['metafora_utama']} | {len(scene_timings)} scenes | {cur_t:.1f} dtk")
    return data, cur_t, scene_timings


# ==============================================================================
# 3. MUSIK STUDIO: AMBIENT PIANO & PAD LEMBUT (TANPA SUARA MANUSIA)
# ==============================================================================
def buat_musik_ambient(durasi, out_wav="bgm.wav"):
    d = durasi + 1.0
    pad = (
        "0.16*sin(2*PI*t*(if(lt(mod(t,20),5),220.00,if(lt(mod(t,20),10),174.61,if(lt(mod(t,20),15),261.63,196.00))))) + "
        "0.12*sin(2*PI*t*(if(lt(mod(t,20),5),261.63,if(lt(mod(t,20),10),220.00,if(lt(mod(t,20),15),329.63,246.94))))) + "
        "0.08*sin(2*PI*t*(if(lt(mod(t,20),5),329.63,if(lt(mod(t,20),10),261.63,if(lt(mod(t,20),15),392.00,293.66)))))"
    )
    arp = (
        "0.18*sin(2*PI*t*(if(lt(mod(t,5),1.25),440.00,if(lt(mod(t,5),2.5),523.25,if(lt(mod(t,5),3.75),659.25,523.25)))))*"
        "exp(-1.15*mod(t,1.25))"
    )
    bass = (
        "0.15*sin(2*PI*t*(if(lt(mod(t,20),5),110.00,if(lt(mod(t,20),10),87.31,if(lt(mod(t,20),15),130.81,98.00)))))"
    )
    expr = f"({pad}) + ({arp}) + ({bass})"
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", f"aevalsrc='{expr}':s=44100:d={d}",
        "-af", f"lowpass=f=820,aecho=0.82:0.88:95:0.46,afade=t=in:st=0:d=2.0,afade=t=out:st={max(0.5, d-3.0)}:d=3.0,volume=0.68",
        out_wav
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    log("[Musik Studio] Ambient piano & pad lembut selesai dibuat.")


# ==============================================================================
# 4. MESIN LUKIS HTML5: SMOOTH HELPER + FULL SELF-CODING SCENE
# ==============================================================================
def build_html(storyboard, durasi, scene_timings):
    scenes_json = json.dumps(scene_timings, ensure_ascii=False)
    accent_json = json.dumps(storyboard.get("accent_color", "#F4C95D"), ensure_ascii=False)
    cta_json = json.dumps(storyboard.get("cta_bawah", ""), ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden; background: #0b111a; }}
canvas {{ display: block; width: {WIDTH}px; height: {HEIGHT}px; }}
</style>
</head>
<body>
<canvas id="stage" width="{WIDTH}" height="{HEIGHT}"></canvas>
<script>
const W = {WIDTH}, H = {HEIGHT};
const DURATION = {durasi:.3f};
const SCENES = {scenes_json};
const ACCENT = {accent_json};
const CTA_BAWAH = {cta_json};

const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');

function lerp(a, b, p) {{
  p = Math.max(0, Math.min(1, p));
  return a + (b - a) * p;
}}

function easeInOut(p) {{
  p = Math.max(0, Math.min(1, p));
  return p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
}}

function drawSoftGlow(ctx, x, y, radius, rgbaColor) {{
  const g = ctx.createRadialGradient(x, y, 4, x, y, Math.max(10, radius));
  g.addColorStop(0, rgbaColor || 'rgba(244, 201, 93, 0.35)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(x, y, Math.max(10, radius), 0, Math.PI * 2);
  ctx.fill();
}}

function drawStars(ctx, t, count = 36) {{
  ctx.save();
  for (let i = 0; i < count; i++) {{
    const sx = ((i * 173) % (W - 40)) + 20;
    const sy = ((i * 97) % 520) + 30;
    const a = 0.20 + 0.52 * (0.5 + 0.5 * Math.sin(t * 1.1 + i * 1.7));
    const r = (i % 3 === 0) ? 2.2 : 1.3;
    ctx.fillStyle = `rgba(255, 248, 225, ${{a}})`;
    ctx.beginPath();
    ctx.arc(sx, sy, r, 0, Math.PI * 2);
    ctx.fill();
  }}
  ctx.restore();
}}

function drawRain(ctx, t, count = 48, color = 'rgba(185, 215, 245, 0.30)') {{
  ctx.save();
  ctx.strokeStyle = color;
  ctx.lineWidth = 1.6;
  ctx.lineCap = 'round';
  for (let i = 0; i < count; i++) {{
    const rx = ((i * 97 + t * 48) % (W + 100)) - 50;
    const ry = ((i * 131 + t * 380) % (H + 120)) - 60;
    ctx.beginPath();
    ctx.moveTo(rx, ry);
    ctx.lineTo(rx - 9, ry + 28);
    ctx.stroke();
  }}
  ctx.restore();
}}

function drawLabelTag(ctx, x, y, text, bgColor = 'rgba(18,24,34,0.86)', textColor = '#F8FAFC', alpha = 1.0) {{
  if (!text || alpha <= 0.01) return;
  ctx.save();
  ctx.globalAlpha *= Math.max(0, Math.min(1, alpha));
  ctx.font = 'bold 18px sans-serif';
  const tw = ctx.measureText(text).width;
  const pw = tw + 24, ph = 34;
  ctx.fillStyle = bgColor;
  ctx.strokeStyle = 'rgba(255,255,255,0.24)';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.roundRect(x - pw / 2, y - ph / 2, pw, ph, 9);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = textColor;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, x, y + 1);
  ctx.restore();
}}

function drawSpeechBubble(ctx, x, y, text, align = 'center', alpha = 1.0) {{
  if (!text || alpha <= 0.01) return;
  ctx.save();
  ctx.globalAlpha *= Math.max(0, Math.min(1, alpha));
  ctx.font = '600 20px sans-serif';
  const tw = ctx.measureText(text).width;
  const pw = Math.min(380, tw + 36), ph = 48;
  let bx = x - pw / 2;
  if (align === 'left') bx = x;
  if (align === 'right') bx = x - pw;
  const by = y - ph;

  ctx.fillStyle = 'rgba(250, 248, 242, 0.94)';
  ctx.strokeStyle = 'rgba(28, 34, 44, 0.22)';
  ctx.lineWidth = 1.8;
  ctx.beginPath();
  ctx.roundRect(bx, by, pw, ph, 14);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = 'rgba(250, 248, 242, 0.94)';
  ctx.beginPath();
  ctx.moveTo(x - 8, by + ph);
  ctx.lineTo(x + 8, by + ph);
  ctx.lineTo(x, by + ph + 10);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = '#1d2430';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, bx + pw / 2, by + ph / 2 + 1);
  ctx.restore();
}}

// Stick-figure smooth & organik menggunakan waktu t
function drawStickFigure(ctx, x, y, scale = 1, pose = 'stand', color = '#F1F5F9', t = 0, label = '') {{
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = 5.2;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  const breath = Math.sin(t * 2.2) * 2.2;
  const sway = Math.sin(t * 1.4) * 3.0;
  const walk = Math.sin(t * 4.6);

  // kepala dengan napas halus
  const headX = pose === 'tired' ? 8 + sway * 0.4 : sway * 0.5;
  const headY = (pose === 'tired' ? -102 : -110) + breath * 0.7;
  ctx.beginPath();
  ctx.arc(headX, headY, 18, 0, Math.PI * 2);
  ctx.stroke();

  // badan
  const neckY = headY + 18;
  const hipY = -40 + breath * 0.3;
  ctx.beginPath();
  if (pose === 'tired' || pose === 'sit') {{
    ctx.moveTo(headX - 2, neckY);
    ctx.quadraticCurveTo(10 + sway * 0.4, (neckY + hipY) / 2, 2, hipY);
  }} else {{
    ctx.moveTo(headX * 0.5, neckY);
    ctx.lineTo(0, hipY);
  }}
  ctx.stroke();

  // kaki
  ctx.beginPath();
  if (pose === 'sit') {{
    ctx.moveTo(2, hipY); ctx.lineTo(28, hipY + 10); ctx.lineTo(28 + Math.sin(t * 1.8) * 3, 0);
    ctx.moveTo(2, hipY); ctx.lineTo(15, hipY + 16); ctx.lineTo(15 - Math.sin(t * 1.8) * 2, 0);
  }} else if (pose === 'walk') {{
    ctx.moveTo(0, hipY); ctx.lineTo(-walk * 18, -18); ctx.lineTo(-walk * 24, 0);
    ctx.moveTo(0, hipY); ctx.lineTo(walk * 18, -18); ctx.lineTo(walk * 24, 0);
  }} else {{
    ctx.moveTo(0, hipY); ctx.lineTo(-15, 0);
    ctx.moveTo(0, hipY); ctx.lineTo(15, 0);
  }}
  ctx.stroke();

  // tangan
  const shY = neckY + 12;
  ctx.beginPath();
  if (pose === 'hold') {{
    const bob = Math.sin(t * 2.5) * 3;
    ctx.moveTo(0, shY); ctx.lineTo(24, shY + 14 + bob); ctx.lineTo(38, shY + bob);
    ctx.moveTo(0, shY); ctx.lineTo(-18, shY + 26 + bob * 0.5);
  }} else if (pose === 'reach') {{
    const reachY = shY - 22 + Math.sin(t * 2.0) * 5;
    ctx.moveTo(0, shY); ctx.lineTo(34, reachY);
    ctx.moveTo(0, shY); ctx.lineTo(-20, shY + 26);
  }} else if (pose === 'tired') {{
    ctx.moveTo(4, shY); ctx.lineTo(18, shY + 32 + breath);
    ctx.moveTo(4, shY); ctx.lineTo(-10, shY + 30 + breath);
  }} else if (pose === 'wave') {{
    ctx.moveTo(0, shY); ctx.lineTo(24, shY - 22); ctx.lineTo(30 + Math.sin(t * 6.5) * 9, shY - 40);
    ctx.moveTo(0, shY); ctx.lineTo(-20, shY + 28);
  }} else if (pose === 'walk') {{
    ctx.moveTo(0, shY); ctx.lineTo(walk * 20, shY + 28);
    ctx.moveTo(0, shY); ctx.lineTo(-walk * 20, shY + 28);
  }} else {{
    ctx.moveTo(0, shY); ctx.lineTo(-20 - sway * 0.5, shY + 28);
    ctx.moveTo(0, shY); ctx.lineTo(20 + sway * 0.5, shY + 28);
  }}
  ctx.stroke();

  if (label) {{
    ctx.font = 'bold 16px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = color;
    ctx.fillText(label, headX, headY - 30);
  }}
  ctx.restore();
}}

// Kompilasi aman untuk scene_js unik buatan Gemini
const sceneRenderers = SCENES.map(sc => {{
  const code = (sc.scene_js || '').trim();
  if (!code) return null;
  try {{
    return new Function(
      'ctx', 'W', 'H', 't', 'localP', 'ACCENT', 'lerp', 'easeInOut',
      'drawStickFigure', 'drawSpeechBubble', 'drawLabelTag', 'drawRain', 'drawStars', 'drawSoftGlow',
      code
    );
  }} catch (e) {{
    return null;
  }}
}});

function drawFallbackScene(ctx, t, localP) {{
  const grad = ctx.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0, '#0a121f');
  grad.addColorStop(0.65, '#18283c');
  grad.addColorStop(1, '#0b131e');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);
  drawStars(ctx, t, 30);
  drawSoftGlow(ctx, W / 2, 740, 220 + Math.sin(t * 1.6) * 18, 'rgba(244, 201, 93, 0.24)');
  ctx.strokeStyle = 'rgba(241, 245, 249, 0.40)';
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(60, 930); ctx.lineTo(W - 60, 930); ctx.stroke();
  drawStickFigure(ctx, lerp(250, 420, easeInOut(localP)), 930, 1.35, 'walk', '#F1F5F9', t, '');
}}

function drawSingleScene(ctx, scene, t) {{
  const localP = Math.max(0, Math.min(1, (t - scene.start) / Math.max(0.1, scene.durasi)));
  const fn = sceneRenderers[scene.index];

  ctx.save();
  // Slow breathing camera zoom agar terasa hidup & sinematik
  const camScale = lerp(1.0, 1.045, easeInOut(localP));
  ctx.translate(W / 2, H / 2);
  ctx.scale(camScale, camScale);
  ctx.translate(-W / 2, -H / 2);

  let ok = false;
  if (fn) {{
    try {{
      fn(
        ctx, W, H, t, localP, ACCENT, lerp, easeInOut,
        drawStickFigure, drawSpeechBubble, drawLabelTag, drawRain, drawStars, drawSoftGlow
      );
      ok = true;
    }} catch (e) {{
      ok = false;
    }}
  }}
  if (!ok) {{
    drawFallbackScene(ctx, t, localP);
  }}
  ctx.restore();
}}

function drawTopTypography(ctx, scene, t, activeIdx) {{
  const timeIn = t - scene.start;
  const timeOut = scene.end - t;
  const alphaIn = Math.min(1, timeIn / 0.75);
  const alphaOut = Math.min(1, timeOut / 0.65);
  const alpha = Math.max(0, Math.min(1, Math.min(alphaIn, alphaOut)));

  const topGrad = ctx.createLinearGradient(0, 0, 0, 340);
  topGrad.addColorStop(0, 'rgba(6, 10, 16, 0.88)');
  topGrad.addColorStop(0.65, 'rgba(6, 10, 16, 0.50)');
  topGrad.addColorStop(1, 'rgba(6, 10, 16, 0)');
  ctx.fillStyle = topGrad;
  ctx.fillRect(0, 0, W, 340);

  if (!scene.teks_atas) return;
  ctx.save();
  ctx.globalAlpha = alpha;
  const yOffset = (1 - easeInOut(alphaIn)) * 14;
  ctx.font = 'bold 40px sans-serif';
  const maxLineW = W - 110;
  const spaceW = ctx.measureText(' ').width;
  const words = scene.teks_atas.split(' ');
  const lines = [];
  let curLine = [], curW = 0;

  for (const w of words) {{
    const ww = ctx.measureText(w).width;
    if (curLine.length > 0 && curW + spaceW + ww > maxLineW) {{
      lines.push(curLine); curLine = [w]; curW = ww;
    }} else {{
      curLine.push(w); curW += (curLine.length > 1 ? spaceW : 0) + ww;
    }}
  }}
  if (curLine.length > 0) lines.push(curLine);

  const highlights = scene.highlights || [];
  let startY = 148 + yOffset;
  lines.forEach(lineWords => {{
    const totalW = lineWords.reduce((acc, w, i) => acc + ctx.measureText(w).width + (i > 0 ? spaceW : 0), 0);
    let dx = (W - totalW) / 2;
    ctx.textAlign = 'left';
    lineWords.forEach(w => {{
      const cleanW = w.toLowerCase().replace(/[.,!?…]/g, '');
      const isHi = highlights.some(h => h && (cleanW.includes(h) || h.includes(cleanW)) && cleanW.length > 2);
      ctx.fillStyle = 'rgba(0,0,0,0.75)';
      ctx.fillText(w, dx + 2, startY + 2);
      ctx.fillStyle = isHi ? ACCENT : '#F8FAFC';
      ctx.fillText(w, dx, startY);
      dx += ctx.measureText(w).width + spaceW;
    }});
    startY += 54;
  }});
  ctx.restore();

  // CTA lembut di scene terakhir
  if (activeIdx === SCENES.length - 1 && CTA_BAWAH && timeIn > 1.2) {{
    const ctaAlpha = Math.min(1, (timeIn - 1.2) / 0.9);
    ctx.save();
    ctx.globalAlpha = ctaAlpha * alphaOut;
    ctx.font = '600 26px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = 'rgba(0,0,0,0.75)';
    ctx.fillText(CTA_BAWAH, W / 2 + 1, H - 118);
    ctx.fillStyle = ACCENT;
    ctx.fillText(CTA_BAWAH, W / 2, H - 120);
    ctx.restore();
  }}
}}

window.renderFrame = function(t) {{
  let activeIdx = SCENES.findIndex(s => t >= s.start && t <= s.end);
  if (activeIdx === -1) activeIdx = SCENES.length - 1;
  const activeScene = SCENES[activeIdx];

  drawSingleScene(ctx, activeScene, t);

  // Crossfade super halus 0.75 detik antar scene
  const timeIn = t - activeScene.start;
  if (activeIdx > 0 && timeIn < 0.75) {{
    ctx.save();
    ctx.globalAlpha = 1.0 - easeInOut(timeIn / 0.75);
    drawSingleScene(ctx, SCENES[activeIdx - 1], t);
    ctx.restore();
  }}

  // Vignette sinematik tipis
  const vig = ctx.createRadialGradient(W/2, H/2, 260, W/2, H/2, 780);
  vig.addColorStop(0, 'rgba(0,0,0,0)');
  vig.addColorStop(1, 'rgba(4,7,12,0.48)');
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, W, H);

  drawTopTypography(ctx, activeScene, t, activeIdx);

  // Garis progres tipis di paling atas
  const prog = Math.max(0, Math.min(1, t / DURATION));
  ctx.fillStyle = 'rgba(255,255,255,0.14)';
  ctx.fillRect(48, 52, W - 96, 3);
  ctx.fillStyle = ACCENT;
  ctx.fillRect(48, 52, (W - 96) * prog, 3);
}};

window.renderFrame(0);
</script>
</body>
</html>"""

    with open("scene_dinamis.html", "w", encoding="utf-8") as f:
        f.write(html)
    log(f"[Studio Visual] HTML animasi ({len(scene_timings)} scenes) selesai dirakit.")


# ==============================================================================
# 5. RENDERER PLAYWRIGHT -> FFMPEG (CEPAT & RINGAN)
# ==============================================================================
async def render_video(storyboard, durasi, scene_timings, out_mp4="output_reels.mp4"):
    build_html(storyboard, durasi, scene_timings)
    total_frames = int(math.ceil(durasi * FPS))
    html_path = "file://" + os.path.abspath("scene_dinamis.html")

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe", "-vcodec", "mjpeg",
        "-r", str(FPS), "-i", "-",
        "-i", "bgm.wav",
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-shortest", out_mp4
    ]
    proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    t_start = time.time()
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        await page.goto(html_path, wait_until="load")

        for frame_idx in range(total_frames):
            t = frame_idx / float(FPS)
            data_url = await page.evaluate(f"""() => {{
                window.renderFrame({t:.4f});
                return document.getElementById('stage').toDataURL('image/jpeg', 0.92);
            }}""")
            proc.stdin.write(base64.b64decode(data_url.split(",", 1)[1]))

            if (frame_idx + 1) % 300 == 0 or frame_idx + 1 == total_frames:
                log(f"[Render Studio] Progres: {frame_idx + 1}/{total_frames} frame ({time.time() - t_start:.1f} dtk)")

        await browser.close()

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg gagal dengan kode {proc.returncode}")
    log(f"[Render Studio] Selesai! ({durasi:.1f} dtk) dalam {time.time() - t_start:.1f} detik.")


# ==============================================================================
# 6. UPLOAD OTOMATIS KE FACEBOOK REELS
# ==============================================================================
def upload_facebook_reels(video_path, caption):
    if not FB_PAGE_ID or not FB_ACCESS_TOKEN:
        log("[Admin FB] FB_PAGE_ID atau FB_ACCESS_TOKEN kosong.")
        return "SIMULATED_VIDEO_ID"

    file_size = os.path.getsize(video_path)
    with open(video_path, "rb") as vf:
        video_bytes = vf.read()

    log(f"[Admin FB] Mengunggah ke Facebook Reels ({file_size // 1024} KB)...")
    fb_host = "https:" + chr(47) + chr(47) + "graph.facebook.com"
    init_url = build_url(fb_host, "v21.0", FB_PAGE_ID, "video_reels")

    try:
        req1 = urllib.request.Request(
            init_url,
            data=json.dumps({"upload_phase": "start", "access_token": FB_ACCESS_TOKEN}).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req1, timeout=30) as r1:
            res1 = json.loads(r1.read().decode("utf-8"))
            video_id = res1["video_id"]
            upload_url = res1["upload_url"]

        req2 = urllib.request.Request(upload_url, data=video_bytes, headers={
            "Authorization": f"OAuth {FB_ACCESS_TOKEN}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream"
        })
        with urllib.request.urlopen(req2, timeout=120) as r2:
            _ = r2.read()

        req3 = urllib.request.Request(
            init_url,
            data=json.dumps({
                "upload_phase": "finish",
                "video_id": video_id,
                "video_state": "PUBLISHED",
                "description": caption,
                "access_token": FB_ACCESS_TOKEN
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req3, timeout=30) as r3:
            res3 = json.loads(r3.read().decode("utf-8"))
            log(f"[Admin FB] Sukses tayang! Video ID: {video_id} | Response: {res3}")
            return video_id
    except urllib.error.HTTPError as e:
        err_detail = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Facebook API HTTP {e.code}: {err_detail}")


# ==============================================================================
# EKSEKUSI UTAMA
# ==============================================================================
async def main():
    now_wib = datetime.now(WIB)
    slot_id, slot_tema, label_jam = cek_jadwal_wib(now_wib)
    force_run = os.environ.get("FORCE_RUN", "false").lower() == "true"

    history = load_json(HISTORY_FILE, {
        "posted_slots": [],
        "used_titles": [],
        "recent_topics": [],
        "recent_metaphors": [],
        "logs": []
    })
    history.setdefault("recent_topics", [])
    history.setdefault("recent_metaphors", [])

    if slot_id in history["posted_slots"] and not force_run:
        log(f"[Info] Slot {slot_id} ({label_jam}) sudah tayang hari ini. Melewati.")
        return

    log(f"=== SHIFT LANTAI 4: {slot_id} | Target Prime Time: {label_jam} ===")

    storyboard, durasi, scene_timings = riset_ide_dan_storyboard(slot_tema, history)
    buat_musik_ambient(durasi, "bgm.wav")
    await render_video(storyboard, durasi, scene_timings, "output_reels.mp4")

    caption = f"{storyboard['judul']}\n\n{storyboard['caption_fb']}"
    video_id = upload_facebook_reels("output_reels.mp4", caption)

    if slot_id not in history["posted_slots"]:
        history["posted_slots"].append(slot_id)
    history["used_titles"].append(storyboard["judul"])
    history["recent_topics"].append(storyboard.get("topik_riset", storyboard["judul"]))
    history["recent_metaphors"].append(storyboard.get("metafora_utama", ""))
    history["logs"].append({
        "waktu_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "slot": slot_id,
        "judul": storyboard["judul"],
        "topik_riset": storyboard.get("topik_riset", ""),
        "metafora_utama": storyboard.get("metafora_utama", ""),
        "durasi_detik": round(durasi, 1),
        "jumlah_scene": len(scene_timings),
        "video_id": video_id
    })

    history["posted_slots"] = history["posted_slots"][-90:]
    history["used_titles"] = history["used_titles"][-150:]
    history["recent_topics"] = history["recent_topics"][-50:]
    history["recent_metaphors"] = history["recent_metaphors"][-50:]
    history["logs"] = history["logs"][-100:]
    save_json(HISTORY_FILE, history)

    save_json(STATUS_FILE, {
        "last_run_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "last_slot": slot_id,
        "last_title": storyboard["judul"],
        "topik_riset": storyboard.get("topik_riset", ""),
        "metafora_utama": storyboard.get("metafora_utama", ""),
        "durasi_detik": round(durasi, 1),
        "jumlah_scene": len(scene_timings),
        "status": "SUCCESS"
    })


if __name__ == "__main__":
    asyncio.run(main())
