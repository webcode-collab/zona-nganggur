import os
import json
import time
import random
import asyncio
import subprocess
import urllib.request
from datetime import datetime, timezone, timedelta
import edge_tts
from playwright.async_api import async_playwright

# ==============================================================================
# KONFIGURASI UTAMA (720x1280 @ 30fps - Bersih Tanpa Watermark Pribadi)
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

# ==============================================================================
# 1. MANAJEMEN JADWAL WIB & ANTI-DUPLIKAT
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
    """
    3 Jadwal Tayang Harian (WIB):
    - Shift 1 (12:00 WIB) -> Masalah Ekonomi & Rezeki
    - Shift 2 (18:30 WIB) -> Masalah Rumah Tangga & Pasangan
    - Shift 3 (21:30 WIB) -> Beban Hidup & Overthinking Malam
    """
    jam = now_wib.hour
    tgl = now_wib.strftime("%Y-%m-%d")

    if 10 <= jam < 16:
        return f"{tgl}_shift1_1200", "ekonomi", "12:00 WIB"
    elif 16 <= jam < 20:
        return f"{tgl}_shift2_1830", "rumah_tangga", "18:30 WIB"
    else:
        return f"{tgl}_shift3_2130", "beban_hidup", "21:30 WIB"

def call_gemini(prompt, temperature=0.85):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diset di GitHub Secrets!")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature}
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        return res["candidates"][0]["content"]["parts"][0]["text"].strip()

# ==============================================================================
# 2. KARYAWAN AI #1: RISET IDE & PENULIS NASKAH UNIK HARIAN
# ==============================================================================
def riset_ide_dan_naskah(tema, history):
    riwayat_judul = history.get("used_titles", [])[-40:]
    deskripsi_pilar = {
        "ekonomi": "masalah ekonomi keluarga, cicilan, usaha sepi, gaji pas-pasan, dan ikhtiar menjemput rezeki",
        "rumah_tangga": "masalah rumah tangga, salah paham suami-istri, ego, lelah mengurus rumah/anak, dan menjaga keharmonisan",
        "beban_hidup": "beban hidup berat, rasa lelah batin, membandingkan diri dengan orang lain, overthinking malam hari, dan semangat pulih"
    }[tema]

    prompt = f"""Kamu adalah Direktur Kreatif & Penulis Naskah untuk halaman Facebook Reels bertema refleksi kehidupan Indonesia.
Tugasmu: Cari 1 sudut pandang cerita yang SANGAT SPESIFIK, menyentuh, membumi, dan belum pernah dibahas dari pilar: {deskripsi_pilar}.
DILARANG mengulang atau mirip dengan judul-judul sebelumnya ini: {json.dumps(riwayat_judul, ensure_ascii=False)}.

Balas HANYA dalam format JSON valid (tanpa ```json) dengan struktur:
{{
  "judul": "Judul spesifik 4-7 kata",
  "konsep_visual": "Deskripsi detail latar ruangan, waktu, ekspresi, dan gerakan tubuh karakter manusia yang berubah dari tertekan menjadi tenang sesuai alur cerita (bahasa Indonesia, 2-3 kalimat)",
  "hook": "Kalimat pembuka 10-18 kata yang langsung menghentikan scroll orang yang sedang lelah",
  "isi": "2-3 kalimat nasihat hangat, dewasa, tidak menggurui, penuh empati (35-50 kata)",
  "penutup": "1 kalimat penguat + pertanyaan ringan untuk memancing komentar audiens (12-20 kata)",
  "caption_fb": "Caption Facebook Reels singkat 2 baris yang hangat + 4 hashtag relevan",
  "suara": "pilih salah satu sesuai karakter utama cerita: id-ID-GadisNeural atau id-ID-ArdiNeural"
}}"""

    raw = call_gemini(prompt, temperature=0.9)
    raw = raw.replace("```json", "").replace("```", "").strip()
    naskah = json.loads(raw)
    naskah["tema"] = tema
    print(f"[Karyawan 1 - Penulis] Ide baru ditemukan: {naskah['judul']}")
    return naskah

# ==============================================================================
# 3. KARYAWAN AI #2: NARATOR SUARA HANGAT (EDGE-TTS) & TIMESTAMPS
# ==============================================================================
async def rekam_suara_dan_subtitle(naskah, out_mp3="voice.mp3"):
    full_text = f"{naskah['hook']} ... {naskah['isi']} ... {naskah['penutup']}"
    suara = naskah.get("suara", "id-ID-GadisNeural")
    if suara not in ("id-ID-GadisNeural", "id-ID-ArdiNeural"):
        suara = "id-ID-GadisNeural"

    communicate = edge_tts.Communicate(text=full_text, voice=suara, rate="-7%", pitch="-2Hz")
    words = []
    with open(out_mp3, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                st = chunk["offset"] / 10_000_000.0
                dur = chunk["duration"] / 10_000_000.0
                words.append({"text": chunk["text"], "start": st, "end": st + dur})

    durasi = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", out_mp3
    ]).decode().strip())

    subtitles = []
    if words:
        buf, st_time = [], words[0]["start"]
        for w in words:
            buf.append(w["text"])
            if len(buf) >= 4 or w["text"].endswith((".", ",", "?", "!")):
                subtitles.append({"start": st_time, "end": w["end"] + 0.15, "text": " ".join(buf)})
                buf, st_time = [], w["end"]
        if buf:
            subtitles.append({"start": st_time, "end": durasi, "text": " ".join(buf)})
    else:
        bagian = [naskah["hook"], naskah["isi"], naskah["penutup"]]
        per_bag = durasi / 3.0
        for i, kal in enumerate(bagian):
            kata = kal.split()
            grup = [" ".join(kata[j:j+4]) for j in range(0, len(kata), 4)]
            d_sub = per_bag / max(1, len(grup))
            for k, g in enumerate(grup):
                subtitles.append({"start": i * per_bag + k * d_sub, "end": i * per_bag + (k + 1) * d_sub, "text": g})

    print(f"[Karyawan 2 - Narator] Audio selesai ({durasi:.1f} detik, {len(subtitles)} baris subtitle)")
    return durasi, subtitles

def buat_musik_ambient(durasi, out_wav="bgm.wav"):
    d = durasi + 1.5
    flt = (
        f"sine=frequency=174.61:duration={d}[a];"
        f"sine=frequency=220.00:duration={d}[b];"
        f"sine=frequency=261.63:duration={d}[c];"
        f"[a][b][c]amix=inputs=3:duration=longest,lowpass=f=380,"
        f"tremolo=f=0.22:d=0.35,afade=t=in:st=0:d=2,afade=t=out:st={max(0.5, d-2.5)}:d=2.5,volume=0.13[out]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-filter_complex", flt, "-map", "[out]", "-t", str(d), out_wav
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

# ==============================================================================
# 4. KARYAWAN AI #3: SELF-CODING ANIMATOR (MENULIS KODE HTML5 CANVAS SENDIRI)
# ==============================================================================
def self_coding_animator(naskah, durasi, subtitles, error_sebelumnya=""):
    subs_json = json.dumps(subtitles, ensure_ascii=False)
    judul_json = json.dumps(naskah["judul"], ensure_ascii=False)

    catatan_fix = ""
    if error_sebelumnya:
        catatan_fix = f"\nPERBAIKI ERROR DARI PERCOBAAN SEBELUMNYA INI:\n{error_sebelumnya}\n"

    prompt = f"""Kamu adalah Senior Creative Coder & 2D Canvas Animator.
Tugasmu: Tulis kode HTML5 + JavaScript lengkap dari nol untuk merender animasi cerita vertikal {WIDTH}x{HEIGHT} berdurasi {durasi:.2f} detik.

DETAIL CERITA & KONSEP VISUAL YANG HARUS DIGAMBAR:
- Judul: {naskah['judul']}
- Pilar Tema: {naskah['tema']}
- Konsep Visual Spesifik: {naskah['konsep_visual']}
{catatan_fix}

ATURAN WAJIB KODE (AGAR KARAKTER LUWES & TIDAK ERROR):
1. Jangan tampilkan watermark nama pribadi apa pun.
2. Harus mendefinisikan fungsi global `window.renderFrame(t)` di mana `t` adalah waktu dalam detik (0 sampai {durasi:.2f}), dan langsung memanggil `window.renderFrame(0)` saat halaman dimuat.
3. Gambar latar ruangan/suasana yang kaya dan atmosferik sesuai konsep visual (pencahayaan hangat, bayangan, objek pendukung cerita seperti meja, jendela, hujan, lampu kamar, kopi mengepul, dll).
4. Gambar karakter manusia 2D berproporsi natural (bukan stickman garis tipis) menggunakan kurva Bezier/quadraticCurveTo berlapis:
   - Gerakan napas halus (`Math.sin(t * 2)`) pada bahu dan dada.
   - Mata berkedip periodik secara natural.
   - Artikulasi lengan, kepala, dan ekspresi alis/mulut yang berubah mulus dari posisi tertekan/lelah di awal (`t = 0`) menjadi lega/tenang/berharap di akhir (`t = {durasi:.2f}`).
   - Rambut/pakaian atau partikel cahaya/hujan ikut bergerak organik mengikuti waktu `t`.
5. Di area bawah (`y = 820` hingga `1160`), tampilkan gradasi gelap lembut agar teks subtitle berikut terbaca sangat jelas (font bold 40px sans-serif putih dengan shadow hitam, auto word-wrap rapi di tengah layar):
   const SUBTITLES = {subs_json};
6. Di area atas (`y = 110`), tampilkan judul kecil elegan: {judul_json}.
7. Balas HANYA dengan kode HTML lengkap dimulai dari `<!DOCTYPE html>` hingga `</html>` tanpa penjelasan teks atau markdown ```html."""

    html_code = call_gemini(prompt, temperature=0.7)
    html_code = html_code.replace("```html", "").replace("```", "").strip()
    if not html_code.startswith("<!DOCTYPE"):
        idx = html_code.find("<!DOCTYPE")
        if idx != -1:
            html_code = html_code[idx:]
    with open("scene_dinamis.html", "w", encoding="utf-8") as f:
        f.write(html_code)
    print("[Karyawan 3 - Self-Coding AI] Berhasil menulis kode animasi scene_dinamis.html!")

# ==============================================================================
# 5. KARYAWAN AI #4: RENDERER & QA (AUTO-HEALING JIKA KODE AI ERROR)
# ==============================================================================
async def render_video_dengan_qa(naskah, durasi, subtitles, out_mp4="output_reels.mp4"):
    total_frames = int(math.ceil(durasi * FPS))
    error_log = ""

    for attempt in range(1, 4):
        try:
            self_coding_animator(naskah, durasi, subtitles, error_sebelumnya=error_log)
            html_path = "file://" + os.path.abspath("scene_dinamis.html")

            ffmpeg_cmd = [
                "ffmpeg", "-y",
                "-f", "rawvideo", "-vcodec", "rawvideo",
                "-s", f"{WIDTH}x{HEIGHT}", "-pix_fmt", "rgba",
                "-r", str(FPS), "-i", "-",
                "-i", "voice.mp3", "-i", "bgm.wav",
                "-filter_complex", "[1:a]volume=1.15[v];[2:a]volume=0.85[m];[v][m]amix=inputs=2:duration=first[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-shortest", out_mp4
            ]
            proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

            async with async_playwright() as p:
                browser = await p.chromium.launch()
                page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
                page_errors = []
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                await page.goto(html_path, wait_until="load")
                has_fn = await page.evaluate("typeof window.renderFrame === 'function'")
                if not has_fn:
                    raise RuntimeError("Fungsi window.renderFrame(t) tidak ditemukan di kode HTML AI.")

                for frame_idx in range(total_frames):
                    t = frame_idx / float(FPS)
                    await page.evaluate(f"window.renderFrame({t:.4f})")
                    if page_errors:
                        raise RuntimeError(f"JS Runtime Error: {page_errors[0]}")
                    raw_rgba = await page.evaluate("""() => {
                        const c = document.querySelector('canvas');
                        if (!c) throw new Error('Elemen <canvas> tidak ditemukan');
                        const ctx = c.getContext('2d');
                        return Array.from(ctx.getImageData(0, 0, c.width, c.height).data);
                    }""")
                    proc.stdin.write(bytes(raw_rgba))

                await browser.close()

            proc.stdin.close()
            proc.wait()
            if proc.returncode != 0:
                raise RuntimeError(f"FFmpeg gagal dengan kode {proc.returncode}")

            print(f"[Karyawan 4 - QA & Render] Video {out_mp4} selesai dirender ({total_frames} frames)!")
            return True

        except Exception as e:
            error_log = str(e)
            print(f"[QA Self-Healing] Percobaan {attempt} gagal ({error_log}), menyuruh AI menulis ulang kode...")
            if attempt == 3:
                raise RuntimeError(f"Gagal setelah 3x percobaan self-coding: {error_log}")

# ==============================================================================
# 6. KARYAWAN AI #5: ADMIN FACEBOOK REELS (UPLOAD OTOMATIS VIA GRAPH API)
# ==============================================================================
def upload_facebook_reels(video_path, caption):
    if not FB_PAGE_ID or not FB_ACCESS_TOKEN:
        print("[Admin FB] FB_PAGE_ID atau FB_ACCESS_TOKEN kosong. Mode simulasi lokal selesai.")
        return "SIMULATED_VIDEO_ID"

    # Step 1: Initialize Upload Session
    init_url = f"https://graph.facebook.com/v21.0/{FB_PAGE_ID}/video_reels"
    init_data = json.dumps({
        "upload_phase": "start",
        "access_token": FB_ACCESS_TOKEN
    }).encode("utf-8")
    req1 = urllib.request.Request(init_url, data=init_data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req1, timeout=30) as r1:
        res1 = json.loads(r1.read().decode("utf-8"))
        video_id = res1["video_id"]
        upload_url = res1["upload_url"]

    # Step 2: Upload Binary Video
    file_size = os.path.getsize(video_path)
    with open(video_path, "rb") as vf:
        video_bytes = vf.read()

    req2 = urllib.request.Request(upload_url, data=video_bytes, headers={
        "Authorization": f"OAuth {FB_ACCESS_TOKEN}",
        "offset": "0",
        "file_size": str(file_size),
        "Content-Type": "application/octet-stream"
    })
    with urllib.request.urlopen(req2, timeout=120) as r2:
        _ = r2.read()

    # Step 3: Publish Reels
    pub_data = json.dumps({
        "upload_phase": "finish",
        "video_id": video_id,
        "video_state": "PUBLISHED",
        "description": caption,
        "access_token": FB_ACCESS_TOKEN
    }).encode("utf-8")
    req3 = urllib.request.Request(init_url, data=pub_data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req3, timeout=30) as r3:
        res3 = json.loads(r3.read().decode("utf-8"))
        print(f"[Admin FB] Sukses tayang di Facebook Reels! Video ID: {video_id} | Response: {res3}")
        return video_id

# ==============================================================================
# EKSEKUSI UTAMA WORKER
# ==============================================================================
async def main():
    now_wib = datetime.now(WIB)
    slot_id, tema, label_jam = cek_jadwal_wib(now_wib)
    force_run = os.environ.get("FORCE_RUN", "false").lower() == "true"

    history = load_json(HISTORY_FILE, {"posted_slots": [], "used_titles": [], "logs": []})

    if slot_id in history["posted_slots"] and not force_run:
        print(f"[Info] Slot {slot_id} ({label_jam}) sudah tayang hari ini. Melewati eksekusi.")
        return

    print(f"=== MEMULAI SHIFT KARYAWAN AI: {slot_id} | Target: {label_jam} | Tema: {tema.upper()} ===")

    naskah = riset_ide_dan_naskah(tema, history)
    durasi, subtitles = await rekam_suara_dan_subtitle(naskah, "voice.mp3")
    buat_musik_ambient(durasi, "bgm.wav")
    await render_video_dengan_qa(naskah, durasi, subtitles, "output_reels.mp4")

    caption = f"{naskah['judul']}\n\n{naskah['caption_fb']}"
    video_id = upload_facebook_reels("output_reels.mp4", caption)

    # Simpan riwayat agar topik tidak pernah berulang
    if slot_id not in history["posted_slots"]:
        history["posted_slots"].append(slot_id)
    history["used_titles"].append(naskah["judul"])
    history["logs"].append({
        "waktu_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "slot": slot_id,
        "tema": tema,
        "judul": naskah["judul"],
        "video_id": video_id
    })
    # Jaga ukuran file log tetap ramping (simpan 100 terakhir)
    history["posted_slots"] = history["posted_slots"][-90:]
    history["used_titles"] = history["used_titles"][-150:]
    history["logs"] = history["logs"][-100:]
    save_json(HISTORY_FILE, history)

    save_json(STATUS_FILE, {
        "last_run_wib": now_wib.strftime("%Y-%m-%d %H:%M:%S WIB"),
        "last_slot": slot_id,
        "last_title": naskah["judul"],
        "status": "SUCCESS"
    })

if __name__ == "__main__":
    asyncio.run(main())
