import os
import re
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
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.0-flash"
]

MATH_VISUAL_SYSTEMS = [
    {
        "name": "Navy Blueprint Chalkboard",
        "bg_dark": "#0D192B",
        "bg_card": "#13233A",
        "accent": "#38BDF8",
        "highlight": "#FFB800",
        "success": "#22C55E"
    },
    {
        "name": "Emerald Smart-Board Studio",
        "bg_dark": "#071A17",
        "bg_card": "#0E2924",
        "accent": "#34D399",
        "highlight": "#FBBF24",
        "success": "#38BDF8"
    },
    {
        "name": "Obsidian Geometric Lab",
        "bg_dark": "#0B0F19",
        "bg_card": "#151C2E",
        "accent": "#60A5FA",
        "highlight": "#F97316",
        "success": "#22C55E"
    },
    {
        "name": "Royal Slate Abacus Grid",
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
                if any(skip in nama for skip in ("embedding", "tts", "audio", "vision", "1.0", "1.5")):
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


def _request_gemini(payload, timeout_sec=120):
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


def panggil_gemini_json(prompt_teks, timeout_sec=110):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {
            "temperature": 0.92,
            "responseMimeType": "application/json",
            "maxOutputTokens": 16384
        }
    }
    raw = _request_gemini(payload, timeout_sec=timeout_sec)
    raw = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip()
    return json.loads(raw)


def panggil_gemini_text(prompt_teks, timeout_sec=120, temp=0.75):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {"temperature": temp, "maxOutputTokens": 16384}
    }
    return _request_gemini(payload, timeout_sec=timeout_sec)


def perintahkan_raka_buat_konsep(riwayat_topik, riwayat_gaya, riwayat_hook, riwayat_konsep, episode_ke, state):
    update_crew(state, "raka", "Working", f"Riset tren paling dicari untuk Ep {episode_ke}...")

    seed_acak = f"MathTrick Ep {episode_ke} | {waktu_wib().strftime('%Y-%m-%d %H:%M:%S')} | #{random.randint(1000, 9999)}"

    prompt = f"""
Kamu adalah RAKA, Autonomous AI Researcher & Senior Creative Director untuk halaman Facebook Reels "{CHANNEL_NAME}".

TUGAS 1 — RISET MANDIRI (PALING DICARI):
Lakukan riset internal untuk memilih **1 topik Trik Hitung Cepat Matematika yang PALING SERING DICARI** di Indonesia (seperti kebutuhan siswa SD/SMP/SMA, tes CPNS, UTBK/SNBT, psikotes kerja, atau hitung cepat sehari-hari yang bikin penonton kaget & ingin share).
- **DILARANG** mengulang topik yang sudah pernah dibuat ini:
  {json.dumps(list(riwayat_topik)[-80:], ensure_ascii=False)}
- **DILARANG** mengulang konsep visual ini:
  {json.dumps(list(riwayat_konsep)[-30:], ensure_ascii=False)}
- **DILARANG** mengulang gaya hook yang baru saja dipakai ini:
  {json.dumps(list(riwayat_hook)[-5:], ensure_ascii=False)}

TUGAS 2 — RANCANG NASKAH 6 SEGMEN (HOOK TAJAM & NATURAL):
- Pastikan SEMUA perhitungan matematika 100% BENAR dan sudah kamu verifikasi ulang.
- Total TEPAT 6 segmen:
  1. Segmen 1 (Hook 3 Detik): Langsung tantang penonton dengan soal atau kesalahan umum tanpa basa-basi.
  2. Segmen 2 (Fokus Soal): Tunjukkan soalnya dengan jelas.
  3. Segmen 3 (Trik Rahasia - Langkah 1): Bongkar triknya secara visual & mudah.
  4. Segmen 4 (Hasil Akhir): Gabungkan dan tampilkan jawaban tepat dengan efek perayaan.
  5. Segmen 5 (Tantangan Komentar): Berikan 1 soal baru untuk dijawab penonton di komentar.
  6. Segmen 6 (Outro): Wajib mengandung kalimat **"jangan lupa follow akun ini ya!"**.
- **ATURAN SUARA NATURAL (`voice_text`):**
  - Bahasa Indonesia santai, energik, cepat, seperti kreator Reels muda.
  - **SEMUA ANGKA & SIMBOL DI `voice_text` WAJIB DIEJA KATA** (contoh: `tujuh puluh lima dikali tujuh puluh lima`).

TUGAS 3 — TENTUKAN IDENTITAS VISUAL UNIK:
Ciptakan sendiri palet warna (hex) yang kontras, modern, dan enak dilihat di layar HP untuk episode ini (berbeda dari sebelumnya: {json.dumps(list(riwayat_gaya)[-10:], ensure_ascii=False)}).

Seed: {seed_acak}

Kembalikan HANYA JSON valid:
{{
  "episode_number": {episode_ke},
  "topic": "Judul Singkat Trik",
  "alasan_riset": "Kenapa trik ini paling dicari & berpotensi viral",
  "hook_style": "Gaya hook yang kamu pilih",
  "visual_concept": "Nama unik konsep visual (contoh: diagonal_split_merge / glowing_nodes / chalkboard_erase)",
  "challenge_question": "85 × 85 = ?",
  "challenge_answer": "7225",
  "art_direction": "Nama Gaya Visual Unik Ep {episode_ke}",
  "visual_system": {{
    "name": "Nama Gaya Visual",
    "bg_dark": "#0A1120",
    "bg_card": "#121E36",
    "accent": "#38BDF8",
    "highlight": "#FACC15",
    "success": "#22C55E"
  }},
  "fb_caption": "Caption Facebook Reels tajam + soal tantangan + ajakan 'Jangan lupa follow akun ini ya!' + 7 hashtag relevan",
  "segments": [
    {{
      "scene_id": 1,
      "badge": "TES 3 DETIK",
      "headline": "BISA HITUNG TANPA KALKULATOR?",
      "visual_main": "75 × 75 = ?",
      "visual_sub": "Cuma 3 Detik!",
      "voice_text": "Ngitung tujuh puluh lima dikali tujuh puluh lima tanpa kalkulator? Tiga detik cukup!",
      "rate": "+10%",
      "pitch": "+4Hz",
      "pause_after": 0.25
    }}
  ]
}}
"""
    data_naskah = None
    for coba in range(1, 4):
        try:
            data_naskah = panggil_gemini_json(prompt, timeout_sec=110)
            if data_naskah and len(data_naskah.get("segments", [])) == 6:
                break
        except Exception as e:
            tambah_log(state, f"Raka mengulang riset Episode {episode_ke} ({coba}/3): {e}")
            time.sleep(3)

    if not data_naskah or len(data_naskah.get("segments", [])) != 6:
        raise RuntimeError(f"Raka gagal meriset konsep Episode {episode_ke} dari Gemini.")

    if not isinstance(data_naskah.get("visual_system"), dict):
        data_naskah["visual_system"] = random.choice(MATH_VISUAL_SYSTEMS)

    data_naskah.setdefault("hook_style", f"hook_ep{episode_ke}")
    data_naskah.setdefault("visual_concept", f"concept_ep{episode_ke}")

    seg6 = data_naskah["segments"][-1]
    if "follow" not in seg6.get("voice_text", "").lower():
        seg6["voice_text"] = "Biar nggak ketinggalan trik hitung cepat berikutnya, jangan lupa follow akun ini ya!"
    if "follow" not in data_naskah.get("fb_caption", "").lower():
        data_naskah["fb_caption"] += "\n\nJangan lupa follow akun ini ya! #MathTrick #TrikMatematika #HitungCepat"

    os.makedirs(STORYBOARD_DIR, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", f"ep{episode_ke}_{data_naskah['topic'][:30]}").strip("_")
    simpan_json(os.path.join(STORYBOARD_DIR, f"{safe_stem}.json"), data_naskah)

    update_crew(state, "raka", "Standby", f"Riset Ep {episode_ke}: '{data_naskah['topic'][:20]}...' siap!")
    tambah_log(state, f"Raka selesai riset mandiri Ep {episode_ke}: '{data_naskah['topic']}' ({data_naskah.get('alasan_riset', '')[:60]}).")
    return data_naskah


async def _sintesis_audio_id(teks, out_mp3, rate="+8%", pitch="+3Hz"):
    """Mencoba suara wanita Indonesia edge-tts; jika gagal, otomatis fallback ke gTTS Indonesia."""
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

            rate = seg.get("rate", "+10%")
            pitch = seg.get("pitch", "+4Hz")
            pause_after = float(seg.get("pause_after", 0.30))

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


def perintahkan_ai_ngoding_html(data_naskah, timeline, error_sebelumnya=""):
    """AI menulis sendiri 1 file HTML5 Canvas 2D lengkap dari nol (bukan template)."""
    vsys = json.dumps(data_naskah["visual_system"], ensure_ascii=False)
    tl_json = json.dumps(timeline, ensure_ascii=False)
    topik = data_naskah["topic"]
    konsep = data_naskah.get("visual_concept", "custom_dynamic")
    ep_num = data_naskah.get("episode_number", 1)

    catatan_fix = ""
    if error_sebelumnya:
        catatan_fix = f"""
PERINGATAN PENTING: Kode kamu sebelumnya ERROR saat dijalankan di Playwright Chromium:
{error_sebelumnya[:500]}
PERBAIKI error tersebut agar berjalan 100% mulus tanpa error JavaScript!
"""

    prompt = f"""
Kamu adalah Senior Creative Coder spesialis HTML5 Canvas 2D Motion Graphics.
TULIS **1 FILE HTML LENGKAP** (`<!DOCTYPE html>...</html>`) yang merender video animasi vertikal **1080x1920** untuk:
- Judul / Trik: "{topik}" (Episode {ep_num})
- Konsep Visual Unik: "{konsep}"
- Palet Warna: {vsys}
- Data Timeline Audio (WAJIB dipakai persis apa adanya): {tl_json}
{catatan_fix}

SYARAT TEKNIS WAJIB:
1. `<canvas id="stage" width="1080" height="1920"></canvas>`
2. Wajib mendefinisikan fungsi global: `window.renderAtTime = function(t) {{ ... }}`
   - Saat dipanggil dengan waktu `t` (dalam detik), fungsi ini menggambar frame pada waktu `t` berdasarkan array `TIMELINE`.
3. **ZERO TEMPLATE:** Buat animasi yang **benar-benar menjelaskan trik "{topik}"** secara visual (angka terbelah/bergeser dengan lerp, panah penghubung, lingkari angka penting, countdown 3-2-1 di segmen pertama, coretan cara lama jika relevan, dan efek selebrasi/konfeti saat jawaban muncul di segmen 4).
4. **SAFE ZONE REELS:**
   - Brand header di `y = 80..150`.
   - Area animasi utama di `x = 80..1000`, `y = 240..1360`.
   - Caption suara (subtitle karaoke per kata yang otomatis menyala mengikuti progres segmen) di `y = 1400..1630`.
   - Progress bar tipis di `y = 1710`.
5. Pastikan **tidak ada syntax error, tidak ada library eksternal/CDN** (100% Vanilla JS Canvas 2D agar cepat & offline-safe).

Balas HANYA dengan kode HTML murni mulai dari `<!DOCTYPE html>` sampai `</html>` tanpa teks penjelasan dan tanpa ```html.
"""
    raw_html = panggil_gemini_text(prompt, timeout_sec=120, temp=0.75)
    raw_html = re.sub(r"^```html|```$", "", raw_html, flags=re.MULTILINE).strip()
    start_idx = raw_html.lower().find("<!doctype html")
    if start_idx == -1:
        start_idx = raw_html.lower().find("<html")
    if start_idx != -1:
        raw_html = raw_html[start_idx:]
    end_idx = raw_html.lower().rfind("</html>")
    if end_idx != -1:
        raw_html = raw_html[:end_idx + 7]
    return raw_html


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

        update_crew(state, "tari", "Working", f"AI sedang ngoding animasi unik Ep {ep_num}...")
        last_err = ""
        sukses_render = False

        for coba_koding in range(1, 4):
            html_unik = perintahkan_ai_ngoding_html(data_naskah, timeline, error_sebelumnya=last_err)
            with open(temp_html, "w", encoding="utf-8") as f:
                f.write(html_unik)

            _bangun_runner_tari(tari_script_path, temp_html, temp_audio, out_mp4, ffmpeg_bin, total_dur, fps=fps)
            tambah_log(state, f"Tari merender kode mandiri AI Ep {ep_num} (percobaan {coba_koding}/3)...")

            hasil = subprocess.run(
                [sys.executable, tari_script_path],
                capture_output=True,
                text=True,
                timeout=600
            )
            if hasil.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) >= 50000:
                sukses_render = True
                break

            last_err = (hasil.stderr or hasil.stdout or "Unknown render error")[-600:]
            tambah_log(state, f"Kode AI Ep {ep_num} error, meminta AI memperbaiki sendiri ({coba_koding}/3)...")

        if not sukses_render:
            raise RuntimeError(f"Render mandiri Ep {ep_num} gagal setelah 3x perbaikan AI: {last_err}")

        tambah_log(state, f"BERHASIL! Video unik Ep {ep_num} selesai dirender ({total_dur:.1f} detik).")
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
    upload_url = start_data.get("upload_url", f"[https://rupload.facebook.com/video-upload/](https://rupload.facebook.com/video-upload/){GRAPH_API_VERSION}/{video_id}")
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

    fb_reel_url = f"[https://www.facebook.com/reel/](https://www.facebook.com/reel/){video_id}"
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
        "hook_styles": [],
        "visual_concepts": [],
        "published_files": [],
        "replied_comment_ids": []
    })
    riwayat_topik = set(riwayat.get("topics", []))
    riwayat_gaya = riwayat.get("styles", [])
    riwayat_hook = riwayat.get("hook_styles", [])
    riwayat_konsep = riwayat.get("visual_concepts", [])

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
        data_naskah = perintahkan_raka_buat_konsep(
            riwayat_topik, riwayat_gaya, riwayat_hook, riwayat_konsep, episode_berikutnya, state
        )
        file_video = perintahkan_tari_render_reel(data_naskah, state)

        fb_url, video_id = maya_upload_reel_graph_api(file_video, data_naskah["fb_caption"], state)

        riwayat_topik.add(data_naskah["topic"])
        riwayat_gaya.append(data_naskah.get("art_direction", ""))
        riwayat_hook.append(data_naskah.get("hook_style", ""))
        riwayat_konsep.append(data_naskah.get("visual_concept", ""))
        pub_files = riwayat.get("published_files", [])
        pub_files.append(f"Ep{episode_berikutnya}: {data_naskah['topic']} (ID:{video_id})")
        simpan_json(HISTORY_FILE, {
            "last_episode": episode_berikutnya,
            "topics": list(riwayat_topik)[-250:],
            "styles": riwayat_gaya[-50:],
            "hook_styles": riwayat_hook[-50:],
            "visual_concepts": riwayat_konsep[-50:],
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
