import os
import json
import time
import random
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

def waktu_wib():
    return datetime.now(WIB)

def siapkan_cookies_youtube():
    cookies_raw = os.environ.get("YOUTUBE_COOKIES_TXT", "").strip()
    if cookies_raw:
        with open(COOKIES_FILE, "w", encoding="utf-8") as f:
            f.write(cookies_raw + "\n")
        return COOKIES_FILE
    return None

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "office_open": True,
        "last_updated": "",
        "active_work": 0,
        "tokens_used": 0,
        "uploaded_ids": [],
        "replied_comment_ids": [],
        "watchlist": [],
        "latest_seo": {},
        "logs": [],
        "crew": {
            "nara": {"name": "Nara", "role": "Viral Engagement Analyst", "division": "Riset & Kurasi", "status": "Standby", "bubble": "Siap memindai tren"},
            "raka": {"name": "Raka", "role": "Cloud Acquisition & Sub ID", "division": "Produksi Media", "status": "Standby", "bubble": "Siap unduh & sub Indo"},
            "sari": {"name": "Sari", "role": "YouTube SEO & Publisher", "division": "Distribusi Channel", "status": "Standby", "bubble": "Siap posting & SEO"},
            "kira": {"name": "Kira", "role": "Community & Comment Specialist", "division": "Interaksi Penonton", "status": "Standby", "bubble": "Memantau komentar"},
            "damar": {"name": "Damar", "role": "Head of Production & Reporter", "division": "Manajemen Eksekutif", "status": "Monitoring", "bubble": "Mengawasi shift"}
        }
    }

def save_state(state):
    state["last_updated"] = waktu_wib().strftime("%Y-%m-%d %H:%M:%S WIB")
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

def tambah_log(state, pesan):
    jam_str = waktu_wib().strftime("%H:%M:%S WIB")
    state["logs"].insert(0, f"[{jam_str}] {pesan}")
    state["logs"] = state["logs"][:30]
    print(f"[{jam_str}] {pesan}")
    save_state(state)

def set_staf(state, key, status, bubble):
    state["crew"][key]["status"] = status
    state["crew"][key]["bubble"] = bubble
    save_state(state)

def kirim_laporan_bos(pesan_teks):
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat_id:
        try:
            url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            data = urllib.parse.urlencode({"chat_id": tg_chat_id, "text": pesan_teks}).encode("utf-8")
            with urllib.request.urlopen(url, data=data, timeout=15) as resp:
                print("SUKSES Telegram:", resp.status)
        except Exception as e:
            print("GAGAL Telegram:", repr(e))

def get_youtube_service():
    token_raw = os.environ.get("YOUTUBE_TOKEN_JSON", "").strip()
    if not token_raw:
        return None
    info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(info)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)

def format_srt_time(detik):
    ms = int((detik % 1) * 1000)
    s = int(detik)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def buat_subtitel_indo_nol_token(video_path, srt_path):
    from faster_whisper import WhisperModel
    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(video_path, beam_size=3)
    translator = GoogleTranslator(source="auto", target="id")

    with open(srt_path, "w", encoding="utf-8") as f:
        idx = 1
        for seg in segments:
            teks_asli = seg.text.strip()
            if not teks_asli:
                continue
            try:
                teks_id = translator.translate(teks_asli)
            except Exception:
                teks_id = teks_asli
            f.write(f"{idx}\n{format_srt_time(seg.start)} --> {format_srt_time(seg.end)}\n{teks_id}\n\n")
            idx += 1

def susun_balasan_kontekstual_kira(nama_penonton, komentar_asli, judul_video):
    teks = komentar_asli.lower().strip()
    nama_sapaan = nama_penonton.split()[0] if nama_penonton else "Kak"
    judul_ringkas = judul_video[:45] + "..." if len(judul_video) > 45 else judul_video

    if any(k in teks for k in ["part", "lanjut", "eps", "episode", "kelanjutan", "mana lagi", "sambungan"]):
        return random.choice([
            f"Halo {nama_sapaan}! Kelanjutan ceritanya sedang disiapkan tim produksi kami ya. Pantau terus channel ini biar nggak ketinggalan episode berikutnya! 🎬",
            f"Siap {nama_sapaan}, bagian lanjutannya sudah masuk antrean tayang studio kami. Jangan lupa nyalakan loncengnya ya! 🔔"
        ])
    if any(k in teks for k in ["judul", "apa ini", "nama drama", "pemeran", "artis", "aktor", "aktris", "lagu", "ost"]):
        return random.choice([
            f"Halo {nama_sapaan}, untuk episode ini kami tayangkan dalam versi Sub Indonesia '{judul_ringkas}'. Selamat menikmati alur ceritanya ya! ✨",
            f"Terima kasih sudah mampir {nama_sapaan}! Judul lengkap tayangan ini bisa dicek di deskripsi video ya. Semoga suka dengan alurnya! 😊"
        ])
    if any(k in teks for k in ["sub", "terjemah", "bahasa", "suara", "audio", "dub", "buram", "jernih", "hd"]):
        return random.choice([
            f"Terima kasih masukannya {nama_sapaan}! Tim Sub Indo kami selalu berusaha menyempurnakan terjemahan dan kualitas tayangan di setiap episode berikutnya. 🙏",
            f"Halo {nama_sapaan}, masukan soal takarir dan kualitas tayangan langsung kami catat untuk peningkatan produksi berikutnya ya! 🎬"
        ])
    if any(k in teks for k in ["kesel", "emosi", "jahat", "pelakor", "sedih", "nangis", "baper", "mantap", "puas", "karma", "plot twist", "seru", "keren", "bagus"]):
        return random.choice([
            f"Setuju banget {nama_sapaan}, bagian konflik di '{judul_ringkas}' ini memang bikin campur aduk! Menurut {nama_sapaan} adegan mana yang paling berkesan?",
            f"Betul {nama_sapaan}, alurnya memang penuh kejutan! Terima kasih sudah ikut menyimak sampai selesai ya. 🔥"
        ])
    return random.choice([
        f"Terima kasih banyak sudah menonton dan mendukung channel kami, {nama_sapaan}! Ditunggu pendapatnya di episode berikutnya ya. 😊",
        f"Halo {nama_sapaan}! Senang banget kamu mampir ke tayangan '{judul_ringkas}'. Semoga terhibur! 🙌"
    ])

def jalankan_balas_komentar_kira(youtube, state):
    set_staf(state, "kira", "Working", "Membaca & membalas komentar sesuai konteks...")
    balasan_baru = 0
    try:
        ch_res = youtube.channels().list(part="contentDetails", mine=True).execute()
        items = ch_res.get("items", [])
        if not items:
            return 0
        uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        pl_res = youtube.playlistItems().list(part="snippet", playlistId=uploads_id, maxResults=8).execute()

        for item in pl_res.get("items", []):
            vid_id = item["snippet"]["resourceId"]["videoId"]
            judul_video = item["snippet"].get("title", "Drama Pilihan")
            try:
                th_res = youtube.commentThreads().list(
                    part="snippet", videoId=vid_id, maxResults=15, textFormat="plainText"
                ).execute()
                for th in th_res.get("items", []):
                    top_comment = th["snippet"]["topLevelComment"]
                    cid = top_comment["id"]
                    if cid in state["replied_comment_ids"]:
                        continue
                    penulis = top_comment["snippet"].get("authorDisplayName", "Penonton")
                    teks_komen = top_comment["snippet"].get("textDisplay", "")

                    balasan = susun_balasan_kontekstual_kira(penulis, teks_komen, judul_video)
                    youtube.comments().insert(
                        part="snippet",
                        body={"snippet": {"parentId": cid, "textOriginal": balasan}}
                    ).execute()
                    state["replied_comment_ids"].append(cid)
                    state["replied_comment_ids"] = state["replied_comment_ids"][-500:]
                    balasan_baru += 1
                    tambah_log(state, f"Kira membalas komentar {penulis} ('{teks_komen[:28]}...') secara kontekstual.")
                    time.sleep(2)
            except Exception:
                continue
    except Exception as e:
        tambah_log(state, f"Kira melewati pengecekan komentar: {str(e)[:60]}")
    set_staf(state, "kira", "Standby", "Memantau komentar penonton")
    return balasan_baru

def cari_kandidat_dailymotion(kueri, uploaded_ids):
    hasil = []
    try:
        q = urllib.parse.quote(kueri)
        api_url = f"https://api.dailymotion.com/videos?search={q}&fields=id,title,duration,views_total,url&limit=15&sort=relevance"
        req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for v in data.get("list", []):
                vid_id = f"dm_{v['id']}"
                if vid_id in uploaded_ids:
                    continue
                dur = v.get("duration") or 0
                if dur < 60 or dur > 5400:
                    continue
                views = v.get("views_total") or 1000
                hasil.append({
                    "id": vid_id,
                    "title": v.get("title") or "Drama Pendek Pilihan",
                    "url": v.get("url") or f"https://www.dailymotion.com/video/{v['id']}",
                    "views": views,
                    "duration": dur,
                    "engagement_score": int(views * 1.2),
                    "dub_type": "Dailymotion Cloud Source"
                })
    except Exception as e:
        print("Info Dailymotion API:", repr(e))
    return hasil

def riset_gigih_nara(state, target_kw_manual, region_dub, punya_cookies):
    kueri_dasar = [
        "chinese short drama full episode",
        "drama pendek china full",
        "short drama ceo romance full",
        "chinese vertical drama full",
        "mini drama china sub eng"
    ]
    if target_kw_manual and target_kw_manual != "Sang Perintis Miliarder drama china ai":
        kueri_dasar.insert(0, target_kw_manual)
    else:
        random.shuffle(kueri_dasar)

    kandidat = []

    # 1. Jika cookies YouTube tersedia, prioritaskan YouTube lebih dulu
    if punya_cookies:
        for percobaan, kueri in enumerate(kueri_dasar[:3], start=1):
            set_staf(state, "nara", "Working", f"Riset YouTube #{percobaan}: '{kueri}'...")
            tambah_log(state, f"Nara memindai tren YouTube #{percobaan}: '{kueri}'...")
            ydl_opts = {"quiet": True, "no_warnings": True, "skip_download": True, "ignoreerrors": True, "extract_flat": "in_playlist"}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch15:{kueri}", download=False)
                for e in (info or {}).get("entries") or []:
                    if not e or not e.get("id") or e["id"] in state["uploaded_ids"] or e.get("is_live"):
                        continue
                    dur = e.get("duration") or 0
                    if dur > 0 and (dur < 60 or dur > 5400):
                        continue
                    views = e.get("view_count") or 5000
                    kandidat.append({
                        "id": e["id"],
                        "title": e.get("title") or "Drama Pilihan",
                        "url": f"https://www.youtube.com/watch?v={e['id']}",
                        "views": views,
                        "duration": dur,
                        "engagement_score": views,
                        "dub_type": "Dub China Original" if region_dub == "china" else "Dub Amerika Original"
                    })
            if len(kandidat) >= 5:
                break

    # 2. Sumber utama bebas blokir IP cloud (Dailymotion) selalu disertakan
    for percobaan, kueri in enumerate(kueri_dasar, start=1):
        set_staf(state, "nara", "Working", f"Riset Cloud #{percobaan}: '{kueri}'...")
        tambah_log(state, f"Nara memindai sumber bebas blokir #{percobaan}: '{kueri}'...")
        dm_list = cari_kandidat_dailymotion(kueri, state["uploaded_ids"])
        for item in dm_list:
            if not any(k["id"] == item["id"] for k in kandidat):
                kandidat.append(item)
        if len(kandidat) >= 8:
            break

    kandidat.sort(key=lambda x: x["engagement_score"], reverse=True)
    return kandidat

def jalankan_shift_kantor():
    state = load_state()
    sekarang = waktu_wib()
    jam = sekarang.hour

    if jam < 6 or jam >= 21:
        state["office_open"] = False
        state["active_work"] = 0
        for k in state["crew"]:
            set_staf(state, k, "Off-Duty", "Kantor tutup (21:00 - 06:00 WIB)")
        tambah_log(state, "Kantor tutup (di luar jam kerja 06:00-21:00 WIB). Seluruh tim beristirahat.")
        return

    state["office_open"] = True
    state["active_work"] = 1
    save_state(state)

    youtube = get_youtube_service()
    if not youtube:
        tambah_log(state, "Peringatan: YOUTUBE_TOKEN_JSON belum dipasang di GitHub Secrets.")
        state["active_work"] = 0
        save_state(state)
        return

    cookies_path = siapkan_cookies_youtube()
    total_balasan = jalankan_balas_komentar_kira(youtube, state)

    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    is_slot_produksi = (jam in [7, 15]) or (event_name == "workflow_dispatch")

    laporan_video = "Tidak ada jadwal unggah video pada jam ini (Fokus pemantauan komentar)."

    if is_slot_produksi:
        target_kw = os.environ.get("TARGET_KEYWORD", "").strip()
        region_dub = os.environ.get("REGION_DUB", "china").lower()

        set_staf(state, "damar", "Monitoring", "Mengawasi riset & produksi tim")
        kandidat = riset_gigih_nara(state, target_kw, region_dub, bool(cookies_path))

        if not kandidat:
            set_staf(state, "nara", "Standby", "Semua sumber sudah dipindai")
            tambah_log(state, "Nara telah memindai seluruh sumber namun belum ada video baru.")
        else:
            state["watchlist"] = kandidat[:5]
            set_staf(state, "nara", "Standby", f"Ditemukan {len(kandidat)} kandidat viral")
            tambah_log(state, f"Nara mengunci {len(kandidat)} kandidat viral teratas dan menyerahkan daftar ke Raka.")

            os.makedirs(TEMP_DIR, exist_ok=True)
            berhasil_produksi = False

            for urutan, terpilih in enumerate(kandidat[:10], start=1):
                video_path = os.path.join(TEMP_DIR, f"{terpilih['id']}.mp4")
                srt_path = os.path.join(TEMP_DIR, f"{terpilih['id']}_id.srt")

                try:
                    set_staf(state, "raka", "Working", f"Mengunduh kandidat #{urutan} & meracik Sub Indo...")
                    tambah_log(state, f"Raka mengunduh kandidat #{urutan}: '{terpilih['title'][:45]}...'")

                    ydl_dl_opts = {
                        "format": "best[height<=720][ext=mp4]/bestvideo[height<=720]+bestaudio/best",
                        "outtmpl": video_path,
                        "merge_output_format": "mp4",
                        "quiet": True,
                        "no_warnings": True,
                        "nocheckcertificate": True,
                        "geo_bypass": True
                    }
                    if cookies_path and "youtube.com" in terpilih["url"]:
                        ydl_dl_opts["cookiefile"] = cookies_path

                    with yt_dlp.YoutubeDL(ydl_dl_opts) as ydl_dl:
                        ydl_dl.download([terpilih["url"]])

                    if not os.path.exists(video_path):
                        raise RuntimeError("File video gagal tersimpan setelah unduhan.")

                    tambah_log(state, "Raka menyusun takarir Bahasa Indonesia otomatis (0 token)...")
                    buat_subtitel_indo_nol_token(video_path, srt_path)
                    set_staf(state, "raka", "Standby", "Sub Indo selesai, dioper ke Sari")

                    set_staf(state, "sari", "Working", "Mengunggah video & Sub Indo ke YouTube...")
                    judul_bersih = terpilih["title"][:68]
                    judul_seo = f"{judul_bersih} | Drama Pendek Sub Indo Full Episode"
                    deskripsi_seo = (
                        f"Nonton {judul_bersih} dengan terjemahan Subtitle Bahasa Indonesia.\n\n"
                        f"Diproduksi otomatis oleh Studio Zona Nganggur.\n"
                        f"#DramaChinaSubIndo #DramaPendek #ShortDrama #SubIndo #DramaViral"
                    )
                    tags_seo = ["Drama China Sub Indo", "Drama Pendek", "Short Drama", "Sub Indo", "Drama Romantis", "Alur Cerita Drama"]

                    body_upload = {
                        "snippet": {
                            "title": judul_seo[:100],
                            "description": deskripsi_seo,
                            "tags": tags_seo,
                            "categoryId": "24"
                        },
                        "status": {
                            "privacyStatus": "public",
                            "selfDeclaredMadeForKids": False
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

                    state["uploaded_ids"].append(terpilih["id"])
                    state["latest_seo"] = {
                        "youtube_title": judul_seo,
                        "youtube_url": f"https://www.youtube.com/watch?v={yt_new_id}"
                    }
                    set_staf(state, "sari", "Standby", "Tayang sukses di YouTube!")
                    tambah_log(state, f"Sari menerbitkan video ke YouTube: https://youtu.be/{yt_new_id}")
                    laporan_video = f"Video Baru Tayang: {judul_seo}\nLink: https://youtu.be/{yt_new_id}"
                    berhasil_produksi = True
                    break

                except Exception as e:
                    pesan_err = str(e).replace("\n", " ")[:75]
                    tambah_log(state, f"Kandidat #{urutan} dilewati ({pesan_err}), lanjut berikutnya...")
                finally:
                    for f_tmp in [video_path, srt_path]:
                        if os.path.exists(f_tmp):
                            os.remove(f_tmp)

            if not berhasil_produksi:
                set_staf(state, "raka", "Standby", "Menunggu shift berikutnya")
                set_staf(state, "sari", "Standby", "Menunggu bahan dari Raka")
                laporan_video = "Seluruh kandidat mengalami kendala unduhan sumber; akan diulang pada shift berikutnya."

    if cookies_path and os.path.exists(cookies_path):
        os.remove(cookies_path)

    state["active_work"] = 0
    set_staf(state, "damar", "Monitoring", "Laporan shift terkirim ke HP Bos")
    ringkasan = (
        f"LAPORAN SHIFT ZONA NGANGGUR ({sekarang.strftime('%H:%M WIB')})\n"
        f"• Status Kantor: BUKA & AKTIF\n"
        f"• Produksi: {laporan_video}\n"
        f"• Komentar Dibalas Kira (Kontekstual): {total_balasan} komentar\n"
        f"• Pantau Ruang 3D: https://webcode-collab.github.io/zona-nganggur/"
    )
    kirim_laporan_bos(ringkasan)
    tambah_log(state, "Damar mengirim laporan operasional ke HP Bos.")

if __name__ == "__main__":
    jalankan_shift_kantor()
