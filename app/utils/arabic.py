"""Arabic text shaping (RTL) and number-to-words helpers."""
from __future__ import annotations

import arabic_reshaper
from bidi.algorithm import get_display

_reshaper = arabic_reshaper.ArabicReshaper(
    configuration={"delete_harakat": False, "support_ligatures": True}
)


def shape(text: str) -> str:
    """Return a display-ready (reshaped + bidi reordered) string for anchors."""
    if not text:
        return ""
    reshaped = _reshaper.reshape(str(text))
    return get_display(reshaped)


# --- number to Arabic words -------------------------------------------------

_ONES = ["", "واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة"]
_TEENS = [
    "عشرة", "أحد عشر", "اثنا عشر", "ثلاثة عشر", "أربعة عشر",
    "خمسة عشر", "ستة عشر", "سبعة عشر", "ثمانية عشر", "تسعة عشر",
]
_TENS = ["", "", "عشرون", "ثلاثون", "أربعون", "خمسون", "ستون", "سبعون", "ثمانون", "تسعون"]
_HUNDREDS = ["", "مئة", "مئتان", "ثلاثمئة", "أربعمئة", "خمسمئة", "ستمئة", "سبعمئة", "ثمانمئة", "تسعمئة"]


def _below_1000(n: int) -> str:
    parts: list[str] = []
    h, rest = divmod(n, 100)
    if h:
        parts.append(_HUNDREDS[h])
    if 10 <= rest <= 19:
        parts.append(_TEENS[rest - 10])
    else:
        t, o = divmod(rest, 10)
        sub: list[str] = []
        if o:
            sub.append(_ONES[o])
        if t:
            sub.append(_TENS[t])
        if sub:
            parts.append(" و".join(sub))
    return " و".join(p for p in parts if p)


_SCALES = [
    ("", "", ""),                       # units
    ("ألف", "ألفان", "آلاف"),           # thousands
    ("مليون", "مليونان", "ملايين"),      # millions
    ("مليار", "ملياران", "مليارات"),     # billions
]


def int_to_arabic_words(n: int) -> str:
    if n == 0:
        return "صفر"
    if n < 0:
        return "سالب " + int_to_arabic_words(-n)

    groups: list[int] = []
    while n > 0:
        n, rem = divmod(n, 1000)
        groups.append(rem)

    chunks: list[str] = []
    for idx in range(len(groups) - 1, -1, -1):
        g = groups[idx]
        if g == 0:
            continue
        singular, dual, plural = _SCALES[idx] if idx < len(_SCALES) else ("", "", "")
        if idx == 0:
            chunk = _below_1000(g)
        elif g == 1:
            chunk = singular
        elif g == 2:
            chunk = dual
        elif 3 <= g <= 10:
            chunk = _below_1000(g) + " " + plural
        else:
            chunk = _below_1000(g) + " " + singular
        chunks.append(chunk)

    return " و".join(chunks)


def amount_to_arabic_words(amount: float) -> str:
    """Format an integer amount as e.g. 'خمسون شيكلاً فقط لا غير.'"""
    whole = int(round(amount))
    words = int_to_arabic_words(whole)
    if whole == 1:
        currency = "شيكل"
    elif whole == 2:
        currency = "شيكلان"
    elif 3 <= whole <= 10:
        currency = "شيكلات"
    else:
        currency = "شيكلاً"
    return f"{words} {currency} فقط لا غير."
