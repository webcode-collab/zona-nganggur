import os
import re
import ast
import sys
import json
import time
import random
import shutil
import asyncio
import subprocess
from datetime import datetime, timezone, timedelta
import requests
import edge_tts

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
# Jam tayang prima WIB (5 slot/hari) agar jeda upload natural & tidak terkena limit spam
JAM_TAYANG_WIB = [7, 11, 15, 18, 20]

STORYBOARD_DIR = os.path.join("studio_mathtrick", "storyboards")
GENERATED_JOBS_DIR = os.path.join("studio_mathtrick", "generated_jobs")
OUTPUT_DIR = os.path.join("studio_mathtrick", "output")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_PAGE_ACCESS_TOKEN = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

GRAPH_API_VERSION = "v21.0"
GRAPH_BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash"
]

MATH_THEMES = [
    "Clean Flat Vector Chalkboard & Grid: Deep Navy (#0D192B) background with subtle architectural grid, Slate Board (#13233A), Warm Yellow (#FFB800) & Sky Blue (#38BDF8) crisp geometric highlights",
    "Minimalist Modern Geometry Studio: Deep Midnight Navy (#0B1626), floating glass cards, animated step-by-step digit splitters, glowing number badges in Amber (#FFB800) and Cyan (#38BDF8)",
    "Interactive Smart-Board Explainer: Deep Obsidian Navy (#0D192B), crisp vector ruler/protractor accents, kinetic number morphing, emerald green (#22C55E) answer reveal cards"
]

POLA_SPAM = re.compile(
    r"(slot|gacor|maxwin|zeus|scatter|togel|judi|depo|withdraw|situs\s*resmi|link\s*bio|crypto\s*signals|whatsapp\s*me|telegram\s*me|free\s*money|pinjol|dana\s*kaget)",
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


def get_audio_duration_sec(filepath):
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
    return 5.0


def _request_gemini(payload, timeout_sec=120):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diatur!")
    last_err = ""
    for model_name in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
        try:
            res = requests.post(url, json=payload, timeout=timeout_sec)
            if res.ok:
                data = res.json()
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
            last_err = f"[{model_name}] HTTP {res.status_code}: {res.text[:220]}"
        except Exception as e:
            last_err = f"[{model_name}] {e}"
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


def panggil_gemini_code(prompt_teks, timeout_sec=150):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {
            "temperature": 0.65,
            "maxOutputTokens": 32768
        }
    }
    raw = _request_gemini(payload, timeout_sec=timeout_sec)
    raw = re.sub(r"^```python|^```py|^```|```$", "", raw, flags=re.MULTILINE).strip()
    return raw


def panggil_gemini_text(prompt_teks, timeout_sec=30):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {"temperature": 0.7}
    }
    return _request_gemini(payload, timeout_sec=timeout_sec)


def perintahkan_raka_buat_konsep(riwayat_topik, episode_ke, state):
    update_crew(state, "raka", "Working", f"Meriset trik hitung cepat Episode {episode_ke}...")

    chosen_style = random.choice(MATH_THEMES)
    seed_acak = f"MathTrick Ep {episode_ke} | {waktu_wib().strftime('%Y-%m-%d %H:%M:%S')} | #{random.randint(1000, 9999)}"

    prompt = f"""
Kamu adalah RAKA, Creative Director untuk halaman edukasi Facebook Reels "{CHANNEL_NAME}".
Buatkan konsep konten **Trik Hitung Cepat Matematika (3 Detik Tanpa Kalkulator)** untuk **EPISODE {episode_ke}**.

ATURAN WAJIB:
1. JANGAN PERNAH mengulang topik yang sudah pernah dibuat ini:
   {json.dumps(list(riwayat_topik)[-50:], ensure_ascii=False)}
   (Contoh topik segar: Trik Kuadrat Angka Berakhiran 5, Trik Perkalian 5 Cepat, Trik Pembagian 5 Tanpa Porogapit, Trik Perkalian 25, Trik Perkalian Angka Kembar 111, Trik Perkalian Belasan 12x14, Trik Persentase Cepat 15% dari 80, Trik Penjumlahan Pecahan Kupu-Kupu, Trik Pengurangan dari 1000, Trik Kuadrat Dekat 50, dll.)
2. Pastikan perhitungan matematika 100% BENAR dan AKURAT!
3. Total ada TEPAT 6 segmen adegan:
   - Segmen 1 (Hook): Tunjukkan soal contoh dan sindir cara lama yang ribet/lama, lalu tawarkan trik 3 detik.
   - Segmen 2 (Fokus Soal): Tampilkan soal utama dengan jelas dan antusias ("Oke, perhatiin ya...").
   - Segmen 3 (Langkah 1): Jelaskan langkah pertama secara visual & mudah dipahami.
   - Segmen 4 (Langkah 2 & Hasil): Jelaskan langkah kedua dan gabungkan menjadi jawaban akhir yang tepat.
   - Segmen 5 (Tantangan Penonton): Berikan 1 soal baru untuk ditebak penonton di kolom komentar.
   - Segmen 6 (Outro Wajib): Ajakan menutup video dengan kalimat wajib **"jangan lupa follow akun ini ya!"**.
4. **ATURAN SUARA NATURAL (SANGAT PENTING)**:
   - Kolom `"voice_text"` akan dibacakan oleh TTS Bahasa Indonesia (`id-ID-GadisNeural`).
   - Tulis gaya bahasa santai, akrab, seperti kakak/tutor ramah di TikTok/Reels ("Eh, kalau ketemu soal...", "Gampang banget, kan?", "Coba tes sendiri deh!").
   - **SEMUA ANGKA & SIMBOL DI `voice_text` WAJIB DIEJA MENJADI KATA** (contoh: jangan tulis `75 x 75`, tulis `"tujuh puluh lima dikali tujuh puluh lima"`; jangan tulis `5.625`, tulis `"lima ribu enam ratus dua puluh lima"`) agar pelafalan suara 100% alami tanpa salah baca!
   - Sementara pada `"visual_equation"`, `"step_1_visual"`, `"step_2_visual"`, dan `"challenge_question"`, gunakan angka dan simbol matematika asli (`75 × 75 = ?`, `7 × 8 = 56`, dll.).

Art Direction: "{chosen_style}"
Seed: {seed_acak}

Kembalikan HANYA JSON valid dengan struktur persis seperti ini:
{{
  "episode_number": {episode_ke},
  "topic": "Judul Singkat Trik (misal: Trik Kuadrat Angka Berakhiran 5)",
  "challenge_question": "85 × 85 = ?",
  "challenge_answer": "7225",
  "art_direction": {json.dumps(chosen_style)},
  "palette": {{
    "bg_dark": "#0D192B",
    "bg_card": "#13233A",
    "accent": "#38BDF8",
    "highlight": "#FFB800",
    "success": "#22C55E"
  }},
  "fb_caption": "Caption Facebook Reels bahasa Indonesia yang menarik (2 paragraf pendek + soal tantangan + ajakan 'Jangan lupa follow akun ini ya!' + 7 hashtag relevan termasuk #MathTrick #TrikMatematika #HitungCepat)",
  "segments": [
    {{
      "scene_id": 1,
      "badge": "CARA LAMA ❌",
      "headline": "MASIH HITUNG 75 × 75 CARA LAMA?!",
      "visual_main": "75 × 75 = ?",
      "visual_sub": "Trik Hitung Cepat Cuma 3 Detik!",
      "voice_text": "Eh, kalau ketemu soal tujuh puluh lima dikali tujuh puluh lima... kalian masih ngitung pakai cara susun ke bawah? Aduh, kelamaan! Sini, aku kasih tahu trik yang cuma butuh tiga detik!",
      "rate": "+7%",
      "pitch": "+4Hz",
      "pause_after": 0.35
    }},
    {{
      "scene_id": 2,
      "badge": "TRIK 3 DETIK ⚡",
      "headline": "PERHATIKAN POLA ANGKANYA",
      "visual_main": "75 × 75 = ....",
      "visual_sub": "Cukup 2 langkah tanpa kalkulator!",
      "voice_text": "Oke, perhatiin baik-baik ya. Kuncinya cuma dua langkah gampang banget.",
      "rate": "+4%",
      "pitch": "+2Hz",
      "pause_after": 0.3
    }},
    {{
      "scene_id": 3,
      "badge": "LANGKAH 1",
      "headline": "KALIKAN ANGKA DEPAN DENGAN KAKAKNYA",
      "visual_main": "7 × (7 + 1) = 7 × 8 = 56",
      "visual_sub": "Simpan 56 di bagian depan",
      "voice_text": "Langkah pertama: lihat angka depannya, yaitu tujuh. Kalikan tujuh dengan angka setelahnya, yaitu delapan. Tujuh dikali delapan sama dengan lima puluh enam. Simpan di depan!",
      "rate": "+5%",
      "pitch": "+3Hz",
      "pause_after": 0.35
    }},
    {{
      "scene_id": 4,
      "badge": "LANGKAH 2 & HASIL",
      "headline": "BELAKANGNYA PASTI 25!",
      "visual_main": "5 × 5 = 25 → 5625 ✓",
      "visual_sub": "Jadi 75 × 75 = 5.625",
      "voice_text": "Langkah kedua: angka lima di belakang tinggal dikali lima, hasilnya pasti dua puluh lima! Gabungin deh... jadi lima ribu enam ratus dua puluh lima! Gampang banget, kan?",
      "rate": "+6%",
      "pitch": "+4Hz",
      "pause_after": 0.4
    }},
    {{
      "scene_id": 5,
      "badge": "GILIRAN KAMU TES!",
      "headline": "COBA JAWAB DI KOMENTAR 👇",
      "visual_main": "85 × 85 = ?",
      "visual_sub": "Hitung dalam 3 detik tanpa kalkulator!",
      "voice_text": "Nggak percaya? Coba tes sendiri deh! Kalau delapan puluh lima dikali delapan puluh lima, berapa hasilnya? Tulis jawaban kalian di kolom komentar ya!",
      "rate": "+7%",
      "pitch": "+5Hz",
      "pause_after": 0.35
    }},
    {{
      "scene_id": 6,
      "badge": "MATH TRICK",
      "headline": "JANGAN LUPA FOLLOW AKUN INI YA!",
      "visual_main": "+ FOLLOW MATH TRICK",
      "visual_sub": "Update Trik Matematika Setiap Hari!",
      "voice_text": "Biar nggak ketinggalan trik hitung cepat lainnya, jangan lupa follow akun ini ya! Sampai ketemu di episode berikutnya!",
      "rate": "+5%",
      "pitch": "+4Hz",
      "pause_after": 0.5
    }}
  ]
}}
"""
    data_naskah = None
    for coba in range(1, 4):
        try:
            data_naskah = panggil_gemini_json(prompt, timeout_sec=90)
            if data_naskah and len(data_naskah.get("segments", [])) == 6:
                break
        except Exception as e:
            tambah_log(state, f"Raka mengulang penyusunan naskah Episode {episode_ke} ({coba}/3): {e}")
            time.sleep(3)

    if not data_naskah or len(data_naskah.get("segments", [])) != 6:
        raise RuntimeError(f"Raka gagal membuat konsep Episode {episode_ke} dari Gemini.")

    # Pastikan outro selalu mengandung ajakan follow sesuai aturan halaman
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


async def _buat_audio_natural_dan_timeline(segments, final_audio_path, temp_dir, ffmpeg_bin):
    """Merekam suara wanita Indonesia per segmen dengan jeda napas & variasi pitch agar tidak seperti robot."""
    voice = "id-ID-GadisNeural"
    timeline = []
    current_time = 0.0
    concat_list_path = os.path.join(temp_dir, "audio_list.txt")

    with open(concat_list_path, "w", encoding="utf-8") as list_file:
        for idx, seg in enumerate(segments):
            raw_mp3 = os.path.join(temp_dir, f"seg_{idx}_raw.mp3")
            padded_wav = os.path.join(temp_dir, f"seg_{idx}.wav")

            rate = seg.get("rate", "+5%")
            pitch = seg.get("pitch", "+3Hz")
            pause_after = float(seg.get("pause_after", 0.35))

            communicate = edge_tts.Communicate(
                text=seg["voice_text"],
                voice=voice,
                rate=rate,
                pitch=pitch
            )
            await communicate.save(raw_mp3)

            subprocess.run([
                ffmpeg_bin, "-y", "-i", raw_mp3,
                "-af", f"apad=pad_dur={pause_after}",
                "-ar", "44100", "-ac", "2", padded_wav
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

            dur = get_audio_duration_sec(padded_wav)
            timeline.append({
                "index": idx,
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
            list_file.write(f"file '{padded_wav.replace(os.sep, '/')}'\n")

    subprocess.run([
        ffmpeg_bin, "-y", "-f", "concat", "-safe", "0",
        "-i", concat_list_path, "-c", "copy", final_audio_path
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    return current_time, timeline


def perintahkan_tari_render_reel(data_naskah, state):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(GENERATED_JOBS_DIR, exist_ok=True)

    width, height, fps = 1080, 1920, 30
    ep_num = data_naskah.get("episode_number", 4)
    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    temp_dir = os.path.abspath(f"temp_mt_ep{ep_num}_{ts}")
    os.makedirs(temp_dir, exist_ok=True)

    temp_audio = os.path.join(temp_dir, "narasi_full.wav")
    temp_timeline = os.path.join(temp_dir, "timeline.json")
    tari_script_path = os.path.abspath(os.path.join(GENERATED_JOBS_DIR, f"tari_mt_ep{ep_num}_{ts}.py"))
    out_mp4 = os.path.abspath(os.path.join(OUTPUT_DIR, f"math_trick_ep{ep_num}_{ts}.mp4"))
    ffmpeg_bin = get_ffmpeg_exe()

    update_crew(state, "tari", "Working", f"Merekam suara natural Ep {episode_ke_str(ep_num)}...")
    total_dur, timeline = asyncio.run(
        _buat_audio_natural_dan_timeline(data_naskah["segments"], temp_audio, temp_dir, ffmpeg_bin)
    )
    simpan_json(temp_timeline, timeline)

    palette = data_naskah.get("palette", {
        "bg_dark": "#0D192B",
        "bg_card": "#13233A",
        "accent": "#38BDF8",
        "highlight": "#FFB800",
        "success": "#22C55E"
    })

    catatan_error = ""
    sukses = False

    for percobaan in range(1, 4):
        update_crew(state, "tari", "Working", f"Tari coding visual Ep {ep_num} ({percobaan}/3)...")

        bagian_fix = ""
        if catatan_error:
            bagian_fix = f"""
YOUR PREVIOUS SCRIPT FAILED WITH THIS ERROR:
{catatan_error}
Fix the bug completely and keep the script compact (~350-440 lines total)!
"""

        perintah_ke_tari = f"""
You are TARI, an autonomous Motion Graphic Designer & Creative Coder for "{CHANNEL_NAME}" Facebook Reels.
Write a COMPLETE, COMPACT (~350 to 440 lines total, NEVER exceeding 500 lines), standalone Python 3 script that renders a sleek **9:16 VERTICAL 2D MOTION GRAPHIC MATH EXPLAINER REEL** (Episode {ep_num}, {len(timeline)} scenes).

HARDCODE THESE EXACT CONSTANTS IN PYTHON:
- TIMELINE_PATH = {json.dumps(temp_timeline)}
- AUDIO_PATH = {json.dumps(temp_audio)}
- OUTPUT_MP4 = {json.dumps(out_mp4)}
- FFMPEG_BIN = {json.dumps(ffmpeg_bin)}
- WIDTH = {width}
- HEIGHT = {height}
- FPS = {fps}
- TOTAL_DUR = {total_dur:.3f}
- EPISODE_NUM = {ep_num}
- PALETTE = {json.dumps(palette)}

EPISODE BRIEF:
- Topic: {json.dumps(data_naskah.get("topic", ""))}
- Art Direction: {json.dumps(data_naskah.get("art_direction", ""))}
- Read full segments list at runtime from `TIMELINE_PATH` and inject `json.dumps(timeline)` into HTML; do NOT duplicate the JSON in Python!
{bagian_fix}

STRICT DESIGN & MOTION GRAPHIC STANDARDS (FLAT VECTOR CHALKBOARD BRAND):
1. **Brand Consistency ("MATH TRICK")**:
   - Clean flat vector aesthetic (NO AI neon glow, NO 3D gradients, NO stickmen).
   - Background: solid deep navy `PALETTE["bg_dark"]` (`#0D192B`) with subtle architectural math grid lines (`rgba(255,255,255,0.04)`).
   - Top Header (`y = 85px`): Left badge `π MATH TRICK` (white & `#FFB800`), Right pill `EPISODE {ep_num}` (`#38BDF8` border).
2. **Dynamic Scene Choreography (Scenes 0 to {len(timeline) - 1})**:
   - Drive smooth spring/cubic animations using scene progress `p = (t - seg.start) / (seg.end - seg.start)`.
   - Center Slate Card (`x = 70..1010`, `y = 260..1360`, `#13233A`, border `4px solid #263E63`, radius `36px`):
     - Animated stage pill `seg.badge` at top of card.
     - Bold uppercase `seg.headline` (`54px` bold sans-serif).
     - Main mathematical equation box (`seg.visual_main`) in huge crisp typography (`88px`–`104px` bold, `#FFB800` & `#38BDF8`), with animated reveal/pop-in as `p` advances!
     - On Scene 0 (Hook): show a crossed-out slow calculation visual badge (`❌`) appearing mid-scene.
     - On Scene 3 (Result): highlight the final answer in an emerald green box (`#0F2922` with `4px solid #22C55E`).
     - On Scene 5 (Outro): display circular `π` Math Trick emblem, bold text `"Jangan lupa follow akun ini ya!"`, and an animated yellow button `+ FOLLOW SEKARANG`.
     - Subtitle highlight box (`seg.visual_sub`) near the bottom of the card.
   - Bottom Caption Ticker (`y = 1430..1620`): clean dark translucent pill displaying `seg.voice_text` wrapped neatly in 2–3 readable lines, plus segmented progress bar at `y = 1750px`.
3. **PREFLIGHT VISUAL CHECK & FAST JPEG PIPE TO FFMPEG**:
   - Launch Chromium via `playwright.async_api.async_playwright` with `args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]` and `viewport={{"width": WIDTH, "height": HEIGHT}}, device_scale_factor=1`.
   - Test frame at `t = 1.0` (`await page.evaluate("window.renderAtTime(1.0)")`), capture `test_bytes = await page.screenshot(type="jpeg", quality=85)`, and assert `len(test_bytes) > 20000`.
   - Pipe JPEG frames (`quality=90, animations="disabled"`) to FFmpeg with soft lo-fi background ambient pad mixed low under the clear voiceover:
     `[FFMPEG_BIN, "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-", "-i", AUDIO_PATH, "-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude=0.008:d={{TOTAL_DUR+1:.2f}}", "-filter_complex", "[2:a]lowpass=f=240,volume=0.18[amb];[1:a][amb]amix=inputs=2:duration=first[aout]", "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-shortest", OUTPUT_MP4]`
4. **ZERO SYNTAX ERROR RULES**:
   - NEVER use Python f-strings (`f'''...'''` or `f\"\"\"...\"\"\"`) for HTML/CSS/JS; use plain `'''...'''` + `.replace(...)`.
   - Output ONLY raw executable Python code (no markdown fences).
"""
        kode_tari = panggil_gemini_code(perintah_ke_tari, timeout_sec=150)
        if not kode_tari or len(kode_tari) < 500:
            catatan_error = "Generated code was empty or too short."
            continue

        with open(tari_script_path, "w", encoding="utf-8") as f:
            f.write(kode_tari)

        try:
            ast.parse(kode_tari)
        except SyntaxError as syn_err:
            catatan_error = f"SyntaxError at line {syn_err.lineno}: {syn_err.msg}. Keep script modular (~360-430 lines) and close all triple quotes!"
            tambah_log(state, f"Percobaan Tari {percobaan}/3 gagal sintaks ({syn_err.msg}), menulis ulang...")
            continue

        tambah_log(state, f"Tari merender Episode {ep_num} ('{os.path.basename(tari_script_path)}')...")
        hasil = subprocess.run(
            [sys.executable, tari_script_path],
            capture_output=True,
            text=True,
            timeout=600
        )

        if hasil.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 50000:
            sukses = True
            tambah_log(state, f"BERHASIL! Video Episode {ep_num} selesai dirender ({total_dur:.1f} detik).")
            break
        else:
            catatan_error = (hasil.stderr or hasil.stdout or "Unknown execution error")[-1500:]
            tambah_log(state, f"Percobaan Tari {percobaan}/3 menemui kendala, memperbaiki kode...")
            if os.path.exists(out_mp4):
                try:
                    os.remove(out_mp4)
                except Exception:
                    pass

    shutil.rmtree(temp_dir, ignore_errors=True)

    if not sukses:
        raise RuntimeError(f"Tari gagal menyelesaikan render Ep {ep_num} setelah 3 percobaan. Error: {catatan_error[:300]}")

    update_crew(state, "tari", "Standby", f"Video Ep {ep_num} siap tayang!")
    return out_mp4


def episode_ke_str(ep_num):
    return str(ep_num)


def lia_balas_komentar_otomatis(riwayat, state):
    """Lia memantau komentar pada Reels Math Trick: hapus spam/judol & balas komentar penonton dengan ramah."""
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

                # 1. Hapus komentar spam / judol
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

                # 2. Balas maksimal 4 komentar relevan per siklus agar natural & aman dari rate limit
                if moderated_count < 4:
                    reply_prompt = (
                        f"Kamu adalah Lia, admin komunitas halaman edukasi matematika '{FB_PAGE_NAME}' di Facebook.\n"
                        f"Konteks caption video: {json.dumps(reel_desc, ensure_ascii=False)}\n"
                        f"Komentar dari {author_name}: {json.dumps(msg, ensure_ascii=False)}\n\n"
                        f"Tugasmu: Tulis balasan singkat (1-2 kalimat) dalam Bahasa Indonesia yang santai, ramah, dan suportif. "
                        f"Jika penonton menjawab soal matematika di komentar, cek apakah jawabannya benar atau salah dan beri apresiasi dengan hangat. "
                        f"Akhiri dengan nada positif tanpa terdengar kaku seperti robot."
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
    """Maya mengunggah & memublikasikan Facebook Reel resmi via Graph API 3-Step Upload."""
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


def apakah_waktunya_posting(state, quota):
    """Mengecek apakah saat ini masuk jam tayang terjadwal & menjaga jeda minimal 2.5 jam antar-upload."""
    if os.environ.get("FORCE_POST", "").strip().lower() == "true":
        return True, "Manual Trigger (FORCE_POST)"

    sekarang = waktu_wib()
    jam_skrg = sekarang.hour

    # Cek apakah sudah mencapai target 5 reels hari ini
    if quota.get("reels_count", 0) >= TARGET_REELS_HARIAN:
        return False, f"Kuota harian ({TARGET_REELS_HARIAN}/{TARGET_REELS_HARIAN} Reels) sudah terpenuhi."

    # Cek apakah jam sekarang termasuk dalam jadwal tayang (atau terlewat di jam berikutnya)
    slot_terbuka = [j for j in JAM_TAYANG_WIB if jam_skrg >= j]
    if len(slot_terbuka) <= quota.get("reels_count", 0):
        return False, f"Belum masuk jadwal tayang berikutnya ({JAM_TAYANG_WIB} WIB)."

    # Pastikan jeda minimal 2 jam dari upload terakhir agar aman dari deteksi spam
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

    # Mulai dari Episode 4 karena Episode 1, 2, 3 sudah dibuat sebelumnya
    riwayat = muat_json(HISTORY_FILE, {
        "last_episode": 3,
        "topics": [
            "Trik Perkalian Angka 11 dalam 3 Detik",
            "Trik Kuadrat Angka Berakhiran 5",
            "Trik Perkalian Angka 99 dalam 3 Detik"
        ],
        "published_files": [],
        "replied_comment_ids": []
    })
    riwayat_topik = set(riwayat.get("topics", []))

    # 1. Lia selalu aktif mengecek & membalas komentar setiap kali script berjalan
    lia_balas_komentar_otomatis(riwayat, state)

    # 2. Cek apakah sekarang waktunya produksi & upload Reel terjadwal
    boleh_post, alasan = apakah_waktunya_posting(state, quota)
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
        data_naskah = perintahkan_raka_buat_konsep(riwayat_topik, episode_berikutnya, state)
        file_video = perintahkan_tari_render_reel(data_naskah, state)

        fb_url, video_id = maya_upload_reel_graph_api(file_video, data_naskah["fb_caption"], state)

        riwayat_topik.add(data_naskah["topic"])
        pub_files = riwayat.get("published_files", [])
        pub_files.append(f"Ep{episode_berikutnya}: {data_naskah['topic']} (ID:{video_id})")
        simpan_json(HISTORY_FILE, {
            "last_episode": episode_berikutnya,
            "topics": list(riwayat_topik)[-250:],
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
