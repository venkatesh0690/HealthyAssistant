"""Extract one label column from a local photo. Review text before submitting /label."""
import argparse, shutil, subprocess, sys
from pathlib import Path
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image',type=Path)
    args=parser.parse_args()
    if not args.image.is_file():
        sys.exit(f"Error: image file '{args.image}' not found.")
    tesseract_bin = shutil.which('tesseract')
    if not tesseract_bin:
        sys.exit("Error: 'tesseract' CLI not found on PATH. Install Tesseract OCR to use this tool.")
    try:
        result=subprocess.run([tesseract_bin,str(args.image.resolve()),'stdout','--psm','6'],capture_output=True,text=True,check=True,timeout=45)
        print(result.stdout)
    except subprocess.CalledProcessError as e:
        sys.exit(f"Tesseract OCR failed with code {e.returncode}: {e.stderr}")
    except subprocess.TimeoutExpired:
        sys.exit("Tesseract OCR timed out after 45 seconds.")
