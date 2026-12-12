import os
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

HTML_URI = Path("/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/generated_jobs_fb/stage_fb_20261212_135755.html").as_uri()
AUDIO_PATH = "/home/runner/work/zona-nganggur/zona-nganggur/temp_fb_audio_20261212_135755.mp3"
OUTPUT_MP4 = "/home/runner/work/zona-nganggur/zona-nganggur/studio_3d/output_fb/motion_pulse_reel_20261212_135755.mp4"
FFMPEG_BIN = "/usr/bin/ffmpeg"
FPS = 30
TOTAL_DUR = 49.176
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
        "-i", f"aevalsrc=0.015*sin(2*PI*110*t)+0.010*sin(2*PI*165*t)+0.008*sin(2*PI*220*t):s=44100:d={TOTAL_DUR + 1.0:.2f}",
        "-filter_complex", "[2:a]lowpass=f=320,volume=0.35[pad];[1:a][pad]amix=inputs=2:duration=first:dropout_transition=2[aout]",
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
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

            # Uji render awal & tengah sebelum memulai loop penuh
            for test_t in (0.5, TOTAL_DUR * 0.5):
                page.evaluate("window.renderAtTime", test_t)
                if page_errors:
                    raise RuntimeError(f"JS Runtime Error: {page_errors[0]}")
                sample = canvas.screenshot(type="jpeg", quality=85, animations="disabled")
                assert len(sample) > 15000, "Canvas render kosong!"

            for idx in range(TOTAL_FRAMES):
                t = idx / FPS
                page.evaluate("window.renderAtTime", t)
                frame_bytes = canvas.screenshot(type="jpeg", quality=92, animations="disabled")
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
