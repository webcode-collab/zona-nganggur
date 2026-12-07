import os
import re
import json
import time
import random
import zipfile
from datetime import datetime, timezone, timedelta
import requests

WIB = timezone(timedelta(hours=7))
FACTORY_NAME = "AI Factory"
STATUS_FILE = "status_factory.json"
HISTORY_FILE = "riwayat_factory.json"

STUDIO_DIR = "studio_factory"
PACKAGES_DIR = os.path.join(STUDIO_DIR, "packages")
RELEASES_DIR = os.path.join(STUDIO_DIR, "releases")

TARGET_TOOLS_HARIAN = 2

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro"
]

TOOL_BLUEPRINTS = [
    {
        "slug": "batch_watermark_resize_studio",
        "name": "Batch Watermark & Resize Studio",
        "price_usd": 12,
        "category": "Creator & E-Commerce Utility",
        "brief": "Offline HTML5 Canvas batch image watermarker, multi-position/tile text overlay, max-width resizer, and JPG/PNG/WebP exporter with instant preview and one-click download."
    },
    {
        "slug": "srt_subtitle_editor_cleaner",
        "name": "SRT Subtitle Timing & Cleaner Pro",
        "price_usd": 14,
        "category": "Video & Localization Utility",
        "brief": "Offline browser SRT subtitle editor with millisecond time-shift offset adjuster, empty/duplicate line cleaner, character/CPS length warning badge, live search/replace, and .srt download."
    },
    {
        "slug": "json_csv_schema_formatter",
        "name": "JSON / CSV Formatter & Flattener",
        "price_usd": 11,
        "category": "Developer & Data Utility",
        "brief": "Offline JSON beautifier/validator, nested JSON-to-CSV converter, key filter, and copy/download utility with error line hints and clean dark UI."
    },
    {
        "slug": "invoice_quote_pdf_generator",
        "name": "Freelance Invoice & Quote Studio",
        "price_usd": 15,
        "category": "Freelancer & Agency Tool",
        "brief": "Offline browser invoice and project quote builder with dynamic line items, tax/discount calculation, currency selector, client notes, and print-to-PDF layout."
    },
    {
        "slug": "utm_campaign_link_builder",
        "name": "UTM Campaign Link & QR Studio",
        "price_usd": 10,
        "category": "Marketing & Affiliate Utility",
        "brief": "Offline UTM parameter link builder with preset templates (YouTube, TikTok, Newsletter, Ads), validation, history list in localStorage, and one-click copy."
    },
    {
        "slug": "pomodoro_deep_work_planner",
        "name": "Deep Work & Session Log Studio",
        "price_usd": 9,
        "category": "Productivity Utility",
        "brief": "Offline focus timer with customizable work/break intervals, task checklist, daily completed-session counter, sound chime via Web Audio API, and CSV export."
    }
]


def waktu_wib():
    return datetime.now(WIB)


def str_wib():
    return waktu_wib().strftime("%Y-%m-%d %H:%M:%S WIB")


def jam_wib_str():
    return waktu_wib().strftime("%H:%M:%S WIB")


def kirim_telegram_pesan(pesan):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(
            url,
            json={"chat_id": TELEGRAM_CHAT_ID, "text": pesan, "parse_mode": "HTML"},
            timeout=20
        )
    except Exception as e:
        print(f"[Telegram Message Error] {e}")


def kirim_telegram_dokumen(filepath, caption=""):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID or not os.path.exists(filepath):
        return False
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument"
        with open(filepath, "rb") as f:
            r = requests.post(
                url,
                data={"chat_id": TELEGRAM_CHAT_ID, "caption": caption[:1000]},
                files={"document": f},
                timeout=90
            )
        return r.ok
    except Exception as e:
        print(f"[Telegram Document Error] {e}")
        return False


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


def _request_gemini(payload, timeout_sec=120):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diatur di GitHub Secrets!")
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


def panggil_gemini_json(prompt_teks, timeout_sec=120):
    payload = {
        "contents": [{"parts": [{"text": prompt_teks}]}],
        "generationConfig": {
            "temperature": 0.65,
            "responseMimeType": "application/json",
            "maxOutputTokens": 16384
        }
    }
    raw = _request_gemini(payload, timeout_sec=timeout_sec)
    raw = re.sub(r"^```json|```$", "", raw, flags=re.MULTILINE).strip()
    return json.loads(raw)


def pilih_blueprint_berikutnya(riwayat_slugs):
    sudah_ada = set(riwayat_slugs[-len(TOOL_BLUEPRINTS):]) if len(riwayat_slugs) >= len(TOOL_BLUEPRINTS) else set(riwayat_slugs)
    kandidat = [b for b in TOOL_BLUEPRINTS if b["slug"] not in sudah_ada]
    if not kandidat:
        kandidat = [b for b in TOOL_BLUEPRINTS if not riwayat_slugs or b["slug"] != riwayat_slugs[-1]]
    return random.choice(kandidat)


def nana_riset_dan_spesifikasi(riwayat_slugs, state):
    bp = pilih_blueprint_berikutnya(riwayat_slugs)
    update_crew(state, "nana", "Working", f"Meriset spesifikasi '{bp['name']}'...")

    prompt = f"""
You are Nana, Product Market Researcher for "{FACTORY_NAME}".
Design a commercial-grade, 100% offline single-file HTML/CSS/JS micro-tool package for international buyers on Gumroad/Lemon Squeezy.

Selected Tool Blueprint:
- Slug: {bp["slug"]}
- Name: {bp["name"]}
- Category: {bp["category"]}
- Suggested Price (USD): ${bp["price_usd"]}
- Functional Brief: {bp["brief"]}

Return ONLY valid JSON with keys:
{{
  "slug": "{bp["slug"]}",
  "product_name": "{bp["name"]}",
  "version": "v1.0",
  "price_usd": {bp["price_usd"]},
  "category": "{bp["category"]}",
  "value_proposition": "Concise 1-sentence English hook for buyers",
  "core_features": ["Feature 1", "Feature 2", "Feature 3", "Feature 4"],
  "listing_title": "Compelling English marketplace title",
  "listing_description": "Clear English product description (2 short paragraphs + bullet summary)"
}}
"""
    spec = panggil_gemini_json(prompt, timeout_sec=90)
    spec["slug"] = bp["slug"]
    spec["product_name"] = spec.get("product_name") or bp["name"]
    spec["version"] = "v1.0"
    spec["price_usd"] = int(spec.get("price_usd") or bp["price_usd"])
    spec["category"] = spec.get("category") or bp["category"]

    state["watchlist"] = [{
        "title": f"{spec['product_name']} (${spec['price_usd']})",
        "url": "https://github.com/webcode-collab/zona-nganggur",
        "engagement_score": random.randint(120000, 480000),
        "dub_type": f"Micro-Tool • {spec['category']}"
    }]

    update_crew(state, "nana", "Standby", f"Spek '{spec['product_name']}' siap!")
    tambah_log(state, f"Nana menyelesaikan riset micro-tool '{spec['product_name']}' (${spec['price_usd']}) dan menyerahkan ke Bimo.")
    return spec, bp


def bimo_bangun_paket_profesional(spec, bp, state):
    os.makedirs(PACKAGES_DIR, exist_ok=True)
    os.makedirs(RELEASES_DIR, exist_ok=True)

    update_crew(state, "bimo", "Working", f"Membangun kode profesional '{spec['product_name']}'...")

    prompt = f"""
You are Bimo, Senior Frontend & Micro-Tool Engineer at "{FACTORY_NAME}".
Write a complete, polished, bug-free, 100% self-contained single-file `index.html` (including clean embedded CSS and vanilla JavaScript—no external paid APIs or broken CDN dependencies) for this micro-tool:

Product Name: {spec["product_name"]}
Category: {spec["category"]}
Functional Requirements: {bp["brief"]}
Core Features to Support: {json.dumps(spec.get("core_features", []))}

Quality Standards:
- Clean modern dark/slate UI with clear visual hierarchy, responsive layout, helpful status feedback, error handling, and instant export/copy/download actions.
- Zero placeholder TODOs and zero syntax errors.

Return ONLY valid JSON:
{{
  "index_html": "<!DOCTYPE html>..."
}}
"""
    kode_html = ""
    for coba in range(1, 3):
        try:
            res_json = panggil_gemini_json(prompt, timeout_sec=150)
            calon = (res_json.get("index_html") or "").strip()
            if "<!DOCTYPE html>" in calon.lower() or "<html" in calon.lower():
                kode_html = calon
                break
        except Exception as e:
            tambah_log(state, f"Bimo mengulang penyusunan kode ({coba}/2): {e}")
            time.sleep(2)

    if not kode_html:
        raise RuntimeError("Bimo gagal menghasilkan index.html yang valid.")

    pkg_folder = os.path.join(PACKAGES_DIR, f"{spec['slug']}_{spec['version']}")
    os.makedirs(pkg_folder, exist_ok=True)

    html_path = os.path.join(pkg_folder, "index.html")
    readme_path = os.path.join(pkg_folder, "README_BUYER.md")
    license_path = os.path.join(pkg_folder, "LICENSE.txt")

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(kode_html)

    features_md = "\n".join([f"- {item}" for item in spec.get("core_features", [])])
    readme_text = (
        f"# {spec['product_name']} ({spec['version']})\n\n"
        f"{spec.get('value_proposition', '')}\n\n"
        f"## Included Features\n{features_md}\n\n"
        f"## How to Run\n"
        f"1. Extract the ZIP folder to your computer.\n"
        f"2. Open `index.html` in any modern web browser (Chrome, Edge, Brave, Firefox, Safari).\n"
        f"3. All processing runs locally in your browser.\n"
    )
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(readme_text)

    license_text = (
        f"Commercial & Personal Single-User License — {spec['product_name']}\n"
        f"Produced by {FACTORY_NAME}.\n"
        f"You may use this tool for personal and client work. "
        f"Redistribution, public re-uploading, or reselling the raw package as-is is prohibited.\n"
    )
    with open(license_path, "w", encoding="utf-8") as f:
        f.write(license_text)

    ts = waktu_wib().strftime("%Y%m%d_%H%M%S")
    zip_filename = f"{spec['slug']}_{spec['version']}_{ts}.zip"
    zip_path = os.path.join(RELEASES_DIR, zip_filename)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        arc_root = f"{spec['slug']}_{spec['version']}"
        for fname, arc_name in [
            (html_path, f"{arc_root}/index.html"),
            (readme_path, f"{arc_root}/README_BUYER.md"),
            (license_path, f"{arc_root}/LICENSE.txt"),
        ]:
            zf.write(fname, arcname=arc_name)

    if not os.path.exists(zip_path) or os.path.getsize(zip_path) < 1024:
        raise RuntimeError("Paket ZIP micro-tool gagal dibungkus atau ukurannya terlalu kecil.")

    update_crew(state, "bimo", "Standby", f"Paket {zip_filename} selesai!")
    tambah_log(state, f"Bimo merakit paket profesional '{zip_filename}' ({os.path.getsize(zip_path)} bytes) dan menyerahkan ke Dina.")
    return zip_path, zip_filename


def dina_siapkan_katalog_dan_rekap(spec, zip_path, zip_filename, state):
    update_crew(state, "dina", "Working", f"Menyiapkan materi katalog '{spec['product_name']}'...")

    features_bullet = "\n".join([f"• {item}" for item in spec.get("core_features", [])])
    listing_copy = (
        f"<b>📦 {spec['product_name']} ({spec['version']})</b>\n"
        f"• Kategori: {spec['category']}\n"
        f"• Saran Harga: <b>${spec['price_usd']}</b>\n"
        f"• File Paket: <code>{zip_filename}</code>\n\n"
        f"<b>Draf Deskripsi Jualan (EN):</b>\n"
        f"{spec.get('listing_description', spec.get('value_proposition', ''))}\n\n"
        f"<b>Fitur Utama:</b>\n{features_bullet}"
    )

    state["latest_product"] = {
        "product_name": spec["product_name"],
        "slug": spec["slug"],
        "version": spec["version"],
        "price_usd": spec["price_usd"],
        "zip_file": zip_path,
        "approval_status": "pending_owner_verification",
        "updated_at": str_wib()
    }

    update_crew(state, "dina", "Standby", "Materi katalog & rekap siap!")
    tambah_log(state, f"Dina menyiapkan draf katalog '${spec['price_usd']}' untuk '{spec['product_name']}'.")
    return listing_copy


def indah_kirim_ke_telegram_untuk_verifikasi(spec, zip_path, zip_filename, listing_copy, state):
    update_crew(state, "indah", "Working", "Mengirim paket ke Telegram untuk diverifikasi...")

    caption = (
        f"🏭 <b>[{FACTORY_NAME.upper()} — PAKET MICRO-TOOL SIAP UJI COBA]</b>\n"
        f"• Produk: <b>{spec['product_name']}</b> (${spec['price_usd']})\n"
        f"• Status: <b>Menunggu Verifikasi Kamu</b> sebelum rilis publik\n"
        f"• File: <code>{zip_filename}</code>"
    )
    terkirim_zip = kirim_telegram_dokumen(zip_path, caption=caption)
    kirim_telegram_pesan(listing_copy)

    if terkirim_zip:
        update_crew(state, "indah", "Working", f"Terkirim ke Telegram • Menunggu verifikasi")
        tambah_log(state, f"Indah mengirim '{zip_filename}' + draf jualan ke Telegram untuk kamu uji coba.")
    else:
        update_crew(state, "indah", "Working", "Cek konfigurasi bot Telegram")
        tambah_log(state, f"Indah mencoba mengirim '{zip_filename}' ke Telegram (cek BOT_TOKEN/CHAT_ID bila belum masuk).")
    return terkirim_zip


def main():
    hari_ini = waktu_wib().strftime("%Y-%m-%d")

    state = muat_json(STATUS_FILE, {})
    if not isinstance(state, dict):
        state = {}

    default_crew = {
        "nana": {"name": "Nana", "role": f"{FACTORY_NAME} Niche Scout", "division": "Riset Micro-Tool Unik & Spesifikasi", "status": "Standby", "bubble": "Siap meriset micro-tool baru"},
        "bimo": {"name": "Bimo", "role": "Micro-Tool Builder", "division": "Coding Aplikasi Offline & Paket ZIP", "status": "Standby", "bubble": "Siap membangun kode produk"},
        "dina": {"name": "Dina", "role": f"{FACTORY_NAME} Catalog & Sales", "division": "Materi Jualan & Rekap Penjualan", "status": "Standby", "bubble": "Siap menyusun katalog produk"},
        "indah": {"name": "Indah", "role": "24H QA & Approval Guard", "division": "Kirim Uji Coba Telegram & Gerbang Rilis", "status": "Working", "bubble": "Siaga menjaga gerbang verifikasi"},
        "bos_jem": {"name": "Bos Jem", "role": "Head of AI Factory", "division": "Pengatur Jadwal Otomatis & Target Harian", "status": "Monitoring", "bubble": f"Mengawasi jadwal {FACTORY_NAME}"}
    }
    if "crew" not in state or not isinstance(state["crew"], dict):
        state["crew"] = default_crew
    else:
        for k, v in default_crew.items():
            state["crew"].setdefault(k, v)
            state["crew"][k]["role"] = v["role"]
            state["crew"][k]["division"] = v["division"]

    state.setdefault("logs", [])
    state.setdefault("watchlist", [])
    state.setdefault("sales_summary", {
        "total_orders": 0,
        "gross_revenue_usd": 0.0,
        "verified_products": 0
    })
    state["factory_name"] = FACTORY_NAME
    state["office_open"] = True

    quota = state.get("daily_quota", {})
    if quota.get("date") != hari_ini:
        quota = {"date": hari_ini, "tools_count": 0}
        state["daily_quota"] = quota

    riwayat = muat_json(HISTORY_FILE, {"produced_slugs": [], "packages": []})
    produced_slugs = list(riwayat.get("produced_slugs", []))
    packages_hist = list(riwayat.get("packages", []))

    if quota.get("tools_count", 0) >= TARGET_TOOLS_HARIAN:
        state["active_work"] = 0
        update_crew(state, "bos_jem", "Monitoring", f"Target harian {TARGET_TOOLS_HARIAN} paket micro-tool tuntas!")
        state["last_updated"] = str_wib()
        simpan_json(STATUS_FILE, state)
        return

    state["active_work"] = 1
    tambah_log(state, f"Bos Jem memulai jadwal otomatis {FACTORY_NAME} (paket #{quota.get('tools_count', 0) + 1}/{TARGET_TOOLS_HARIAN} hari ini).")

    try:
        spec, bp = nana_riset_dan_spesifikasi(produced_slugs, state)
        zip_path, zip_filename = bimo_bangun_paket_profesional(spec, bp, state)
        listing_copy = dina_siapkan_katalog_dan_rekap(spec, zip_path, zip_filename, state)
        terkirim_zip = indah_kirim_ke_telegram_untuk_verifikasi(spec, zip_path, zip_filename, listing_copy, state)

        quota["tools_count"] = quota.get("tools_count", 0) + 1
        produced_slugs.append(spec["slug"])

        record = {
            "product_name": spec["product_name"],
            "slug": spec["slug"],
            "version": spec["version"],
            "price_usd": spec["price_usd"],
            "zip_file": zip_path,
            "telegram_sent": terkirim_zip,
            "status": "awaiting_verification",
            "created_at": str_wib()
        }
        packages_hist.append(record)
        simpan_json(HISTORY_FILE, {
            "produced_slugs": produced_slugs[-100:],
            "packages": packages_hist[-100:]
        })

        tambah_log(state, f"SELESAI: '{spec['product_name']}' (${spec['price_usd']}) dikirim ke Telegram untuk diverifikasi.")
    except Exception as e:
        tambah_log(state, f"Kendala produksi {FACTORY_NAME}: {e}")

    state["active_work"] = 0
    state["last_updated"] = str_wib()
    simpan_json(STATUS_FILE, state)


if __name__ == "__main__":
    main()
