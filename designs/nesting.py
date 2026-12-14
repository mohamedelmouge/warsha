"""ترتيب القطع على الألواح (رفوف + دوران) وحساب الهالك.

الفكرة من برامج تحسين القص المفتوحة (opcut وغيرها): توزيع القطع على مقاس اللوح
مع سُمك القص (kerf)، وحساب نسبة الهالك الفعلية بدل التقدير.

حدود النسخة الحالية: مفيش تثبيت اتجاه العرق (grain)، ومفيش قص بزاوية.
"""
from dataclasses import dataclass, field


@dataclass
class Piece:
    name: str
    width_mm: int
    height_mm: int
    qty: int = 1


@dataclass
class Placement:
    name: str
    x: int
    y: int
    w: int
    h: int
    rotated: bool = False

    @property
    def area(self):
        return self.w * self.h


@dataclass
class Sheet:
    index: int
    width_mm: int
    height_mm: int
    placements: list = field(default_factory=list)

    @property
    def used_area(self):
        return sum(p.area for p in self.placements)

    @property
    def area(self):
        return self.width_mm * self.height_mm

    @property
    def waste_ratio(self):
        if not self.area:
            return 0.0
        return 1 - self.used_area / self.area


def _orient(w, h, sheet_w, sheet_h):
    """يحط الضلع الأطول في اتجاه عرض اللوح، عشان صفوف القص تبقى أقل ارتفاعًا."""
    rotated = False
    if w < h:
        w, h = h, w
        rotated = True
    if w > sheet_w:
        w, h = h, w
        rotated = not rotated
    if w > sheet_w or h > sheet_h:
        return w, h, rotated  # هيتسجل كقطعة أكبر من اللوح
    return w, h, rotated


def nest(pieces, sheet_w=2440, sheet_h=1220, kerf=4):
    """يرجع (الألواح، القطع اللي مقاسها أكبر من اللوح)."""
    items = []
    for p in pieces:
        for _ in range(max(1, p.qty)):
            items.append(p)

    prepared = []
    too_big = []
    for p in items:
        w, h, rotated = _orient(p.width_mm, p.height_mm, sheet_w, sheet_h)
        if w > sheet_w or h > sheet_h:
            too_big.append(p)
        else:
            prepared.append((p, w, h, rotated))
    prepared.sort(key=lambda t: (t[2], t[1]), reverse=True)  # الأعلى أولاً ثم الأعرض

    sheets = []
    current = Sheet(1, sheet_w, sheet_h)
    rows = []  # [y, height, cursor_x]
    y_cursor = 0

    for piece, w, h, rotated in prepared:
        placed = False
        for row in rows:
            if h <= row[1] and row[2] + w <= sheet_w:
                current.placements.append(Placement(piece.name, row[2], row[0], w, h, rotated))
                row[2] += w + kerf
                placed = True
                break
        if placed:
            continue

        if y_cursor + h <= sheet_h:
            rows.append([y_cursor, h, w + kerf])
            current.placements.append(Placement(piece.name, 0, y_cursor, w, h, rotated))
            y_cursor += h + kerf
        else:
            sheets.append(current)
            current = Sheet(len(sheets) + 1, sheet_w, sheet_h)
            rows = [[0, h, w + kerf]]
            current.placements.append(Placement(piece.name, 0, 0, w, h, rotated))
            y_cursor = h + kerf

    if current.placements:
        sheets.append(current)
    return sheets, too_big


def summary(sheets, too_big=()):
    used = sum(s.used_area for s in sheets)
    total = sum(s.area for s in sheets)
    return {
        "sheets": len(sheets),
        "used_m2": round(used / 1_000_000, 3),
        "bought_m2": round(total / 1_000_000, 3),
        "waste_percent": round((1 - used / total) * 100, 1) if total else 0.0,
        "too_big": list(too_big),
    }
