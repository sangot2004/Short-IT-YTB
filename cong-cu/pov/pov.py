"""Dựng phim POV dọc (1080×1920): hội thoại nhiều giọng VieNeu, hiệu ứng âm thanh, thẻ bình chọn A/B.

  ./.venv/bin/python pov.py dung kich-ban/tap-01.json [--nhap]
  ./.venv/bin/python pov.py prompt kich-ban/tap-01.json     # in prompt ảnh cho Gemini

Ảnh cảnh: đặt vào anh/<tên kịch bản>/canh-01.png, canh-02.jpg… (cảnh thiếu ảnh dùng nền tối dự phòng).
"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter

GOC = Path(__file__).resolve().parent
from chung import _tao_giong_goc, chia_phu_de, doc_wav, ease, font, xuong_dong

W, H, FPS, SR = 1080, 1920, 30, 48000
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- âm thanh
HIEU_UNG = {
    "tre_con": "asetrate={sr}*1.14,aresample=48000,atempo=0.877",
    "sau_cua": "lowpass=f=2200,aecho=0.8:0.5:40:0.25",
    "dien_thoai": "highpass=f=350,lowpass=f=3200,acompressor=threshold=0.1:ratio=4",
    "rung_ron": "atempo=0.92,aecho=0.8:0.7:90|180:0.35|0.2,lowpass=f=2600",
}


def giong_nv(loi: str, nv: dict, hieu_ung: list, cache: Path) -> np.ndarray:
    goc = _tao_giong_goc(loi, nv["giong"], cache)
    _, sr = sf.read(str(goc), frames=1)
    loc = [f"atempo={nv.get('toc_do', 1.0)}"] if abs(nv.get("toc_do", 1.0) - 1) > 0.01 else []
    loc += [HIEU_UNG[h].format(sr=sr) for h in hieu_ung]
    if not loc:
        a = doc_wav(goc)
    else:
        chuoi = ",".join(loc) + ",aresample=48000"
        p = cache / f"{goc.stem}-{hashlib.sha1(chuoi.encode()).hexdigest()[:8]}.wav"
        if not p.exists():
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(goc), "-af", chuoi, str(p)], check=True)
        a = doc_wav(p)
    rms = np.sqrt(np.mean(a ** 2)) + 1e-6
    return np.clip(a * (0.09 / rms), -0.98, 0.98).astype("float32")


def _t(giay):
    return np.arange(int(giay * SR)) / SR


def am_go_cua():
    ra = np.zeros(int(1.1 * SR), "float32")
    for bd in (0.0, 0.3, 0.6):
        t = _t(0.22)
        s = (np.sin(2 * np.pi * 85 * t) * 0.9 + rng.normal(0, 0.4, len(t)) * np.exp(-t * 90)) * np.exp(-t * 28)
        i = int(bd * SR)
        ra[i:i + len(s)] += s * 0.5
    return ra


def am_rung():
    ra = np.zeros(int(1.4 * SR), "float32")
    for bd in (0.0, 0.7):
        t = _t(0.42)
        s = np.sin(2 * np.pi * 165 * t) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 30 * t))) * 0.22
        s *= np.minimum(1, np.minimum(t / 0.02, (0.42 - t) / 0.02))
        i = int(bd * SR)
        ra[i:i + len(s)] += s
    return ra


def am_cua_ket():
    t = _t(1.6)
    f = 230 + 90 * np.sin(2 * np.pi * 0.9 * t) + rng.normal(0, 6, len(t)).cumsum() * 0.02
    pha = np.cumsum(f) / SR
    s = ((pha % 1) * 2 - 1) * (0.55 + 0.45 * np.abs(np.sin(2 * np.pi * 7 * t)))
    s = np.convolve(s, np.ones(6) / 6, "same")
    env = np.minimum(1, np.minimum(t / 0.15, (1.6 - t) / 0.3))
    return (s * env * 0.18).astype("float32")


def am_tim_dap(so=4):
    ra = np.zeros(int(so * 0.85 * SR), "float32")
    for k in range(so):
        for lech, to in ((0.0, 1.0), (0.18, 0.7)):
            t = _t(0.16)
            s = np.sin(2 * np.pi * 52 * t) * np.exp(-t * 30) * 0.55 * to
            i = int((k * 0.85 + lech) * SR)
            ra[i:i + len(s)] += s
    return ra


def am_tat_dien():
    t = _t(1.3)
    tan = 100 - 30 * t
    s = np.sin(2 * np.pi * np.cumsum(tan) / SR) * 0.12 * np.clip(1 - t / 1.2, 0, 1)
    click = np.zeros_like(s)
    click[:400] = rng.normal(0, 0.5, 400) * np.exp(-np.arange(400) / 60)
    return (s + click).astype("float32")


AM = {"go_cua": am_go_cua, "rung": am_rung, "cua_ket": am_cua_ket, "tim_dap": am_tim_dap, "tat_dien": am_tat_dien}


def nen_am(giay):
    """Tiếng ù nền rất nhỏ: nhiễu nâu + 55 Hz chập chờn."""
    n = int(giay * SR)
    trang = rng.normal(0, 1, n)
    nau = np.cumsum(trang)
    nau -= np.convolve(nau, np.ones(4801) / 4801, "same")
    nau /= np.abs(nau).max() + 1e-6
    t = np.arange(n) / SR
    return (nau * 0.035 + np.sin(2 * np.pi * 55 * t) * 0.012 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.13 * t))).astype("float32")


# ---------------------------------------------------------------- dòng thời gian
def lap_dong_thoi_gian(kb: dict, cache: Path):
    nvs = kb["nhan_vat"]
    giong_tl, am_tl, phu_de, lop, canh = [], [], [], [], []
    t = 0.0
    for ci, c in enumerate(kb["canh"]):
        bd_canh = t
        for d in c["dong"]:
            if "ai" in d:
                nv = nvs[d["ai"]]
                a = giong_nv(d.get("doc") or d["loi"], nv, d.get("hieu_ung", nv.get("hieu_ung", [])), cache)
                giong_tl.append((t, a))
                dai = len(a) / SR
                phan = chia_phu_de(d["loi"], 7)
                ts = [len(p) + 6 for p in phan]
                tt = t
                for p, w in zip(phan, ts):
                    phu_de.append((tt, tt + dai * w / sum(ts), d["ai"], p))
                    tt += dai * w / sum(ts)
                t += dai + d.get("nghi_sau", 0.35)
            elif "am" in d:
                a = AM[d["am"]]()
                am_tl.append((t, a))
                if not d.get("chong"):
                    t += len(a) / SR + 0.2
            elif "nghi" in d:
                t += d["nghi"]
            elif "goi" in d:
                am_tl.append((t, np.tile(am_rung(), 2)))
                lop.append({"loai": "goi_den", "ten": d["goi"], "bd": t, "kt": t + 2.4})
                lop.append({"loai": "dang_goi", "ten": d["goi"], "bd": t + 2.4, "kt": None, "canh": ci})
                t += 2.6
            elif "tin_nhan" in d:
                am_tl.append((t, am_rung()))
                lop.append({"loai": "tin_nhan", **d["tin_nhan"], "bd": t, "kt": None, "canh": ci})
                t += d.get("giu", 2.5)
        t += c.get("nghi_cuoi", 0.3)
        canh.append({"bd": bd_canh, "kt": t, **c})
    for l in lop:
        if l["kt"] is None:
            l["kt"] = canh[l["canh"]]["kt"]
    bc = None
    if kb.get("binh_chon"):
        bc = {"bd": t, "kt": t + 6.5, **kb["binh_chon"]}
        am_tl.append((t, am_tim_dap(7)))
        t += 6.5
    return giong_tl, am_tl, phu_de, lop, canh, bc, t


def tron_am(giong_tl, am_tl, tong, ra: Path):
    n = int((tong + 0.5) * SR)
    mix = nen_am(tong + 0.5)
    for bd, a in giong_tl + am_tl:
        i = int(bd * SR)
        j = min(n, i + len(a))
        mix[i:j] += a[: j - i]
    mix /= max(1.0, np.abs(mix).max() / 0.95)
    sf.write(str(ra), mix, SR)


# ---------------------------------------------------------------- hình
def toi_mau(im: Image.Image, he_so: float) -> Image.Image:
    return Image.eval(im, lambda v: int(v * he_so))


def nen_du_phong(c: dict) -> Image.Image:
    """Nền tối có vệt sáng đèn pin, dùng khi cảnh chưa có ảnh."""
    y, x = np.mgrid[0:H, 0:W]
    r = np.sqrt(((x - W * 0.5) / (W * 0.55)) ** 2 + ((y - H * 0.46) / (H * 0.32)) ** 2)
    sang = np.clip(1 - r, 0, 1) ** 2 * 38
    rgb = np.stack([10 + sang * 1.0, 11 + sang * 0.92, 18 + sang * 0.75], -1)
    return Image.fromarray(rgb.astype("uint8"), "RGB").convert("RGBA")


def lop_vien_toi() -> Image.Image:
    y, x = np.mgrid[0:H, 0:W]
    r = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.6)) ** 2)
    a = np.clip((r - 0.55) * 300, 0, 235)
    im = np.zeros((H, W, 4), "uint8")
    im[..., 3] = a.astype("uint8")
    return Image.fromarray(im, "RGBA")


def lop_hat(k):
    a = rng.integers(0, 2, (H // 2, W // 2), dtype="uint8") * rng.integers(0, 34, (H // 2, W // 2), dtype="uint8")
    im = np.zeros((H // 2, W // 2, 4), "uint8")
    im[..., :3] = 255 if k % 2 else 0
    im[..., 3] = a
    return Image.fromarray(im, "RGBA").resize((W, H), Image.NEAREST)


def tim_anh(thu_muc: Path, so: int):
    for duoi in ("png", "jpg", "jpeg", "webp"):
        p = thu_muc / f"canh-{so:02d}.{duoi}"
        if p.exists():
            return p
    return None


def anh_phu(p: Path) -> Image.Image:
    im = Image.open(p).convert("RGB")
    ti = max(W * 1.1 / im.width, H * 1.1 / im.height)
    im = im.resize((int(im.width * ti), int(im.height * ti)), Image.LANCZOS)
    x, y = (im.width - int(W * 1.1)) // 2, (im.height - int(H * 1.1)) // 2
    return toi_mau(im.crop((x, y, x + int(W * 1.1), y + int(H * 1.1))), 0.82)


def chu_vien(d, xy, s, f, fill, anchor="mm", vien=6):
    d.text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=vien, stroke_fill=(0, 0, 0))


def ve_phu_de(ai, text, nvs):
    nv = nvs[ai]
    f = font(62, "dam" if ai != "toi" else "vua")
    dong = xuong_dong(text, f, 930)
    nhan = nv.get("nhan")
    im = Image.new("RGBA", (W, len(dong) * 82 + (70 if nhan else 20)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = 10
    if nhan:
        chu_vien(d, (W / 2, y + 22), nhan, font(36, "dam"), tuple(nv["mau"]), vien=4)
        y += 56
    for s in dong:
        chu_vien(d, (W / 2, y + 38), s, f, tuple(nv["mau"]))
        y += 82
    return im


def ve_dau_trang(c, phan):
    im = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    chu_vien(d, (60, 120), c.get("noi", ""), font(38, "vua"), (225, 225, 230), anchor="lm", vien=4)
    d.rounded_rectangle((60, 40, 230, 88), 12, fill=(200, 30, 45))
    d.text((145, 64), f"PHẦN {phan}", font=font(30, "dam"), fill="white", anchor="mm")
    if c.get("pin") is not None:
        p = c["pin"]
        x0, y0 = W - 150, 100
        d.rounded_rectangle((x0, y0, x0 + 80, y0 + 40), 8, outline=(230, 230, 230), width=4)
        d.rectangle((x0 + 80, y0 + 12, x0 + 88, y0 + 28), fill=(230, 230, 230))
        d.rectangle((x0 + 7, y0 + 7, x0 + 7 + int(66 * p / 100) + 4, y0 + 33), fill=(255, 70, 70) if p <= 20 else "white")
        chu_vien(d, (x0 - 16, y0 + 20), f"{p}%", font(34, "dam"), (255, 110, 110) if p <= 20 else "white", anchor="rm", vien=3)
    return im


def ve_tieu_de(kb):
    im = Image.new("RGBA", (W, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    chu_vien(d, (W / 2, 120), "POV", font(70, "dam"), (255, 80, 90), vien=6)
    chu_vien(d, (W / 2, 240), kb["ten"].upper(), font(120, "hep"), "white", vien=10)
    chu_vien(d, (W / 2, 350), f"Phần {kb['phan']}", font(50, "vua"), (220, 220, 225), vien=5)
    return im


def ve_tin_nhan(l):
    im = Image.new("RGBA", (960, 230), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 959, 229), 36, fill=(235, 235, 240, 235))
    d.text((40, 48), l.get("tu", ""), font=font(38, "dam"), fill=(20, 20, 25), anchor="lm")
    d.text((920, 48), "bây giờ", font=font(30), fill=(110, 110, 120), anchor="rm")
    for i, s in enumerate(xuong_dong(l.get("noi_dung", ""), font(38), 880)[:3]):
        d.text((40, 105 + i * 48), s, font=font(38), fill=(30, 30, 35), anchor="lm")
    return im


def ve_goi_den(ten, nhip):
    im = Image.new("RGBA", (W, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((90, 0, W - 90, 690), 60, fill=(20, 22, 30, 225))
    d.ellipse((W / 2 - 90, 70, W / 2 + 90, 250), fill=(90, 95, 115))
    d.text((W / 2, 160), ten[:1], font=font(100, "dam"), fill="white", anchor="mm")
    d.text((W / 2, 330), ten, font=font(72, "dam"), fill="white", anchor="mm")
    d.text((W / 2, 410), "Cuộc gọi đến…", font=font(40), fill=(180, 180, 190, int(150 + 105 * nhip)), anchor="mm")
    for cx, mau_nut in ((W / 2 - 200, (235, 60, 60)), (W / 2 + 200, (50, 200, 90))):
        r = 70 + 6 * nhip * (cx > W / 2)
        d.ellipse((cx - r, 560 - r, cx + r, 560 + r), fill=mau_nut)
    return im


def ve_dang_goi(ten, giay):
    im = Image.new("RGBA", (520, 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 519, 89), 45, fill=(40, 170, 80, 235))
    d.text((260, 45), f"{ten}  ·  {giay // 60:02d}:{giay % 60:02d}", font=font(38, "dam"), fill="white", anchor="mm")
    return im


def ve_binh_chon(bc):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 170))
    d = ImageDraw.Draw(im)
    chu_vien(d, (W / 2, 560), bc["cau_hoi"], font(96, "hep"), "white", vien=8)
    for i, (k, mau_o) in enumerate((("a", (220, 50, 60)), ("b", (50, 110, 230)))):
        y = 760 + i * 260
        d.rounded_rectangle((90, y, W - 90, y + 210), 40, fill=(*mau_o, 235))
        d.text((190, y + 105), k.upper(), font=font(110, "dam"), fill="white", anchor="mm")
        for j, s in enumerate(xuong_dong(bc[k], font(50, "dam"), 700)[:2]):
            d.text((290, y + 105 + (j - (len(xuong_dong(bc[k], font(50, 'dam'), 700)[:2]) - 1) / 2) * 62), s,
                   font=font(50, "dam"), fill="white", anchor="lm")
    for j, s in enumerate(xuong_dong(bc["loi_nhac"], font(42, "vua"), 900)):
        chu_vien(d, (W / 2, 1330 + j * 58), s, font(42, "vua"), (240, 240, 240), vien=4)
    return im


def mo(im, a):
    if a >= 1:
        return im
    arr = np.asarray(im).copy()
    arr[..., 3] = (arr[..., 3] * max(0.0, a)).astype("uint8")
    return Image.fromarray(arr, "RGBA")


# ---------------------------------------------------------------- dựng
def dung(p_kb: Path, nhap=False):
    t0 = time.time()
    kb = json.loads(p_kb.read_text(encoding="utf-8"))
    ten = p_kb.stem
    cache = GOC / "tam" / "giong"
    cache.mkdir(parents=True, exist_ok=True)
    (GOC / "xuat").mkdir(exist_ok=True)
    thu_muc_anh = GOC / "anh" / ten
    thu_muc_anh.mkdir(parents=True, exist_ok=True)

    print("[1/3] Giọng đọc và âm thanh…")
    giong_tl, am_tl, phu_de, lop, canh, bc, tong = lap_dong_thoi_gian(kb, cache)
    wav = GOC / "tam" / f"{ten}.wav"
    tron_am(giong_tl, am_tl, tong, wav)
    print(f"  tổng {tong:.1f}s")

    print("[2/3] Chuẩn bị hình…")
    nvs = kb["nhan_vat"]
    thieu = []
    for i, c in enumerate(canh):
        p = tim_anh(thu_muc_anh, i + 1)
        c["_anh"] = anh_phu(p) if p else None
        c["_nen"] = None if p else nen_du_phong(c)
        c["_dau"] = ve_dau_trang(c, kb["phan"])
        if not p:
            thieu.append(i + 1)
    vien = lop_vien_toi()
    hat = [lop_hat(k) for k in range(4)]
    tieu_de = ve_tieu_de(kb)
    pd_img = [(bd, kt, ve_phu_de(ai, s, nvs)) for bd, kt, ai, s in phu_de]
    for l in lop:
        if l["loai"] == "tin_nhan":
            l["_img"] = ve_tin_nhan(l)
    bc_img = ve_binh_chon(bc) if bc else None
    ghi_chu = font(30)

    print("[3/3] Xuất video…")
    fps = 15 if nhap else FPS
    ra = GOC / "xuat" / f"{ten}{'-nhap' if nhap else ''}.mp4"
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
         "-i", "-", "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
         "-preset", "veryfast" if nhap else "medium", "-crf", "28" if nhap else "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(ra)], stdin=subprocess.PIPE)
    nen_cache = {}
    for k in range(int(tong * fps)):
        t = k / fps
        ci = next((i for i, c in enumerate(canh) if c["bd"] <= t < c["kt"]), len(canh) - 1)
        c = canh[ci]
        lt = (t - c["bd"]) / max(0.1, c["kt"] - c["bd"])
        chap_chon = 1.0 - (0.18 if rng.random() < 0.025 else 0) - 0.04 * math.sin(t * 9.1) * math.sin(t * 3.7)
        if c["_anh"] is not None:
            z = 1.0 + 0.08 * lt
            cw, ch_ = int(W * 1.1 / z), int(H * 1.1 / z)
            x0, y0 = (c["_anh"].width - cw) // 2, (c["_anh"].height - ch_) // 2
            khung = c["_anh"].crop((x0, y0, x0 + cw, y0 + ch_)).resize((W, H), Image.BILINEAR).convert("RGBA")
        else:
            if ci not in nen_cache:
                nen_cache[ci] = c["_nen"]
            khung = nen_cache[ci].copy()
        khung = toi_mau(khung.convert("RGB"), chap_chon).convert("RGBA")
        khung.alpha_composite(hat[k % 4])
        khung.alpha_composite(vien)
        d = ImageDraw.Draw(khung)
        if c["_anh"] is None and nhap:
            d.text((W / 2, 1180), f"[thiếu ảnh canh-{ci + 1:02d}]", font=ghi_chu, fill=(90, 90, 100), anchor="mm")
        # mở đầu: tiêu đề phim
        if t < 3.4:
            khung.alpha_composite(mo(tieu_de, 1 - ease((t - 2.6) / 0.8)), (0, 620))
        # đầu trang
        a_dau = ease((t - c["bd"]) / 0.5)
        khung.alpha_composite(mo(c["_dau"], a_dau), (0, 40))
        # lớp điện thoại
        for l in lop:
            if not (l["bd"] <= t < l["kt"]):
                continue
            if l["loai"] == "goi_den":
                nhip = 0.5 + 0.5 * math.sin((t - l["bd"]) * 8)
                khung.alpha_composite(mo(ve_goi_den(l["ten"], nhip), ease((t - l["bd"]) / 0.3)), (0, 520))
            elif l["loai"] == "dang_goi":
                khung.alpha_composite(ve_dang_goi(l["ten"], int(t - l["bd"])), ((W - 520) // 2, 250))
            elif l["loai"] == "tin_nhan":
                a = ease((t - l["bd"]) / 0.35)
                khung.alpha_composite(mo(l["_img"], a), (60, int(260 - (1 - a) * 80)))
        # phụ đề
        for bd, kt, img in pd_img:
            if bd <= t < kt + 0.05:
                khung.alpha_composite(img, (0, 1300))
                break
        # bình chọn
        if bc and t >= bc["bd"]:
            khung.alpha_composite(mo(bc_img, ease((t - bc["bd"]) / 0.6)))
        ff.stdin.write(khung.convert("RGB").tobytes())
    ff.stdin.close()
    ff.wait()
    if ff.returncode:
        sys.exit("ffmpeg lỗi")

    dang = kb.get("dang", {})
    (GOC / "xuat" / f"{ten}-dang.txt").write_text(
        f"{dang.get('tieu_de', '')}\n\n{dang.get('mo_ta', '')}\n\n{' '.join(dang.get('hashtag', []))}\n", encoding="utf-8")
    viet_prompt(kb, ten)
    print(f"Xong: {ra} ({tong:.1f}s) trong {time.time() - t0:.0f}s")
    if thieu:
        print(f"Cảnh chưa có ảnh: {thieu} → đặt vào {thu_muc_anh}/canh-XX.png (xem xuat/{ten}-prompt-anh.txt)")
    return ra


def viet_prompt(kb, ten):
    dong = [f"Prompt ảnh cho {kb['ten']} – Phần {kb['phan']} (khổ dọc 9:16, cùng một phong cách cho mọi cảnh)\n"]
    for i, c in enumerate(kb["canh"]):
        dong.append(f"canh-{i + 1:02d}  ({c.get('noi', '')})\n{c.get('hinh', '')}\n")
    p = GOC / "xuat" / f"{ten}-prompt-anh.txt"
    p.write_text("\n".join(dong), encoding="utf-8")
    return p


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="lenh", required=True)
    d = sp.add_parser("dung")
    d.add_argument("kich_ban")
    d.add_argument("--nhap", action="store_true")
    p = sp.add_parser("prompt")
    p.add_argument("kich_ban")
    a = ap.parse_args()
    kb_path = Path(a.kich_ban).resolve()
    if a.lenh == "dung":
        dung(kb_path, a.nhap)
    else:
        print(viet_prompt(json.loads(kb_path.read_text(encoding="utf-8")), kb_path.stem).read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
