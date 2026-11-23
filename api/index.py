"""Vercel Serverless Function entry point for HealthyAssistant."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import Handler


class handler(Handler):
    pass
