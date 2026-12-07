# Học kiếm tiền — phim POV

Công cụ làm phim POV (góc nhìn thứ nhất) dạng dọc 9:16: mỗi phần khoảng 60 giây, cuối phần cho khán giả bình chọn A/B, phần sau đi theo lựa chọn được bình luận nhiều nhất.

| Thư mục | Nội dung |
|---|---|
| `cong-cu/pov/` | Công cụ dựng phim. Xem `cong-cu/pov/HUONG-DAN.md`. |

## Cài lại trên máy mới

```bash
cd cong-cu/pov
python3.12 -m venv .venv
.venv/bin/pip install vieneu pillow numpy soundfile
```

Cần thêm: `ffmpeg` (brew) và macOS (dùng font Helvetica Neue có sẵn).
