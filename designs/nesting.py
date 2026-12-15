"""ترتيب القطع على الألواح (رفوف + دوران) وحساب الهالك.

الفكرة من برامج تحسين القص المفتوحة (opcut وغيرها): توزيع القطع على مقاس اللوح
مع سُمك القص (kerf)، وحساب نسبة الهالك الفعلية بدل التقدير.

اتجاه العرق: القطعة اللي ليها عرق (grain) ممنوع تتدور ٩٠ درجة، الدوران ١٨٠
درجة مش بيغيّر المقاس فمفيش تدوير خالص. القطعة اللي مالهاش عرق بتتدور عادي.

بواقي المخزون: القطع بتتحط في البواقي المتاحة الأول، والباقي بيتقص من ألواح جديدة.
"""
from dataclasses import dataclass, field


@dataclass
class Piece:
    name: str
    width_mm: int
    height_mm: int
    qty: int = 1
    grain: bool = False  # اتجاه عرق الخشب/اللامينيت في اتجاه الطول
    key: str = ""  # مفتاح يميّز النسخة الواحدة عن غيرها


@dataclass
class Placement:
    name: str
    x: int
    y: int
    w: int
    h: int
    rotated: bool = False
    key: str = ""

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


def _orient(w, h, sheet_w, sheet_h, grain=False):
    """يحط الضلع الأطول في اتجاه عرض اللوح، عشان صفوف القص تبقى أقل ارتفاعًا.

    اتجاه العرق: عرق اللوح بيمشي في اتجاه الطول (عرض اللوح)، والقطعة اللي
    ليها عرق لازم عرقها يفضل في نفس الاتجاه — يعني ضلعها الأطول على عرض
    اللوح. التدوير المسموح ليها ١٨٠ درجة بس، فلو ضلعها الأطول أطول من عرض
    اللوح ممنوع تلف ٩٠ درجة وبتتسجل «أكبر من اللوح».

    القطعة اللي مالهاش عرق بتلف عادي عشان تدخل.
    """
    rotated = False
    if w < h:
        w, h = h, w
        rotated = True
    if w > sheet_w:
        if grain:
            return w, h, rotated  # مش مسموح تقلب الاتجاه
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
        w, h, rotated = _orient(p.width_mm, p.height_mm, sheet_w, sheet_h, p.grain)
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
                current.placements.append(Placement(piece.name, row[2], row[0], w, h, rotated, piece.key))
                row[2] += w + kerf
                placed = True
                break
            # القطعة اللي مالهاش عرق تقدر تتلف ٩٠ درجة عشان تركب في الصف
            if (not piece.grain) and w <= row[1] and row[2] + h <= sheet_w:
                current.placements.append(Placement(piece.name, row[2], row[0], h, w, True, piece.key))
                row[2] += h + kerf
                placed = True
                break
        if placed:
            continue

        if y_cursor + h <= sheet_h:
            rows.append([y_cursor, h, w + kerf])
            current.placements.append(Placement(piece.name, 0, y_cursor, w, h, rotated, piece.key))
            y_cursor += h + kerf
        else:
            sheets.append(current)
            current = Sheet(len(sheets) + 1, sheet_w, sheet_h)
            rows = [[0, h, w + kerf]]
            current.placements.append(Placement(piece.name, 0, 0, w, h, rotated, piece.key))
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


@dataclass
class OffcutBin:
    """بقية لوح موجودة في المخزون (أو بقية متاحة للاستخدام)."""

    key: str
    width_mm: int
    height_mm: int


@dataclass
class OffcutUse:
    key: str
    width_mm: int
    height_mm: int
    placements: list = field(default_factory=list)

    @property
    def used_area(self):
        return sum(p.area for p in self.placements)


def _expand(pieces):
    out = []
    for p in pieces:
        for n in range(max(1, p.qty)):
            out.append(Piece(p.name, p.width_mm, p.height_mm, 1, p.grain, f"{p.name}|{n}"))
    return out


def _take_placed(pool, placements):
    """يشيل القطع اللي اتحطت من المخزون المتبقي (بالمقاس والاتجاه)."""
    remaining = list(pool)
    for placement in placements:
        for i, piece in enumerate(remaining):
            if placement.key and piece.key:
                if piece.key == placement.key:
                    remaining.pop(i)
                    break
                continue
            same = piece.width_mm == placement.w and piece.height_mm == placement.h
            swapped = piece.width_mm == placement.h and piece.height_mm == placement.w and not piece.grain
            if same or swapped:
                remaining.pop(i)
                break
    return remaining


def nest_with_offcuts(pieces, sheet_w=2440, sheet_h=1220, kerf=4, offcuts=()):
    """يستخدم بواقي المخزون الأول وبعدين ألواح جديدة.

    يرجع (الألواح الجديدة، البواقي اللي اتستخدمت، القطع الأكبر من اللوح).
    """
    pool = _expand(pieces)
    uses = []
    for offcut in sorted(offcuts, key=lambda o: o.width_mm * o.height_mm, reverse=True):
        if not pool:
            break
        sheets, _ = nest(pool, offcut.width_mm, offcut.height_mm, kerf)
        if not sheets or not sheets[0].placements:
            continue
        placements = sheets[0].placements
        uses.append(OffcutUse(offcut.key, offcut.width_mm, offcut.height_mm, placements))
        pool = _take_placed(pool, placements)

    sheets, too_big = nest(pool, sheet_w, sheet_h, kerf)
    return sheets, uses, too_big


def sheet_leftovers(sheet, min_width_mm=200, min_height_mm=200, kerf=4):
    """يرجع المستطيلات الفاضية في لوح بعد القص، اللي تستاهل تتحفظ كبقية."""
    rows = {}
    for p in sheet.placements:
        rows.setdefault(p.y, []).append(p)

    leftovers = []
    for y in sorted(rows):
        placed = sorted(rows[y], key=lambda p: p.x)
        row_height = max(p.h for p in placed)
        last = placed[-1]
        space_w = sheet.width_mm - (last.x + last.w)
        if space_w >= min_width_mm and row_height >= min_height_mm:
            leftovers.append((space_w, row_height))
        # الفراغ اللي فوق القطع الأقصر في نفس الصف (صف فيه قطعة عالية وقطع واطية)
        for p in placed:
            gap_h = row_height - p.h
            if gap_h >= min_height_mm and p.w >= min_width_mm:
                leftovers.append((p.w, gap_h))

    if rows:
        bottom = max(p.y + p.h for p in sheet.placements) + kerf
        space_h = sheet.height_mm - bottom
        if space_h >= min_height_mm and sheet.width_mm >= min_width_mm:
            leftovers.append((sheet.width_mm, space_h))

    return leftovers
