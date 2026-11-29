"""Sprint 10 End-to-End Playwright Browser Verification Suite (Next.js + FastAPI)."""

import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright
import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT_DIR / "frontend"


def _is_up(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2.0) as resp:
            return resp.status < 500
    except Exception:
        return False


def _kill_proc_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if platform.system().lower().startswith("win"):
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        proc.terminate()
        proc.wait(timeout=5)


@pytest.fixture(scope="module")
def full_stack_urls():
    """Ensure FastAPI (:8000) and production Next.js (:3000) are running cleanly for Playwright E2E."""
    started = []
    try:
        if not _is_up("http://127.0.0.1:8000/api/v1/health"):
            be = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000"],
                cwd=str(ROOT_DIR),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
            )
            started.append(be)
            for _ in range(45):
                if _is_up("http://127.0.0.1:8000/api/v1/health"):
                    break
                time.sleep(1)
            else:
                raise RuntimeError("FastAPI backend did not become healthy on :8000 within 45s")

        if not _is_up("http://127.0.0.1:3000"):
            npm_bin = "npm.cmd" if platform.system().lower().startswith("win") else "npm"
            fe = subprocess.Popen(
                [npm_bin, "run", "start"],
                cwd=str(FRONTEND_DIR),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
            )
            started.append(fe)
            for _ in range(45):
                if _is_up("http://127.0.0.1:3000"):
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Next.js frontend did not become reachable on :3000 within 45s")

        yield "http://127.0.0.1:3000"
    finally:
        for p in reversed(started):
            _kill_proc_tree(p)


def test_e2e_browser_flows_and_mobile_responsiveness(full_stack_urls: str):
    console_errors = []
    page_errors = []
    server_errors = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True,
            args=[
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
            ],
        )
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on("response", lambda res: server_errors.append(f"{res.status} {res.url}") if res.status >= 500 else None)

        # 1. Campus Command Center & live backend health check
        page.goto(full_stack_urls, wait_until="domcontentloaded")
        page.get_by_text("Backend: healthy").wait_for(timeout=15000)
        page.get_by_text("CAMPUS NEXUS").first.wait_for(timeout=10000)

        # 2. Authenticate via Login Modal as Energy Operator
        page.get_by_role("button", name="Sign in").click()
        page.get_by_text("Sign in to CAMPUS NEXUS").wait_for(timeout=5000)
        page.get_by_role("button", name="Authenticate").click()
        page.get_by_text("Energy Operator").wait_for(timeout=10000)

        # 3. Digital Twin 3D canvas render check
        page.goto(f"{full_stack_urls}/digital-twin", wait_until="domcontentloaded")
        page.get_by_text("3D Campus Digital Twin").wait_for(timeout=10000)
        page.locator("canvas").first.wait_for(timeout=15000)

        # 4. Run real NEXUS AI workflow from UI
        page.goto(f"{full_stack_urls}/assistant", wait_until="domcontentloaded")
        page.get_by_role("button", name="Execute NEXUS AI").click()
        page.get_by_text("16-Step Execution Trace").wait_for(timeout=25000)

        # 5. Run MILP Optimizer from UI
        page.goto(f"{full_stack_urls}/microgrid", wait_until="domcontentloaded")
        page.get_by_role("button", name="Solve & Verify MILP").click()
        page.get_by_text("Optimal · Verified").wait_for(timeout=15000)

        # 6. Navigate core intelligence & governance pages cleanly
        for route in ["/monitoring", "/forecasting", "/anomalies", "/incidents", "/simulation", "/mlops", "/reports", "/system-health", "/settings"]:
            resp = page.goto(f"{full_stack_urls}{route}", wait_until="domcontentloaded")
            assert resp is not None and resp.status < 400, f"Route failed: {route}"
            page.locator("main h1").first.wait_for(timeout=10000)

        # 7. Verify mobile layout & slide-out navigation drawer (390x844)
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(full_stack_urls, wait_until="domcontentloaded")
        page.get_by_role("button", name="Open menu").click()
        page.get_by_role("button", name="Close navigation").wait_for(timeout=5000)

        browser.close()

    assert len(page_errors) == 0, f"Uncaught page errors: {page_errors}"
    assert len(server_errors) == 0, f"HTTP 5xx API errors: {server_errors}"
    # Ignore any benign 3D WebGL driver warnings if headless software GL isn't verbose; fail on real app errors
    app_console_errs = [e for e in console_errors if "WebGL" not in e and "swiftshader" not in e.lower()]
    assert len(app_console_errs) == 0, f"Console errors: {app_console_errs}"
