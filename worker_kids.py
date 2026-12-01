import os
import re
import json
import glob
import random
import subprocess
from datetime import datetime, timezone, timedelta
import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

WIB = timezone(timedelta(hours=7))
STATUS_FILE = "status_kids.json"
QUEUE_FILE = "antrean_kids.json"
HISTORY_FILE = "riwayat_kids.json"

INBOX_LAGU_DIR = os.path.join("studio_3d", "inbox_lagu")
LAGU_QUEUE_FILE = "lagu_masuk_lt2.json"
LAGU_OUTPUT_DIR = os.path.join("studio_3d", "output")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
YOUTUBE_TOKEN_KIDS_JSON = os.environ.get("YOUTUBE_TOKEN_KIDS_JSON", "").strip()
YOUTUBE_COOKIES_TXT = os.environ.get("YOUTUBE_COOKIES_TXT", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

# Tetap False (Not Made for Kids) agar komentar, lonceng, & monetisasi aktif penuh
MADE_FOR_KIDS = False

# Kata kunci konten ramah anak & keluarga (animasi petualangan, dongeng, sains seru, hewan lucu, lagu anak)
KATA_KUNCI_ANAK = [
    "animasi petualangan keluarga sub indo hd",
    "cerita dongeng fantasi animasi 3d sub indo",
    "fakta unik hewan lucu untuk semua umur hd",
    "eksperimen sains seru dan kreatif hd",
    "film pendek animasi 3d tanpa dialog inspiratif hd",
    "kereta api mainan dan miniatur petualangan hd",
    "lagu lagu anak anak indonesia animasi hd"
]

POLA_JUDOL = re.compile(
    r"(slot|gacor|maxwin|zeus|scatter|togel|judi|depo|withdraw|situs\s*resmi|link\s*bio|rtp\s*live|mahjong\s*ways|pragmatic|sbobet|bola88|jp\s*paus)",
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

def opsi_ytdlp_anti_bot():
    opsi = [
        "--js-runtimes", "node",
        "--remote-components", "ejs:github",
        "--extractor-args", "youtube:player_client=tv_embedded,web_safari,web"
    ]
    if YOUTUBE_COOKIES_TXT:
        with open("yt_cookies_lt2.txt", "w", encoding="utf-8") as f:
            f.write(YOUTUBE_COOKIES_TXT)
        opsi.extend(["--cookies", "yt_cookies_lt2.txt"])
    return opsi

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
        res = requests.post(url, json=payload, timeout=30)
        if res.ok:
            data = res.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[Gemini Error] {e}")
    return ""

def cek_lagu_baru_lantai_2(state):
    """Mengecek lagu (.mp3/.wav) yang diunggah manual ke Lantai 2 via dashboard."""
    os.makedirs(INBOX_LAGU_DIR, exist_ok=True)
    os.makedirs(LAGU_OUTPUT_DIR, exist_ok=True)

    antrean = muat_json(LAGU_QUEUE_FILE, {"pending": [], "processed": []})
    pending = antrean.get("pending", [])
    processed = set(antrean.get("processed", []))

    for ext in ("*.mp3", "*.wav", "*.m4a", "*.ogg"):
        for fpath in sorted(glob.glob(os.path.join(INBOX_LAGU_DIR, ext))):
            nama_file = os.path.basename(fpath)
            if nama_file not in processed and not any(item.get("filename") == nama_file for item in pending):
                pending.append({
                    "filename": nama_file,
                    "filepath": os.path.abspath(fpath),
                    "title": os.path.splitext(nama_file)[0].replace("_", " ").title(),
                    "lyrics": "",
                    "platforms": ["youtube", "shorts", "tiktok", "reels"],
                    "added_at": str_wib()
                })

    if not pending:
        state["active_song_job"] = None
        return None

    job_aktif = pending[0]
    fpath = os.path.join(INBOX_LAGU_DIR, job_aktif.get("filename", ""))
    if os.path.exists(fpath):
        job_aktif["filepath"] = os.path.abspath(fpath)
    elif not os.path.exists(job_aktif.get("filepath", "")):
        tambah_log(state, f"Lantai 2: File lagu '{job_aktif.get('filename')}' tidak ditemukan di {INBOX_LAGU_DIR}.")
        pending.pop(0)
        antrean["pending"] = pending
        simpan_json(LAGU_QUEUE_FILE, antrean)
        return None

    antrean["pending"] = pending
    simpan_json(LAGU_QUEUE_FILE, antrean)

    state["active_song_job"] = job_aktif
    update_crew(state, "bos_jem", "Working", f"Lagu masuk: {job_aktif['title']} (Siap diproses)")
    update_crew(state, "nana", "Working", f"Menyiapkan storyboard lagu: {job_aktif['title']}")
    tambah_log(state, f"Lantai 2 menerima lagu baru: {job_aktif['filename']} -> tim AI mulai bersiap.")
    return job_aktif

def moderasi_dan_balas_komentar(youtube, state):
    """Indah Lantai 2: Hapus komentar spam judol & balas komentar penonton."""
    update_crew(state, "indah", "Working", "Memindai komentar baru & menyapu spam judol...")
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

        judol_terhapus = 0
        komentar_dibalas = 0

        for item in threads_res.get("items", []):
            top = item["snippet"]["topLevelComment"]
            comment_id = top["id"]
            c_snip = top["snippet"]
            author_channel = c_snip.get("authorChannelId", {}).get("value", "")
            teks_asli = c_snip.get("textOriginal", "")

            if author_channel == channel_id:
                continue

            teks_bersih = re.sub(r"[^a-zA-Z0-9\s]", "", teks_asli)
            if POLA_JUDOL.search(teks_asli) or POLA_JUDOL.search(teks_bersih):
                try:
                    youtube.comments().setModerationStatus(
                        id=comment_id,
                        moderationStatus="rejected"
                    ).execute()
                    judol_terhapus += 1
                    continue
                except Exception as e:
                    print(f"[Gagal hapus judol] {e}")

            sudah_dibalas = False
            for rep in item.get("replies", {}).get("comments", []):
                rep_author = rep["snippet"].get("authorChannelId", {}).get("value", "")
                if rep_author == channel_id:
                    sudah_dibalas = True
                    break

            if not sudah_dibalas and komentar_dibalas < 5:
                prompt = (
                    "Kamu adalah admin channel YouTube hiburan ramah anak & keluarga (Zona Anak) yang sopan, ceria, dan positif. "
                    f"Balas komentar penonton berikut dalam bahasa Indonesia ramah (maksimal 18 kata, tanpa hashtag, tanpa link):\n"
                    f"Komentar: \"{teks_asli}\""
                )
                balasan = panggil_gemini(prompt)
                if not balasan:
                    balasan = "Terima kasih sudah menonton! Bagian mana dari cerita ini yang paling kamu suka?"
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
                except Exception as e:
                    print(f"[Gagal balas komen] {e}")

        state["deleted_judol_count"] = state.get("deleted_judol_count", 0) + judol_terhapus
        if judol_terhapus > 0 or komentar_dibalas > 0:
            tambah_log(state, f"Indah (Lt.2): Menghapus {judol_terhapus} spam judol & membalas {komentar_dibalas} komentar penonton.")
            update_crew(state, "indah", "Working", f"Sapu {judol_terhapus} judol • Balas {komentar_dibalas} komen")
        else:
            update_crew(state, "indah", "Working", "Siaga 23 jam • Komentar Lt.2 bersih")
    except Exception as e:
        print(f"[Moderasi Lt.2 Error] {e}")

def deteksi_bahasa_indonesia(judul):
    kata_indo = ["sub indo", "bahasa indonesia", "dubbing", "cerita", "petualangan", "dongeng", "fakta", "hewan", "lucu", "seru", "anak", "lagu"]
    j_low = judul.lower()
    return any(k in j_low for k in kata_indo)

def cari_kandidat_konten_anak(mode_shorts, riwayat_ids, state):
    """Nana meriset konten ramah anak & keluarga viral HD (>=720p), mirip pola Lantai 1."""
    update_crew(state, "nana", "Working", f"Riset konten ramah anak {'Shorts' if mode_shorts else 'Panjang'} HD...")

    q_data = muat_json(QUEUE_FILE, {"queue": []})
    queue = q_data.get("queue", [])
    if queue:
        url_prioritas = queue.pop(0)
        simpan_json(QUEUE_FILE, {"queue": queue})
        tambah_log(state, f"Nana mengambil link cadangan Lantai 2: {url_prioritas}")
        return {
            "url": url_prioritas,
            "title": "Konten Pilihan Antrean Lantai 2",
            "id": url_prioritas,
            "engagement_score": 99999,
            "dub_type": "Link Cadangan Lt.2"
        }

    kueri = random.choice(KATA_KUNCI_ANAK)
    if mode_shorts:
        kueri += " #shorts"

    cmd = [
        "yt-dlp",
        *opsi_ytdlp_anti_bot(),
        f"ytsearch15:{kueri}",
        "--dump-json",
        "--flat-playlist",
        "--no-warnings"
    ]
    try:
        out = subprocess.check_output(cmd, text=True, timeout=60)
    except Exception as e:
        tambah_log(state, f"Nana gagal pencarian yt-dlp: {e}")
        return None

    kandidat_valid = []
    watchlist = []

    for line in out.strip().splitlines():
        try:
            item = json.loads(line)
            vid_id = item.get("id", "")
            title = item.get("title", "")
            dur = item.get("duration") or 0
            views = item.get("view_count") or 0

            if not vid_id or vid_id in riwayat_ids:
                continue

            if mode_shorts:
                if not (15 <= dur <= 59):
                    continue
            else:
                if not (300 <= dur <= 10800):
                    continue

            is_indo = deteksi_bahasa_indonesia(title)
            skor = views * (2 if is_indo else 1)
            label_bahasa = "Sub/Dub Indo HD" if is_indo else "Visual Universal HD"

            url = f"https://www.youtube.com/watch?v={vid_id}"
            kandidat_valid.append({
                "id": vid_id,
                "url": url,
                "title": title,
                "duration": dur,
                "engagement_score": skor,
                "dub_type": label_bahasa
            })
            if len(watchlist) < 5:
                watchlist.append({
                    "title": title,
                    "url": url,
                    "engagement_score": views,
                    "dub_type": label_bahasa
                })
        except Exception:
            continue

    if watchlist:
        state["watchlist"] = watchlist

    if not kandidat_valid:
        return None

    kandidat_valid.sort(key=lambda x: x["engagement_score"], reverse=True)
    terpilih = kandidat_valid[0]
    update_crew(state, "nana", "Standby", f"Kandidat terpilih: {terpilih['title'][:38]}...")
    return terpilih

def unduh_dan_rakit_hd(kandidat, mode_shorts, state):
    """Bimo mengunduh & memastikan kualitas gambar minimal HD 720p."""
    update_crew(state, "bimo", "Working", "Mengunduh & merakit video HD (>=720p)...")
    for f in glob.glob("temp_lt2_*"):
        try:
            os.remove(f)
        except Exception:
            pass

    output_template = "temp_lt2_raw.%(ext)s"
    format_selector = "bestvideo[height>=720]+bestaudio/best[height>=720]/bestvideo+bestaudio/best"

    cmd = [
        "yt-dlp",
        *opsi_ytdlp_anti_bot(),
        kandidat["url"],
        "-f", format_selector,
        "--merge-output-format", "mp4",
        "-o", output_template,
        "--no-playlist",
        "--max-filesize", "1800M"
    ]
    try:
        subprocess.run(cmd, check=True, timeout=600)
    except Exception as e:
        tambah_log(state, f"Bimo gagal mengunduh kandidat HD: {e}")
        return None

    files = glob.glob("temp_lt2_raw*.mp4")
    if not files:
        return None

    raw_file = files[0]
    try:
        probe = subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=height", "-of", "csv=p=0", raw_file
        ], text=True).strip()
        height = int(probe.splitlines()[0])
        if height < 720:
            tambah_log(state, f"Bimo menolak video karena resolusi di bawah 720p ({height}p).")
            os.remove(raw_file)
            return None
    except Exception:
        pass

    update_crew(state, "bimo", "Standby", "Render HD >=720p lolos audit!")
    return raw_file

def buat_metadata_seo(judul_asal, mode_shorts, state):
    """Dina menyusun judul & SEO ramah keluarga (Not Made for Kids)."""
    update_crew(state, "dina", "Working", "Menyusun judul menarik & SEO ramah keluarga...")
    jenis = "YouTube Shorts (vertikal singkat)" if mode_shorts else "Video Panjang Hiburan & Edukasi Keluarga"
    prompt = (
        f"Buatkan metadata SEO YouTube bahasa Indonesia yang menarik, positif, dan ramah keluarga untuk {jenis} berdasarkan judul referensi:\n"
        f"\"{judul_asal}\"\n\n"
        "Balas HANYA dalam format JSON valid tanpa markdown:\n"
        "{\"title\": \"judul maksimal 85 karakter\", \"description\": \"deskripsi singkat 2 paragraf + ajakan subscribe\", \"tags\": [\"animasi\", \"ceritapendek\", \"hiburankeluarga\"]}"
    )
    hasil = panggil_gemini(prompt)
    try:
        bersih = re.sub(r"^```json|```$", "", hasil.strip(), flags=re.MULTILINE).strip()
        meta = json.loads(bersih)
        if mode_shorts and "#shorts" not in meta["title"].lower():
            meta["title"] = (meta["title"][:76] + " #Shorts").strip()
        return meta
    except Exception:
        prefix = "Kisah Seru & Menarik! " if not mode_shorts else "Momen Seru & Lucu! #Shorts "
        return {
            "title": (prefix + judul_asal)[:85],
            "description": f"{judul_asal}\n\nSelamat menonton! Jangan lupa like, komentar, dan subscribe channel Zona Anak untuk cerita seru lainnya.",
            "tags": ["animasi", "petualangan", "edukasi", "shorts" if mode_shorts else "ceritaanak"]
        }

def upload_ke_youtube(youtube, file_path, meta, state):
    update_crew(state, "dina", "Working", "Mengunggah video ke channel Lantai 2...")
    body = {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta.get("tags", []),
            "categoryId": "24"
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
        "youtube_title": meta["title"],
        "youtube_url": yt_url
    }
    update_crew(state, "dina", "Standby", "Publikasi Lantai 2 sukses!")
    return vid_id, yt_url

def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")
    jam_sekarang = waktu_wib().hour

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "nana": {"name": "Nana", "role": "Kids & Family Trend Researcher", "division": "Riset Konten Anak & Keluarga Viral", "status": "Standby", "bubble": "Siap riset konten ramah anak"},
        "bimo": {"name": "Bimo", "role": "HD Video Assembler & Quality Control", "division": "Unduh & Audit Resolusi HD (>=720p)", "status": "Standby", "bubble": "Siap rakit video HD"},
        "dina": {"name": "Dina", "role": "Family SEO & Audience Specialist", "division": "Judul Menarik, SEO & Not Made for Kids", "status": "Standby", "bubble": "Siap optimasi SEO"},
        "indah": {"name": "Indah", "role": "23H Community & Anti-Judol Moderator", "division": "Hapus Judol & Balas Komen (1-5 mnt)", "status": "Working", "bubble": "Siaga 23 jam sapu judol"},
        "bos_jem": {"name": "Bos Jem", "role": "Head of Studio (Lantai 1 & 2)", "division": "Pengawasan Drama AI & Zona Anak", "status": "Monitoring", "bubble": "Mengawasi Lantai 2"}
    }
    if "crew" not in state or not isinstance(state["crew"], dict):
        state["crew"] = default_crew
    else:
        for k, v in default_crew.items():
            if k not in state["crew"]:
                state["crew"][k] = v
            else:
                state["crew"][k]["role"] = v["role"]
                state["crew"][k]["division"] = v["division"]

    state.setdefault("deleted_judol_count", 0)
    state.setdefault("watchlist", [])
    state.setdefault("latest_seo", {})
    state.setdefault("logs", [])
    state["made_for_kids"] = MADE_FOR_KIDS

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

    riwayat = muat_json(HISTORY_FILE, {"uploaded_ids": []})
    uploaded_ids = set(riwayat.get("uploaded_ids", []))

    youtube = get_youtube_service()

    # 1. Indah memoderasi judol & membalas komentar penonton
    moderasi_dan_balas_komentar(youtube, state)

    # 2. Prioritas Tahap 1: Cek lagu yang diunggah manual ke Lantai 2
    job_lagu = cek_lagu_baru_lantai_2(state)
    if job_lagu:
        state["active_work"] = 1
        tambah_log(state, f"Lagu Lantai 2 siap diproses di Tahap 2: {job_lagu['title']} ({job_lagu['filename']})")
        state["last_updated"] = str_wib()
        simpan_json(STATUS_FILE, state)
        return

    # 3. Cek kuota harian Lantai 2 (1 Shorts + 1 Video Panjang)
    target_mode = None
    if quota.get("shorts_count", 0) < 1:
        target_mode = "shorts"
    elif quota.get("long_count", 0) < 1:
        target_mode = "long"

    if target_mode is None:
        state["active_work"] = 0
        state["need_backup_link"] = False
        update_crew(state, "bos_jem", "Monitoring", "Kuota Lantai 2 hari ini tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    is_shorts = (target_mode == "shorts")
    tambah_log(state, f"Memulai shift produksi Lantai 2 ({'Shorts' if is_shorts else 'Panjang'})...")

    kandidat = cari_kandidat_konten_anak(is_shorts, uploaded_ids, state)
    if not kandidat:
        state["need_backup_link"] = True
        tambah_log(state, "Belum ditemukan kandidat baru. Menunggu link cadangan di antrean_kids.json.")
        kirim_telegram("⚠️ <b>[LANTAI 2 — ZONA ANAK]</b> Tim belum menemukan kandidat baru. Tempel link video ramah anak di dashboard Lantai 2!")
    else:
        file_video = unduh_dan_rakit_hd(kandidat, is_shorts, state)
        if not file_video:
            state["need_backup_link"] = True
            tambah_log(state, "Unduhan gagal/resolusi <720p. Meminta link cadangan di Lantai 2.")
        else:
            state["need_backup_link"] = False
            meta = buat_metadata_seo(kandidat["title"], is_shorts, state)
            try:
                vid_id, yt_url = upload_ke_youtube(youtube, file_video, meta, state)
                uploaded_ids.add(kandidat["id"])
                uploaded_ids.add(vid_id)
                simpan_json(HISTORY_FILE, {"uploaded_ids": list(uploaded_ids)[-300:]})

                if is_shorts:
                    quota["shorts_count"] = quota.get("shorts_count", 0) + 1
                else:
                    quota["long_count"] = quota.get("long_count", 0) + 1

                tambah_log(state, f"SUKSES TAYANG LT.2: {meta['title']} ({yt_url})")
                kirim_telegram(
                    f"🌟 <b>[LANTAI 2 — ZONA ANAK TAYANG]</b>\n"
                    f"• Format: {'Shorts HD' if is_shorts else 'Video Panjang HD'}\n"
                    f"• Judul: {meta['title']}\n"
                    f"• Link: {yt_url}\n"
                    f"• Kuota Lt.2: Panjang {quota['long_count']}/1 • Shorts {quota['shorts_count']}/1"
                )
            except Exception as e:
                tambah_log(state, f"Gagal upload ke YouTube Lantai 2: {e}")
            finally:
                if os.path.exists(file_video):
                    os.remove(file_video)

    if os.path.exists("yt_cookies_lt2.txt"):
        try:
            os.remove("yt_cookies_lt2.txt")
        except Exception:
            pass

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)

if __name__ == "__main__":
    main()
