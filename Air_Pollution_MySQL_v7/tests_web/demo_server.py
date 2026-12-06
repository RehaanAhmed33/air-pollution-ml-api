"""TEST ONLY: runs the site against fake, deterministic data. Never use for real results."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn
import web_server
from fakes import FakeProviders, fake_stations

if __name__ == '__main__':
    code = sys.argv[2] if len(sys.argv) > 2 else ''
    app = web_server.create_app(providers=FakeProviders(), researcher_code=code, station_lookup=fake_stations)
    uvicorn.run(app, host='127.0.0.1', port=int(sys.argv[1]) if len(sys.argv) > 1 else 8123, log_level='warning')
