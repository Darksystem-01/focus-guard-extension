#!/usr/bin/env python3
"""Check persisted ON/OFF state and content scripts across a full browser restart."""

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


ROOT = Path(__file__).resolve().parents[1]
URL = "https://jasonli0616.github.io/tabs-test/"
CHROME = os.environ.get("CHROME_BIN", "chromium")


def command(ws, method, params=None):
    ws.send(json.dumps({"id": 1, "method": method, "params": params or {}}))
    while True:
        message = json.loads(ws.recv())
        if message.get("id") == 1:
            if "error" in message:
                raise RuntimeError(message["error"])
            return message.get("result", {})


def evaluate(ws, expression):
    result = command(ws, "Runtime.evaluate", {"expression": expression, "returnByValue": True})
    if "exceptionDetails" in result:
        raise RuntimeError(result["exceptionDetails"].get("text"))
    return result["result"].get("value")


def wait_for(fn, desired, label):
    actual = None
    for _ in range(150):
        try:
            actual = fn()
        except (KeyError, StopIteration, RuntimeError):
            pass
        if actual == desired:
            return
        time.sleep(.1)
    raise RuntimeError(f"{label}: expected {desired!r}, got {actual!r}")


profile = tempfile.mkdtemp(prefix="focus-guard-restart-")
try:
    for run_number in (1, 2):
        process = subprocess.Popen([
            "xvfb-run", "-a", CHROME, "--ozone-platform=x11", "--no-first-run",
            "--no-default-browser-check", "--remote-allow-origins=*",
            "--remote-debugging-port=0", "--user-data-dir=" + profile,
            "--load-extension=" + str(ROOT), "--disable-extensions-except=" + str(ROOT), URL,
        ], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            port_file = Path(profile) / "DevToolsActivePort"
            wait_for(port_file.exists, True, "debug port")
            port = int(port_file.read_text().splitlines()[0])

            def targets():
                return json.load(urlopen(f"http://127.0.0.1:{port}/json", timeout=3))

            wait_for(lambda: any(t.get("type") == "service_worker" for t in targets()), True, "extension worker")
            found = [None]
            def find_extension():
                for target in targets():
                    if target.get("type") != "service_worker":
                        continue
                    worker = websocket.create_connection(target["webSocketDebuggerUrl"], timeout=5)
                    try:
                        if evaluate(worker, "chrome.runtime.getManifest().name") == "Tabs Test Focus Guard":
                            found[0] = target["url"].split("/")[2]
                            return True
                    except RuntimeError:
                        pass
                    finally:
                        worker.close()
                return False
            wait_for(find_extension, True, "Focus Guard worker")
            extension_id = found[0]

            browser_url = json.load(urlopen(f"http://127.0.0.1:{port}/json/version", timeout=3))["webSocketDebuggerUrl"]
            browser = websocket.create_connection(browser_url, timeout=5)
            try:
                popup_id = command(browser, "Target.createTarget", {
                    "url": f"chrome-extension://{extension_id}/popup.html"})["targetId"]
                wait_for(lambda: any(t.get("id") == popup_id for t in targets()), True, "popup target")
                popup_target = next(t for t in targets() if t.get("id") == popup_id)
                popup = websocket.create_connection(popup_target["webSocketDebuggerUrl"], timeout=5)
                try:
                    expected = "true" if run_number == 1 else "false"
                    wait_for(lambda: evaluate(popup, "document.body?.dataset.enabled"), expected, "persisted state")
                    print(f"launch {run_number}: ON={expected}", flush=True)
                    if run_number == 1:
                        evaluate(popup, "document.getElementById('power-switch').click(); true")
                        wait_for(lambda: evaluate(popup, "document.body.dataset.enabled"), "false", "OFF saved")
                    else:
                        page_target = next(t for t in targets() if t.get("type") == "page" and t.get("url") == URL)
                        page = websocket.create_connection(page_target["webSocketDebuggerUrl"], timeout=5)
                        try:
                            wait_for(lambda: evaluate(page, "typeof timesSwitched"), "number", "demo loaded")
                            other = command(browser, "Target.createTarget", {"url": "about:blank"})["targetId"]
                            command(browser, "Target.activateTarget", {"targetId": page_target["id"]})
                            time.sleep(.2)
                            command(browser, "Target.activateTarget", {"targetId": other})
                            time.sleep(.3)
                            command(browser, "Target.activateTarget", {"targetId": page_target["id"]})
                            time.sleep(.3)
                            off_count = evaluate(page, "timesSwitched")
                            if off_count != 1:
                                raise RuntimeError(f"OFF after restart failed: switch count {off_count}")
                            evaluate(popup, "document.getElementById('power-switch').click(); true")
                            wait_for(lambda: evaluate(popup, "document.body.dataset.enabled"), "true", "ON restored")
                            command(browser, "Target.activateTarget", {"targetId": other})
                            time.sleep(.3)
                            command(browser, "Target.activateTarget", {"targetId": page_target["id"]})
                            time.sleep(.3)
                            on_count = evaluate(page, "timesSwitched")
                            if on_count != off_count:
                                raise RuntimeError(f"ON after restart failed: switch count {on_count}")
                            print(f"after restart: OFF count {off_count}, ON count {on_count}", flush=True)
                        finally:
                            page.close()
                finally:
                    popup.close()
            finally:
                browser.close()
        finally:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=5)
            port_file.unlink(missing_ok=True)
            time.sleep(.3)
finally:
    shutil.rmtree(profile, ignore_errors=True)
