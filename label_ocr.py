"""Extract one label column from a local photo. Review text before submitting /label."""
import argparse,subprocess
from pathlib import Path
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image',type=Path)
    args=parser.parse_args()
    result=subprocess.run(['tesseract',str(args.image.resolve()),'stdout','--psm','6'],capture_output=True,text=True,check=True,timeout=45)
    print(result.stdout)
