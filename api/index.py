import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("BB_DB", "/tmp/bloodbridge.db")
os.environ.setdefault("BB_SECRET", secrets.token_urlsafe(48))

from app import create_app

app = create_app()
