# Hệ Thống Theo Dõi Giá OTA - Hotel Price Tracker (Thừa Thiên Huế)

Theo dõi **tự động** giá phòng theo thời gian thực từ các sàn OTA (Booking.com, Agoda, Trip.com, Expedia, Priceline, Vio.com...) cho 6 khách sạn tiêu biểu tại Huế.

## Cấu trúc dự án

```
hotel_prices/
├── price_tracker.py          # Chương trình chính
├── test_diagnostic.py        # Công cụ kiểm tra & chẩn đoán
├── hotel_prices_tracking.csv # Dữ liệu đầu ra (tự động tạo)
├── requirements.txt
└── README.md
```

## Cài đặt

Yêu cầu **Python 3.9+**:

```bash
pip install -r requirements.txt
playwright install chromium
```

## Chạy chương trình

```bash
python price_tracker.py
```

Chương trình sẽ:
1. Quét giá **ngay lập tức** (lần đầu khi khởi động)
2. Tự động **ngủ đông** và thức dậy đúng giờ: `08:00` | `14:00` | `20:00` | `23:00`
3. Ghi kết quả vào `hotel_prices_tracking.csv`

> ⚠️ **Không tắt Terminal!** Thu nhỏ xuống Taskbar là được.

## Kiểm tra hệ thống

Trước khi chạy chính thức, kiểm tra pipeline bằng:

```bash
python test_diagnostic.py
```

Kết quả thành công trông như sau:
```
✓✓ THÀNH CÔNG — 7 giá OTA:
    Trip.com             → $82
    Booking.com          → $86
    Agoda                → $74
    ...
```

## Cấu trúc CSV đầu ra

| Cột | Mô tả | Ví dụ |
|-----|-------|-------|
| `Date` | Ngày quét | `2026-04-07` |
| `Time_Period` | Khung giờ | `8h`, `14h`, `20h`, `23h` |
| `Hotel_Name` | Tên khách sạn | `Pilgrimage Village Boutique Resort Spa` |
| `Hotel_URL` | URL TripAdvisor | `https://...` |
| `OTA` | Tên sàn đặt phòng | `Booking.com`, `Agoda`... |
| `Price` | Giá phòng/đêm | `$82` |

## Danh sách khách sạn theo dõi

| # | Khách sạn |
|---|-----------|
| 1 | Pilgrimage Village Boutique Resort & Spa |
| 2 | Azerai La Residence Hue |
| 3 | Thanh Lich Royal Boutique Hotel |
| 4 | TTC Imperial Hotel |
| 5 | Silk Path Grand Hue Hotel |
| 6 | The Scarlett Boutique Hotel |

Để thêm/bớt khách sạn, chỉnh sửa mảng `HOTELS` trong `price_tracker.py`.

## Công nghệ

- **Playwright** + **playwright-stealth**: Giả lập hành vi người dùng thật, tránh bot-detection
- **schedule**: Lập lịch tự động theo khung giờ
- **Kỹ thuật Parse**: Đọc tham số `priceShown=` từ URL `/Commerce?` — không phụ thuộc CSS class, miễn nhiễm với thay đổi giao diện TripAdvisor
