"""Requires Playwright for Python and a Chromium browser."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    server = subprocess.Popen([sys.executable, str(root / "server.py")], env={
        **os.environ, "PORT": "0", "GROCERY_DB": str(Path(tmp) / "test.db")
    }, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        url = server.stdout.readline().split()[1]
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"), args=["--no-sandbox"])
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto(url)
        def tab(label):
            page.get_by_role("navigation").get_by_role("button", name=label, exact=True).click()
        def number(id, value):
            field = page.locator("#" + id)
            field.fill(str(value))
            field.press("Tab")
        page.get_by_role("button", name="Save household").click()
        number("qty-rice",750)
        page.locator('[data-stock=rice] button').click()
        page.get_by_role("button", name="Generate monthly list").click()
        expect(page.locator("#plan-rice")).to_have_value("2")
        expect(page.locator("#screen")).to_contain_text("Need 1250 g")
        expect(page.locator(".stat")).to_have_text("₹816.00")
        number("plan-oats",2)
        page.get_by_text("Regenerate with current preferences").click()
        expect(page.locator("#plan-oats")).to_have_value("2")
        expect(page.locator(".stat")).to_have_text("₹906.00")
        tab("Shopping")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(page.locator("#status")).to_have_text("Synced")
        ctx.set_offline(True)
        number("bought-rice",1)
        tab("Review")
        expect(page.locator("#screen")).to_contain_text("Price missing for Rice")
        tab("Shopping")
        number("price-rice",0)
        tab("Review")
        expect(page.locator("#screen")).not_to_contain_text("Price missing")
        tab("Shopping")
        number("price-rice",70)
        page.close()
        page=ctx.new_page()
        page.goto(url.split("#")[0])
        tab("Shopping")
        expect(page.locator("#bought-rice")).to_have_value("1")
        expect(page.locator("#price-rice")).to_have_value("70")
        for _ in range(2):
            ctx.set_offline(False)
            page.evaluate("sync()")
            expect(page.locator("#status")).to_have_text("Synced")
            ctx.set_offline(True)
        ctx.set_offline(False)
        number("price-rice",68)
        expect(page.locator("#status")).to_have_text("Synced")
        tab("Review")
        expect(page.locator(".stat")).to_have_text(["₹816.00","₹68.00","₹11,932.00"])
        expect(page.locator("#screen")).to_contain_text("Rice · 1 pack(s)")
        tab("Pantry")
        expect(page.locator("#qty-rice")).to_have_value("1750")
        second=browser.new_context().new_page()
        second.goto(url)
        second.wait_for_function("get('trip/'+month()+'/rice')?.price===6800")
        second.get_by_role("button",name="Pantry",exact=True).click()
        expect(second.locator("#qty-rice")).to_have_value("1750")
        ctx.set_offline(True)
        tab("Shopping")
        number("price-rice",65)
        second.get_by_role("button",name="Shopping",exact=True).click()
        second.locator("#price-rice").fill("66")
        second.locator("#price-rice").press("Tab")
        expect(second.locator("#status")).to_have_text("Synced")
        ctx.set_offline(False)
        expect(page.get_by_role("button",name="Use synced")).to_be_visible()
        page.get_by_role("button",name="Use synced").click()
        expect(page.locator("#price-rice")).to_have_value("66")
        print("PASS: original 816, edited 906, corrected spend 68, balance 11932, stock 1750 g; missing/zero price, offline reopen, duplicate reconnect, second-device conflict.")
        browser.close()
    finally:
        server.terminate()
        server.wait()
