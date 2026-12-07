# Công cụ phim POV — hướng dẫn

Đầu vào là **một file kịch bản .json** và **ảnh cảnh**. Công cụ tự làm phần còn lại:
- Đọc lời từng nhân vật bằng giọng VieNeu, mỗi nhân vật một giọng riêng.
- Thêm hiệu ứng giọng: trẻ con, nói vọng qua cửa, qua điện thoại, rùng rợn.
- Tự tạo tiếng động: tắt điện, rung điện thoại, gõ cửa, cửa kẽo kẹt, tim đập, tiếng ù nền.
- Vẽ giao diện POV: tiêu đề phim, nhãn "Phần", giờ và địa điểm, pin điện thoại, cuộc gọi đến, tin nhắn.
- Phụ đề mỗi nhân vật một màu, thẻ bình chọn A/B ở cuối.
- Xuất video dọc 1080×1920.

## Các lệnh

Chạy trong thư mục `cong-cu/pov`:

| Việc | Lệnh |
|---|---|
| Dựng bản nháp nhanh (15 khung/giây) | `./.venv/bin/python pov.py dung kich-ban/tap-01.json --nhap` |
| Dựng bản đăng | `./.venv/bin/python pov.py dung kich-ban/tap-01.json` |
| In prompt ảnh cho Gemini | `./.venv/bin/python pov.py prompt kich-ban/tap-01.json` |

Kết quả nằm trong `xuat/`: video `.mp4`, gói đăng bài `-dang.txt` (tiêu đề, mô tả, hashtag) và `-prompt-anh.txt`.

Giọng đã tạo được lưu trong `tam/giong/`. Sửa một câu thì chỉ câu đó phải đọc lại.

## Ảnh cảnh

- Đặt vào `anh/<tên kịch bản>/canh-01.png`, `canh-02.png`… (nhận cả jpg và webp).
- Cảnh chưa có ảnh dùng nền tối tạm. Bản nháp có ghi chú "[thiếu ảnh canh-XX]".
- Ảnh khổ dọc 9:16. Tạo tất cả cảnh của một tập trong **cùng một cuộc trò chuyện Gemini**, mở đầu prompt bằng "Same style, same apartment…" để bối cảnh nhất quán.
- Nhớ xoá dấu ngôi sao Gemini ở góc dưới bên phải trước khi dùng.

## Cấu trúc kịch bản

```json
{
  "ten": "Đêm Mất Điện", "phan": 1,
  "nhan_vat": {
    "toi": {"giong": "Quốc Tuấn", "toc_do": 1.05, "mau": [240,240,245]},
    "na":  {"giong": "Quỳnh Anh", "hieu_ung": ["tre_con","sau_cua"], "mau": [255,170,195], "nhan": "NA"}
  },
  "canh": [
    {"noi": "23:04 · Khu tập thể", "pin": 12, "hinh": "prompt ảnh tiếng Anh…",
     "dong": [
       {"am": "tat_dien"},
       {"ai": "toi", "loi": "Mười một giờ đêm, cả khu tập thể mất điện."},
       {"nghi": 0.6},
       {"goi": "Mẹ"},
       {"tin_nhan": {"tu": "Mẹ", "noi_dung": "…"}, "giu": 2.5},
       {"ai": "na", "loi": "…", "hieu_ung": ["tre_con","rung_ron"]}
     ]}
  ],
  "binh_chon": {"cau_hoi": "BẠN SẼ LÀM GÌ?", "a": "…", "b": "…", "loi_nhac": "Bình luận A hoặc B…"},
  "dang": {"tieu_de": "…", "mo_ta": "…", "hashtag": ["#pov"]}
}
```

| Loại dòng | Ý nghĩa |
|---|---|
| `{"ai": "...", "loi": "..."}` | Nhân vật nói. Thêm `"doc"` nếu cách đọc khác chữ hiện trên phụ đề, `"hieu_ung"` để đổi hiệu ứng riêng câu đó, `"nghi_sau"` để chỉnh khoảng nghỉ sau câu. |
| `{"am": "..."}` | Tiếng động: `tat_dien`, `rung`, `go_cua`, `cua_ket`, `tim_dap`. Thêm `"chong": true` để chồng lên lời nói. |
| `{"nghi": 0.6}` | Khoảng lặng (giây). |
| `{"goi": "Mẹ"}` | Cuộc gọi đến, rồi thanh đang gọi cho đến hết cảnh. |
| `{"tin_nhan": {...}}` | Thông báo tin nhắn hiện đến hết cảnh. |

Hiệu ứng giọng: `tre_con`, `sau_cua`, `dien_thoai`, `rung_ron`.

Danh sách giọng VieNeu: `./.venv/bin/python -c "from vieneu import Vieneu; [print(m) for m, _ in Vieneu().list_preset_voices()]"`. File nghe thử nằm trong `giong-mau/`.

## Quy trình mỗi phần

1. Viết kịch bản phần mới. Từ phần 2 trở đi, viết theo lựa chọn được bình luận nhiều nhất ở phần trước.
2. Tạo ảnh cảnh bằng Gemini, đặt vào `anh/<tên>/`.
3. Dựng nháp, xem lại, sửa, rồi dựng bản đăng.
4. Khi đăng: chọn **Có** ở câu hỏi nội dung dùng AI hoặc nội dung chỉnh sửa. Mô tả ghi rõ truyện hư cấu, hình và giọng do AI tạo.
5. Đủ khoảng 6 phần thì ghép thành bản "trọn bộ".

## Đăng YouTube tự động (`dang-ytb/`, chưa dùng được ngay)

`dang_ytb.py` là công cụ tải lên YouTube qua API, giữ lại từ dự án Shorts cũ. Hiện nó:
- Gắn với tài khoản Google và project `ban-tin-it` của kênh cũ. Muốn dùng cho kênh POV thì phải đăng nhập lại bằng tài khoản kênh POV.
- Đang tìm video theo tên ngày (`xuat/<ngày>.mp4`), nên cần sửa cho khớp tên tập trước khi dùng.
- Project Google chưa được duyệt nên video tải lên chỉ để Riêng tư được.
