"""End to end: start the real dashboard and request every page."""

import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest
from conftest import ROOT, requires_results

PAGES = {"/": "harvest today and what is possible", "/crops": "In numbers", "/climate": "How much warmer?",
         "/models": "Short answer", "/twin": "Where the harvest went"}
DEV_TEXT = ("config/", "scripts/", ".parquet", "data/results")   # documentation belongs in the docs, not the dashboard


def _port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    port = _port()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST", "NICEGUI"))}
    env["NICEGUI_STORAGE_PATH"] = str(tmp_path_factory.mktemp("store"))
    proc = subprocess.Popen([sys.executable, str(ROOT / "main.py"), "--port", str(port)], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(120):
            if proc.poll() is not None:
                pytest.fail(proc.stdout.read() if proc.stdout else "server exited")
            try:
                urllib.request.urlopen(base + "/crops", timeout=5)
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.fail("server did not start")
        yield base
    finally:
        proc.terminate()
        proc.wait(timeout=20)


@requires_results
@pytest.mark.parametrize("path", list(PAGES))
def test_page_renders(server, path):
    with urllib.request.urlopen(server + path, timeout=60) as r:
        assert r.status == 200
        html = r.read().decode()
    assert PAGES[path] in html
    for text in DEV_TEXT:
        assert text not in html, f"{path} shows developer text {text!r}"
