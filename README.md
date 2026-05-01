# Carousel Screenshot Tool

A Python CLI tool that automatically extracts and screenshots individual carousel slides from a single HTML file containing multiple React-rendered posters.

## Problem Statement

When generating social media carousels (like Instagram posts), you often have a single HTML file with multiple slides rendered via React. Manually screenshotting each slide is tedious and time-consuming. This tool automates that process.

## What It Does

- Takes a single HTML file as input (containing multiple 1080x1080px carousel slides)
- Automatically detects all individual slide elements
- Screenshots each slide separately in high quality
- Saves them as PNG and/or JPG files with sequential naming
- Works seamlessly on macOS (and other platforms)

---

## Project Setup

### Prerequisites

- Python 3.8 or higher
- pip (Python package manager)

### Step 1: Create Project Structure

```bash
mkdir carousel-screenshot-tool
cd carousel-screenshot-tool

# Create necessary files
touch carousel_tool.py
touch requirements.txt
touch README.md
```

Your project structure should look like:
```
carousel-screenshot-tool/
├── carousel_tool.py       # Main CLI script
├── requirements.txt       # Python dependencies
└── README.md             # This file
```

### Step 2: Install Dependencies

Create `requirements.txt` with:
```
playwright==1.40.0
```

Then install:
```bash
pip install -r requirements.txt

# Install Playwright browsers (required for headless browser)
playwright install chromium
```

---

## Implementation Guide

### Main Script: `carousel_tool.py`

This is your CLI tool. Here's the complete implementation:

```python
#!/usr/bin/env python3
"""
Carousel Screenshot Tool
Automatically screenshots individual slides from HTML carousel files
"""

import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright


def get_file_path():
    """Prompt user for HTML file location"""
    while True:
        file_path = input("\nEnter the path to your HTML file: ").strip()
        
        # Remove quotes if user copied path with quotes
        file_path = file_path.strip('"').strip("'")
        
        # Expand ~ to home directory
        file_path = os.path.expanduser(file_path)
        
        if os.path.isfile(file_path):
            if file_path.lower().endswith('.html'):
                return file_path
            else:
                print("❌ Error: File must be an HTML file (.html)")
        else:
            print(f"❌ Error: File not found: {file_path}")


def get_output_folder():
    """Prompt user for output folder location"""
    default_folder = os.path.join(os.getcwd(), "screenshots")
    
    folder_path = input(f"\nEnter output folder path (press Enter for '{default_folder}'): ").strip()
    
    if not folder_path:
        folder_path = default_folder
    else:
        # Remove quotes if present
        folder_path = folder_path.strip('"').strip("'")
        folder_path = os.path.expanduser(folder_path)
    
    # Create folder if it doesn't exist
    Path(folder_path).mkdir(parents=True, exist_ok=True)
    
    return folder_path


def get_output_format():
    """Prompt user for output format"""
    print("\nSelect output format:")
    print("1. PNG only (lossless, larger files)")
    print("2. JPG only (compressed, smaller files)")
    print("3. Both PNG and JPG")
    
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


def screenshot_carousel_slides(html_file, output_folder, formats):
    """
    Main function to screenshot all carousel slides
    
    Args:
        html_file: Path to the HTML file
        output_folder: Folder to save screenshots
        formats: List of formats ['png'] or ['jpg'] or ['png', 'jpg']
    """
    print("\n🚀 Starting screenshot process...")
    print(f"📄 HTML file: {html_file}")
    print(f"📁 Output folder: {output_folder}")
    print(f"🎨 Formats: {', '.join(formats).upper()}")
    
    with sync_playwright() as p:
        # Launch browser in headless mode
        print("\n🌐 Launching browser...")
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1080, 'height': 1080})
        
        # Load the HTML file
        print(f"📖 Loading HTML file...")
        file_url = f"file://{os.path.abspath(html_file)}"
        page.goto(file_url)
        
        # Wait for React to render (wait for slide elements)
        print("⏳ Waiting for slides to render...")
        page.wait_for_selector('.slide', timeout=10000)
        
        # Additional wait to ensure all assets load
        page.wait_for_timeout(2000)
        
        # Find all slide elements
        slides = page.query_selector_all('.slide')
        total_slides = len(slides)
        
        print(f"✅ Found {total_slides} slides")
        
        if total_slides == 0:
            print("❌ No slides found in the HTML file!")
            browser.close()
            return
        
        # Screenshot each slide
        print("\n📸 Taking screenshots...")
        for idx, slide in enumerate(slides, start=1):
            slide_name = f"slide_{str(idx).zfill(2)}"
            
            # Screenshot in requested formats
            for fmt in formats:
                output_path = os.path.join(output_folder, f"{slide_name}.{fmt}")
                
                if fmt == "png":
                    slide.screenshot(path=output_path, type="png")
                else:  # jpg
                    slide.screenshot(path=output_path, type="jpeg", quality=95)
                
                print(f"  ✓ Saved: {slide_name}.{fmt}")
        
        browser.close()
        
        print(f"\n✨ Success! {total_slides} slides saved to: {output_folder}")


def main():
    """Main CLI entry point"""
    print("=" * 60)
    print("🎨 Carousel Screenshot Tool")
    print("=" * 60)
    
    try:
        # Get inputs from user
        html_file = get_file_path()
        output_folder = get_output_folder()
        formats = get_output_format()
        
        # Process screenshots
        screenshot_carousel_slides(html_file, output_folder, formats)
        
        print("\n" + "=" * 60)
        print("✅ Process completed successfully!")
        print("=" * 60)
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Process cancelled by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
```

---

## How It Works

### Technical Flow

1. **User Input**: CLI prompts for:
   - HTML file location (supports drag-and-drop paths)
   - Output folder (creates if doesn't exist)
   - Image format (PNG/JPG/Both)

2. **Browser Launch**: Playwright launches Chromium in headless mode with 1080x1080 viewport

3. **Page Load**: Opens the HTML file via `file://` protocol

4. **Wait for Render**: 
   - Waits for `.slide` elements to appear (React rendering)
   - Additional 2-second wait for assets (fonts, images)

5. **Element Detection**: Queries all `.slide` class elements

6. **Screenshot Loop**:
   - For each slide element:
     - Takes high-quality screenshot (95 quality for JPG)
     - Saves with sequential naming (`slide_01.png`, `slide_02.png`, etc.)

7. **Cleanup**: Closes browser and reports success

### Key Technical Decisions

**Why Playwright?**
- Modern, fast, and maintained by Microsoft
- Excellent screenshot capabilities with element-level precision
- Works perfectly on macOS
- Handles React/dynamic content well
- Better than Selenium for this use case

**Why Chromium?**
- Best rendering accuracy for web content
- Lightweight compared to full Chrome
- Cross-platform consistency

**Screenshot Strategy**
- Element-level screenshots (not full page) for precision
- High JPG quality (95) to maintain visual quality
- PNG for lossless when needed

---

## Usage

### Basic Usage

1. Run the tool:
```bash
python carousel_tool.py
```

2. Follow the interactive prompts:
```
🎨 Carousel Screenshot Tool
============================================================

Enter the path to your HTML file: /path/to/carousel.html

Enter output folder path (press Enter for './screenshots'): 

Select output format:
1. PNG only (lossless, larger files)
2. JPG only (compressed, smaller files)
3. Both PNG and JPG
Enter choice (1-3, press Enter for PNG only): 3

🚀 Starting screenshot process...
📄 HTML file: /path/to/carousel.html
📁 Output folder: ./screenshots
🎨 Formats: PNG, JPG

🌐 Launching browser...
📖 Loading HTML file...
⏳ Waiting for slides to render...
✅ Found 5 slides

📸 Taking screenshots...
  ✓ Saved: slide_01.png
  ✓ Saved: slide_01.jpg
  ✓ Saved: slide_02.png
  ✓ Saved: slide_02.jpg
  ...

✨ Success! 5 slides saved to: ./screenshots

============================================================
✅ Process completed successfully!
============================================================
```

### Advanced: Command-Line Arguments (Optional Enhancement)

You can extend the tool to accept command-line arguments for automation:

```bash
python carousel_tool.py --file carousel.html --output ./images --format png
```

To implement this, add `argparse` at the top of your script.

---

## Output

### File Naming Convention

Screenshots are saved with zero-padded sequential numbering:
```
screenshots/
├── slide_01.png
├── slide_02.png
├── slide_03.png
├── slide_04.png
└── slide_05.png
```

If both formats selected:
```
screenshots/
├── slide_01.png
├── slide_01.jpg
├── slide_02.png
├── slide_02.jpg
└── ...
```

### Quality Specifications

- **PNG**: Lossless compression, larger file size (~500KB-2MB per slide)
- **JPG**: 95% quality, smaller file size (~200KB-500KB per slide)
- **Resolution**: Exactly 1080x1080px (matches original slide dimensions)

---

## Troubleshooting

### Common Issues

#### 1. "playwright not found"
```bash
# Reinstall Playwright and browsers
pip install playwright
playwright install chromium
```

#### 2. "No slides found"
- Verify your HTML file contains elements with class `slide`
- Check browser console by running in non-headless mode (change `headless=False` temporarily)

#### 3. "Screenshots are blank/incomplete"
- Increase wait time in the script:
  ```python
  page.wait_for_timeout(5000)  # Wait 5 seconds instead of 2
  ```

#### 4. Permission denied on macOS
```bash
chmod +x carousel_tool.py
```

#### 5. Path with spaces
- Wrap path in quotes: `"/Users/name/my folder/carousel.html"`

---

## Customization

### Change Screenshot Quality

For JPG quality (default is 95):
```python
slide.screenshot(path=output_path, type="jpeg", quality=90)  # Lower quality
```

### Change Wait Time

If slides take longer to load:
```python
page.wait_for_timeout(5000)  # 5 seconds
```

### Custom Naming Pattern

Modify the naming in the loop:
```python
slide_name = f"carousel_{idx}"  # Results in: carousel_1.png
slide_name = f"poster_{str(idx).zfill(3)}"  # Results in: poster_001.png
```

### Full Page Screenshot

To capture entire page instead of individual slides:
```python
page.screenshot(path=output_path, full_page=True)
```

---

## Making It Executable (Optional)

### macOS/Linux

1. Add shebang to top of file (already included):
```python
#!/usr/bin/env python3
```

2. Make executable:
```bash
chmod +x carousel_tool.py
```

3. Run directly:
```bash
./carousel_tool.py
```

### Create Alias

Add to `~/.zshrc` or `~/.bashrc`:
```bash
alias carousel="python3 /full/path/to/carousel_tool.py"
```

Then use anywhere:
```bash
carousel
```

---

## Future Enhancements

Potential features to add:

- [ ] Progress bar for large carousel sets
- [ ] Parallel screenshot processing (faster)
- [ ] PDF export option (all slides in one PDF)
- [ ] Custom CSS selector support (not just `.slide`)
- [ ] Batch processing (multiple HTML files)
- [ ] Web UI version
- [ ] Docker container for portability
- [ ] Configuration file support (YAML/JSON)

---

## System Requirements

- **Python**: 3.8+
- **OS**: macOS, Linux, Windows
- **RAM**: Minimum 512MB (Chromium browser)
- **Disk**: ~200MB (Playwright + Chromium)

---

## License

MIT License - feel free to modify and distribute.

---

## Contributing

Found a bug or want to add a feature? Contributions are welcome!

1. Fork the repository
2. Create your feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

---

## Support

For issues or questions:
- Check the Troubleshooting section above
- Review Playwright documentation: https://playwright.dev/python/
- Open an issue in the repository

---

## Acknowledgments

- Built with [Playwright](https://playwright.dev/) - Microsoft's browser automation library
- Inspired by the need to automate social media content creation workflows

---

**Version**: 1.0.0  
**Last Updated**: 2026-05-01
