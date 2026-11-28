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

def waktu_wib():
    return datetime.now(WIB)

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

    wa_token = os.environ.get("WA_API_TOKEN", "").strip()
    wa_target = os.environ.get("WA_TARGET_NUMBER", "").strip()
    if wa_token and wa_target:
        try:
            req = urllib.request.Request(
                "https://api.fonnte.com/send",
                data=urllib.parse.urlencode({"target": wa_target, "message": pesan_teks}).encode("utf-8"),
                headers={"Authorization": wa_token}
            )
            urllib.request.urlopen(req, timeout=15)
        except Exception as e:
            print("GAGAL WhatsApp:", repr(e))

def get_youtube_service():
    token_raw = os.environ.get("YOUTUBE_TOKEN_JSON", "").strip()
    if not token_raw:
        return None
    info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(info, [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.force-ssl",
        "https://www.googleapis.com/auth/youtube.readonly"
    ])
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)

def format_srt_time(detik):
    ms = int((detik % 1) * 1000)
    s = int(detik)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def buat_subtitel_indo_nol_token(video_path, srt_path, bahasa_asal="zh-CN"):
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

    # 1. Penonton bertanya kelanjutan episode / part berikutnya
    if any(k in teks for k in ["part", "lanjut", "eps", "episode", "kelanjutan", "mana lagi", "sambungan"]):
        opsi = [
            f"Halo {nama_sapaan}! Kelanjutan ceritanya sedang disiapkan tim produksi kami ya. Pantau terus channel ini biar nggak ketinggalan episode berikutnya! 🎬",
            f"Siap {nama_sapaan}, bagian lanjutannya sudah masuk antrean tayang studio kami. Jangan lupa nyalakan loncengnya ya! 🔔"
        ]
        return random.choice(opsi)

    # 2. Penonton menanyakan judul asli / pemeran / lagu / asal drama
    if any(k in teks for k in ["judul", "apa ini", "nama drama", "pemeran", "artis", "aktor", "aktris", "lagu", "ost"]):
        opsi = [
            f"Halo {nama_sapaan}, untuk episode ini kami tayangkan dalam versi Sub Indonesia '{judul_ringkas}'. Selamat menikmati alur ceritanya ya! ✨",
            f"Terima kasih sudah mampir {nama_sapaan}! Judul lengkap tayangan ini bisa dicek di deskripsi video ya. Semoga suka dengan alurnya! 😊"
        ]
        return random.choice(opsi)

    # 3. Penonton membahas subtitle / terjemahan / audio / kualitas video
    if any(k in teks for k in ["sub", "terjemah", "bahasa", "suara", "audio", "dub", "buram", "jernih", "hd"]):
        opsi = [
            f"Terima kasih masukannya {nama_sapaan}! Tim Sub Indo kami selalu berusaha menyempurnakan terjemahan dan kualitas tayangan di setiap episode berikutnya. 🙏",
            f"Halo {nama_sapaan}, masukan soal takarir dan kualitas tayangan langsung kami catat untuk peningkatan produksi berikutnya ya! 🎬"
        ]
        return random.choice(opsi)

    # 4. Penonton terbawa emosi alur cerita (kesal tokoh jahat, sedih, baper, plot twist)
    if any(k in teks for k in ["kesel", "emosi", "jahat", "pelakor", "sedih", "nangis", "baper", "mantap", "puas", "karma", "plot twist", "seru", "keren", "bagus"]):
        opsi = [
            f"Setuju banget {nama_sapaan}, bagian konflik di '{judul_ringkas}' ini memang bikin campur aduk! Menurut {nama_sapaan} adegan mana yang paling berkesan?",
            f"Betul {nama_sapaan}, alurnya memang penuh kejutan! Terima kasih sudah ikut menyimak sampai selesai ya. 🔥"
        ]
        return random.choice(opsi)

    # 5. Komentar sapaan umum / singkat / emoji
    opsi_umum = [
        f"Terima kasih banyak sudah menonton dan mendukung channel kami, {nama_sapaan}! Ditunggu pendapatnya di episode berikutnya ya. 😊",
        f"Halo {nama_sapaan}! Senang banget kamu mampir ke tayangan '{judul_ringkas}'. Semoga terhibur! 🙌"
    ]
    return random.choice(opsi_umum)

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

def riset_gigih_nara(state, target_kw_manual, region_dub):
    bank_kueri = []
    if target_kw_manual and target_kw_manual != "Sang Perintis Miliarder drama china ai":
        bank_kueri.append(target_kw_manual)

    kueri_china = [
        "drama pendek china full episode",
        "short drama china ceo sub eng",
        "drama china romantis full movie",
        "chinese short drama full episode",
        "drama pendek china balas dendam",
        "drama china kerajaan romantis full",
        "mini drama china sub indo",
        "chinese vertical drama full"
    ]
    kueri_amerika = [
        "vertical drama short film full",
        "billionaire short drama full episode",
        "american short drama full movie",
        "romance short drama full episode"
    ]

    pool_utama = kueri_china if region_dub == "china" else kueri_amerika
    pool_cadangan = kueri_amerika if region_dub == "china" else kueri_china
    random.shuffle(pool_utama)
    random.shuffle(pool_cadangan)
    bank_kueri.extend(pool_utama)
    bank_kueri.extend(pool_cadangan)

    kandidat = []
    for percobaan, kueri in enumerate(bank_kueri, start=1):
        set_staf(state, "nara", "Working", f"Riset #{percobaan}: '{kueri}'...")
        tambah_log(state, f"Nara memindai tren #{percobaan}: '{kueri}'...")

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "ignoreerrors": True,
            "extract_flat": "in_playlist"
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch20:{kueri}", download=False)
            entries = (info or {}).get("entries") or []

            for e in entries:
                if not e or not e.get("id"):
                    continue
                vid_id = e["id"]
                if vid_id in state["uploaded_ids"]:
                    continue
                if any(k["id"] == vid_id for k in kandidat):
                    continue
                if e.get("is_live"):
                    continue

                judul = e.get("title") or "Drama Pilihan"
                dur = e.get("duration") or 0
                views = e.get("view_count") or 0

                if dur > 0 and (dur < 60 or dur > 7200):
                    continue

                bonus_durasi = 1.25 if 300 <= dur <= 2700 else 1.0
                skor_viral = int((views if views > 0 else 5000) * bonus_durasi)

                kandidat.append({
                    "id": vid_id,
                    "title": judul,
                    "url": f"https://www.youtube.com/watch?v={vid_id}",
                    "views": views,
                    "duration": dur,
                    "engagement_score": skor_viral,
                    "dub_type": "Dub China Original" if kueri in kueri_china else "Dub Amerika Original"
                })

        # Pantang menyerah sebelum terkumpul minimal 5 kandidat unik siap produksi
        if len(kandidat) >= 5:
            break

    kandidat.sort(key=lambda x: x["engagement_score"], reverse=True)
    return kandidat

def jalankan_shift_kantor():
    state = load_state()
    sekarang = waktu_wib()
    jam = sekarang.hour

    # 1. Jam operasional disiplin 06:00 - 21:00 WIB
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

    # 2. Kira selalu aktif mengecek & membalas komentar dengan memperhatikan isi kata-katanya
    total_balasan = jalankan_balas_komentar_kira(youtube, state)

    # 3. Shift produksi video (07:05 WIB, 15:05 WIB, atau saat dipicu manual)
    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    is_slot_produksi = (jam in [7, 15]) or (event_name == "workflow_dispatch")

    laporan_video = "Tidak ada jadwal unggah video pada jam ini (Fokus pemantauan komentar)."

    if is_slot_produksi:
        target_kw = os.environ.get("TARGET_KEYWORD", "").strip()
        region_dub = os.environ.get("REGION_DUB", "china").lower()

        set_staf(state, "damar", "Monitoring", "Mengawasi riset & produksi tim")
        kandidat = riset_gigih_nara(state, target_kw, region_dub)

        if not kandidat:
            set_staf(state, "nara", "Standby", "Semua sumber sudah dipindai")
            tambah_log(state, "Nara telah memindai seluruh bank kueri namun belum ada video baru.")
        else:
            state["watchlist"] = kandidat[:5]
            set_staf(state, "nara", "Standby", f"Ditemukan {len(kandidat)} kandidat viral")
            tambah_log(state, f"Nara mengunci {len(kandidat)} kandidat viral teratas dan menyerahkan daftar ke Raka.")

            os.makedirs(TEMP_DIR, exist_ok=True)
            berhasil_produksi = False

            # Raka & Sari mencoba berurutan dari kandidat #1 sampai #5 jika ada video yang dibatasi region/DRM
            for urutan, terpilih in enumerate(kandidat[:5], start=1):
                video_path = os.path.join(TEMP_DIR, f"{terpilih['id']}.mp4")
                srt_path = os.path.join(TEMP_DIR, f"{terpilih['id']}_id.srt")

                try:
                    set_staf(state, "raka", "Working", f"Mengunduh kandidat #{urutan} & meracik Sub Indo...")
                    tambah_log(state, f"Raka mengunduh kandidat #{urutan}: '{terpilih['title'][:45]}...'")

                    with yt_dlp.YoutubeDL({
                        "format": "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
                        "outtmpl": video_path,
                        "merge_output_format": "mp4",
                        "quiet": True,
                        "no_warnings": True
                    }) as ydl_dl:
                        ydl_dl.download([terpilih["url"]])

                    if not os.path.exists(video_path):
                        raise RuntimeError("File video gagal tersimpan setelah unduhan.")

                    tambah_log(state, "Raka menyusun takarir Bahasa Indonesia otomatis (0 token)...")
                    buat_subtitel_indo_nol_token(video_path, srt_path, "zh-CN" if region_dub == "china" else "en")
                    set_staf(state, "raka", "Standby", "Sub Indo selesai, dioper ke Sari")

                    # Sari: Optimasi SEO & Unggah ke YouTube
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
                    tambah_log(state, f"Kandidat #{urutan} dilewati ({str(e)[:45]}), mencoba kandidat berikutnya...")
                finally:
                    for f_tmp in [video_path, srt_path]:
                        if os.path.exists(f_tmp):
                            os.remove(f_tmp)

            if not berhasil_produksi:
                set_staf(state, "raka", "Standby", "Menunggu shift berikutnya")
                set_staf(state, "sari", "Standby", "Menunggu bahan dari Raka")
                laporan_video = "Seluruh 5 kandidat teratas mengalami pembatasan unduhan sumber; akan diulang pada shift berikutnya."

    # 4. Damar mengirim laporan akhir shift ke HP Anda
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
