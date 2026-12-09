"""Deterministic Arabic natural-language registration parser.

No AI, no network. Uses normalisation, regex and keyword detection. It never
guesses: anything ambiguous is left empty and reported in ``missing`` so the
UI can ask the user to confirm/complete it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

from app.core import pricing
from app.models.subscription import DocumentationType

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
TATWEEL = "\u0640"

LETTERS = r"\u0621-\u064A\u06A4\u06A9\u06CC\u200C"
NAME_RE = rf"[{LETTERS}]+(?:[ \u00A0]+[{LETTERS}]+)*"

STOPWORDS = {
    "بناء", "بناءً", "بناءا", "على", "علي", "طلب", "تسجل", "تُسجّل", "تسجّل",
    "يسجل", "سجل", "بتسجلو", "بتسجله", "بتسجيل", "بقيمة", "بسعر", "شامل",
    "اشتراك", "إشتراك", "االشتراك", "الاشتراك", "سنة", "سنه", "شهور", "شهر",
    "أشهر", "اشهر", "قيمة", "شيكل", "شيقل", "شيكلاً", "شيقلاً", "للتوثيق",
    "توثيق", "تم", "تفعيل", "تفعيله", "كمان", "من", "حساب", "الحساب",
    "المسجل", "عليه", "باسم", "ضمن", "فقط", "الجديد", "جديد", "تنشيط",
    "سبيس", "تڤ", "tv", "space", "و", "ثم", "عبارة", "عن", "هو", "هي",
    "علىحساب", "الموزع", "الموزّع", "موزع", "موزّع", "بقيمه",
}


@dataclass
class ParsedResult:
    raw: str = ""
    subscriber_name: Optional[str] = None
    duration_months: Optional[int] = None
    distributor_id: Optional[int] = None
    distributor_name: Optional[str] = None
    distributor_candidate: Optional[str] = None
    requesting_person: Optional[str] = None
    documentation_type: Optional[str] = None
    price_detected: Optional[int] = None
    warnings: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)

    @property
    def is_complete(self) -> bool:
        return not self.missing


def normalize(text: str) -> str:
    """Light normalisation for parsing while preserving name letter forms."""
    t = (text or "").translate(ARABIC_DIGITS)
    t = DIACRITICS.sub("", t)
    t = t.replace(TATWEEL, "")
    t = re.sub(r"[ \t\r\n]+", " ", t)
    return t.strip()


def fold_match(text: str) -> str:
    """Aggressive folding used only for comparing names (never for display)."""
    t = normalize(text)
    t = (
        t.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ة", "ه")
        .replace("ى", "ي")
    )
    return t


def _clean_name(raw: str) -> str:
    raw = re.sub(r"[.,،؛;:!?؟\"'()\[\]/\\]", " ", raw or "")
    words = raw.split()
    kept: List[str] = []
    for w in words:
        low = w.lower()
        if low in STOPWORDS:
            break
        if re.fullmatch(r"\d+", w):
            break
        if not re.search(rf"[{LETTERS}]", w):
            break
        kept.append(w)
    return " ".join(kept).strip()


def _mask_spans(text: str, spans: Sequence[Tuple[int, int]]) -> str:
    chars = list(text)
    for start, end in spans:
        for i in range(start, min(end, len(chars))):
            chars[i] = "#"
    return "".join(chars)


def _find_requesting(text: str) -> Tuple[Optional[str], List[Tuple[int, int]]]:
    spans: List[Tuple[int, int]] = []
    result: Optional[str] = None
    patterns = [
        rf"(?:على|علي)\s*طلب\s+(?P<n>{NAME_RE})",
        rf"بطلب\s*(?:من)?\s+(?P<n>{NAME_RE})",
    ]
    for pat in patterns:
        for m in re.finditer(pat, text):
            name = _clean_name(m.group("n"))
            spans.append(m.span())
            if name and result is None:
                result = name
    return result, spans


def _find_distributor(
    masked: str, distributors: Sequence[Tuple[int, str]]
) -> Tuple[Optional[str], Optional[int], Optional[str], List[Tuple[int, int]]]:
    spans: List[Tuple[int, int]] = []
    candidate: Optional[str] = None
    patterns = [
        rf"الحساب\s*المسجل\s*عليه\s*:?\s*(?P<n>{NAME_RE})",
        rf"على\s*حساب\s+(?P<n>{NAME_RE})",
        rf"(?:تُسجل|تسجل|تسجّل|يسجل|سجل|بتسجلو|بتسجله|تسجيل)\b[^،.]*?على\s+(?P<n>{NAME_RE})",
        rf"باسم\s+(?P<n>{NAME_RE})",
        rf"على\s+(?!طلب)(?P<n>{NAME_RE})",
    ]
    for pat in patterns:
        for m in re.finditer(pat, masked):
            name = _clean_name(m.group("n"))
            if name:
                spans.append(m.span())
                if candidate is None:
                    candidate = name
        if candidate:
            break

    if candidate is None:
        return None, None, None, spans

    # Match against the known distributor list.
    norm_candidate = fold_match(candidate)
    best_id: Optional[int] = None
    best_name: Optional[str] = None
    partial: List[Tuple[int, str]] = []
    for dist_id, dist_name in distributors:
        ndn = fold_match(dist_name)
        if ndn == norm_candidate:
            best_id, best_name = dist_id, dist_name
            break
        if ndn in norm_candidate.split() or norm_candidate.split()[:1] == [ndn]:
            partial.append((dist_id, dist_name))
        elif ndn in norm_candidate or norm_candidate in ndn:
            partial.append((dist_id, dist_name))
    if best_id is None and len(partial) == 1:
        best_id, best_name = partial[0]
    return best_name, best_id, candidate, spans


def _find_duration(text: str) -> Tuple[Optional[int], Optional[int]]:
    """Return (duration_months, price_detected)."""
    price_matches = re.findall(r"(\d{1,3})\s*(?:شيكل|شيقل|₪|ils|ش\.?ج|ج\.?م)", text, re.IGNORECASE)
    price = int(price_matches[-1]) if price_matches else None

    duration: Optional[int] = None
    # Explicit month numbers, e.g. "6 شهور", "12 شهر".
    for m in re.finditer(r"(\d{1,2})\s*(?:شهور|شهر|أشهر|اشهر)", text):
        num = int(m.group(1))
        if num in (6, 12):
            duration = num
            break
        if num == 1:
            duration = 12
    if duration is None:
        if re.search(r"نصف\s*(?:سنة|سنه)|نصف\s*سنوية|ستة\s*أشهر|ست[\s]*أشهر|ست\s*شهور|٦\s*شهور", text):
            duration = 6
    if duration is None:
        if re.search(r"(?<!نصف\s)(?<!نصف)(?:سنة|سنه|سنوية|عام|عاماً|سنويا|كاملة|كامل)", text):
            # A bare year word, but avoid matching "نصف سنة".
            if not re.search(r"نصف\s*(?:سنة|سنه)", text):
                duration = 12
    # Infer from an explicit fixed price only if duration still unknown.
    if duration is None and price in (50, 90):
        duration = 6 if price == 50 else 12
    if duration is not None:
        # Validate through the pricing engine; ignore invalid.
        try:
            duration = pricing.validate_duration(duration)
        except Exception:
            duration = None
    return duration, price


def _find_documentation_type(text: str) -> Optional[str]:
    if re.search(r"تم\s*تفعيل|تفعيل|للتوثيق|توثيق|تنشيط|فُعّل|فعل", text):
        return DocumentationType.ACTIVATION.value
    if re.search(r"اشتراك\s*جديد|تسجيل\s*جديد|كمان\s*اشتراك|اشتراك\s*لكمان", text):
        return DocumentationType.NEW_REGISTRATION.value
    return None


def _find_subscriber(masked: str) -> Optional[str]:
    patterns = [
        rf"للمشتركه?\s+(?P<n>{NAME_RE})",
        rf"(?<![{LETTERS}])ل(?:ـ)?\s+(?P<n>{NAME_RE})",
        rf"اشتراك[^،.#]*?[ \u00A0]ل(?P<n>{NAME_RE})",
    ]
    for pat in patterns:
        for m in re.finditer(pat, masked):
            name = _clean_name(m.group("n"))
            if name and len(name) >= 2:
                return name
    return None


def extract(text: str, distributors: Sequence[Tuple[int, str]] = ()) -> ParsedResult:
    raw = text or ""
    norm = normalize(raw)
    result = ParsedResult(raw=raw)
    if not norm:
        result.missing = ["اسم المشترك", "مدة الاشتراك", "الحساب المسجل عليه"]
        return result

    # Requesting person first and mask it so its words aren't misread.
    requesting, req_spans = _find_requesting(norm)
    masked = _mask_spans(norm, req_spans)

    dist_name, dist_id, dist_candidate, dist_spans = _find_distributor(masked, distributors)
    masked = _mask_spans(masked, dist_spans)

    duration, price = _find_duration(norm)
    doc_type = _find_documentation_type(norm)
    subscriber = _find_subscriber(masked)

    result.subscriber_name = subscriber
    result.duration_months = duration
    result.distributor_name = dist_name
    result.distributor_id = dist_id
    result.distributor_candidate = dist_candidate
    result.requesting_person = requesting
    result.documentation_type = doc_type
    result.price_detected = price

    if dist_candidate and dist_id is None:
        result.warnings.append(
            f"الموزّع «{dist_candidate}» غير مطابق لقائمة الموزعين — يرجى التأكيد."
        )

    missing: List[str] = []
    if not subscriber:
        missing.append("اسم المشترك")
    if duration is None:
        missing.append("مدة الاشتراك")
    if dist_id is None:
        missing.append("الحساب المسجل عليه")
    result.missing = missing
    return result


__all__ = ["ParsedResult", "extract", "normalize"]
