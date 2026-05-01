#!/usr/bin/env python3
"""
Carousel Screenshot Tool
Automatically screenshots individual slides from HTML carousel files.

Usage:
    Interactive mode:   python carousel_tool.py
    CLI mode:           python carousel_tool.py --file carousel.html --output ./images --format png
"""

import argparse
import io
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

# Ensure UTF-8 output on Windows (cp1252 can't render emojis)
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")


# ──────────────────────────────────────────────
# File browser helpers (tkinter)
# ──────────────────────────────────────────────

def _open_file_dialog() -> str | None:
    """Open a native OS file picker for HTML files. Returns path or None."""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()          # Hide the main tkinter window
        root.attributes("-topmost", True)  # Bring dialog to front

        file_path = filedialog.askopenfilename(
            title="Select HTML Carousel File",
            filetypes=[
                ("HTML files", "*.html *.htm"),
                ("All files", "*.*"),
            ],
        )
        root.destroy()
        return file_path if file_path else None
    except Exception:
        return None


def _open_folder_dialog() -> str | None:
    """Open a native OS folder picker. Returns path or None."""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)

        folder_path = filedialog.askdirectory(
            title="Select Output Folder for Screenshots",
        )
        root.destroy()
        return folder_path if folder_path else None
    except Exception:
        return None


# ──────────────────────────────────────────────
# User-input helpers (interactive mode)
# ──────────────────────────────────────────────

def get_file_path() -> str:
    """Prompt user for HTML file — opens file browser first, falls back to text input."""
    # Try GUI file picker first
    print("\n📂 Opening file browser...")
    picked = _open_file_dialog()
    if picked and os.path.isfile(picked):
        print(f"   Selected: {picked}")
        return picked

    # Fallback to text input
    print("   (No file selected — enter path manually)")
    while True:
        file_path = input("\nEnter the path to your HTML file: ").strip()

        # Remove quotes if user copied path with quotes
        file_path = file_path.strip('"').strip("'")

        # Expand ~ to home directory
        file_path = os.path.expanduser(file_path)

        if os.path.isfile(file_path):
            if file_path.lower().endswith(".html") or file_path.lower().endswith(".htm"):
                return file_path
            else:
                print("❌ Error: File must be an HTML file (.html or .htm)")
        else:
            print(f"❌ Error: File not found: {file_path}")


def get_output_folder() -> str:
    """Prompt user for output folder — opens folder browser first, falls back to text input."""
    default_folder = os.path.join(os.getcwd(), "screenshots")

    # Try GUI folder picker first
    print("\n📂 Opening folder browser...")
    picked = _open_folder_dialog()
    if picked:
        Path(picked).mkdir(parents=True, exist_ok=True)
        print(f"   Selected: {picked}")
        return picked

    # Fallback to text input
    print(f"   (No folder selected — press Enter for '{default_folder}')")
    folder_path = input("\nEnter output folder path: ").strip()

    if not folder_path:
        folder_path = default_folder
    else:
        folder_path = folder_path.strip('"').strip("'")
        folder_path = os.path.expanduser(folder_path)

    # Create folder if it doesn't exist
    Path(folder_path).mkdir(parents=True, exist_ok=True)

    return folder_path


def get_output_format() -> list[str]:
    """Prompt user for output format."""
    print("\nSelect output format:")
    print("  1. PNG only  (lossless, larger files)")
    print("  2. JPG only  (compressed, smaller files)")
    print("  3. Both PNG and JPG")

    while True:
        choice = input("Enter choice (1-3, press Enter for PNG only): ").strip()

        if not choice or choice == "1":
            return ["png"]
        elif choice == "2":
            return ["jpg"]
        elif choice == "3":
            return ["png", "jpg"]
        else:
            print("❌ Invalid choice. Please enter 1, 2, or 3.")


# ──────────────────────────────────────────────
# Core screenshot logic
# ──────────────────────────────────────────────

# Common selectors to try when auto-detecting slides
_AUTO_SELECTORS = [
    ".dc-card",
    ".slide",
    ".poster",
    ".card",
    ".carousel-slide",
    ".carousel-item",
    ".page",
]


def _auto_detect_slides(page, user_selector: str) -> list:
    """
    Scan the entire DOM to find ALL poster-sized elements (≈1080×1080).

    Strategy:
      1. Try the user-supplied selector.
      2. Try common carousel selectors.
      3. Scan every element for 1080×1080 bounding boxes.
      4. Return whichever method found the most slides.
    """
    best_slides = []
    best_source = ""

    # --- Strategy 1: user-supplied selector ---
    user_slides = page.query_selector_all(user_selector)
    if len(user_slides) > len(best_slides):
        best_slides = user_slides
        best_source = f"selector '{user_selector}'"

    # --- Strategy 2: common selectors ---
    for sel in _AUTO_SELECTORS:
        if sel == user_selector:
            continue
        try:
            found = page.query_selector_all(sel)
            if len(found) > len(best_slides):
                best_slides = found
                best_source = f"selector '{sel}'"
        except Exception:
            pass

    # --- Strategy 3: full DOM scan for 1080×1080 elements ---
    # Uses JavaScript to find ALL elements whose rendered size is ~1080×1080
    js_handles = page.evaluate_handle("""() => {
        const TOLERANCE = 20;  // allow ±20px from 1080
        const TARGET = 1080;
        const results = [];
        const all = document.querySelectorAll('*');
        for (const el of all) {
            const rect = el.getBoundingClientRect();
            if (Math.abs(rect.width - TARGET) <= TOLERANCE &&
                Math.abs(rect.height - TARGET) <= TOLERANCE) {
                // Skip if a child of an already-found element (avoid parent+child dupes)
                let dominated = false;
                for (const prev of results) {
                    if (prev.contains(el) || el.contains(prev)) {
                        // Keep the inner (child) element for tighter screenshots
                        if (prev.contains(el)) { dominated = false; }
                        else { dominated = true; }
                    }
                }
                if (!dominated) results.push(el);
            }
        }
        // Deduplicate: if parent and child both match, keep child only
        const filtered = results.filter(el => {
            return !results.some(other => other !== el && other.contains(el));
        });
        return filtered;
    }""")

    scan_count = js_handles.evaluate("a => a.length")
    if scan_count > len(best_slides):
        # Convert JS array handles to Playwright element handles
        scan_slides = []
        for i in range(scan_count):
            handle = js_handles.evaluate_handle(f"a => a[{i}]")
            scan_slides.append(handle.as_element())
        best_slides = scan_slides
        best_source = f"DOM scan ({scan_count} elements ≈1080×1080)"

    return best_slides, best_source


def screenshot_carousel_slides(
    html_file: str,
    output_folder: str,
    formats: list[str],
    selector: str = ".slide",
    wait_time: int = 2000,
    jpg_quality: int = 95,
) -> None:
    """
    Screenshot all carousel slides found in *html_file*.

    Uses smart auto-detection: tries the given CSS selector, common carousel
    selectors, and a full DOM scan for 1080×1080 elements — picks whichever
    finds the most slides so nothing is missed.

    Args:
        html_file:     Path to the HTML file containing carousel slides.
        output_folder: Folder to save the screenshot images.
        formats:       List of output formats, e.g. ['png'], ['jpg'], or ['png', 'jpg'].
        selector:      CSS selector used to locate slide elements (default: '.slide').
        wait_time:     Extra milliseconds to wait after the selector is found (default: 2000).
        jpg_quality:   JPEG compression quality 0-100 (default: 95).
    """
    print("\n🚀 Starting screenshot process...")
    print(f"   📄 HTML file:     {html_file}")
    print(f"   📁 Output folder: {output_folder}")
    print(f"   🎨 Format(s):     {', '.join(f.upper() for f in formats)}")
    print(f"   🔍 Selector:      {selector}")

    with sync_playwright() as p:
        # Launch browser in headless mode
        print("\n🌐 Launching headless Chromium...")
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})

        # Build the file URL — handle Windows paths correctly
        abs_path = os.path.abspath(html_file)
        file_url = Path(abs_path).as_uri()  # Produces proper file:///C:/... on Windows

        print("📖 Loading HTML file...")
        page.goto(file_url)

        # Wait for React/dynamic content to render
        print("⏳ Waiting for content to render...")
        try:
            # Try user selector first; if it fails, wait for body as fallback
            page.wait_for_selector(selector, timeout=10000)
        except Exception:
            print(f"   ⚠️  '{selector}' not found, scanning full page...")
            page.wait_for_timeout(3000)

        # Additional wait for fonts, images, and other assets
        page.wait_for_timeout(wait_time)

        # Auto-detect all slides across the entire DOM
        print("🔎 Scanning entire page for slides...")
        slides, source = _auto_detect_slides(page, selector)
        total_slides = len(slides)

        if total_slides == 0:
            print("❌ No slides found! Try opening the HTML in a browser to check the structure.")
            browser.close()
            return

        print(f"✅ Found {total_slides} slide{'s' if total_slides != 1 else ''} via {source}\n")

        # Screenshot each slide
        print("📸 Taking screenshots...")
        saved_count = 0
        pad_width = max(2, len(str(total_slides)))  # At least 2-digit zero padding

        for idx, slide in enumerate(slides, start=1):
            slide_name = f"slide_{str(idx).zfill(pad_width)}"
            progress = f"[{idx}/{total_slides}]"

            for fmt in formats:
                output_path = os.path.join(output_folder, f"{slide_name}.{fmt}")

                if fmt == "png":
                    slide.screenshot(path=output_path, type="png")
                else:  # jpg
                    slide.screenshot(path=output_path, type="jpeg", quality=jpg_quality)

                print(f"   ✓ {progress} Saved: {slide_name}.{fmt}")
                saved_count += 1

        browser.close()

        print(f"\n✨ Done! {saved_count} file{'s' if saved_count != 1 else ''} "
              f"({total_slides} slides) saved to: {output_folder}")


# ──────────────────────────────────────────────
# CLI argument parser
# ──────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    """Build the argparse parser for CLI mode."""
    parser = argparse.ArgumentParser(
        description="📸 Carousel Screenshot Tool — extract individual slides from HTML carousel files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python carousel_tool.py                                    # Interactive mode\n"
            "  python carousel_tool.py -f carousel.html                   # Quick run with defaults\n"
            "  python carousel_tool.py -f carousel.html -o ./out -F both  # PNG + JPG output\n"
            "  python carousel_tool.py -f carousel.html -s '.poster'      # Custom CSS selector\n"
        ),
    )

    parser.add_argument(
        "-f", "--file",
        help="Path to the HTML file containing carousel slides.",
    )
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="Output folder for screenshots (default: ./screenshots).",
    )
    parser.add_argument(
        "-F", "--format",
        choices=["png", "jpg", "both"],
        default=None,
        help="Output image format: png, jpg, or both (default: png).",
    )
    parser.add_argument(
        "-s", "--selector",
        default=".slide",
        help="CSS selector for slide elements (default: .slide).",
    )
    parser.add_argument(
        "-w", "--wait",
        type=int,
        default=2000,
        help="Extra wait time in ms after slides are detected (default: 2000).",
    )
    parser.add_argument(
        "-q", "--quality",
        type=int,
        default=95,
        help="JPEG quality 0-100 (default: 95).",
    )

    return parser


# ──────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────

def main() -> None:
    """Main entry point — dispatches to interactive or CLI mode."""
    parser = build_parser()
    args = parser.parse_args()

    print("=" * 60)
    print("🎨  Carousel Screenshot Tool")
    print("=" * 60)

    try:
        # ── Determine mode: CLI vs Interactive ──
        if args.file:
            # --- CLI mode ---
            html_file = os.path.expanduser(args.file.strip('"').strip("'"))
            if not os.path.isfile(html_file):
                print(f"❌ Error: File not found: {html_file}")
                sys.exit(1)

            output_folder = args.output or os.path.join(os.getcwd(), "screenshots")
            output_folder = os.path.expanduser(output_folder)
            Path(output_folder).mkdir(parents=True, exist_ok=True)

            fmt_map = {"png": ["png"], "jpg": ["jpg"], "both": ["png", "jpg"]}
            formats = fmt_map.get(args.format, ["png"])

        else:
            # --- Interactive mode ---
            html_file = get_file_path()
            output_folder = get_output_folder()
            formats = get_output_format()

        # ── Run ──
        screenshot_carousel_slides(
            html_file=html_file,
            output_folder=output_folder,
            formats=formats,
            selector=args.selector,
            wait_time=args.wait,
            jpg_quality=args.quality,
        )

        print("\n" + "=" * 60)
        print("✅ Process completed successfully!")
        print("=" * 60)

    except KeyboardInterrupt:
        print("\n\n⚠️  Process cancelled by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
