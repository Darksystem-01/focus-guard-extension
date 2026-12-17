#!/usr/bin/env python3
"""Exercise the extension popup and ON/OFF behavior in temporary Chromium."""

import base64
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
EXT = ROOT
URL = "https://jasonli0616.github.io/tabs-test/"
CHROME = os.environ.get("CHROME_BIN", "chromium")


def call(ws, method, params=None, request_id=1):
    ws.send(json.dumps({"id": request_id, "method": method, "params": params or {}}))
    while True:
        response = json.loads(ws.recv())
        if response.get("id") == request_id:
            if "error" in response:
                raise RuntimeError(response["error"])
            return response.get("result", {})


def evaluate(ws, expression, request_id=1):
    return call(ws, "Runtime.evaluate", {"expression": expression, "returnByValue": True}, request_id)["result"].get("value")


def until(fn, wanted, label, attempts=100):
    for _ in range(attempts):
        value = fn()
        if value == wanted:
            return
        time.sleep(.1)
    raise RuntimeError(f"{label}: expected {wanted!r}, got {value!r}")


profile = tempfile.mkdtemp(prefix="focus-guard-toggle-")
args = ["xvfb-run", "-a", CHROME, "--ozone-platform=x11", "--no-first-run",
        "--no-default-browser-check", "--remote-allow-origins=*", "--remote-debugging-port=0",
        "--user-data-dir=" + profile, "--load-extension=" + str(EXT),
        "--disable-extensions-except=" + str(EXT), URL]
process = subprocess.Popen(args, start_new_session=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    port_file = Path(profile) / "DevToolsActivePort"
    until(port_file.exists, True, "debug port")
    port = int(port_file.read_text().splitlines()[0])

    def targets():
        return json.load(urlopen(f"http://127.0.0.1:{port}/json", timeout=3))

    until(lambda: any(t["type"] == "service_worker" for t in targets()), True, "service worker")
    page_target = next(t for t in targets() if t.get("type") == "page" and t.get("url") == URL)
    page = websocket.create_connection(page_target["webSocketDebuggerUrl"], timeout=5)
    browser_url = json.load(urlopen(f"http://127.0.0.1:{port}/json/version", timeout=3))["webSocketDebuggerUrl"]
    browser = websocket.create_connection(browser_url, timeout=5)
    try:
        until(lambda: evaluate(page, "typeof timesSwitched"), "number", "demo script")

        extension_id = None
        for worker in [t for t in targets() if t["type"] == "service_worker"]:
            worker_ws = websocket.create_connection(worker["webSocketDebuggerUrl"], timeout=5)
            try:
                if evaluate(worker_ws, "chrome.runtime.getManifest().name") == "Tabs Test Focus Guard":
                    extension_id = worker["url"].split("/")[2]
                    break
            finally:
                worker_ws.close()
        if not extension_id:
            raise RuntimeError("extension worker not found")

        worker_target = next(t for t in targets() if t["type"] == "service_worker" and extension_id in t["url"])
        worker = websocket.create_connection(worker_target["webSocketDebuggerUrl"], timeout=5)
        try:
            registered = call(worker, "Runtime.evaluate", {
                "expression": "chrome.scripting.getRegisteredContentScripts().then(scripts => scripts.length)",
                "returnByValue": True,
                "awaitPromise": True,
            })["result"].get("value")
            if registered != 0:
                raise RuntimeError(f"obsolete dynamic scripts remain: {registered}")
        finally:
            worker.close()

        popup_url = f"chrome-extension://{extension_id}/popup.html"
        popup_id = call(browser, "Target.createTarget", {"url": popup_url})["targetId"]
        until(lambda: any(t.get("id") == popup_id for t in targets()), True, "popup target")
        popup_target = next(t for t in targets() if t.get("id") == popup_id)
        popup = websocket.create_connection(popup_target["webSocketDebuggerUrl"], timeout=5)
        try:
            until(lambda: evaluate(popup, "document.body?.dataset.enabled"), "true", "popup initial ON")
            until(lambda: evaluate(popup, "document.getElementById('access-card').hidden"), True, "all-site access")
            print("initial", evaluate(popup, "({state:document.body.dataset.enabled,pill:document.getElementById('state-pill').textContent})"))

            call(popup, "Emulation.setDeviceMetricsOverride", {"width": 360, "height": 600, "deviceScaleFactor": 1, "mobile": False})
            screenshot = call(popup, "Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})["data"]
            preview = ROOT / "tests/popup-preview.png"
            preview.write_bytes(base64.b64decode(screenshot))
            print("preview", preview)

            evaluate(popup, "document.getElementById('power-switch').click(); true")
            until(lambda: evaluate(popup, "document.body.dataset.enabled"), "false", "popup OFF")
            until(lambda: evaluate(page, "typeof timesSwitched === 'number' && timesSwitched === 0"), True, "page reloaded OFF")
            other = call(browser, "Target.createTarget", {"url": "about:blank"})["targetId"]
            call(browser, "Target.activateTarget", {"targetId": page_target["id"]})
            time.sleep(.2)
            call(browser, "Target.activateTarget", {"targetId": other})
            time.sleep(.4)
            call(browser, "Target.activateTarget", {"targetId": page_target["id"]})
            time.sleep(.4)
            print("OFF switch count", evaluate(page, "timesSwitched"))
            if evaluate(page, "timesSwitched") != 1:
                raise RuntimeError("OFF did not restore demo behavior")

            evaluate(popup, "document.getElementById('power-switch').click(); true")
            until(lambda: evaluate(popup, "document.body.dataset.enabled"), "true", "popup ON again")
            until(lambda: evaluate(page, "document.hasFocus()"), True, "ON state applied")
            call(browser, "Target.activateTarget", {"targetId": page_target["id"]})
            time.sleep(.2)
            call(browser, "Target.activateTarget", {"targetId": other})
            time.sleep(.4)
            call(browser, "Target.activateTarget", {"targetId": page_target["id"]})
            time.sleep(.4)
            print("ON switch count", evaluate(page, "timesSwitched"))
            if evaluate(page, "timesSwitched") != 1:
                raise RuntimeError("ON did not guard the demo")

            second_url = "https://udityaprakash.github.io/tab-switch-counter/"
            second_id = call(browser, "Target.createTarget", {"url": second_url})["targetId"]
            until(lambda: any(t.get("id") == second_id for t in targets()), True, "second tab")
            second_target = next(t for t in targets() if t.get("id") == second_id)
            second = websocket.create_connection(second_target["webSocketDebuggerUrl"], timeout=5)
            try:
                until(lambda: evaluate(second, "typeof tabSwitchCount"), "number", "second demo")
                before = evaluate(second, "tabSwitchCount")
                call(browser, "Target.activateTarget", {"targetId": other})
                time.sleep(.4)
                call(browser, "Target.activateTarget", {"targetId": second_id})
                time.sleep(.4)
                after = evaluate(second, "tabSwitchCount")
                print("second tab ON count", before, after)
                if after != before:
                    raise RuntimeError("ON did not reach another tab")

                evaluate(popup, "document.getElementById('power-switch').click(); true")
                until(lambda: evaluate(popup, "document.body.dataset.enabled"), "false", "second tab OFF")
                call(browser, "Target.activateTarget", {"targetId": second_id})
                time.sleep(.2)
                call(browser, "Target.activateTarget", {"targetId": other})
                time.sleep(.4)
                call(browser, "Target.activateTarget", {"targetId": second_id})
                time.sleep(.4)
                off_count = evaluate(second, "tabSwitchCount")
                print("second tab OFF count", off_count)
                if off_count <= after:
                    raise RuntimeError("OFF did not reach another tab")

                third_id = call(browser, "Target.createTarget", {"url": URL})["targetId"]
                until(lambda: any(t.get("id") == third_id for t in targets()), True, "tab opened while OFF")
                third_target = next(t for t in targets() if t.get("id") == third_id)
                third = websocket.create_connection(third_target["webSocketDebuggerUrl"], timeout=5)
                try:
                    until(lambda: evaluate(third, "typeof timesSwitched"), "number", "third demo")
                    call(browser, "Target.activateTarget", {"targetId": other})
                    time.sleep(.4)
                    call(browser, "Target.activateTarget", {"targetId": third_id})
                    time.sleep(.4)
                    print("new tab while OFF count", evaluate(third, "timesSwitched"))
                    if evaluate(third, "timesSwitched") != 1:
                        raise RuntimeError("new tab did not inherit OFF")

                    evaluate(popup, "document.getElementById('power-switch').click(); true")
                    until(lambda: evaluate(popup, "document.body.dataset.enabled"), "true", "third tab ON")
                    call(browser, "Target.activateTarget", {"targetId": third_id})
                    time.sleep(.2)
                    call(browser, "Target.activateTarget", {"targetId": other})
                    time.sleep(.4)
                    call(browser, "Target.activateTarget", {"targetId": third_id})
                    time.sleep(.4)
                    print("new tab after ON count", evaluate(third, "timesSwitched"))
                    if evaluate(third, "timesSwitched") != 1:
                        raise RuntimeError("new tab did not receive ON")
                finally:
                    third.close()
            finally:
                second.close()
        finally:
            popup.close()
    finally:
        browser.close()
        page.close()
finally:
    os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
    time.sleep(.3)
    shutil.rmtree(profile, ignore_errors=True)
