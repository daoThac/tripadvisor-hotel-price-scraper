"""
test_diagnostic.py
==================
File chẩn đoán chi tiết từng bước — ghi rõ trạng thái DOM sau mỗi giai đoạn.
Giúp xác định chính xác vấn đề nằm ở đâu.

Chạy:
    py test_diagnostic.py
"""

import re
import os
import time
import random
from datetime import datetime
from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth

TEST_URL = "https://www.tripadvisor.com/Hotel_Review-g293926-d582872-Reviews-Pilgrimage_Village_Boutique_Resort_Spa-Hue_Thua_Thien_Hue_Province.html"

OTA_NAME_MAP = {
    "BookingCom":  "Booking.com", "Agoda": "Agoda",
    "CtripTA":     "Trip.com",    "TripCom": "Trip.com",
    "Expedia":     "Expedia",     "HotelsCom": "Hotels.com",
    "HotelsCom2":  "Hotels.com",  "Priceline": "Priceline",
    "HRS":         "HRS",         "VIO": "Vio.com",
    "Vio":         "Vio.com",     "Kayak": "Kayak",
}


def sep(label=""):
    print(f"\n{'─'*55}")
    if label:
        print(f"  {label}")
        print(f"{'─'*55}")


def count_commerce_links(page):
    return page.evaluate(
        "() => document.querySelectorAll('a[href*=\"/Commerce?\"]').length"
    )


def parse_deals(page):
    raw = page.evaluate('''() =>
        Array.from(document.querySelectorAll('a[href*="/Commerce?"]')).map(a => a.href)
    ''')
    deals, seen = [], set()
    for href in raw:
        m_p     = re.search(r'[?&]p=([^&]+)', href)
        m_price = re.search(r'[?&]priceShown=([^&]+)', href)
        if m_p and m_price:
            ota   = OTA_NAME_MAP.get(m_p.group(1), m_p.group(1))
            price = f"${m_price.group(1)}"
            if ota not in seen:
                seen.add(ota)
                deals.append({'ota': ota, 'price': price})
    return deals


def screenshot_price_section(page, filename):
    """Scroll đến khu vực giá OTA rồi chụp ảnh viewport."""
    # Scroll đến block giá (khoảng 600-800px từ đầu trang)
    page.evaluate("window.scrollTo(0, 600)")
    time.sleep(1)
    page.screenshot(path=filename, full_page=False)
    print(f"  📸 Screenshot (khu vực giá): {filename}")


def run_diagnostic():
    print("=" * 55)
    print("   CHẨN ĐOÁN CHI TIẾT - Hotel Price Tracker")
    print(f"   {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 55)

    # ── BƯỚC 1: Thư viện ──────────────────────────────────
    sep("BƯỚC 1: Kiểm tra thư viện")
    ok = True
    for lib in ["schedule", "playwright_stealth"]:
        try:
            __import__(lib)
            print(f"  ✓ {lib}")
        except ImportError:
            print(f"  ✗ {lib}  →  pip install {lib.replace('_','-')}")
            ok = False
    if not ok:
        print("\n  Cài đặt thư viện thiếu rồi chạy lại.")
        return

    # ── BƯỚC 2: Khởi động browser ─────────────────────────
    sep("BƯỚC 2: Khởi động trình duyệt")
    print("  Đang mở Chromium với Stealth mode...")

    with Stealth().use_sync(sync_playwright()) as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"]
        )
        context = browser.new_context(
            viewport={'width': 1366, 'height': 768},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            locale='en-US',
            timezone_id='Asia/Ho_Chi_Minh',
        )
        page = context.new_page()
        print("  ✓ Trình duyệt đã mở")

        # ── BƯỚC 3: Tải trang ─────────────────────────────
        sep("BƯỚC 3: Tải trang TripAdvisor")
        print(f"  URL: {TEST_URL[:80]}...")
        try:
            page.goto(TEST_URL, timeout=60000)
            print(f"  ✓ Đã load  |  URL hiện tại: {page.url[:80]}")
        except Exception as e:
            print(f"  ✗ Lỗi load: {e}")
            browser.close()
            return

        # ── BƯỚC 4: Chờ 15 giây ───────────────────────────
        sep("BƯỚC 4: Chờ 15 giây để bảng giá tải")
        for i in range(15, 0, -5):
            print(f"  Còn {i}s...", end="\r")
            time.sleep(5)
        print("  ✓ Xong                           ")

        # Kiểm tra ngay sau load — KHÔNG click hay scroll gì hết
        c_after_load = count_commerce_links(page)
        title_after_load = page.title()
        url_after_load = page.url
        print(f"  URL sau load   : {url_after_load[:80]}")
        print(f"  Tiêu đề trang  : {title_after_load[:60]}")
        print(f"  Link /Commerce?: {c_after_load}  {'✓ CÓ GIÁ' if c_after_load > 0 else '✗ KHÔNG CÓ GIÁ'}")

        # ── Chụp ảnh khu vực giá (không click, chỉ scroll nhẹ) ──
        screenshot_price_section(page, "diag_1_price_section_after_load.png")

        # Parse ngay nếu đã có Commerce links
        deals_from_load = parse_deals(page)
        if deals_from_load:
            sep("✓ ĐÃ THẤY GIÁ NGAY SAU LOAD (không cần scroll)")
            for d in deals_from_load:
                print(f"    {d['ota']:<20} → {d['price']}")

        # ── BƯỚC 5: Thử bấm "View all deals" để lấy thêm OTA ──
        sep("BƯỚC 5: Click 'View all deals' để lấy tất cả OTA")
        # Đảm bảo URL không thay đổi trước khi click
        print(f"  URL trước click: {page.url[:80]}")

        clicked = False
        try:
            btn = page.locator('button[data-automation="view_all_deals_dropdown"]').first
            if btn.is_visible(timeout=3000):
                btn.click()
                time.sleep(4)
                clicked = True
                print("  ✓ Đã click 'View all deals'")
            else:
                print("  (Nút không visible – có thể đã hiển thị hết hoặc không tồn tại)")
        except Exception as e:
            print(f"  (Nút không tìm thấy: {e})")

        print(f"  URL sau click  : {page.url[:80]}")
        
        # Cảnh báo nếu URL thay đổi
        if page.url != url_after_load:
            print("  ⚠ URL ĐÃ THAY ĐỔI! Click đã gây navigation ra ngoài trang!")
        else:
            print("  ✓ URL vẫn là trang khách sạn, không bị navigate ra ngoài")

        c_after_click = count_commerce_links(page)
        print(f"  Link /Commerce? sau click: {c_after_click}")

        # Chụp ảnh khu vực giá sau click
        screenshot_price_section(page, "diag_2_price_section_after_viewall.png")

        # ── BƯỚC 6: Parse lần cuối ─────────────────────────
        sep("BƯỚC 6: Parse toàn bộ giá sau khi View all")
        final_deals = parse_deals(page)

        context.close()
        browser.close()

    # ── TỔNG KẾT ──────────────────────────────────────────
    sep("TỔNG KẾT CHẨN ĐOÁN")
    print(f"  Link /Commerce? sau load  : {c_after_load}")
    print(f"  Link /Commerce? sau click : {c_after_click}")
    print(f"  Số deals parse được       : {len(final_deals)}")
    print()

    if final_deals:
        print(f"  ✓✓ THÀNH CÔNG — {len(final_deals)} giá OTA:\n")
        for d in final_deals:
            print(f"      {d['ota']:<20} → {d['price']}")
        print()
        print("  ► Pipeline hoạt động bình thường.")
        print("  ► Có thể chạy: py price_tracker.py")
    elif c_after_load > 0 and len(final_deals) == 0:
        print("  ⚠ CÓ DỮ LIỆU sau load nhưng bị MẤT sau đó.")
        print("  Nguyên nhân: click/scroll đã gây navigate ra trang khác.")
        print("  Giải pháp: parse giá NGAY SAU bước chờ 15s, trước mọi hành động khác.")
    else:
        print("  ✗✗ THẤT BẠI — Không parse được giá nào.")
        print("\n  Kiểm tra 2 file screenshot để xem trang thực tế.")

    sep()
    print(f"  Screenshots: {os.path.abspath('diag_1_price_section_after_load.png')}")
    print(f"               {os.path.abspath('diag_2_price_section_after_viewall.png')}")
    print("=" * 55)


if __name__ == "__main__":
    run_diagnostic()
