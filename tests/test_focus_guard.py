#!/usr/bin/env python3
"""Compare the demo's blur counter in a temporary Chrome profile."""

import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
from urllib.request import urlopen

import websocket


URL = os.environ.get("TEST_URL", "https://jasonli0616.github.io/tabs-test/")
COUNT = ("document.getElementById('textoutput')?.textContent.trim().length || 0"
         if "daftlogic" in URL else
         "document.querySelectorAll('#rows tr:not(.empty)').length"
         if "autocue-interview-tools" in URL else
         "tabSwitchCount" if "udityaprakash" in URL else "timesSwitched")
EXTENSION = Path(__file__).resolve().parents[1]


def command(socket, method, params, request_id):
    socket.send(json.dumps({"id": request_id, "method": method, "params": params}))
    while True:
        response = json.loads(socket.recv())
        if response.get("id") == request_id:
            return response["result"]


def evaluate(socket, expression, request_id):
    result = command(socket, "Runtime.evaluate", {"expression": expression, "returnByValue": True}, request_id)
    return result["result"].get("value")


def run(use_extension):
    profile = tempfile.mkdtemp(prefix="tabs-test-chrome-")
    args = [
        "xvfb-run", "-a", os.environ.get("CHROME_BIN", "chromium"),
        "--ozone-platform=x11", "--no-first-run", "--no-default-browser-check",
        "--disable-gpu", "--remote-allow-origins=*", "--remote-debugging-port=0",
        "--user-data-dir=" + profile,
    ]
    if use_extension:
        args += [
            "--disable-extensions-except=" + str(EXTENSION),
            "--load-extension=" + str(EXTENSION),
        ]
    process = subprocess.Popen(args + [URL], start_new_session=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        port_file = Path(profile) / "DevToolsActivePort"
        for _ in range(150):
            if port_file.exists():
                break
            if process.poll() is not None:
                raise RuntimeError(f"Chrome exited with {process.returncode}")
            time.sleep(.1)
        port = int(port_file.read_text().splitlines()[0])
        for _ in range(150):
            targets = json.load(urlopen(f"http://127.0.0.1:{port}/json", timeout=2))
            pages = [t for t in targets if t.get("type") == "page" and t.get("url", "").startswith(URL)]
            if pages:
                break
            time.sleep(.1)
        socket = websocket.create_connection(pages[0]["webSocketDebuggerUrl"], timeout=5)
        try:
            for _ in range(150):
                state = evaluate(socket, f"({{ready:document.readyState,script:typeof {COUNT},app:document.getElementById('verdictWord')?.textContent}})", 1)
                app_ready = ("autocue-interview-tools" not in URL or state.get("app") not in (None, "Checking…"))
                if state and state["ready"] == "complete" and state["script"] == "number" and app_ready:
                    break
                time.sleep(.1)
            browser_ws = json.load(urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2))["webSocketDebuggerUrl"]
            browser = websocket.create_connection(browser_ws, timeout=5)
            try:
                other = command(browser, "Target.createTarget", {"url": "about:blank"}, 10)["targetId"]
                command(browser, "Target.activateTarget", {"targetId": other}, 11)
                time.sleep(.4)
                command(browser, "Target.activateTarget", {"targetId": pages[0]["id"]}, 12)
                time.sleep(.4)
                return evaluate(socket, f"({{count:{COUNT},events:document.getElementById('rows')?.innerText?.slice(0,300)}})", 2)
            finally:
                browser.close()
        finally:
            socket.close()
    finally:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        time.sleep(.3)
        shutil.rmtree(profile, ignore_errors=True)


for label, enabled in [("baseline", False), ("extension", True)]:
    print(label, run(enabled), flush=True)
