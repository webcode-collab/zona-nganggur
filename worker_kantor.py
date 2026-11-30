import os
import json
import time
import random
import re
import subprocess
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta
import yt_dlp
from deep_translator import GoogleTranslator
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

WIB = timezone(timedelta(hours=7))
STATE_FILE = "status_kantor.json"
TEMP_DIR = "temp_produksi"
COOKIES_FILE = "yt_cookies.txt"

PENANDA_BONUS_AI = [
    "ai drama", "ai short drama", "ai micro drama", "ai movie", "ai film",
    "ai animation", "aidrama", "aivideo", "ai generated", "made with ai",
    "sora", "kling", "runway", "hailuo", "vidu", "seedance", "veo",
    "midjourney", "realistic ai", "ai短剧", "ai微短剧", "ai漫剧", "写实ai"
]

BLACKLIST_OTT_DAN_ASING = [
    "behind the scenes", "bts", "netflix", "wetv", "iqiyi",
    "youku", "tencent video", "mango tv", "viki", "dramabox", "reelshort",
    "shortmax", "flextv", "goodshort", "moboreels", "kalostv",
    "official mv", "official music video", "español", "espanol",
    "capitulo", "capítulo", "telenovela", "latino", "castellano",
    "pelicula", "película", "telemundo", "univision",
    "hindi", "urdu", "tamil", "telugu", "arabic", "français", "francais", "português"
]

DURASI_SHORTS_MIN = 30
DURASI_SHORTS_MAX = 170
DURASI_PANJANG_MIN = 300   # Minimal 5 menit agar benar-benar video panjang
DURASI_PANJANG_MAX = 4500  # Maksimal 75 menit agar unduhan HD 720p + Sub Indo cepat & anti-timeout

MIN_VIEWS_PANJANG = 1500
MIN_VIEWS_SHORTS = 3000
MIN_RESOLUSI_HD = 720  # Wajib HD 720p atau lebih (720p / 1080p)


def waktu_wib():
    return datetime.now(WIB)


def normalisasi_judul(teks):
    bersih = re.sub(r'[^a-z0-9\s]', ' ', str(teks or "").lower())
    kata_buang = {"sub", "indo", "shorts", "full", "episode", "movie", "drama", "pendek", "hd", "ai", "ep", "eps"}
    kata = [k for k in bersih.split() if k not in kata_buang and len(k) > 1]
    return " ".join(kata[:6])


def apakah_judul_duplikat(judul_baru, daftar_judul_lama):
    norm_baru = normalisasi_judul(judul_baru)
    if not norm_baru:
        return False
    set_baru = set(norm_baru.split())
    for lama in daftar_judul_lama:
        norm_lama = normalisasi_judul(lama)
        if not norm_lama:
            continue
        if norm_baru == norm_lama:
            return True
        set_lama = set(norm_lama.split())
        if len(set_baru) >= 3 and len(set_lama) >= 3:
            irisan = len(set_baru.intersection(set_lama))
            rasio = irisan / min(len(set_baru), len(set_lama))
            if rasio >= 0.75:
                return True
    return False


def push_live_status():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    try:
        subprocess.run(["git", "config", "user.name", "Damar AI Manager"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "config", "user.email", "damar@zonanganggur.local"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "add", STATE_FILE], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        diff = subprocess.run(["git", "diff", "--staged", "--quiet"], check=False)
        if diff.returncode != 0:
            subprocess.run(["git", "commit", "-m", "Live update status kantor"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["git", "fetch", "origin", "main"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            rb = subprocess.run(["git", "rebase", "-X", "ours", "origin/main"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if rb.returncode != 0:
                subprocess.run(["git", "rebase", "--abort"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                subprocess.run(["git", "pull", "-X", "ours", "origin", "main"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["git", "push", "origin", "main"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def siapkan_cookies_youtube():
    cookies_raw = os.environ.get("YOUTUBE_COOKIES_TXT", "").strip()
    if cookies_raw:
        with open(COOKIES_FILE, "w", encoding="utf-8") as f:
            f.write(cookies_raw + "\n")
        return COOKIES_FILE
    return None


def opsi_dasar_ytdlp(cookies_path=None, gunakan_cookies=True):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "nocheckcertificate": True,
        "geo_bypass": True,
        "socket_timeout": 30,
        "retries": 2,
        "js_runtimes": {"deno": {}, "node": {}},
        "remote_components": ["ejs:github"],
    }
    if gunakan_cookies and cookies_path and os.path.exists(cookies_path):
        opts["cookiefile"] = cookies_path
    return opts


def cek_resolusi_fisik_ffprobe(video_path):
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "json", video_path
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    info = json.loads(res.stdout or "{}")
    streams = info.get("streams", [])
    if not streams:
        raise RuntimeError("Stream video tidak terbaca oleh ffprobe")

    w = int(streams[0].get("width") or 0)
    h = int(streams[0].get("height") or 0)
    sisi_pendek = min(w, h)
    if sisi_pendek < MIN_RESOLUSI_HD:
        raise RuntimeError(f"Resolusi fisik file hanya {w}x{h} (di bawah standar wajib 720p)")
    return w, h


def load_state():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            data.setdefault("uploaded_ids", [])
            data.setdefault("uploaded_titles", [])
            data.setdefault("published_history", [])
            data.setdefault("blocked_videos", [])
            data.setdefault("replied_comment_ids", [])
            quota = data.get("daily_quota", {})
            if quota.get("date") != hari_ini:
                data["daily_quota"] = {"date": hari_ini, "long_count": 0, "shorts_count": 0}
            return data
    return {
        "office_open": True,
        "last_updated": "",
        "active_work": 1,
        "tokens_used": 0,
        "daily_quota": {"date": hari_ini, "long_count": 0, "shorts_count": 0},
        "uploaded_ids": [],
        "uploaded_titles": [],
        "published_history": [],
        "blocked_videos": [],
        "replied_comment_ids": [],
        "watchlist": [],
        "latest_seo": {},
        "logs": [],
        "crew": {
            "nara": {"name": "Nara", "role": "AI Drama & Copyright Scout", "division": "Riset China & Barat AI", "status": "Working", "bubble": "Berburu kandidat drama AI HD (>=720p)"},
            "raka": {"name": "Raka", "role": "Copyright Audit & Batch Sub ID", "division": "Produksi Media AI", "status": "Working", "bubble": "Menyiapkan audit HD >=720p & sub Indo"},
            "sari": {"name": "Sari", "role": "YouTube SEO & Shorts Router", "division": "Distribusi & Cek Status", "status": "Working", "bubble": "Menyiapkan slot upload harian"},
            "kira": {"name": "Kira", "role": "23H Community & Claim Specialist", "division": "Siaga Komen 23 Jam", "status": "Working", "bubble": "Siaga 23 jam memantau komentar"},
            "damar": {"name": "Damar", "role": "Head of Production & Auditor", "division": "Audit Takedown & Kuota Harian", "status": "Monitoring", "bubble": "Mengawasi kualitas HD >=720p & kuota"}
        }
    }


def save_state(state, sync_github=False):
    state["last_updated"] = waktu_wib().strftime("%Y-%m-%d %H:%M:%S WIB")
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    if sync_github:
        push_live_status()


def tambah_log(state, pesan, sync_github=False):
    jam_str = waktu_wib().strftime("%H:%M:%S WIB")
    state["logs"].insert(0, f"[{jam_str}] {pesan}")
    state["logs"] = state["logs"][:35]
    print(f"[{jam_str}] {pesan}", flush=True)
    save_state(state, sync_github=sync_github)


def set_staf(state, key, status, bubble, sync_github=False):
    state["crew"][key]["status"] = status
    state["crew"][key]["bubble"] = bubble
    save_state(state, sync_github=sync_github)


def kirim_laporan_bos(pesan_teks):
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat_id:
        try:
            url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            data = urllib.parse.urlencode({"chat_id": tg_chat_id, "text": pesan_teks}).encode("utf-8")
            with urllib.request.urlopen(url, data=data, timeout=15) as resp:
                print("SUKSES Telegram:", resp.status, flush=True)
        except Exception as e:
            print("GAGAL Telegram:", repr(e), flush=True)


def get_youtube_service():
    token_raw = os.environ.get("YOUTUBE_TOKEN_JSON", "").strip()
    if not token_raw:
        return None
    info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(info)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def ambil_daftar_judul_channel_live(youtube, state):
    semua_judul = list(state.get("uploaded_titles", []))
    for h in state.get("published_history", []):
        if h.get("title"):
            semua_judul.append(h["title"])
    try:
        ch_res = youtube.channels().list(part="contentDetails", mine=True).execute()
        items = ch_res.get("items", [])
        if items:
            uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
            pl_res = youtube.playlistItems().list(part="snippet", playlistId=uploads_id, maxResults=50).execute()
            for it in pl_res.get("items", []):
                t = it["snippet"].get("title", "")
                if t and t not in semua_judul:
                    semua_judul.append(t)
    except Exception:
        pass
    state["uploaded_titles"] = list(dict.fromkeys(semua_judul))[-300:]
    return state["uploaded_titles"]


def ambil_kunci_seri(judul):
    kata_bersih = "".join(c if c.isalnum() or c.isspace() else " " for c in judul.lower()).split()
    return " ".join(kata_bersih[:2]) if kata_bersih else judul[:15].lower()


def hitung_skor_engagement(views, likes=0, comments=0, created_ts=0, skor_bonus=0):
    skor = float(views)
    if likes > 0:
        skor += likes * 15.0
    if comments > 0:
        skor += comments * 40.0
    if created_ts and created_ts > 0:
        umur_hari = max(1.0, (time.time() - created_ts) / 86400.0)
        kecepatan_harian = views / umur_hari
        skor += kecepatan_harian * 5.0
    pengali_ai = 1.4 if skor_bonus >= 2 else 1.0
    return int(skor * pengali_ai)


def evaluasi_kandidat_ai(judul, deskripsi="", tags=None, uploader="", bahasa=""):
    bahasa_low = (bahasa or "").lower().strip()
    if bahasa_low and bahasa_low not in ["en", "en-us", "en-gb", "zh", "zh-cn", "zh-tw", "zh-hans", "zh-hant", "id", "cmn"]:
        return False, 0

    gabungan = f"{judul} {deskripsi} {' '.join(tags or [])} {uploader}".lower()
    if any(b in gabungan for b in BLACKLIST_OTT_DAN_ASING):
        return False, 0

    skor_bonus = sum(2 for p in PENANDA_BONUS_AI if p in gabungan)
    return True, skor_bonus


def format_srt_time(detik):
    ms = int((detik % 1) * 1000)
    s = int(detik)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def buat_subtitel_indo_cepat(video_path, srt_path):
    from faster_whisper import WhisperModel
    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, info = model.transcribe(video_path, beam_size=1, vad_filter=True)

    bahasa_audio = getattr(info, "language", "")
    if bahasa_audio and bahasa_audio not in ["zh", "en", "id"]:
        raise RuntimeError(f"Audio terdeteksi bahasa '{bahasa_audio.upper()}' (bukan Mandarin/Inggris)")

    daftar_segmen = [(seg.start, seg.end, seg.text.strip()) for seg in segments if seg.text.strip()]
    print(f"Raka menyelesaikan transkripsi suara ({len(daftar_segmen)} baris dialog, bahasa: {bahasa_audio}), menerjemahkan massal...", flush=True)

    translator = GoogleTranslator(source="auto", target="id")
    hasil_terjemahan = []
    ukuran_batch = 25

    for i in range(0, len(daftar_segmen), ukuran_batch):
        potongan = [item[2] for item in daftar_segmen[i:i + ukuran_batch]]
        try:
            terjemah_batch = translator.translate_batch(potongan)
        except Exception:
            terjemah_batch = potongan
        hasil_terjemahan.extend(terjemah_batch)

    with open(srt_path, "w", encoding="utf-8") as f:
        for idx, ((mulai, selesai, _), teks_id) in enumerate(zip(daftar_segmen, hasil_terjemahan), start=1):
            f.write(f"{idx}\n{format_srt_time(mulai)} --> {format_srt_time(selesai)}\n{teks_id or ''}\n\n")


def unduh_video_dengan_fallback(url, video_path, cookies_path):
    """Mengunduh video HANYA dengan kualitas HD 720p atau lebih (720p / 1080p)."""
    is_yt = ("youtube.com" in url) or ("youtu.be" in url)

    format_hd_wajib = (
        "bestvideo[height>=720][height<=1080][ext=mp4]+bestaudio[ext=m4a]/"
        "bestvideo[width>=720][width<=1080][ext=mp4]+bestaudio[ext=m4a]/"
        "bestvideo[height>=720]+bestaudio/"
        "bestvideo[width>=720]+bestaudio/"
        "best[height>=720]/best[width>=720]"
    )

    if is_yt:
        percobaan_opsi = [
            {
                "format": format_hd_wajib,
                "extractor_args": {"youtube": {"player_client": ["web", "mweb"]}},
                "use_cookies": True,
            },
            {
                "format": format_hd_wajib,
                "extractor_args": {"youtube": {"player_client": ["tv_embedded", "android_vr"]}},
                "use_cookies": True,
            },
            {
                "format": format_hd_wajib,
                "extractor_args": {"youtube": {"player_client": ["tv_embedded", "android_vr"]}},
                "use_cookies": False,
            },
            {
                "format": format_hd_wajib,
                "extractor_args": {"youtube": {"player_client": ["ios", "web_safari"]}},
                "use_cookies": True,
            },
        ]
    else:
        percobaan_opsi = [
            {
                "format": format_hd_wajib,
                "extractor_args": {},
                "use_cookies": False,
            }
        ]

    error_terakhir = "Tidak tersedia aliran video HD >= 720p"
    for cfg in percobaan_opsi:
        ydl_opts = opsi_dasar_ytdlp(cookies_path=cookies_path, gunakan_cookies=(cfg["use_cookies"] and is_yt))
        ydl_opts["outtmpl"] = video_path
        ydl_opts["merge_output_format"] = "mp4"
        ydl_opts["format"] = cfg["format"]
        if cfg["extractor_args"]:
            ydl_opts["extractor_args"] = cfg["extractor_args"]

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            if os.path.exists(video_path) and os.path.getsize(video_path) > 50000:
                w, h = cek_resolusi_fisik_ffprobe(video_path)
                return w, h
        except Exception as e:
            if os.path.exists(video_path):
                os.remove(video_path)
            error_terakhir = str(e).replace("\n", " ")[:110]

    raise RuntimeError(error_terakhir)


def susun_balasan_santai_kira(penulis, teks_komen, judul_video=""):
    nama_raw = re.sub(r'[^a-zA-Z0-9\s]', '', str(penulis or "")).strip()
    nama = nama_raw.split()[0].capitalize() if nama_raw else "Kak"
    if len(nama) <= 2 or nama.lower() in ["user", "akun", "channel"]:
        nama = "Kak"

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key:
        try:
            prompt = (
                f"Kamu adalah Kira, admin komunitas channel YouTube 'Zona Nganggur' yang menayangkan drama pendek/panjang AI sub Indo.\n"
                f"Tugasmu: Balas komentar penonton di bawah ini dengan gaya bahasa Indonesia yang santai, ramah, hangat, agak gaul/akrab seperti admin manusia asli (bukan robot/kaku).\n"
                f"Aturan:\n"
                f"- Maksimal 1-2 kalimat singkat (maksimal 180 karakter) dengan 1-2 emoji yang pas.\n"
                f"- Panggil penonton dengan nama '{nama}'.\n"
                f"- Tanggapin langsung maksud komentarnya.\n"
                f"- Jangan gunakan tanda kutip di awal/akhir balasan.\n\n"
                f"Judul Video: {judul_video}\n"
                f"Komentar dari {nama}: {teks_komen}"
            )
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
            payload = json.dumps({
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.85, "maxOutputTokens": 120}
            }).encode("utf-8")

            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                hasil = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                hasil = hasil.strip('"').strip("'")
                if hasil:
                    return hasil
        except Exception:
            pass

    t = teks_komen.lower().strip()
    if any(k in t for k in ["lanjut", "part 2", "episode", "eps", "kelanjutan", "mana lagi", "upload lagi", "gantung", "full movie"]):
        return random.choice([
            f"Sabar ya {nama}, tim sub Indo kita lagi ngebut ngerjain lanjutannya nih! Nyalain lonceng biar gak ketinggalan 🔔",
            f"Gas {nama}! Komen kamu bikin tim makin semangat garap episode selanjutnya 💪✨"
        ])
    elif any(k in t for k in ["seru", "keren", "bagus", "mantap", "gokil", "pecah", "plot twist", "suka banget", "candu"]):
        return random.choice([
            f"Kan! Emang di luar dugaan banget alurnya {nama} 🔥 Makasih banyak udah nonton sampai habis!",
            f"Setuju banget {nama}! Tim kurasi kita seneng banget kalau pilihan ceritanya cocok sama selera kamu 🙌"
        ])
    else:
        return random.choice([
            f"Makasih banyak udah mampir nonton {nama}! Next mau dibawain drama tema apa lagi nih? 🙌",
            f"Thank you udah nemenin nonton sampai habis {nama} ✨ Jangan lupa mampir ke episode lainnya di playlist ya!"
        ])


def jalankan_balas_komentar_dan_pantau_klaim_kira(youtube, state):
    set_staf(state, "kira", "Working", "Siaga 23 jam: Memeriksa komentar baru...", sync_github=True)
    balasan_baru = 0
    temuan_klaim_penonton = []
    try:
        ch_res = youtube.channels().list(part="id,contentDetails", mine=True).execute()
        items = ch_res.get("items", [])
        if not items:
            tambah_log(state, "Kira: Channel YouTube tidak ditemukan pada token.")
            return 0, []

        my_channel_id = items[0]["id"]
        uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        pl_res = youtube.playlistItems().list(part="snippet", playlistId=uploads_id, maxResults=20).execute()

        for item in pl_res.get("items", []):
            vid_id = item["snippet"]["resourceId"]["videoId"]
            judul_video = item["snippet"].get("title", "Drama Pilihan")
            try:
                th_res = youtube.commentThreads().list(
                    part="snippet,replies", videoId=vid_id, maxResults=25, textFormat="plainText"
                ).execute()
                for th in th_res.get("items", []):
                    top_comment = th["snippet"]["topLevelComment"]
                    cid = top_comment["id"]
                    author_id = top_comment["snippet"].get("authorChannelId", {}).get("value", "")
                    penulis = top_comment["snippet"].get("authorDisplayName", "Kak")
                    teks_komen = top_comment["snippet"].get("textDisplay", "")

                    if author_id == my_channel_id:
                        continue

                    if any(w in teks_komen.lower() for w in ["copyright", "hak cipta", "suara hilang", "muted", "diblokir", "blocked"]):
                        temuan_klaim_penonton.append(f"'{judul_video[:30]}...' ({penulis}: {teks_komen[:40]})")

                    if cid in state["replied_comment_ids"]:
                        continue

                    existing_replies = th.get("replies", {}).get("comments", [])
                    sudah_dibalas_channel = any(
                        rep.get("snippet", {}).get("authorChannelId", {}).get("value") == my_channel_id
                        for rep in existing_replies
                    )
                    if sudah_dibalas_channel:
                        state["replied_comment_ids"].append(cid)
                        continue

                    balasan = susun_balasan_santai_kira(penulis, teks_komen, judul_video)
                    youtube.comments().insert(
                        part="snippet",
                        body={"snippet": {"parentId": cid, "textOriginal": balasan}}
                    ).execute()

                    state["replied_comment_ids"].append(cid)
                    state["replied_comment_ids"] = state["replied_comment_ids"][-800:]
                    balasan_baru += 1
                    tambah_log(state, f"Kira membalas komentar {penulis}: '{balasan[:50]}...'")
                    time.sleep(1.5)
            except Exception as err_vid:
                pesan_err = str(err_vid)
                if "commentsDisabled" not in pesan_err:
                    tambah_log(state, f"Kira gagal cek komen video {vid_id}: {pesan_err[:70]}")
                continue
    except Exception as e:
        tambah_log(state, f"Kira error akses komentar: {str(e)[:75]}")
    finally:
        ket_selesai = (
            f"Siaga 23 Jam • Baru balas {balasan_baru} komen"
            if balasan_baru > 0
            else "Siaga 23 Jam • Memantau komentar penonton"
        )
        set_staf(state, "kira", "Working", ket_selesai, sync_github=True)

    return balasan_baru, temuan_klaim_penonton


def audit_takedown_damar(youtube, state):
    set_staf(state, "damar", "Working", "Mengaudit status takedown & blokir video...")
    peringatan_baru = []
    riwayat = state.get("published_history", [])
    if not riwayat:
        return []

    cek_list = riwayat[-15:]
    ids_str = ",".join([v["yt_id"] for v in cek_list if v.get("yt_id")])
    if not ids_str:
        return []

    try:
        res = youtube.videos().list(part="snippet,status,contentDetails", id=ids_str).execute()
        ditemukan_map = {item["id"]: item for item in res.get("items", [])}

        for catatan in cek_list:
            yid = catatan.get("yt_id")
            judul = catatan.get("title", yid)
            if not yid:
                continue

            item = ditemukan_map.get(yid)
            masalah = None

            if not item:
                masalah = "Video hilang / Takedown permanen dari YouTube"
            else:
                st = item.get("status", {})
                cd = item.get("contentDetails", {})
                upload_status = st.get("uploadStatus", "")
                rejection = st.get("rejectionReason", "")
                privacy = st.get("privacyStatus", "")
                region_res = cd.get("regionRestriction", {})
                blocked_regions = region_res.get("blocked", [])

                if upload_status in ["rejected", "deleted", "failed"]:
                    masalah = f"Status {upload_status.upper()} (Alasan: {rejection or 'Pelanggaran/Copyright'})"
                elif privacy == "private" and catatan.get("expected_public", True):
                    masalah = "Video dikunci menjadi Private oleh sistem YouTube"
                elif blocked_regions:
                    masalah = f"Diblokir di {len(blocked_regions)} negara ({', '.join(blocked_regions[:5])})"

            if masalah and yid not in state["blocked_videos"]:
                state["blocked_videos"].append(yid)
                pesan_alert = f"• {judul[:45]}... (https://youtu.be/{yid}) -> {masalah}"
                peringatan_baru.append(pesan_alert)
                tambah_log(state, f"ALERT DAMAR: {pesan_alert}")

    except Exception as e:
        tambah_log(state, f"Damar melewati audit API video: {str(e)[:60]}")

    return peringatan_baru


def durasi_sesuai_target(dur, mode_shorts):
    if mode_shorts:
        return DURASI_SHORTS_MIN <= dur <= DURASI_SHORTS_MAX
    return DURASI_PANJANG_MIN <= dur <= DURASI_PANJANG_MAX


def format_label_durasi(dur):
    menit_total = int(dur // 60)
    if menit_total >= 60:
        jam = menit_total // 60
        sisa_mnt = menit_total % 60
        return f"{jam} jam {sisa_mnt} mnt"
    return f"{round(dur / 60, 1)} mnt"


def cari_kandidat_ai_dailymotion(kueri, uploaded_ids, daftar_judul_lama, mode_shorts):
    hasil = []
    mode_urut = random.choice(["visited", "visited-week", "visited-month", "trending"])
    try:
        q = urllib.parse.quote(kueri)
        api_url = (
            f"https://api.dailymotion.com/videos?search={q}"
            f"&fields=id,title,description,tags,duration,views_total,likes_total,created_time,url,language,owner.screenname"
            f"&limit=40&sort={mode_urut}"
        )
        req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for v in data.get("list", []):
                vid_id = f"dm_{v['id']}"
                if vid_id in uploaded_ids:
                    continue
                dur = v.get("duration") or 0
                if not durasi_sesuai_target(dur, mode_shorts):
                    continue

                views = v.get("views_total") or 0
                min_v = MIN_VIEWS_SHORTS if mode_shorts else MIN_VIEWS_PANJANG
                if views < min_v:
                    continue

                judul = v.get("title") or ""
                if apakah_judul_duplikat(judul, daftar_judul_lama):
                    continue

                desk = v.get("description") or ""
                tags = v.get("tags") or []
                uploader = v.get("owner.screenname") or ""
                bahasa = v.get("language") or ""

                lolos, skor_bonus = evaluasi_kandidat_ai(judul, desk, tags, uploader, bahasa)
                if not lolos:
                    continue

                likes = v.get("likes_total") or 0
                created_ts = v.get("created_time") or 0
                eng_score = hitung_skor_engagement(views, likes, 0, created_ts, skor_bonus)
                label_tipe = "Drama AI" if skor_bonus >= 2 else "Micro-Drama"

                hasil.append({
                    "id": vid_id,
                    "title": judul,
                    "url": v.get("url") or f"https://www.dailymotion.com/video/{v['id']}",
                    "views": views,
                    "duration": dur,
                    "is_short": mode_shorts,
                    "source": "dailymotion",
                    "engagement_score": eng_score,
                    "dub_type": f"{label_tipe} ({format_label_durasi(dur)} • {views:,} views)"
                })
    except Exception as e:
        print("Info Dailymotion Search:", repr(e), flush=True)
    return hasil


def riset_drama_ai_nara(state, target_kw_manual, cookies_path, mode_shorts, daftar_judul_lama):
    if mode_shorts:
        kueri_pencarian = [
            "chinese short drama eng sub",
            "billionaire ceo short drama",
            "short drama vertical episode",
            "ai short drama realistic",
            "短剧 霸总",
            "微短剧 甜宠",
            "ai micro drama"
        ]
    else:
        kueri_pencarian = [
            "chinese short drama full episode eng sub",
            "billionaire ceo full drama movie",
            "vertical short drama full compilation",
            "chinese micro drama full movie",
            "ai short drama full movie",
            "短剧 全集 完整版",
            "霸总 短剧 全集",
            "逆袭 短剧 完整版",
            "AI短剧 全集"
        ]

    if target_kw_manual and target_kw_manual.lower() != "sang perintis miliarder drama china ai":
        kueri_pencarian.insert(0, target_kw_manual)
    else:
        random.shuffle(kueri_pencarian)

    kandidat_yt = []
    kandidat_dm = []
    label_mode = "SHORTS (<3 mnt)" if mode_shorts else "DRAMA PANJANG (5 - 75 mnt)"

    for percobaan, kueri in enumerate(kueri_pencarian[:6], start=1):
        set_staf(state, "nara", "Working", f"Riset HD >=720p ({label_mode}) #{percobaan}...")
        tambah_log(state, f"Nara mencari kandidat HD >=720p ({label_mode}) #{percobaan}: '{kueri}'...")
        ydl_opts = opsi_dasar_ytdlp(cookies_path=cookies_path, gunakan_cookies=True)
        ydl_opts["skip_download"] = True
        ydl_opts["ignoreerrors"] = True
        ydl_opts["extract_flat"] = "in_playlist"
        ydl_opts["playlistend"] = 35

        # Jika mencari Video Panjang, paksa URL pencarian YouTube memakai filter durasi panjang:
        # sp=EgIYAQ%3D%3D (4 - 20 menit) dan sp=EgIYAg%3D%3D (> 20 menit)
        if mode_shorts:
            target_search = f"ytsearch35:{kueri}"
        else:
            filter_durasi_yt = "EgIYAQ%3D%3D" if percobaan % 2 == 1 else "EgIYAg%3D%3D"
            target_search = f"https://www.youtube.com/results?search_query={urllib.parse.quote(kueri)}&sp={filter_durasi_yt}"

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(target_search, download=False)
            for e in (info or {}).get("entries") or []:
                if not e or not e.get("id") or len(e["id"]) != 11 or e["id"] in state["uploaded_ids"] or e.get("is_live"):
                    continue
                dur = e.get("duration") or 0
                if dur <= 0 or not durasi_sesuai_target(dur, mode_shorts):
                    continue
                views = e.get("view_count") or 0
                min_v = MIN_VIEWS_SHORTS if mode_shorts else MIN_VIEWS_PANJANG
                if views > 0 and views < min_v:
                    continue

                judul = e.get("title") or ""
                if apakah_judul_duplikat(judul, daftar_judul_lama):
                    continue

                desk = e.get("description") or ""
                uploader = e.get("uploader") or e.get("channel") or ""
                lolos, skor_bonus = evaluasi_kandidat_ai(judul, desk, [], uploader, "")
                if not lolos:
                    continue

                eng_score = hitung_skor_engagement(views or 5000, 0, 0, 0, skor_bonus)
                label_tipe = "Drama AI" if skor_bonus >= 2 else "Micro-Drama"
                kandidat_yt.append({
                    "id": e["id"],
                    "title": judul,
                    "url": f"https://www.youtube.com/watch?v={e['id']}",
                    "views": views or 5000,
                    "duration": dur,
                    "is_short": mode_shorts,
                    "source": "youtube",
                    "engagement_score": eng_score,
                    "dub_type": f"{label_tipe} ({format_label_durasi(dur)} • {(views or 5000):,} views)"
                })
        if len(kandidat_yt) >= 15:
            break

    for kueri in kueri_pencarian[:4]:
        dm_list = cari_kandidat_ai_dailymotion(kueri, state["uploaded_ids"], daftar_judul_lama, mode_shorts)
        for item in dm_list:
            if not any(k["id"] == item["id"] for k in kandidat_dm):
                kandidat_dm.append(item)
        if len(kandidat_dm) >= 12:
            break

    kandidat_yt.sort(key=lambda x: x["engagement_score"], reverse=True)
    kandidat_dm.sort(key=lambda x: x["engagement_score"], reverse=True)

    gabungan_terurut = kandidat_yt + kandidat_dm
    kandidat_beragam = []
    seri_terpakai = set()
    for item in gabungan_terurut:
        kunci = ambil_kunci_seri(item["title"])
        if kunci in seri_terpakai:
            continue
        seri_terpakai.add(kunci)
        kandidat_beragam.append(item)

    return kandidat_beragam


def audit_copyright_dan_hd_raka(info_dict, mode_shorts, daftar_judul_lama):
    judul_full = str(info_dict.get("title") or "")
    if apakah_judul_duplikat(judul_full, daftar_judul_lama):
        return False, "Judul sudah pernah di-upload ke channel (Anti-Duplikat)"

    uploader = str(info_dict.get("uploader") or info_dict.get("channel") or "").lower()
    ott_resmi = ["wetv", "iqiyi", "youku", "tencent video", "mango tv", "netflix", "telemundo", "univision", "reelshort", "dramabox", "shortmax"]
    if any(st in uploader for st in ott_resmi):
        return False, f"Channel platform OTT resmi ({uploader})"

    bahasa = str(info_dict.get("language") or "").lower()
    if bahasa and bahasa not in ["en", "en-us", "en-gb", "zh", "zh-cn", "zh-tw", "zh-hans", "zh-hant", "id", "cmn"]:
        return False, f"Bahasa terdeteksi '{bahasa}' (bukan China/Inggris)"

    desk_full = str(info_dict.get("description") or "")
    tags_full = info_dict.get("tags") or []
    lolos, _ = evaluasi_kandidat_ai(judul_full, desk_full, tags_full, uploader, bahasa)
    if not lolos:
        return False, "Masuk daftar blokir OTT/bahasa asing"

    dur_asli = info_dict.get("duration") or 0
    if dur_asli <= 0 or not durasi_sesuai_target(dur_asli, mode_shorts):
        return False, f"Durasi ({format_label_durasi(dur_asli)}) di luar batas"

    formats = info_dict.get("formats") or []
    resolusi_maks_terpendek = 0
    for fmt in formats:
        w = fmt.get("width") or 0
        h = fmt.get("height") or 0
        if w > 0 and h > 0:
            resolusi_maks_terpendek = max(resolusi_maks_terpendek, min(w, h))

    if resolusi_maks_terpendek == 0:
        w_top = info_dict.get("width") or 0
        h_top = info_dict.get("height") or 0
        if w_top > 0 and h_top > 0:
            resolusi_maks_terpendek = min(w_top, h_top)

    if resolusi_maks_terpendek > 0 and resolusi_maks_terpendek < MIN_RESOLUSI_HD:
        return False, f"Resolusi maksimal hanya {resolusi_maks_terpendek}p (Wajib HD >= 720p)"

    return True, f"Lolos audit HD ({resolusi_maks_terpendek or '>=720'}p), unik, bahasa & durasi"


def terapkan_status_akhir_tim(state):
    q = state["daily_quota"]
    belum_panjang = q["long_count"] < 1
    belum_shorts = q["shorts_count"] < 1
    ada_tanggungan = belum_panjang or belum_shorts

    if ada_tanggungan:
        sisa_str = []
        if belum_panjang:
            sisa_str.append("Panjang 0/1")
        if belum_shorts:
            sisa_str.append("Shorts 0/1")
        teks_sisa = " & ".join(sisa_str)

        state["active_work"] = 1
        set_staf(state, "nara", "Working", f"Terus menyaring kandidat HD >=720p ({teks_sisa})")
        set_staf(state, "raka", "Working", f"Siap audit HD >=720p & sub Indo ({teks_sisa})")
        set_staf(state, "sari", "Working", f"Menyiapkan jadwal tayang ({teks_sisa})")
        set_staf(state, "damar", "Monitoring", f"Mengawal target belum selesai: {teks_sisa}")
    else:
        state["active_work"] = 0
        set_staf(state, "nara", "Standby", "Target harian 1/1 Panjang & 1/1 Shorts tuntas!")
        set_staf(state, "raka", "Standby", "Produksi HD >=720p hari ini selesai 100%")
        set_staf(state, "sari", "Standby", "Kuota tayang hari ini terpenuhi (1/1 & 1/1)")
        set_staf(state, "damar", "Monitoring", "Kuota Hari Ini Selesai: Panjang 1/1 • Shorts 1/1")


def jalankan_shift_kantor():
    state = load_state()
    sekarang = waktu_wib()
    jam = sekarang.hour
    hari_ini = sekarang.strftime("%Y-%m-%d")

    if jam == 5:
        state["office_open"] = False
        state["active_work"] = 0
        for k in state["crew"]:
            set_staf(state, k, "Off-Duty", "Istirahat kantor (05:00 - 06:00 WIB)")
        tambah_log(state, "Kantor tutup istirahat (05:00-06:00 WIB). Jam operasional 23 jam akan lanjut pukul 06:00 WIB.", sync_github=True)
        return

    state["office_open"] = True
    state["active_work"] = 1
    quota = state["daily_quota"]
    tambah_log(
        state,
        f"Shift kantor 23 jam aktif (Standar HD >=720p) — Kuota hari ini: Panjang ({quota['long_count']}/1), Shorts ({quota['shorts_count']}/1).",
        sync_github=True
    )

    youtube = get_youtube_service()
    if not youtube:
        tambah_log(state, "Peringatan: YOUTUBE_TOKEN_JSON belum dipasang di GitHub Secrets.", sync_github=True)
        terapkan_status_akhir_tim(state)
        save_state(state, sync_github=True)
        return

    cookies_path = siapkan_cookies_youtube()
    daftar_judul_lama = ambil_daftar_judul_channel_live(youtube, state)
    alert_takedown = audit_takedown_damar(youtube, state)

    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    is_manual = (event_name == "workflow_dispatch")

    # Prioritas utama: tuntaskan 1 Video Panjang dulu selama long_count < 1, baru Shorts
    perlu_panjang = (quota["long_count"] < 1) and (jam >= 7 or jam < 5 or is_manual)
    perlu_shorts = (not perlu_panjang) and (quota["shorts_count"] < 1) and (jam >= 15 or jam < 5 or is_manual)

    laporan_video = (
        f"Kuota harian terpenuhi (Panjang {quota['long_count']}/1 • Shorts {quota['shorts_count']}/1). "
        f"Tim fokus pada riset tren & interaksi 23 jam Kira."
    )

    if perlu_panjang or perlu_shorts:
        mode_shorts = perlu_shorts
        target_kw = os.environ.get("TARGET_KEYWORD", "").strip()
        jenis_tayangan = "YouTube Shorts (<3 menit)" if mode_shorts else "Drama Panjang (5 - 75 menit)"

        set_staf(state, "damar", "Monitoring", f"Mengawasi produksi HD >=720p: {jenis_tayangan}")
        kandidat = riset_drama_ai_nara(state, target_kw, cookies_path, mode_shorts, daftar_judul_lama)

        if not kandidat:
            set_staf(state, "nara", "Working", f"Memperluas pencarian HD >=720p {jenis_tayangan}...")
            tambah_log(state, f"Nara belum menemukan kandidat baru HD >=720p untuk {jenis_tayangan}.", sync_github=True)
        else:
            state["watchlist"] = kandidat[:5]
            set_staf(state, "nara", "Working", f"Mengawal {len(kandidat)} kandidat unik ke meja Raka")
            tambah_log(state, f"Nara mengunci {len(kandidat)} kandidat baru & menyerahkan ke Raka.", sync_github=True)

            os.makedirs(TEMP_DIR, exist_ok=True)
            berhasil_produksi = False

            for urutan, terpilih in enumerate(kandidat[:18], start=1):
                video_path = os.path.join(TEMP_DIR, f"{terpilih['id']}.mp4")
                srt_path = os.path.join(TEMP_DIR, f"{terpilih['id']}_id.srt")

                try:
                    set_staf(state, "raka", "Working", f"Audit HD >=720p & bahasa kandidat #{urutan}...")
                    tambah_log(state, f"Raka mengaudit HD >=720p kandidat #{urutan} ({format_label_durasi(terpilih['duration'])}): '{terpilih['title'][:40]}...'")

                    is_yt = ("youtube.com" in terpilih["url"]) or ("youtu.be" in terpilih["url"])
                    ydl_check_opts = opsi_dasar_ytdlp(cookies_path=cookies_path, gunakan_cookies=is_yt)
                    ydl_check_opts["skip_download"] = True
                    ydl_check_opts["ignore_no_formats_error"] = True
                    if is_yt:
                        ydl_check_opts["extractor_args"] = {"youtube": {"player_client": ["web", "mweb", "tv_embedded"]}}

                    with yt_dlp.YoutubeDL(ydl_check_opts) as ydl_chk:
                        meta_lengkap = ydl_chk.extract_info(terpilih["url"], download=False)
                        lolos_audit, alasan_audit = audit_copyright_dan_hd_raka(meta_lengkap or {}, mode_shorts, daftar_judul_lama)
                        if not lolos_audit:
                            raise RuntimeError(f"Ditolak audit Raka: {alasan_audit}")

                    set_staf(state, "raka", "Working", f"Mengunduh HD >=720p kandidat #{urutan} & Sub Indo...")
                    tambah_log(state, f"Raka mengunduh kualitas HD >=720p untuk '{terpilih['title'][:40]}...'", sync_github=True)

                    lebar_px, tinggi_px = unduh_video_dengan_fallback(terpilih["url"], video_path, cookies_path)
                    tambah_log(state, f"Verifikasi fisik lolos: {lebar_px}x{tinggi_px} (HD >=720p). Meracik Sub Indo...")

                    buat_subtitel_indo_cepat(video_path, srt_path)

                    set_staf(state, "sari", "Working", f"Mengunggah HD ({lebar_px}x{tinggi_px}) ke YouTube...")
                    tambah_log(state, f"Sari sedang mengunggah ke YouTube ({jenis_tayangan} • {lebar_px}x{tinggi_px})...", sync_github=True)

                    judul_bersih = terpilih["title"][:62]

                    if mode_shorts:
                        judul_seo = f"{judul_bersih} | Sub Indo #Shorts"
                        deskripsi_seo = (
                            f"{judul_bersih} (Subtitle Bahasa Indonesia)\n"
                            f"Tayangan drama pendek kualitas HD yang telah melalui kurasi dan penerjemahan Subtitle Bahasa Indonesia.\n\n"
                            f"#Shorts #DramaPendek #ShortDrama #SubIndo #AlurCerita"
                        )
                        tags_seo = ["Shorts", "Drama Pendek", "Short Drama", "Sub Indo", "Alur Cerita"]
                    else:
                        judul_seo = f"{judul_bersih} | Drama Pendek Full Sub Indo"
                        deskripsi_seo = (
                            f"Nonton {judul_bersih} — Full Episode kualitas HD dengan terjemahan Subtitle Bahasa Indonesia.\n"
                            f"Tayangan drama pendek pilihan yang dikurasi dengan takarir Bahasa Indonesia.\n\n"
                            f"Diproduksi otomatis oleh Studio Zona Nganggur.\n"
                            f"#DramaPendek #ShortDrama #FullEpisode #SubIndo #AlurCeritaDrama #Miliarder"
                        )
                        tags_seo = ["Drama Pendek", "Full Episode", "Short Drama", "Sub Indo", "Alur Cerita Drama", "Drama Miliarder"]

                    body_upload = {
                        "snippet": {
                            "title": judul_seo[:100],
                            "description": deskripsi_seo,
                            "tags": tags_seo,
                            "categoryId": "24"
                        },
                        "status": {
                            "privacyStatus": "public",
                            "selfDeclaredMadeForKids": False,
                            "containsSyntheticMedia": True
                        }
                    }
                    media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
                    req_up = youtube.videos().insert(part="snippet,status", body=body_upload, media_body=media)
                    res_up = req_up.execute()
                    yt_new_id = res_up["id"]

                    if os.path.exists(srt_path):
                        youtube.captions().insert(
                            part="snippet",
                            body={"snippet": {"videoId": yt_new_id, "language": "id", "name": "Bahasa Indonesia"}},
                            media_body=MediaFileUpload(srt_path, mimetype="application/octet-stream")
                        ).execute()

                    time.sleep(6)
                    cek_post = youtube.videos().list(part="status,contentDetails", id=yt_new_id).execute()
                    status_tayang = "Aman & Publik"
                    if cek_post.get("items"):
                        st_item = cek_post["items"][0].get("status", {})
                        cd_item = cek_post["items"][0].get("contentDetails", {})
                        blocked_now = cd_item.get("regionRestriction", {}).get("blocked", [])
                        if st_item.get("uploadStatus") == "rejected":
                            status_tayang = f"DITOLAK YOUTUBE ({st_item.get('rejectionReason', 'Copyright')})"
                            alert_takedown.append(f"• {judul_seo} -> {status_tayang}")
                        elif blocked_now:
                            status_tayang = f"TERBLOKIR {len(blocked_now)} NEGARA"
                            alert_takedown.append(f"• {judul_seo} -> {status_tayang}")

                    if terpilih["id"] not in state["uploaded_ids"]:
                        state["uploaded_ids"].append(terpilih["id"])
                    state["uploaded_titles"].append(terpilih["title"])
                    state["uploaded_titles"].append(judul_seo)
                    state["uploaded_titles"] = list(dict.fromkeys(state["uploaded_titles"]))[-300:]

                    if mode_shorts:
                        state["daily_quota"]["shorts_count"] += 1
                    else:
                        state["daily_quota"]["long_count"] += 1

                    state["published_history"].append({
                        "yt_id": yt_new_id,
                        "source_id": terpilih["id"],
                        "title": judul_seo,
                        "resolution": f"{lebar_px}x{tinggi_px}",
                        "format": "Shorts" if mode_shorts else "Video Panjang",
                        "published_at": sekarang.strftime("%Y-%m-%d %H:%M WIB"),
                        "expected_public": True
                    })
                    state["published_history"] = state["published_history"][-80:]

                    link_hasil = f"https://www.youtube.com/shorts/{yt_new_id}" if mode_shorts else f"https://www.youtube.com/watch?v={yt_new_id}"
                    state["latest_seo"] = {
                        "youtube_title": judul_seo,
                        "youtube_url": link_hasil
                    }
                    tambah_log(state, f"Sari menerbitkan {jenis_tayangan} ({lebar_px}x{tinggi_px}): {link_hasil} [{status_tayang}]", sync_github=True)
                    laporan_video = (
                        f"{jenis_tayangan} Tayang ({lebar_px}x{tinggi_px}): {judul_seo}\n"
                        f"Kuota Hari Ini ({hari_ini}): Panjang {state['daily_quota']['long_count']}/1 • Shorts {state['daily_quota']['shorts_count']}/1\n"
                        f"Status Hak Cipta: {status_tayang}\nLink: {link_hasil}"
                    )
                    berhasil_produksi = True
                    break

                except Exception as e:
                    pesan_err = str(e).replace("\n", " ")[:110]
                    tambah_log(state, f"Kandidat #{urutan} dilewati ({pesan_err}), lanjut berikutnya...")
                finally:
                    for f_tmp in [video_path, srt_path]:
                        if os.path.exists(f_tmp):
                            os.remove(f_tmp)

            if not berhasil_produksi:
                laporan_video = f"Kandidat HD >=720p untuk {jenis_tayangan} belum tercapai pada putaran ini; tim terus menyaring siklus berikutnya."

    total_balasan, laporan_klaim_kira = jalankan_balas_komentar_dan_pantau_klaim_kira(youtube, state)

    if cookies_path and os.path.exists(cookies_path):
        os.remove(cookies_path)

    terapkan_status_akhir_tim(state)

    if alert_takedown:
        blok_takedown = "\n\n⚠️ PERINGATAN TAKEDOWN / BLOKIR VIDEO:\n" + "\n".join(alert_takedown)
    else:
        blok_takedown = "\n• Audit Keamanan Channel (Damar): Seluruh video aman, 0 takedown/blokir baru."

    blok_klaim_kira = ""
    if laporan_klaim_kira:
        blok_klaim_kira = "\n• Laporan Penonton soal Audio/Klaim (Kira): " + "; ".join(laporan_klaim_kira[:3])

    ringkasan = (
        f"LAPORAN SHIFT ZONA NGANGGUR ({sekarang.strftime('%H:%M WIB')})\n"
        f"• Produksi: {laporan_video}\n"
        f"• Kira (Siaga 23 Jam): Membalas {total_balasan} komentar baru"
        f"{blok_klaim_kira}"
        f"{blok_takedown}\n"
        f"• Pantau Ruang 3D: https://webcode-collab.github.io/zona-nganggur/"
    )
    kirim_laporan_bos(ringkasan)
    tambah_log(state, "Damar mengirim laporan operasional & kuota harian ke HP Bos.", sync_github=True)


if __name__ == "__main__":
    jalankan_shift_kantor()
