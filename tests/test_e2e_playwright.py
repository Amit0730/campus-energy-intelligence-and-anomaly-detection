"""Sprint 10 End-to-End Playwright Browser Verification Suite (Next.js + FastAPI)."""

from decimal import Decimal, ROUND_HALF_UP
import re
from pathlib import Path
import platform
import subprocess
import sys
import time
import urllib.request
import pandas as pd
from playwright.sync_api import expect, sync_playwright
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


@pytest.fixture
def dashboard(full_stack_urls):
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge" if platform.system() == "Windows" else None)
        page = browser.new_page(base_url=full_stack_urls, viewport={"width": 1440, "height": 900})
        page.set_default_timeout(15000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("response", lambda res: errors.append(f"{res.status} {res.url}") if res.status >= 500 and not res.headers.get("x-test-outage") else None)
        yield page
        browser.close()
    assert not errors, errors


def display_number(value, digits):
    rounded = Decimal(str(value)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return f"{rounded:,.{digits}f}".rstrip("0").rstrip(".")


def display_energy(kwh):
    return f"{display_number(kwh / 1000, 2)} MWh" if kwh >= 10000 else f"{display_number(kwh, 1)} kWh"


def test_overview_matches_hourly_files(dashboard):
    page = dashboard
    page.goto("/")
    expect(page.get_by_role("navigation").get_by_role("link", name="Live demo")).to_have_attribute("href", "/live-demo")
    data_dir = ROOT_DIR / "GitHub_WebApp" / "data"
    for source, filename in [
        ("synthetic", "raw_campus_energy_data.csv"), ("bdg2", "bdg2/bdg2_campus_hourly.csv.gz")
    ]:
        hourly = pd.read_csv(data_dir / filename, parse_dates=["timestamp"])
        end = hourly.timestamp.max().normalize() + pd.Timedelta(days=1)
        page.get_by_label("Data source").select_option(source)
        for days in [7, 30]:
            page.get_by_role("button", name=f"{days} days", exact=True).click()
            period = hourly[hourly.timestamp >= end - pd.Timedelta(days=days)]
            total = period.total_power_kwh.sum()
            expect(page.locator(".hero-number")).to_have_text(display_energy(total))
            expected = days * 24 * hourly.building_id.nunique()
            observed = period.total_power_kwh.count()
            if observed < expected:
                expect(page.locator(".hero-change")).to_contain_text(f"{observed:,} of {expected:,} hourly readings")
                expect(page.locator(".delta")).to_have_count(0)
            else:
                previous = hourly[(hourly.timestamp < end - pd.Timedelta(days=days)) &
                                  (hourly.timestamp >= end - pd.Timedelta(days=2 * days))]
                change = (total / previous.total_power_kwh.sum() - 1) * 100
                expect(page.locator(".delta")).to_contain_text(f"{display_number(abs(change), 1)}%")
        if source == "synthetic":
            page.get_by_role("button", name="Solar", exact=True).click()
            expect(page.locator(".hero-number")).to_have_text(display_energy(period.solar_generation_kwh.sum()))
            page.get_by_role("button", name="Show all", exact=False).click()
            page.get_by_role("button", name="Central Library", exact=True).click()
            solar = period.loc[period.building_id == "Central_Library", "solar_generation_kwh"].sum()
            expect(page.locator(".hero-number")).to_have_text(display_energy(solar))
            expect(page.get_by_role("link", name="View forecast for Central Library")).to_have_attribute(
                "href", "/forecasting?building=Central_Library"
            )
        else:
            expect(page.get_by_role("button", name="Solar", exact=True)).to_have_count(0)


def test_forecast_and_alert_evidence(dashboard):
    page = dashboard
    page.goto("/incidents")
    page.get_by_label("Alert status").select_option("All")
    rows = page.locator(".alert-row")
    expect(rows).to_have_count(5)
    page.get_by_role("button", name="Show more alerts").click()
    expect(rows).to_have_count(10)
    rows.nth(1).click()
    expect(rows.nth(1)).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_text("Recorded energy", exact=True)).to_be_visible()
    expect(page.get_by_text("Expected energy", exact=True)).to_be_visible()
    page.get_by_label("Find alerts").fill("no building matches this")
    expect(page.get_by_text("No alerts match these filters.")).to_be_visible()
    page.get_by_label("Find alerts").fill("")
    page.get_by_label("Alert status").select_option("Closed")
    selected = page.get_by_role("link", name="View building forecast")
    expect(selected).to_be_visible()
    building = selected.get_attribute("href").split("=")[1]
    selected.click()
    expect(page.get_by_label("Forecast building")).to_have_value(building)
    benchmark = page.request.get("/api/v1/ml/benchmarks").json()
    for building in page.get_by_label("Forecast building").locator("option").evaluate_all("(options) => options.map(o => o.value)"):
        page.get_by_label("Forecast building").select_option(building)
        prediction = page.request.post("/api/v1/ml/forecast", data={"building_id": building, "horizon_hours": 24}).json()
        assert len(prediction["hourly"]) == 24
        peak = max(prediction["hourly"], key=lambda row: row["expected_kwh"])
        expect(page.locator(".forecast-primary p")).to_contain_text(building.replace("_", " "))
        displayed = display_number(prediction["total_kwh"], 1)
        expect(page.locator(".forecast-primary strong")).to_have_text(f"{displayed} kWh")
        expect(page.locator(".forecast-strip strong").nth(1)).to_have_text(peak["timestamp"][11:16])
        score = next(row for row in benchmark["per_building_forecast"] if row["building_id"] == building)
        mae = display_number(score["all_hours_MAE"], 2)
        expect(page.locator(".scored-value")).to_have_text(f"{mae} kWh")
        expect(page.locator(".score-foot strong")).to_have_text(prediction["model"])


def test_mobile_navigation_and_recovery(dashboard):
    page = dashboard
    page.set_viewport_size({"width": 390, "height": 844})
    overview = "**/api/v1/analytics/overview*"
    page.route(overview, lambda route: route.fulfill(status=503, headers={"x-test-outage": "1"}, content_type="application/json", body='{"detail":"Offline"}'))
    page.goto("/")
    expect(page.get_by_text("Couldn't load this data.").first).to_be_visible()
    page.unroute(overview)
    page.get_by_role("button", name="Try again").first.click()
    expect(page.locator(".hero-number")).to_be_visible()
    page.get_by_label("Data guide").click()
    expect(page.get_by_text("About the data")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_text("About the data")).to_be_hidden()
    for link, title in [("Forecast", "Day-ahead forecast"), ("Alerts", "Energy alerts"), ("Overview", "Energy overview")]:
        page.get_by_role("navigation").get_by_role("link", name=link).click()
        expect(page.get_by_role("heading", name=title)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto("/solar")
    expect(page.locator(".banner-label")).to_contain_text("Solar generation")
    page.goto("/anomalies")
    expect(page).to_have_url(re.compile(r"/incidents$"))
