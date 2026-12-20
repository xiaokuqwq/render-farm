#!/usr/bin/env python3
"""Capture a half-open range of global frames and encode a silent MP4."""

import argparse
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter


def capture_frames(args, html, frames_dir):
    from playwright.sync_api import sync_playwright

    count = args.end_frame - args.start_frame
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport={"width": args.width, "height": args.height},
                device_scale_factor=1,
            )
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(html.as_uri() + "?render=1", wait_until="load")
            page.evaluate("() => document.fonts.ready.then(() => undefined)")
            if errors:
                raise RuntimeError(f"Page error on load: {errors[0]}")
            page.wait_for_function("() => typeof window.__seek === 'function'")

            for done, i in enumerate(range(args.start_frame, args.end_frame), start=1):
                page.evaluate("t => window.__seek(t)", i / args.fps)
                page.screenshot(path=frames_dir / f"frame-{i:06d}.jpg", type="jpeg", quality=95)
                if errors:
                    raise RuntimeError(f"Page error at frame {i}: {errors[0]}")
                if done == 1 or done % args.fps == 0 or done == count:
                    print(f"Captured {done}/{count} frames (global frame {i})", flush=True)
        finally:
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-frame", required=True, type=int, help="First frame (inclusive)")
    parser.add_argument("--end-frame", required=True, type=int, help="End frame (exclusive)")
    parser.add_argument("--fps", required=True, type=int)
    parser.add_argument("--width", required=True, type=int)
    parser.add_argument("--height", required=True, type=int)
    parser.add_argument("--html", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    if not 0 <= args.start_frame < args.end_frame:
        parser.error("Require 0 <= --start-frame < --end-frame")
    if args.fps < 1:
        parser.error("--fps must be a positive integer")
    if any(size < 2 or size % 2 for size in (args.width, args.height)):
        parser.error("--width and --height must be positive even integers for yuv420p")
    html = args.html.resolve()
    if not html.is_file():
        parser.error(f"HTML file does not exist: {html}")
    out = args.out.resolve()
    if out.suffix.lower() != ".mp4":
        parser.error("--out must have an .mp4 extension")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        parser.error("ffmpeg was not found on PATH")
    out.parent.mkdir(parents=True, exist_ok=True)

    started = perf_counter()
    fps = str(args.fps)
    count = str(args.end_frame - args.start_frame)
    print(f"Rendering frames [{args.start_frame}, {args.end_frame}) at {fps} fps", flush=True)
    with TemporaryDirectory(prefix="render-frames-") as temp_dir:
        frames_dir = Path(temp_dir)
        capture_frames(args, html, frames_dir)
        print(f"Encoding {count} frames after {perf_counter() - started:.1f}s of capture", flush=True)
        subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "warning", "-nostdin", "-y",
             "-framerate", fps, "-start_number", str(args.start_frame),
             "-i", str(frames_dir / "frame-%06d.jpg"), "-frames:v", count,
             "-an", "-vf", "scale=in_range=full:out_range=tv,format=yuv420p",
             "-c:v", "libx264", "-crf", "18", "-preset", "medium",
             "-pix_fmt", "yuv420p", "-color_range", "tv",
             "-video_track_timescale", fps, "-movie_timescale", fps,
             "-movflags", "+faststart", str(out)],
            check=True,
        )
    print(f"Wrote {out} in {perf_counter() - started:.1f}s", flush=True)


if __name__ == "__main__":
    main()
