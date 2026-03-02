"""
verify_annotations.py
---------------------
Reads a CSV of text annotations with time windows, extracts frames from a video
using FFmpeg, runs OCR on those frames, and compares results to expected text.

Usage:
    python verify_annotations.py --video myvideo.mp4 --csv annotations.csv

Requirements:
    pip install pytesseract pillow rapidfuzz
    (FFmpeg and Tesseract must be installed on your system)
"""

import argparse
import csv
import os
import shutil
import subprocess
import tempfile

from PIL import Image, ImageOps
import pytesseract
from rapidfuzz import fuzz


# ─── helpers ────────────────────────────────────────────────────────────────

def extract_frames(video_path, start_time, end_time, output_folder, fps=2):
    """
    Use FFmpeg to extract frames between start_time and end_time at `fps` frames/sec.
    Frames are saved as PNG files inside output_folder.
    """
    # -ss  seek to start, -to  stop at end, -vf fps=N  sample rate
    cmd = [
        "ffmpeg",
        "-loglevel", "error",       # suppress noisy output
        "-ss", start_time,          # seek to start time
        "-to", end_time,            # stop at end time
        "-i", video_path,           # input video
        "-vf", f"fps={fps}",        # sample at N frames per second
        os.path.join(output_folder, "frame_%04d.png")
    ]
    subprocess.run(cmd, check=True)


def ocr_frames(folder):
    """
    Run OCR on every image in folder.
    Converts each image to grayscale first, then reads text with pytesseract.
    Returns a single aggregated string of all detected text.
    """
    all_text_parts = []

    image_files = sorted(
        f for f in os.listdir(folder) if f.lower().endswith(".png")
    )

    for filename in image_files:
        image_path = os.path.join(folder, filename)

        # Open image and convert to grayscale (helps OCR accuracy)
        image = Image.open(image_path)
        gray_image = ImageOps.grayscale(image)

        # Extract text from the grayscale image
        text = pytesseract.image_to_string(gray_image)
        cleaned = text.strip()

        if cleaned:
            all_text_parts.append(cleaned)

    # Join all detected text pieces into one string
    aggregated = " ".join(all_text_parts)
    return aggregated


def compare_text(expected, detected, threshold=85):
    """
    Compare expected vs detected text using RapidFuzz partial ratio.
    Returns (score, is_mismatch).
    """
    # partial_ratio handles cases where expected text is a substring of a longer OCR result
    score = fuzz.partial_ratio(expected.lower(), detected.lower())
    is_mismatch = score < threshold
    return score, is_mismatch


def print_result(expected, detected, score, is_mismatch, start, end):
    """Print a clean, readable result block for one annotation."""
    print("─" * 50)
    print(f"  Time window : {start} → {end}")
    print(f"  Expected    : {expected}")
    print(f"  Detected    : {detected if detected else '(nothing detected)'}")
    print(f"  Score       : {score:.1f} / 100")
    if is_mismatch:
        print(f"  ⚠  MISMATCH  (score below threshold)")
    else:
        print(f"  ✓  OK")


# ─── main ───────────────────────────────────────────────────────────────────

def main(video_path, csv_path, fps=2, threshold=85):
    # Make sure the video file exists
    if not os.path.isfile(video_path):
        print(f"ERROR: video file not found: {video_path}")
        return
    if not os.path.isfile(csv_path):
        print(f"ERROR: CSV file not found: {csv_path}")
        return

    # Read all annotation rows from the CSV
    annotations = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            annotations.append({
                "text":  row["Text"].strip(),
                "start": row["StartTime"].strip(),
                "end":   row["EndTime"].strip(),
            })

    print(f"\nLoaded {len(annotations)} annotation(s) from '{csv_path}'")
    print(f"Video : {video_path}\n")

    mismatch_count = 0

    for ann in annotations:
        expected = ann["text"]
        start    = ann["start"]
        end      = ann["end"]

        # Create a temporary folder for this annotation's frames
        tmp_dir = tempfile.mkdtemp(prefix="ocr_frames_")

        try:
            # Step 1: Extract frames from the video for this time window
            extract_frames(video_path, start, end, tmp_dir, fps=fps)

            # Step 2: Run OCR on the extracted frames
            detected = ocr_frames(tmp_dir)

            # Step 3: Compare expected vs detected
            score, is_mismatch = compare_text(expected, detected, threshold)

            if is_mismatch:
                mismatch_count += 1

            # Step 4: Print results
            print_result(expected, detected, score, is_mismatch, start, end)

        except subprocess.CalledProcessError as e:
            print(f"  ERROR running FFmpeg for '{expected}' ({start}→{end}): {e}")

        finally:
            # Clean up temporary frames
            shutil.rmtree(tmp_dir, ignore_errors=True)

    # Summary
    print("\n" + "═" * 50)
    total = len(annotations)
    passed = total - mismatch_count
    print(f"Results: {passed}/{total} passed  |  {mismatch_count} mismatch(es)")
    print("═" * 50 + "\n")


# ─── entry point ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Verify on-screen text annotations in a video using OCR."
    )
    parser.add_argument("--video", required=True, help="Path to the video file")
    parser.add_argument("--csv",   required=True, help="Path to the annotations CSV")
    parser.add_argument("--fps",   type=int, default=2,  help="Frames per second to sample (default: 2)")
    parser.add_argument("--threshold", type=int, default=85, help="Fuzzy match threshold 0-100 (default: 85)")

    args = parser.parse_args()
    main(args.video, args.csv, fps=args.fps, threshold=args.threshold)
