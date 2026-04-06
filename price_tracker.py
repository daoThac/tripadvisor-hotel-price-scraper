"""
price_tracker.py
================
Hệ thống theo dõi giá phòng OTA tự động cho 6 khách sạn tại Huế.

Lịch quét: 08:00 | 14:00 | 20:00 | 23:00 hàng ngày
Đầu ra   : hotel_prices_tracking.csv

Chạy: py price_tracker.py
"""

import os
import csv
import re
import time
import random
from datetime import datetime, timedelta
import schedule
from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth

# =====================================================================
# DANH SÁCH 6 KHÁCH SẠN MỤC TIÊU TẠI HUẾ
# (Thêm/bớt khách sạn tại đây, không sửa chỗ nào khác)
# =====================================================================
HOTELS = [
    {
        "name": "Pilgrimage Village Boutique Resort Spa",
        "url": "https://www.tripadvisor.com/Hotel_Review-g293926-d582872-Reviews-Pilgrimage_Village_Boutique_Resort_Spa-Hue_Thua_Thien_Hue_Province.html"
    },
    {
        "name": "Azerai La Residence Hue",
        "url": "https://www.tripadvisor.com/Hotel_Review-g293926-d585172-Reviews-Azerai_La_Residence_Hue-Hue_Thua_Thien_Hue_Province.html"
    },
    {
        "name": "Thanh Lich Royal Boutique Hotel",
        "url": "https://www.tripadvisor.com/Hotel_Review-g293926-d633695-Reviews-Thanh_Lich_Royal_Boutique_Hotel-Hue_Thua_Thien_Hue_Province.html"
    },
    {
        "name": "TTC Imperial Hotel",
        "url": "https://www.tripadvisor.com/Hotel_Review-g293926-d614747-Reviews-TTC_Imperial_Hotel-Hue_Thua_Thien_Hue_Province.html"
    },
    {
        "name": "Silk Path Grand Hue Hotel",
        "url": "https://www.tripadvisor.com/Hotel_Review-g293926-d653958-Reviews-Silk_Path_Grand_Hue_Hotel-Hue_Thua_Thien_Hue_Province.html"
    },
    {
        "name": "The Scarlett Boutique Hotel",
        "url": "https://www.tripadvisor.com/Hotel_Review-g293926-d10717602-Reviews-The_Scarlett_Boutique_Hotel-Hue_Thua_Thien_Hue_Province.html"
    }
]

CSV_FILE = 'hotel_prices_tracking.csv'
FIELDNAMES = ['Date', 'Time_Period', 'Hotel_Name', 'Hotel_URL', 'OTA', 'Price']

# Bảng quy đổi tên OTA từ mã TripAdvisor sang tên thực
OTA_NAME_MAP = {
    "BookingCom":  "Booking.com",
    "Agoda":       "Agoda",
    "CtripTA":     "Trip.com",
    "TripCom":     "Trip.com",
    "Expedia":     "Expedia",
    "HotelsCom":   "Hotels.com",
    "HotelsCom2":  "Hotels.com",
    "Priceline":   "Priceline",
    "HRS":         "HRS",
    "VIO":         "Vio.com",
    "Vio":         "Vio.com",
    "Kayak":       "Kayak",
}

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0',
]


def create_csv_if_not_exists():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, 'w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()


def build_url_with_dates(base_url):
    """
    Thêm ngày check-in (ngày mai) và check-out (ngày kia) vào URL.
    Đây là điều kiện BẮT BUỘC để TripAdvisor hiển thị bảng giá OTA.
    """
    checkin = datetime.now() + timedelta(days=1)
    checkout = checkin + timedelta(days=1)
    checkin_str = checkin.strftime("%Y-%m-%d")
    checkout_str = checkout.strftime("%Y-%m-%d")

    separator = "&" if "?" in base_url else "?"
    return f"{base_url}{separator}checkin={checkin_str}&checkout={checkout_str}"


def parse_ota_deals(page):
    """
    Trích xuất OTA và giá từ tham số URL trong link /Commerce?
    Cách này hoàn toàn không phụ thuộc DOM class (miễn nhiễm với thay đổi CSS).
    """
    raw = page.evaluate('''() => {
        return Array.from(document.querySelectorAll('a[href*="/Commerce?"]'))
            .map(a => a.href);
    }''')

    deals = []
    seen = set()
    for href in raw:
        m_p = re.search(r'[?&]p=([^&]+)', href)
        m_price = re.search(r'[?&]priceShown=([^&]+)', href)
        if m_p and m_price:
            ota_key = m_p.group(1)
            ota = OTA_NAME_MAP.get(ota_key, ota_key)
            price = f"${m_price.group(1)}"
            if ota not in seen:
                seen.add(ota)
                deals.append({'ota': ota, 'price': price})
    return deals


def scrape_one_hotel(browser, hotel, writer, f, date_str, time_period, attempt=1):
    """
    Scrape 1 khách sạn trong browser context hoàn toàn mới.
    Có cơ chế tự thử lại (retry) nếu không lấy được giá lần đầu.
    """
    url = build_url_with_dates(hotel['url'])
    if attempt > 1:
        print(f"    [THỬ LẠI LẦN {attempt}] Tải lại trang với URL có ngày...")

    context = browser.new_context(
        viewport={
            'width': random.choice([1280, 1366, 1440]),
            'height': random.choice([768, 800, 900])
        },
        user_agent=random.choice(USER_AGENTS),
        locale='en-US',
        timezone_id='Asia/Ho_Chi_Minh',
    )
    page = context.new_page()

    try:
        page.goto(url, timeout=60000, wait_until='domcontentloaded')

        # Chờ 15 giây để TripAdvisor load giá OTA từ API
        print(f"    (Đang chờ 15 giây để TripAdvisor tải dữ liệu từ các sàn...)")
        page.wait_for_timeout(15000)

        # !! KHÔNG click hay scroll ngay —  
        # !! Click(300,100) sẽ vô tình nhấn vào link điều hướng ra trang khác!
        # Parse giá NGAY tại đây, khi link /Commerce? đã xuất hiện
        deals = parse_ota_deals(page)

        # Nếu đã có giá rồi, thử bấm View all để lấy thêm OTA ẩn
        if deals:
            try:
                current_url = page.url  # lưu URL để kiểm tra sau
                btn = page.locator('button[data-automation="view_all_deals_dropdown"]').first
                if btn.is_visible(timeout=2000):
                    btn.click()
                    page.wait_for_timeout(3000)
                    # Chỉ parse lại nếu URL không thay đổi
                    if page.url == current_url:
                        deals = parse_ota_deals(page)
                        print(f"    (Đã mở rộng danh sách — tổng {len(deals)} giá)")
            except:
                pass

        if not deals and attempt < 2:
            context.close()
            delay_retry = random.randint(5, 10)
            print(f"    (Thử lại sau {delay_retry}s...)")
            time.sleep(delay_retry)
            return scrape_one_hotel(browser, hotel, writer, f, date_str, time_period, attempt=2)

        if not deals:
            print(f"    [CẢNH BÁO] Không tìm thấy giá OTA.")
        else:
            for d in deals:
                writer.writerow({
                    'Date': date_str,
                    'Time_Period': time_period,
                    'Hotel_Name': hotel['name'],
                    'Hotel_URL': hotel['url'],
                    'OTA': d['ota'],
                    'Price': d['price']
                })
            f.flush()
            ota_list = ", ".join([f"{d['ota']}={d['price']}" for d in deals])
            print(f"    => Bắt được {len(deals)} giá: {ota_list}")

    except Exception as e:
        print(f"    [LỖI] {e}")
    finally:
        try:
            context.close()
        except:
            pass



def scrape_job(time_period=None):
    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")

    if not time_period:
        time_period = f"{now.hour}h"

    checkin = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    checkout = (now + timedelta(days=2)).strftime("%Y-%m-%d")

    print(f"\n{'='*60}")
    print(f"[{now.strftime('%Y-%m-%d %H:%M:%S')}] QUÉT GIÁ KHUNG {time_period}")
    print(f"Ngày check-in: {checkin} → check-out: {checkout}")
    print(f"{'='*60}")

    create_csv_if_not_exists()

    with Stealth().use_sync(sync_playwright()) as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"]
        )

        with open(CSV_FILE, 'a', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)

            for i, hotel in enumerate(HOTELS):
                print(f"\n[{i+1}/{len(HOTELS)}] {hotel['name']}")
                scrape_one_hotel(browser, hotel, writer, f, date_str, time_period)

                if i < len(HOTELS) - 1:
                    delay = random.randint(10, 20)
                    print(f"    (Nghỉ {delay}s trước khách sạn tiếp theo...)")
                    time.sleep(delay)

        browser.close()

    print(f"\n[HOÀN TẤT] Quét xong {len(HOTELS)} khách sạn lúc {datetime.now().strftime('%H:%M:%S')}.")
    print("Hệ thống Sleep. Đợi mốc giờ tiếp theo...\n")


# =====================================================================
# LẬP LỊCH TỰ ĐỘNG 4 KHUNG GIỜ / NGÀY
# =====================================================================
schedule.every().day.at("08:00").do(lambda: scrape_job("8h"))
schedule.every().day.at("14:00").do(lambda: scrape_job("14h"))
schedule.every().day.at("20:00").do(lambda: scrape_job("20h"))
schedule.every().day.at("23:00").do(lambda: scrape_job("23h"))

if __name__ == "__main__":
    print("=" * 60)
    print("   HỆ THỐNG RADAR THEO DÕI GIÁ PHÒNG KHÁCH SẠN HUẾ")
    print("=" * 60)
    print("Lịch quét: 08:00 | 14:00 | 20:00 | 23:00 hàng ngày")
    print("File CSV : hotel_prices_tracking.csv")
    print()

    # ---------------------------------------------------------------
    # ĐỂ CHẠY THỬ NGAY LẬP TỨC: bỏ dấu # ở dòng dưới
    # Sau khi test xong, thêm lại dấu # để CSV không bị dính data rác
    # ---------------------------------------------------------------
    scrape_job()

    print("-" * 60)
    print("Cỗ máy đang chờ ngầm. ĐỪNG TẮT cửa sổ Terminal này!")
    print("Thu nhỏ Terminal xuống Taskbar là được.")
    print("-" * 60)

    while True:
        schedule.run_pending()
        time.sleep(60)
