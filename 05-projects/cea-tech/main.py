#!/usr/bin/env python3
"""AgriTwin East Africa: crop yields, climate and water for six crops, from data to models to a season twin.

    python main.py            start the dashboard at http://127.0.0.1:8090
    python main.py --port N   on another port
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#1f5f3f"/>'
           '<path d="M16 25c0-7 2-11 8-14-6 0-10 3-8 9-2-5-5-7-9-7 4 3 7 6 9 12z" fill="#cfe8d6"/></svg>')


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--host", default=os.environ.get("AGRITWIN_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("AGRITWIN_PORT", "8090")))
    a = ap.parse_args(argv)
    os.environ.setdefault("NICEGUI_STORAGE_PATH", str(ROOT / ".nicegui"))
    from nicegui import ui

    from agritwin.ui import layout, pages
    pages.register()
    ui.add_css(layout.CSS, shared=True)
    ui.run(host=a.host, port=a.port, title=layout.APP_NAME, favicon=FAVICON, reload=False, show=False)


if __name__ in {"__main__", "__mp_main__"}:
    main()
