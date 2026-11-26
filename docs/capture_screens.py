"""
Capture the output screens used in Chapter 8 of the report.

Requires a running MediVoice server that already contains processed
consultations, and Playwright (``pip install playwright && playwright install chromium``):

    python docs/capture_screens.py --url http://127.0.0.1:5055 \
        --admin admin@medivoice.local:AdminPass1 --doctor doctor@medivoice.local:DoctorPass1
"""
import argparse
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent / "screenshots"
VIEW = {"width": 1400, "height": 900}


def login(page, base, creds):
    email, password = creds.split(":", 1)
    page.goto(f"{base}/login")
    page.fill("#email", email)
    page.fill("#password", password)
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")


def shot(page, name, full=False, clip_selector=None):
    path = OUT / name
    if clip_selector:
        page.locator(clip_selector).first.screenshot(path=str(path))
    else:
        page.screenshot(path=str(path), full_page=full)
    print("saved", path.name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:5055")
    ap.add_argument("--admin", required=True)
    ap.add_argument("--doctor", required=True)
    ap.add_argument("--audio", help="audio file to upload for the live tracker screenshot")
    ap.add_argument("--report-id", type=int, help="audio_id of a completed consultation to show")
    ap.add_argument("--transcript-id", type=int, help="audio_id whose transcript tab is shown (default: report-id)")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    base = args.url.rstrip("/")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=VIEW, device_scale_factor=1.5)

        # 01 login
        page.goto(f"{base}/login")
        shot(page, "01_login.png")

        # doctor screens -------------------------------------------------
        login(page, base, args.doctor)
        shot(page, "02_dashboard.png", full=True)

        page.click("button[data-mode=record]")
        time.sleep(0.6)
        shot(page, "03_record.png", clip_selector=".col-xl-5 .card")

        page.click("button[data-mode=audio]")
        time.sleep(0.4)
        bad = Path(tempfile.mkdtemp()) / "patient_notes.exe"
        bad.write_bytes(b"not audio")
        page.set_input_files("#audioFile", str(bad))
        time.sleep(0.4)
        shot(page, "04_validation.png", clip_selector=".col-xl-5 .card")

        if args.audio:
            page.goto(f"{base}/")
            page.fill("input[name=patient_name]", "")
            page.set_input_files("#audioFile", args.audio)
            page.click("#submitBtn")
            page.wait_for_url("**/consultations/*", timeout=120000)
            time.sleep(6)
            shot(page, "05_tracker.png")

        if args.report_id:
            page.goto(f"{base}/consultations/{args.report_id}")
            page.wait_for_load_state("networkidle")
            shot(page, "06_report.png", full=True)
            page.click("button[data-bs-target='#t-entities']")
            time.sleep(0.5)
            shot(page, "08_entities.png", full=True)
            page.goto(f"{base}/reports/{args.report_id}/print")
            shot(page, "10_print.png", full=True)
            page.goto(f"{base}/consultations/{args.transcript_id or args.report_id}")
            page.click("button[data-bs-target='#t-transcript']")
            time.sleep(0.5)
            shot(page, "07_transcript.png")
            with page.expect_download() as dl:
                page.goto(f"{base}/consultations/{args.report_id}")
                page.click("text=PDF")
            dl.value.save_as(str(OUT / "report_sample.pdf"))

        page.goto(f"{base}/reports?status=COMPLETED")
        shot(page, "09_history.png")

        page.goto(f"{base}/admin/users")
        shot(page, "14_forbidden.png")

        # admin screens -----------------------------------------------------
        ctx = browser.new_context(viewport=VIEW, device_scale_factor=1.5)
        admin = ctx.new_page()
        login(admin, base, args.admin)
        admin.goto(f"{base}/admin/users")
        shot(admin, "11_users.png")
        admin.goto(f"{base}/admin/audit")
        shot(admin, "12_audit.png")
        admin.goto(f"{base}/admin/system")
        shot(admin, "13_settings.png", full=True)
        browser.close()


if __name__ == "__main__":
    main()
