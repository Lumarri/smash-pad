from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from aiohttp import web
from app import create_app
from test_backend import FakeSink

web.run_app(create_app(FakeSink(), "browser-test-key", port=8766, addresses=["127.0.0.1"]),
            host="127.0.0.1", port=8766, access_log=None, print=None)
