import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

HTML_URI = Path("/home/runner/work/zona-nganggur/zona-nganggur/studio_mathtrick/generated_jobs/stage_mt_ep10_20261214_080001.html").as_uri()
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_mt_ep10_20261214_080001/narasi_full.wav"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_mathtrick/output/math_trick_ep10_20261214_080001.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
FPS = 30
TOTAL_DUR = 77.982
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
        "-i", f"anoisesrc=color=pink:amplitude=0.008:d={TOTAL_DUR + 1.0:.2f}",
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
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.goto(HTML_URI, wait_until="load")
            canvas = page.locator("#stage")

            page.evaluate("window.renderAtTime", 1.0)
            if page_errors:
                raise RuntimeError(f"JS Runtime Error: {page_errors[0]}")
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
            raise RuntimeError(f"FFmpeg keluar dengan kode {ret}")

if __name__ == "__main__":
    main()
