import os
import re
import sys
import json
import time
import hashlib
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
CHANNEL_NAME = "Math Trick"
FB_PAGE_NAME = "Math Trick"
STATUS_FILE = "status_mathtrick.json"
HISTORY_FILE = "riwayat_mathtrick.json"

TARGET_REELS_HARIAN = 5
JAM_TAYANG_WIB = [7, 12, 16, 19, 21]

STORYBOARD_DIR = os.path.join("studio_mathtrick", "storyboards")
GENERATED_JOBS_DIR = os.path.join("studio_mathtrick", "generated_jobs")
OUTPUT_DIR = os.path.join("studio_mathtrick", "output")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_PAGE_ACCESS_TOKEN = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

GRAPH_API_VERSION = "v27.0"
GRAPH_BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

FALLBACK_GEMINI_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.8-pro",
    "gemini-3.5-flash",
    "gemini-3.5-pro"
]

MATH_VISUAL_SYSTEMS = [
    {
        "name": "Navy Blueprint Chalkboard",
        "bg_mode": "math_grid",
        "bg_dark": "#0D192B",
        "bg_card": "#13233A",
        "accent": "#38BDF8",
        "highlight": "#FFB800",
        "success": "#22C55E"
    },
    {
        "name": "Emerald Smart-Board Studio",
        "bg_mode": "diagonal_rulers",
        "bg_dark": "#071A17",
        "bg_card": "#0E2924",
        "accent": "#34D399",
        "highlight": "#FBBF24",
        "success": "#38BDF8"
    },
    {
        "name": "Obsidian Geometric Lab",
        "bg_mode": "dot_matrix",
        "bg_dark": "#0B0F19",
        "bg_card": "#151C2E",
        "accent": "#60A5FA",
        "highlight": "#F97316",
        "success": "#22C55E"
    },
    {
        "name": "Royal Slate Abacus Grid",
        "bg_mode": "concentric_arcs",
        "bg_dark": "#101226",
        "bg_card": "#191D3A",
        "accent": "#A78BFA",
        "highlight": "#FACC15",
        "success": "#34D399"
    }
]

POLA_SPAM = re.compile(
    r"(slot|gacor|maxwin|zeus|scatter|togel|judi|depo|withdraw|situs\s*resmi|link\s*bio|crypto\s*signals|whatsapp\s*me|telegram\s*me|free\s*money|pinjol|dana\s*kaget)",
    re.IGNORECASE
)

_CACHED_ACTIVE_MODELS = []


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
    state["logs"] = logs[:40]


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
            if val > 0.3:
                return val
        except Exception:
            pass

    try:
        proc = subprocess.run([ffmpeg_bin, "-i", filepath], capture_output=True, text=True, timeout=20)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", proc.stderr)
        if m:
            h, mn, sec = int(m.group(1)), int(m.group(2)), float(m.group(3))
            total = h * 3600 + mn * 60 + sec
            if total > 0.3:
                return total
    except Exception:
        pass
    return 5.0


def dapatkan_model_gemini_aktif(force_refresh=False):
    global _CACHED_ACTIVE_MODELS
    if _CACHED_ACTIVE_MODELS and not force_refresh:
        return _CACHED_ACTIVE_MODELS

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}"
        res = requests.get(url, timeout=15)
        if res.ok:
            models = res.json().get("models", [])
            kandidat = []
            for m in models:
                if "generateContent" not in m.get("supportedGenerationMethods", []):
                    continue
                nama = m.get("name", "").replace("models/", "")
                if not nama.startswith("gemini-"):
                    continue
                if any(skip in nama for skip in ("embedding", "tts", "audio", "vision", "1.0", "1.5", "2.0")):
                    continue
                if "flash" in nama or "pro" in nama:
                    kandidat.append(nama)

            def skor_model(n):
                nums = [int(x) for x in re.findall(r"\d+", n)]
                major = nums[0] if len(nums) > 0 else 0
                minor = nums[1] if len(nums) > 1 else 0
                is_flash = 1 if "flash" in n else 0
                is_exp = -1 if ("exp" in n or "preview" in n) else 0
                return (major, minor, is_flash, is_exp, n)

            kandidat.sort(key=skor_model, reverse=True)
            if kandidat:
                _CACHED_ACTIVE_MODELS = kandidat[:5]
                print(f"[Gemini Discovery] Model aktif: {_CACHED_ACTIVE_MODELS}")
                return _CACHED_ACTIVE_MODELS
    except Exception as e:
        print(f"[Gemini Discovery Warning] {e}")

    return list(FALLBACK_GEMINI_MODELS)


def _request_gemini(payload, timeout_sec=110):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diatur!")

    kandidat_model = dapatkan_model_gemini_aktif()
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
            kandidat_model = dapatkan_model_gemini_aktif(force_refresh=True)

    raise RuntimeError(last_err)


def panggil_gemini_json(prompt_teks, timeout_sec=100):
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


def panggil_gemini_text(prompt_teks, timeout_sec=90, temp=0.75):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {"temperature": temp, "maxOutputTokens": 16384}
    }
    return _request_gemini(payload, timeout_sec=timeout_sec)


def perintahkan_raka_buat_konsep(riwayat_topik, riwayat_gaya, episode_ke, state):
    update_crew(state, "raka", "Working", f"Meriset trik hitung cepat Episode {episode_ke}...")

    kandidat_gaya = [g for g in MATH_VISUAL_SYSTEMS if g["name"] not in riwayat_gaya[-2:]] or MATH_VISUAL_SYSTEMS
    chosen_style = random.choice(kandidat_gaya)
    seed_acak = f"MathTrick Ep {episode_ke} | {waktu_wib().strftime('%Y-%m-%d %H:%M:%S')} | #{random.randint(1000, 9999)}"

    prompt = f"""
Kamu adalah RAKA, Creative Director untuk halaman edukasi Facebook Reels "{CHANNEL_NAME}".
Buatkan konsep konten **Trik Hitung Cepat Matematika (3 Detik Tanpa Kalkulator)** untuk **EPISODE {episode_ke}**.

ATURAN WAJIB:
1. JANGAN PERNAH mengulang topik yang sudah pernah dibuat ini:
   {json.dumps(list(riwayat_topik)[-60:], ensure_ascii=False)}
   (Contoh topik segar: Trik Perkalian 5 Cepat, Trik Pembagian 5 Tanpa Porogapit, Trik Perkalian 25, Trik Perkalian Angka Kembar 111, Trik Perkalian Belasan 12x14, Trik Persentase Cepat 15% dari 80, Trik Penjumlahan Pecahan Kupu-Kupu, Trik Pengurangan dari 1000, Trik Kuadrat Dekat 50, Trik Perkalian Puluhan Sama Satuan Berjumlah 10, Trik Bagi 25 Cepat, dll.)
2. Pastikan seluruh perhitungan matematika 100% BENAR dan AKURAT!
3. Total ada TEPAT 6 segmen adegan:
   - Segmen 1 (Hook): Tunjukkan soal contoh dan sindir cara lama yang ribet/lama, lalu tawarkan trik 3 detik.
   - Segmen 2 (Fokus Soal): Tampilkan soal utama dengan jelas ("Oke, perhatiin ya...").
   - Segmen 3 (Langkah 1): Jelaskan langkah pertama secara visual & mudah dipahami.
   - Segmen 4 (Langkah 2 & Hasil): Jelaskan langkah kedua dan gabungkan menjadi jawaban akhir yang tepat.
   - Segmen 5 (Tantangan Penonton): Berikan 1 soal baru untuk ditebak penonton di kolom komentar.
   - Segmen 6 (Outro Wajib): Ajakan menutup video dengan kalimat wajib **"jangan lupa follow akun ini ya!"**.
4. **ATURAN SUARA NATURAL**:
   - Kolom `"voice_text"` akan dibacakan TTS Bahasa Indonesia (`id-ID-GadisNeural`).
   - Tulis gaya bahasa santai, akrab, seperti tutor ramah di Reels ("Eh, kalau ketemu soal...", "Gampang banget, kan?", "Coba tes sendiri deh!").
   - **SEMUA ANGKA & SIMBOL DI `voice_text` WAJIB DIEJA MENJADI KATA** (contoh: jangan tulis `75 x 75`, tulis `"tujuh puluh lima dikali tujuh puluh lima"`).
   - Pada `"visual_main"` dan `"visual_sub"`, gunakan angka dan simbol matematika asli (`75 × 75 = ?`, `7 × 8 = 56`, dll.).
   - Pada `"diagram_type"`, pilih salah satu visual diagram yang paling cocok dengan triknya: `"digit_split"`, `"butterfly_cross"`, `"grid_blocks"`, `"number_line"`, atau `"abacus_bars"`.

Visual System: "{chosen_style['name']}"
Seed: {seed_acak}

Kembalikan HANYA JSON valid:
{{
  "episode_number": {episode_ke},
  "topic": "Judul Singkat Trik",
  "challenge_question": "85 × 85 = ?",
  "challenge_answer": "7225",
  "art_direction": {json.dumps(chosen_style['name'])},
  "diagram_type": "digit_split",
  "fb_caption": "Caption Facebook Reels bahasa Indonesia yang menarik (2 paragraf pendek + soal tantangan + ajakan 'Jangan lupa follow akun ini ya!' + 7 hashtag relevan termasuk #MathTrick #TrikMatematika #HitungCepat)",
  "segments": [
    {{
      "scene_id": 1,
      "badge": "CARA LAMA ❌",
      "headline": "MASIH HITUNG CARA LAMA?!",
      "visual_main": "75 × 75 = ?",
      "visual_sub": "Trik Hitung Cepat Cuma 3 Detik!",
      "voice_text": "Eh, kalau ketemu soal...",
      "rate": "+6%",
      "pitch": "+3Hz",
      "pause_after": 0.35
    }}
  ]
}}
"""
    data_naskah = None
    for coba in range(1, 4):
        try:
            data_naskah = panggil_gemini_json(prompt, timeout_sec=100)
            if data_naskah and len(data_naskah.get("segments", [])) == 6:
                break
        except Exception as e:
            tambah_log(state, f"Raka mengulang penyusunan naskah Episode {episode_ke} ({coba}/3): {e}")
            time.sleep(3)

    if not data_naskah or len(data_naskah.get("segments", [])) != 6:
        raise RuntimeError(f"Raka gagal membuat konsep Episode {episode_ke} dari Gemini.")

    data_naskah["visual_system"] = chosen_style

    seg6 = data_naskah["segments"][-1]
    if "follow" not in seg6.get("voice_text", "").lower():
        seg6["voice_text"] = "Biar nggak ketinggalan trik hitung cepat lainnya, jangan lupa follow akun ini ya! Sampai ketemu di episode berikutnya!"
    if "follow" not in data_naskah.get("fb_caption", "").lower():
        data_naskah["fb_caption"] += "\n\nJangan lupa follow akun ini ya! ➕✨ #MathTrick #TrikMatematika #HitungCepat"

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", f"ep{episode_ke}_{data_naskah['topic'][:30]}").strip("_")
    simpan_json(os.path.join(STORYBOARD_DIR, f"{safe_stem}.json"), data_naskah)

    update_crew(state, "raka", "Standby", f"Ep {episode_ke}: '{data_naskah['topic'][:22]}...' siap!")
    tambah_log(state, f"Raka menyerahkan naskah Episode {episode_ke} ('{data_naskah['topic']}') ke Tari.")
    return data_naskah


async def _sintesis_audio_id(teks, out_mp3, rate="+6%", pitch="+3Hz"):
    """Mencoba suara wanita Indonesia edge-tts; jika IP diblokir (1006), otomatis fallback ke gTTS Indonesia."""
    for attempt in range(2):
        try:
            communicate = edge_tts.Communicate(
                text=teks,
                voice="id-ID-GadisNeural",
                rate=rate,
                pitch=pitch
            )
            await communicate.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000:
                return
        except Exception as e:
            print(f"[TTS Retry {attempt+1}] edge-tts gagal ({e}), mencoba ulang/fallback...")
            await asyncio.sleep(1.5)

    tts = gTTS(text=teks, lang="id", slow=False)
    tts.save(out_mp3)


async def _buat_audio_natural_dan_timeline(segments, final_audio_path, temp_dir, ffmpeg_bin):
    timeline = []
    current_time = 0.0
    concat_list_path = os.path.join(temp_dir, "audio_list.txt")

    with open(concat_list_path, "w", encoding="utf-8") as list_file:
        for idx, seg in enumerate(segments):
            raw_mp3 = os.path.join(temp_dir, f"seg_{idx}_raw.mp3")
            padded_wav = os.path.join(temp_dir, f"seg_{idx}.wav")

            rate = seg.get("rate", "+6%")
            pitch = seg.get("pitch", "+3Hz")
            pause_after = float(seg.get("pause_after", 0.35))

            await _sintesis_audio_id(seg["voice_text"], raw_mp3, rate=rate, pitch=pitch)

            subprocess.run([
                ffmpeg_bin, "-y", "-loglevel", "error", "-i", raw_mp3,
                "-af", f"apad=pad_dur={pause_after}",
                "-ar", "44100", "-ac", "2", padded_wav
            ], check=True)

            dur = get_audio_duration_sec(padded_wav, ffmpeg_bin)
            timeline.append({
                "index": idx,
                "total": len(segments),
                "scene_id": seg.get("scene_id", idx + 1),
                "start": round(current_time, 3),
                "end": round(current_time + dur, 3),
                "badge": seg.get("badge", ""),
                "headline": seg.get("headline", ""),
                "visual_main": seg.get("visual_main", ""),
                "visual_sub": seg.get("visual_sub", ""),
                "voice_text": seg.get("voice_text", "")
            })
            current_time += dur
            safe_wav = padded_wav.replace("\\", "/").replace("'", "'\\''")
            list_file.write(f"file '{safe_wav}'\n")
            await asyncio.sleep(0.35)

    subprocess.run([
        ffmpeg_bin, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
        "-i", concat_list_path, "-c", "copy", final_audio_path
    ], check=True)

    return current_time, timeline


def _bangun_html_mathtrick(html_path, data_naskah, timeline):
    """Master HTML5 Canvas 2D Motion Graphic Engine khusus Math Trick (Deterministik & Anti-SyntaxError)."""
    vsys = data_naskah["visual_system"]
    vsys_json = json.dumps(vsys)
    timeline_json = json.dumps(timeline)
    ep_num = int(data_naskah.get("episode_number", 4))
    diagram_type = json.dumps(data_naskah.get("diagram_type", "digit_split"))
    topic_seed = int(hashlib.sha256(data_naskah.get("topic", "mt").encode("utf-8")).hexdigest()[:8], 16)

    html_code = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8" />
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: #0D192B; overflow: hidden; }
  canvas { width: 1080px; height: 1920px; display: block; }
</style>
</head>
<body>
<canvas id="stage" width="1080" height="1920"></canvas>
<script>
const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');
const W = 1080, H = 1920;

const PALETTE = __VSYS_JSON__;
const TIMELINE = __TIMELINE_JSON__;
const EP_NUM = __EP_NUM__;
const DIAGRAM_TYPE = __DIAGRAM_TYPE__;
const SEED = __SEED__;

const clamp = (v, min, max) => Math.max(min, Math.min(max, v));
const easeOutCubic = t => 1 - Math.pow(1 - clamp(t, 0, 1), 3);
const easeOutBack = t => {
  t = clamp(t, 0, 1);
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
};

function wrapLines(text, maxWidth, font) {
  ctx.font = font;
  const words = String(text || '').split(' ');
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

function drawBackground(t) {
  ctx.fillStyle = PALETTE.bg_dark || '#0D192B';
  ctx.fillRect(0, 0, W, H);

  ctx.save();
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.045)';
  ctx.lineWidth = 1.5;
  const mode = PALETTE.bg_mode || 'math_grid';

  if (mode === 'diagonal_rulers') {
    const step = 72;
    const shift = (t * 18) % step;
    for (let i = -H; i < W + H; i += step) {
      ctx.beginPath(); ctx.moveTo(i + shift, 0); ctx.lineTo(i - H * 0.4 + shift, H); ctx.stroke();
    }
  } else if (mode === 'dot_matrix') {
    ctx.fillStyle = 'rgba(255, 255, 255, 0.09)';
    const step = 64;
    const offY = (t * 14) % step;
    for (let x = 32; x < W; x += step) {
      for (let y = -step + offY; y < H; y += step) {
        ctx.beginPath(); ctx.arc(x, y, 2.5, 0, Math.PI * 2); ctx.fill();
      }
    }
  } else if (mode === 'concentric_arcs') {
    for (let r = 160; r < 1100; r += 160) {
      ctx.beginPath(); ctx.arc(W / 2, H * 0.42, r + ((t * 20) % 160), 0, Math.PI * 2); ctx.stroke();
    }
  } else {
    const step = 68;
    const offY = (t * 14) % step;
    for (let x = 0; x <= W; x += step) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
    }
    for (let y = -step + offY; y <= H; y += step) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }
  }
  ctx.restore();
}

function drawVisualDiagram(seg, p, t, cx, cy) {
  const ease = easeOutCubic(p);
  ctx.save();
  ctx.translate(cx, cy);

  if (seg.index === 5) {
    // Scene 6: Outro Pi Emblem + Follow Button
    const pulse = 1 + Math.sin(t * 6) * 0.04;
    ctx.scale(pulse, pulse);
    ctx.fillStyle = PALETTE.highlight;
    ctx.beginPath(); ctx.arc(0, -110, 72, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#0D192B';
    ctx.font = '900 84px Georgia, serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('π', 0, -108);

    ctx.fillStyle = PALETTE.highlight;
    ctx.beginPath(); ctx.roundRect(-260, 40, 520, 86, 43); ctx.fill();
    ctx.fillStyle = '#0D192B';
    ctx.font = '800 34px Inter, Arial, sans-serif';
    ctx.fillText('+ FOLLOW SEKARANG', 0, 84);
    ctx.restore();
    return;
  }

  // Dekorasi diagram geometris dinamis sesuai topik agar setiap episode unik
  if (DIAGRAM_TYPE === 'butterfly_cross') {
    ctx.strokeStyle = PALETTE.accent;
    ctx.lineWidth = 4;
    ctx.globalAlpha = 0.25 * ease;
    ctx.beginPath(); ctx.ellipse(-70, 0, 140 * ease, 70 * ease, -0.5, 0, Math.PI * 2); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(70, 0, 140 * ease, 70 * ease, 0.5, 0, Math.PI * 2); ctx.stroke();
  } else if (DIAGRAM_TYPE === 'grid_blocks') {
    const cols = 4;
    ctx.fillStyle = PALETTE.accent;
    ctx.globalAlpha = 0.16;
    for (let i = 0; i < cols; i++) {
      const h = (45 + ((SEED + i * 17) % 85)) * ease;
      ctx.fillRect(-180 + i * 95, 110 - h, 70, h);
    }
  } else if (DIAGRAM_TYPE === 'number_line') {
    ctx.strokeStyle = PALETTE.accent;
    ctx.lineWidth = 4;
    ctx.globalAlpha = 0.35;
    ctx.beginPath(); ctx.moveTo(-340 * ease, 105); ctx.lineTo(340 * ease, 105); ctx.stroke();
    for (let i = -3; i <= 3; i++) {
      ctx.beginPath(); ctx.moveTo(i * 100 * ease, 92); ctx.lineTo(i * 100 * ease, 118); ctx.stroke();
    }
  } else {
    // digit_split / brackets
    ctx.strokeStyle = PALETTE.accent;
    ctx.lineWidth = 4;
    ctx.globalAlpha = 0.28 * ease;
    ctx.beginPath();
    ctx.moveTo(-260, 85); ctx.lineTo(-260, 115); ctx.lineTo(260, 115); ctx.lineTo(260, 85);
    ctx.stroke();
  }
  ctx.globalAlpha = 1;

  // Kotak Persamaan Utama
  const isResult = seg.index === 3;
  const boxW = 820, boxH = 190;
  const pop = easeOutBack(clamp(p / 0.25, 0, 1));
  ctx.save();
  ctx.scale(0.85 + 0.15 * pop, 0.85 + 0.15 * pop);

  ctx.fillStyle = isResult ? '#0F2922' : 'rgba(255,255,255,0.05)';
  ctx.strokeStyle = isResult ? (PALETTE.success || '#22C55E') : PALETTE.accent;
  ctx.lineWidth = isResult ? 5 : 3;
  ctx.beginPath(); ctx.roundRect(-boxW / 2, -boxH / 2 - 20, boxW, boxH, 26); ctx.fill(); ctx.stroke();

  const eqText = String(seg.visual_main || '');
  const fontSize = eqText.length > 22 ? 54 : (eqText.length > 15 ? 68 : 88);
  ctx.font = `900 ${fontSize}px Inter, Arial, sans-serif`;
  ctx.fillStyle = isResult ? (PALETTE.success || '#22C55E') : PALETTE.highlight;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(eqText, 0, -20);

  // Tanda silang merah pada Scene 0 (Cara Lama) saat p > 0.45
  if (seg.index === 0 && p > 0.45) {
    const crossP = clamp((p - 0.45) / 0.25, 0, 1);
    ctx.strokeStyle = '#EF4444';
    ctx.lineWidth = 10;
    ctx.beginPath();
    ctx.moveTo(-280, -85); ctx.lineTo(-280 + 560 * crossP, 45);
    ctx.moveTo(280, -85); ctx.lineTo(280 - 560 * crossP, 45);
    ctx.stroke();
  }
  ctx.restore();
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
  const popIn = easeOutBack(clamp(p / 0.18, 0, 1));

  drawBackground(t);

  // 1. Header Brand Bar (y = 85)
  ctx.save();
  ctx.font = '900 34px Inter, Arial, sans-serif';
  ctx.fillStyle = PALETTE.highlight;
  ctx.textAlign = 'left';
  ctx.fillText('π', 75, 118);
  ctx.fillStyle = '#FFFFFF';
  ctx.fillText('MATH TRICK', 112, 118);

  const epLabel = `EPISODE ${EP_NUM}`;
  ctx.font = '800 26px Inter, Arial, sans-serif';
  const epW = ctx.measureText(epLabel).width + 44;
  ctx.fillStyle = 'rgba(56, 189, 248, 0.12)';
  ctx.strokeStyle = PALETTE.accent;
  ctx.lineWidth = 2.5;
  ctx.beginPath(); ctx.roundRect(W - 75 - epW, 82, epW, 50, 25); ctx.fill(); ctx.stroke();
  ctx.fillStyle = PALETTE.accent;
  ctx.textAlign = 'center';
  ctx.fillText(epLabel, W - 75 - epW / 2, 115);
  ctx.restore();

  // 2. Center Slate Card (x=70..1010, y=220..1350)
  const cardX = 70, cardY = 220, cardW = 940, cardH = 1130;
  ctx.save();
  ctx.fillStyle = PALETTE.bg_card || '#13233A';
  ctx.strokeStyle = '#263E63';
  ctx.lineWidth = 4;
  ctx.beginPath(); ctx.roundRect(cardX, cardY, cardW, cardH, 36); ctx.fill(); ctx.stroke();

  // Stage Badge Pill
  const badgeText = String(seg.badge || 'TRIK CEPAT').toUpperCase();
  ctx.font = '800 28px Inter, Arial, sans-serif';
  const bW = ctx.measureText(badgeText).width + 56;
  ctx.fillStyle = 'rgba(255, 184, 0, 0.14)';
  ctx.strokeStyle = PALETTE.highlight;
  ctx.lineWidth = 2.5;
  ctx.beginPath(); ctx.roundRect(W / 2 - bW / 2, cardY + 48, bW, 54, 27); ctx.fill(); ctx.stroke();
  ctx.fillStyle = PALETTE.highlight;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(badgeText, W / 2, cardY + 76);

  // Headline
  ctx.save();
  ctx.translate(W / 2, cardY + 195 + (1 - popIn) * 20);
  ctx.globalAlpha = clamp(p / 0.15, 0, 1);
  const headFont = '800 50px Inter, Arial, sans-serif';
  const headLines = wrapLines(String(seg.headline || '').toUpperCase(), 840, headFont);
  ctx.font = headFont;
  ctx.fillStyle = '#FFFFFF';
  ctx.textAlign = 'center';
  headLines.slice(0, 2).forEach((ln, idx) => {
    ctx.fillText(ln, 0, idx * 66);
  });
  ctx.restore();

  // Diagram + Equation Box
  drawVisualDiagram(seg, p, t, W / 2, cardY + 610);

  // Visual Sub-box
  const subBoxText = String(seg.visual_sub || '');
  if (subBoxText) {
    ctx.fillStyle = 'rgba(255,255,255,0.06)';
    ctx.beginPath(); ctx.roundRect(cardX + 60, cardY + 920, cardW - 120, 130, 22); ctx.fill();
    const sFont = '700 36px Inter, Arial, sans-serif';
    const sLines = wrapLines(subBoxText, cardW - 170, sFont);
    ctx.font = sFont;
    ctx.fillStyle = PALETTE.accent;
    ctx.textAlign = 'center';
    sLines.slice(0, 2).forEach((ln, idx) => {
      ctx.fillText(ln, W / 2, cardY + 972 + idx * 46);
    });
  }
  ctx.restore();

  // 3. Bottom Caption Ticker (y = 1410..1640)
  ctx.save();
  ctx.fillStyle = 'rgba(19, 35, 58, 0.88)';
  ctx.strokeStyle = 'rgba(56, 189, 248, 0.25)';
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.roundRect(70, 1410, 940, 230, 28); ctx.fill(); ctx.stroke();

  const capFont = '600 35px Inter, Arial, sans-serif';
  const capLines = wrapLines(seg.voice_text || '', 860, capFont);
  const allWords = String(seg.voice_text || '').split(' ');
  const activeIdx = Math.floor(p * allWords.length);
  let wCounter = 0;

  capLines.slice(0, 3).forEach((line, lIdx) => {
    const words = line.split(' ');
    ctx.font = capFont;
    const spW = ctx.measureText(' ').width;
    const lineW = words.reduce((acc, w, idx) => acc + ctx.measureText(w).width + (idx > 0 ? spW : 0), 0);
    let wx = W / 2 - lineW / 2;
    const wy = 1480 + lIdx * 52;

    words.forEach(w => {
      const isSpoken = wCounter <= activeIdx;
      const isCurrent = wCounter === activeIdx;
      ctx.fillStyle = isCurrent ? PALETTE.highlight : (isSpoken ? '#FFFFFF' : 'rgba(255,255,255,0.45)');
      ctx.textAlign = 'left';
      ctx.fillText(w, wx, wy);
      wx += ctx.measureText(w).width + spW;
      wCounter++;
    });
  });
  ctx.restore();

  // 4. Segmented Progress Bar (y = 1720)
  const barW = 940, gap = 12;
  const segW = (barW - gap * (seg.total - 1)) / seg.total;
  for (let i = 0; i < seg.total; i++) {
    const bx = 70 + i * (segW + gap);
    ctx.fillStyle = 'rgba(255,255,255,0.16)';
    ctx.beginPath(); ctx.roundRect(bx, 1720, segW, 10, 5); ctx.fill();
    if (i < seg.index) {
      ctx.fillStyle = PALETTE.accent;
      ctx.beginPath(); ctx.roundRect(bx, 1720, segW, 10, 5); ctx.fill();
    } else if (i === seg.index) {
      ctx.fillStyle = PALETTE.highlight;
      ctx.beginPath(); ctx.roundRect(bx, 1720, segW * p, 10, 5); ctx.fill();
    }
  }
};
</script>
</body>
</html>"""

    html_code = (
        html_code
        .replace("__VSYS_JSON__", vsys_json)
        .replace("__TIMELINE_JSON__", timeline_json)
        .replace("__EP_NUM__", str(ep_num))
        .replace("__DIAGRAM_TYPE__", diagram_type)
        .replace("__SEED__", str(topic_seed))
    )
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_code)


def _bangun_runner_tari(runner_path, html_path, audio_path, out_mp4, ffmpeg_bin, total_dur, fps=30):
    runner_code = f"""import subprocess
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
        "-i", f"anoisesrc=color=pink:amplitude=0.008:d={{TOTAL_DUR + 1.0:.2f}}",
        "-filter_complex", "[2:a]lowpass=f=240,volume=0.18[amb];[1:a][amb]amix=inputs=2:duration=first[aout]",
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "veryfast",
        "-crf", "20",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        OUTPUT_MP4
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    page_errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
            )
            page = browser.new_page(viewport={{"width": WIDTH, "height": HEIGHT}}, device_scale_factor=1)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.goto(HTML_URI, wait_until="load")
            canvas = page.locator("#stage")

            page.evaluate("window.renderAtTime", 1.0)
            if page_errors:
                raise RuntimeError(f"JS Runtime Error: {{page_errors[0]}}")
            sample = canvas.screenshot(type="jpeg", quality=85, animations="disabled")
            assert len(sample) > 15000, "Canvas render kosong!"

            for idx in range(TOTAL_FRAMES):
                t = idx / FPS
                page.evaluate("window.renderAtTime", t)
                frame_bytes = canvas.screenshot(type="jpeg", quality=90, animations="disabled")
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
    ep_num = data_naskah.get("episode_number", 4)
    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    temp_dir = os.path.abspath(f"temp_mt_ep{ep_num}_{ts}")
    os.makedirs(temp_dir, exist_ok=True)

    temp_audio = os.path.join(temp_dir, "narasi_full.wav")
    temp_html = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"stage_mt_ep{ep_num}_{ts}.html"))
    tari_script_path = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"tari_mt_ep{ep_num}_{ts}.py"))
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"math_trick_ep{ep_num}_{ts}.mp4"))
    ffmpeg_bin = get_ffmpeg_exe()

    try:
        update_crew(state, "tari", "Working", f"Merekam suara natural Ep {ep_num}...")
        total_dur, timeline = asyncio.run(
            _buat_audio_natural_dan_timeline(data_naskah["segments"], temp_audio, temp_dir, ffmpeg_bin)
        )

        update_crew(state, "tari", "Working", f"Merakit & merender visual Ep {ep_num}...")
        _bangun_html_mathtrick(temp_html, data_naskah, timeline)
        _bangun_runner_tari(tari_script_path, temp_html, temp_audio, out_mp4, ffmpeg_bin, total_dur, fps=fps)

        tambah_log(state, f"Tari merender Episode {ep_num} ('{data_naskah['topic']}', {total_dur:.1f}s @ {fps}fps)...")
        hasil = subprocess.run(
            [sys.executable, tari_script_path],
            capture_output=True,
            text=True,
            timeout=600
        )

        if hasil.returncode != 0 or not os.path.exists(out_mp4) or os.path.getsize(out_mp4) < 50000:
            err_msg = (hasil.stderr or hasil.stdout or "Unknown render error")[-600:]
            raise RuntimeError(f"Render Ep {ep_num} gagal: {err_msg}")

        tambah_log(state, f"BERHASIL! Video Episode {ep_num} selesai dirender ({total_dur:.1f} detik).")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        if os.path.exists(temp_html):
            try:
                os.remove(temp_html)
            except Exception:
                pass

    update_crew(state, "tari", "Standby", f"Video Ep {ep_num} siap tayang!")
    return out_mp4


def lia_balas_komentar_otomatis(riwayat, state):
    if not FB_PAGE_ID or not FB_PAGE_ACCESS_TOKEN:
        return

    update_crew(state, "lia", "Working", f"Memeriksa komentar baru di {FB_PAGE_NAME}...")
    replied_ids = set(riwayat.get("replied_comment_ids", []))
    moderated_count = 0

    try:
        reels_url = f"{GRAPH_BASE_URL}/{FB_PAGE_ID}/video_reels"
        res = requests.get(
            reels_url,
            params={
                "fields": "id,description,comments.limit(20){id,message,from}",
                "limit": 6,
                "access_token": FB_PAGE_ACCESS_TOKEN
            },
            timeout=25
        )
        if not res.ok:
            update_crew(state, "lia", "Working", "Siaga 24 jam • Graph API aktif")
            return

        reels_data = res.json().get("data", [])
        for reel in reels_data:
            reel_desc = (reel.get("description") or "")[:300]
            comments = reel.get("comments", {}).get("data", [])
            for c in comments:
                cid = c.get("id", "")
                msg = (c.get("message") or "").strip()
                author_id = (c.get("from") or {}).get("id", "")
                author_name = (c.get("from") or {}).get("name", "Kak")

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
                        tambah_log(state, f"Lia menghapus komentar spam di {FB_PAGE_NAME}.")
                    replied_ids.add(cid)
                    continue

                if moderated_count < 4:
                    reply_prompt = (
                        f"Kamu adalah Lia, admin komunitas halaman edukasi matematika '{FB_PAGE_NAME}' di Facebook.\n"
                        f"Konteks caption video: {json.dumps(reel_desc, ensure_ascii=False)}\n"
                        f"Komentar dari {author_name}: {json.dumps(msg, ensure_ascii=False)}\n\n"
                        f"Tugasmu: Tulis balasan singkat (1-2 kalimat) dalam Bahasa Indonesia yang santai, ramah, dan suportif. "
                        f"Jika penonton menjawab soal matematika di komentar, cek apakah jawabannya benar atau salah dan beri apresiasi dengan hangat."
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
                            tambah_log(state, f"Lia membalas {author_name}: \"{reply_text[:65]}...\"")
                    except Exception:
                        pass
                replied_ids.add(cid)

        riwayat["replied_comment_ids"] = list(replied_ids)[-400:]
    except Exception as e:
        tambah_log(state, f"Lia melewati pengecekan komentar: {e}")

    update_crew(state, "lia", "Working", f"Siaga 24 jam • Komentar {FB_PAGE_NAME} terkendali")


def maya_upload_reel_graph_api(file_path, caption_text, state):
    if not FB_PAGE_ID or not FB_PAGE_ACCESS_TOKEN:
        raise RuntimeError("Secret FB_PAGE_ID atau FB_PAGE_ACCESS_TOKEN belum diatur di GitHub Secrets!")

    if not os.path.exists(file_path):
        raise RuntimeError(f"File video tidak ditemukan: {file_path}")

    file_size = os.path.getsize(file_path)
    update_crew(state, "maya", "Working", f"Membuka sesi upload Reels ({FB_PAGE_NAME})...")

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

    update_crew(state, "maya", "Working", "Mengirim file video MP4 ke Facebook...")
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

    update_crew(state, "maya", "Working", f"Memublikasikan Reel ke {FB_PAGE_NAME}...")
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
    update_crew(state, "maya", "Standby", f"Reel {FB_PAGE_NAME} tayang!")
    return fb_reel_url, video_id


def apakah_waktunya_posting(quota):
    if os.environ.get("FORCE_POST", "").strip().lower() == "true":
        return True, "Manual Trigger (FORCE_POST)"

    sekarang = waktu_wib()
    jam_skrg = sekarang.hour

    if quota.get("reels_count", 0) >= TARGET_REELS_HARIAN:
        return False, f"Kuota harian ({TARGET_REELS_HARIAN}/{TARGET_REELS_HARIAN} Reels) sudah terpenuhi."

    slot_terbuka = [j for j in JAM_TAYANG_WIB if jam_skrg >= j]
    if len(slot_terbuka) <= quota.get("reels_count", 0):
        return False, f"Belum masuk jadwal tayang berikutnya ({JAM_TAYANG_WIB} WIB)."

    last_post_ts = quota.get("last_post_epoch", 0)
    if last_post_ts > 0 and (time.time() - last_post_ts) < 7200:
        sisa_menit = int((7200 - (time.time() - last_post_ts)) / 60)
        return False, f"Menunggu jeda aman antar-upload ({sisa_menit} menit lagi)."

    return True, f"Slot tayang jam {jam_skrg:02d}:00 WIB aktif!"


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "raka": {"name": "Raka", "role": f"{CHANNEL_NAME} Content Strategist", "division": "Riset Trik Hitung Cepat & Naskah", "status": "Standby", "bubble": "Siap meriset trik matematika baru"},
        "tari": {"name": "Tari", "role": "Motion Graphic & Voice Coder", "division": "Animasi 9:16 & Suara Natural Wanita", "status": "Standby", "bubble": "Menunggu naskah dari Raka"},
        "maya": {"name": "Maya", "role": f"{CHANNEL_NAME} Scheduled Publisher", "division": "Upload Terjadwal via Graph API", "status": "Standby", "bubble": f"Siap publish ke {CHANNEL_NAME}"},
        "lia": {"name": "Lia", "role": "24H Comment & Community Admin", "division": "Balas Komentar & Anti-Spam", "status": "Working", "bubble": f"Siaga balas komentar {FB_PAGE_NAME}"},
        "bos_jem": {"name": "Bos Jem", "role": "Head of Studio Math Trick", "division": "Pengawas Jadwal 3-5 Reels/Hari", "status": "Monitoring", "bubble": f"Mengawasi halaman {FB_PAGE_NAME}"}
    }
    if "crew" not in state or not isinstance(state["crew"], dict):
        state["crew"] = default_crew

    state.setdefault("deleted_judol_count", 0)
    state.setdefault("logs", [])
    state["channel_name"] = CHANNEL_NAME
    state["office_open"] = True

    quota = state.get("daily_quota", {})
    if quota.get("date") != hari_ini:
        quota = {"date": hari_ini, "reels_count": 0, "last_post_epoch": 0}
        state["daily_quota"] = quota

    riwayat = muat_json(HISTORY_FILE, {
        "last_episode": 3,
        "topics": [
            "Trik Perkalian Angka 11 dalam 3 Detik",
            "Trik Kuadrat Angka Berakhiran 5",
            "Trik Perkalian Angka 99 dalam 3 Detik"
        ],
        "styles": [],
        "published_files": [],
        "replied_comment_ids": []
    })
    riwayat_topik = set(riwayat.get("topics", []))
    riwayat_gaya = riwayat.get("styles", [])

    lia_balas_komentar_otomatis(riwayat, state)

    boleh_post, alasan = apakah_waktunya_posting(quota)
    if not boleh_post:
        state["active_work"] = 0
        update_crew(state, "bos_jem", "Monitoring", alasan)
        state["last_updated"] = str_wib()
        simpan_json(HISTORY_FILE, riwayat)
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    episode_berikutnya = int(riwayat.get("last_episode", 3)) + 1
    reel_ke = quota.get("reels_count", 0) + 1
    tambah_log(state, f"Bos Jem memulai produksi terjadwal Reel #{reel_ke}/{TARGET_REELS_HARIAN} (Episode {episode_berikutnya})...")

    try:
        data_naskah = perintahkan_raka_buat_konsep(riwayat_topik, riwayat_gaya, episode_berikutnya, state)
        file_video = perintahkan_tari_render_reel(data_naskah, state)

        fb_url, video_id = maya_upload_reel_graph_api(file_video, data_naskah["fb_caption"], state)

        riwayat_topik.add(data_naskah["topic"])
        riwayat_gaya.append(data_naskah.get("art_direction", ""))
        pub_files = riwayat.get("published_files", [])
        pub_files.append(f"Ep{episode_berikutnya}: {data_naskah['topic']} (ID:{video_id})")
        simpan_json(HISTORY_FILE, {
            "last_episode": episode_berikutnya,
            "topics": list(riwayat_topik)[-250:],
            "styles": riwayat_gaya[-50:],
            "published_files": pub_files[-250:],
            "replied_comment_ids": riwayat.get("replied_comment_ids", [])[-400:]
        })

        quota["reels_count"] = quota.get("reels_count", 0) + 1
        quota["last_post_epoch"] = int(time.time())
        state["latest_post"] = {
            "episode": episode_berikutnya,
            "title": data_naskah["topic"],
            "fb_url": fb_url
        }

        tambah_log(state, f"SUKSES TAYANG [{CHANNEL_NAME} Ep {episode_berikutnya} | #{quota['reels_count']}/{TARGET_REELS_HARIAN}]: {data_naskah['topic']} ({fb_url})")
        kirim_telegram(
            f"🧮✨ <b>[MATH TRICK — EPISODE {episode_berikutnya} TAYANG]</b>\n"
            f"• Topik: {data_naskah['topic']}\n"
            f"• Soal Tantangan: {data_naskah.get('challenge_question', '-')}\n"
            f"• Jadwal Hari Ini: {quota['reels_count']}/{TARGET_REELS_HARIAN} Reels\n"
            f"• Link Reel: {fb_url}"
        )

        if os.path.exists(file_video):
            os.remove(file_video)
    except Exception as e:
        tambah_log(state, f"Kendala produksi Math Trick Ep {episode_berikutnya}: {e}")
        simpan_json(HISTORY_FILE, riwayat)

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
