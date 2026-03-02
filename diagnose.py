"""
diagnose.py
-----------
Extracts a few frames from a video and prints exactly what OCR sees.
Run this to verify your setup is working before using the main script.

Usage:
    python diagnose.py --video myvideo.mp4 --start 00:00:02 --end 00:00:10
"""

import argparse
import os
import shutil
import subprocess
import tempfile

from PIL import Image, ImageOps
import pytesseract


def main(video_path, start, end, fps=1):
    print(f"\nExtracting frames from {start} → {end} at {fps} FPS...\n")

    # Create a visible folder so you can inspect the frames yourself
    debug_folder = "diagnose_frames"
    if os.path.exists(debug_folder):
        shutil.rmtree(debug_folder)
    os.makedirs(debug_folder)

    # Extract frames with FFmpeg
    cmd = [
        "ffmpeg",
        "-loglevel", "error",
        "-ss", start,
        "-to", end,
        "-i", video_path,
        "-vf", f"fps={fps}",
        os.path.join(debug_folder, "frame_%04d.png")
    ]
    subprocess.run(cmd, check=True)

    # List what was extracted
    frames = sorted(f for f in os.listdir(debug_folder) if f.endswith(".png"))
    print(f"Extracted {len(frames)} frame(s) → saved in '{debug_folder}/' folder\n")

    if not frames:
        print("ERROR: No frames were extracted. Check your timestamps or video path.")
        return

    # Run OCR on each frame and print what it sees
    for filename in frames:
        path = os.path.join(debug_folder, filename)
        image = Image.open(path)
        gray = ImageOps.grayscale(image)
        text = pytesseract.image_to_string(gray).strip()

        print(f"--- {filename} ---")
        if text:
            print(f"OCR detected:\n{text}")
        else:
            print("(nothing detected)")
        print()

    print(f"Open the '{debug_folder}' folder to visually inspect the frames.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Diagnose OCR on a video segment.")
    parser.add_argument("--video", required=True)
    parser.add_argument("--start", default="00:00:02")
    parser.add_argument("--end",   default="00:00:10")
    parser.add_argument("--fps",   type=int, default=1)
    args = parser.parse_args()

    main(args.video, args.start, args.end, args.fps)
