"""Hàm dùng chung cho pov.py: font, ngắt dòng, phụ đề, giọng đọc VieNeu (tách từ công cụ Shorts cũ)."""
import hashlib
import math
import re
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import ImageFont

SR = 48000
HN = "/System/Library/Fonts/HelveticaNeue.ttc"
MONO = "/System/Library/Fonts/SFNSMono.ttf"
_font_cache = {}
_tts = None


def font(co: int, kieu: str = "thuong") -> ImageFont.FreeTypeFont:
    chi_so = {"thuong": 0, "dam": 1, "vua": 10, "hep": 4, "mong": 7}
    k = (co, kieu)
    if k not in _font_cache:
        if kieu == "mono":
            _font_cache[k] = ImageFont.truetype(MONO, co)
        else:
            _font_cache[k] = ImageFont.truetype(HN, co, index=chi_so[kieu])
    return _font_cache[k]


def dai(text, f):
    return f.getlength(text)


def xuong_dong(text: str, f, rong: int) -> list[str]:
    dong, hien = [], ""
    for tu in text.split():
        thu = (hien + " " + tu).strip()
        if dai(thu, f) <= rong or not hien:
            hien = thu
        else:
            dong.append(hien)
            hien = tu
    if hien:
        dong.append(hien)
    return dong


def ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def chia_phu_de(text: str, toi_da_tu: int = 8) -> list[str]:
    cau = [s.strip() for s in re.split(r"(?<=[.,!?;:…])\s+", text) if s.strip()]
    kq = []
    for c in cau:
        tu = c.split()
        so_phan = math.ceil(len(tu) / toi_da_tu)
        co = math.ceil(len(tu) / so_phan)
        for i in range(0, len(tu), co):
            kq.append(" ".join(tu[i:i + co]))
    # gộp mẩu quá ngắn (ví dụ "Ba.") vào mẩu sau
    gop = []
    for p in kq:
        if gop and len(gop[-1].split()) < 3 and len(gop[-1].split()) + len(p.split()) <= toi_da_tu + 2:
            gop[-1] = gop[-1] + " " + p
        else:
            gop.append(p)
    return gop


def _tao_giong_goc(text: str, giong: str, thu_muc: Path) -> Path:
    global _tts
    khoa = hashlib.sha1(f"{giong}|{text}".encode()).hexdigest()[:16]
    p = thu_muc / f"{khoa}.wav"
    if p.exists():
        return p
    if _tts is None:
        print("  · nạp mô hình giọng VieNeu (lần đầu ~40 giây)…")
        from vieneu import Vieneu
        _tts = Vieneu()
    a = _tts.infer(text, voice=giong)
    _tts.save(a, str(p))
    return p


def doc_wav(p: Path) -> np.ndarray:
    a, sr = sf.read(str(p), dtype="float32", always_2d=False)
    if a.ndim > 1:
        a = a.mean(axis=1)
    if sr != SR:
        x = np.linspace(0, len(a), int(len(a) * SR / sr), endpoint=False)
        a = np.interp(x, np.arange(len(a)), a).astype("float32")
    # cắt bớt khoảng lặng đầu/cuối
    nguong = 0.01
    idx = np.where(np.abs(a) > nguong)[0]
    if len(idx):
        a = a[max(0, idx[0] - int(0.03 * SR)): idx[-1] + int(0.08 * SR)]
    return a
