"""حساب شبابيك وأبواب الألوميتال: التخصيمة، القص، الزجاج، الإكسسوار، والسعر.

الألوميتال بيفرق عن UPVC في حاجتين لازم الحساب يعرفهم:

- **مفيش لحام حراري**: الحلق والدرفة بيتقصوا بالمقاس النهائي بالظبط، والتجميع
  بكورنر (زاوية تجميع) ومسامير. يعني مفيش «زيادة لحام» على طول القص.
- **القطاع بيتشترى بالمتر أو بالكيلو**: بعض الموردين بيسعّروا الكيلو، فسعر المتر
  = وزن المتر × سعر الكيلو، والوزن الإجمالي بيتعرض في الحساب.

القواعد هنا هي نفس فكرة «التخصيمة» في برامج الورش المصرية: جدول خصومات ثابت لكل
نظام ولكل نوع فتح، بيتظبط من كتالوج المصنّع (حلق، مجرى، تشابك، بيد).

الوحدة بايثون خالص من غير Django عشان تتختبر لوحدها.
"""
from dataclasses import dataclass, field
from decimal import Decimal

from .bars import BarPiece, cut_bars
from .calc import Calc, CostLine, GlassPart, Hw, LinearPart, _apply_color, money, q2

D = Decimal

FRAME = "frame"
SASH = "sash"
TRACK = "track"
INTERLOCK = "interlock"
MULLION = "mullion"
BEAD = "bead"

PROFILE_LABELS = {
    FRAME: "حلق",
    SASH: "درفة",
    TRACK: "مجرى",
    INTERLOCK: "قائم تشابك",
    MULLION: "قائم/عارضة",
    BEAD: "بيد زجاج",
}

PROFILE_ORDER = (FRAME, SASH, TRACK, INTERLOCK, MULLION, BEAD)

SUPPORTED_OPENINGS = ("fixed", "casement", "tilt_turn", "door", "sliding", "double")


@dataclass(frozen=True)
class AluRules:
    """تخصيمة نظام ألوميتال لنوع منتج واحد — كل رقم جاي من صف CutRule في الداتا بيز."""

    name: str
    depth_mm: int
    bar_length_mm: int
    frame_sightline_mm: int
    track_mm: int
    mullion_mm: int
    sash_overlap_mm: int  # زيادة الدرفة عن الفتحة (الإجمالي)
    glass_sash_deduction_mm: int
    glass_fixed_deduction_mm: int
    bead_sash_deduction_mm: int
    sliding_sash_width_deduction_mm: int
    sliding_sash_height_deduction_mm: int
    interlock_overlap_mm: int
    corner_cleats_per_corner: int


@dataclass
class CutPiece:
    """قطعة قطاع ألوميتال بالطول اللي بيتقص فعلاً (من غير زيادة لحام)."""

    kind: str
    label: str
    length_mm: int
    qty: int = 1

    @property
    def metres(self):
        return D(self.length_mm) * D(self.qty) / D(1000)


@dataclass
class Pane:
    label: str
    width_mm: int
    height_mm: int
    opens: bool = False


@dataclass
class Layout:
    rules: AluRules
    width_mm: int = 0
    height_mm: int = 0
    opening: str = "fixed"
    pieces: list = field(default_factory=list)
    panes: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def metres(self, kind):
        return sum((p.metres for p in self.pieces if p.kind == kind), D("0"))

    def total_metres(self):
        return sum((p.metres for p in self.pieces), D("0"))

    @property
    def area_m2(self):
        return D(self.width_mm) * D(self.height_mm) / D(1_000_000)

    @property
    def sashes(self):
        return [p for p in self.panes if p.opens]

    def glass_area_m2(self):
        return sum((D(p.width_mm) * D(p.height_mm) / D(1_000_000) for p in self.panes), D("0"))

    def glazing_perimeter_m(self):
        return sum((D(2 * (p.width_mm + p.height_mm)) / D(1000) for p in self.panes), D("0"))

    def sash_perimeter_m(self):
        return sum((D(2 * (p.width_mm + p.height_mm)) / D(1000) for p in self.sashes), D("0"))

    def weight_kg(self, profiles):
        """وزن القطاعات: مجموع أمتار كل قطاع × وزن متره (للتسعير بالكيلو وللمراجعة)."""
        total = D("0")
        for kind in PROFILE_ORDER:
            metres = self.metres(kind)
            entry = profiles.get(kind)
            if metres <= 0 or not entry:
                continue
            weight = entry[2] if len(entry) > 2 else D("0")
            total += metres * D(weight or 0)
        return total


def _piece(lay, kind, label, length_mm, qty):
    length_mm = int(round(length_mm))
    if length_mm <= 0 or qty <= 0:
        return
    lay.pieces.append(CutPiece(kind, label, length_mm, int(qty)))


def layout(
    rules: AluRules,
    width_mm: int,
    height_mm: int,
    opening: str = "fixed",
    cols: int = 1,
    rows: int = 1,
    fixed_panes: int = 0,
    leaves: int = 2,
) -> Layout:
    """يرجع قطع الألوميتال والزجاج لشباك/باب واحد حسب تخصيمة النظام."""
    lay = Layout(rules=rules, width_mm=int(width_mm), height_mm=int(height_mm), opening=opening)
    w, h = lay.width_mm, lay.height_mm
    sight = rules.frame_sightline_mm
    inner_w = w - 2 * sight
    inner_h = h - 2 * sight
    if inner_w <= 0 or inner_h <= 0:
        lay.warnings.append("المقاس أصغر من الحلق نفسه. كبّر المقاس أو صغّر عرض القطاع.")
        return lay
    if opening not in SUPPORTED_OPENINGS:
        lay.warnings.append("نوع الفتح ده لسه مش محسوب بالتفصيل في الألوميتال.")

    cols = max(1, int(cols))
    rows = max(1, int(rows))

    # ===== السحاب: الدرفة بتتحسب من الحلق على عدد الدرف + نقاط التشابك =====
    if opening == "sliding":
        leaves = max(2, int(leaves or 2))
        _piece(lay, FRAME, "حلق أفقي", w, 2)
        _piece(lay, FRAME, "حلق رأسي", h, 2)
        _piece(lay, TRACK, "مجرى علوي", w, 1)
        _piece(lay, TRACK, "مجرى سفلي", w, 1)
        interlock_points = leaves - 1
        sash_w = (w - rules.sliding_sash_width_deduction_mm
                  + interlock_points * rules.interlock_overlap_mm) / leaves
        sash_h = h - rules.sliding_sash_height_deduction_mm
        if sash_w < 200 or sash_h < 200:
            lay.warnings.append("عدد الدرف كبير على المقاس: الدرفة أقل من 200 مم.")
        for idx in range(1, leaves + 1):
            sw, sh = int(sash_w), int(sash_h)
            _piece(lay, SASH, f"درفة {idx} أفقية", sw, 2)
            _piece(lay, SASH, f"درفة {idx} رأسية", sh, 1)
            _piece(lay, INTERLOCK, f"تشابك درفة {idx}", sh, 1)
            glass_w = sw - rules.glass_sash_deduction_mm
            glass_h = sh - rules.glass_sash_deduction_mm
            lay.panes.append(Pane(f"زجاج درفة {idx}", glass_w, glass_h, opens=True))
            bead_w = glass_w + rules.bead_sash_deduction_mm
            bead_h = glass_h + rules.bead_sash_deduction_mm
            _piece(lay, BEAD, f"بيد درفة {idx} أفقي", bead_w, 2)
            _piece(lay, BEAD, f"بيد درفة {idx} رأسي", bead_h, 2)
        return lay

    # الحلق: قطعتين بالعرض وقطعتين بالارتفاع، بكورنر مش بلحام
    _piece(lay, FRAME, "حلق أفقي", w, 2)
    _piece(lay, FRAME, "حلق رأسي", h, 2)
    if cols > 1:
        _piece(lay, MULLION, "قائم داخلي", inner_h, cols - 1)
    if rows > 1:
        _piece(lay, MULLION, "عارضة داخلية", inner_w, rows - 1)

    pane_w = (inner_w - (cols - 1) * rules.mullion_mm) / cols
    pane_h = (inner_h - (rows - 1) * rules.mullion_mm) / rows
    if pane_w < 200 or pane_h < 200:
        lay.warnings.append("عدد الضلف/الأعمدة كبير على المقاس: الفتحة أقل من 200 مم.")

    opens = opening in ("casement", "tilt_turn", "door", "double")
    total = cols * rows
    fixed = max(0, min(int(fixed_panes), total))
    idx = 0
    for _r in range(rows):
        for _c in range(cols):
            idx += 1
            pw, ph = int(pane_w), int(pane_h)
            is_open = opens and idx > fixed
            if not is_open:
                glass_w = pw - rules.glass_fixed_deduction_mm
                glass_h = ph - rules.glass_fixed_deduction_mm
                lay.panes.append(Pane(f"زجاج ثابت {idx}", glass_w, glass_h, opens=False))
                _piece(lay, BEAD, f"بيد ثابت {idx} أفقي", pw, 2)
                _piece(lay, BEAD, f"بيد ثابت {idx} رأسي", ph, 2)
                continue

            sash_w = pw + rules.sash_overlap_mm
            sash_h = ph + rules.sash_overlap_mm
            _piece(lay, SASH, f"درفة {idx} أفقية", sash_w, 2)
            _piece(lay, SASH, f"درفة {idx} رأسية", sash_h, 2)
            glass_w = sash_w - rules.glass_sash_deduction_mm
            glass_h = sash_h - rules.glass_sash_deduction_mm
            lay.panes.append(Pane(f"زجاج درفة {idx}", glass_w, glass_h, opens=True))
            bead_w = sash_w - rules.bead_sash_deduction_mm
            bead_h = sash_h - rules.bead_sash_deduction_mm
            _piece(lay, BEAD, f"بيد درفة {idx} أفقي", bead_w, 2)
            _piece(lay, BEAD, f"بيد درفة {idx} رأسي", bead_h, 2)

    return lay


@dataclass
class Prices:
    """أسعار نظام الألوميتال: قطاعات (اسم، سعر المتر، وزن المتر)، زجاج، جوان، إكسسوار."""

    profiles: dict = field(default_factory=dict)
    glass: tuple | None = None
    gaskets: dict = field(default_factory=dict)
    hardware: dict = field(default_factory=dict)
    labor_rate: D = D("0")
    margin_percent: D = D("0")
    color: tuple | None = None  # (اسم اللون، نسبة فرق السعر)


def _hw_line(prices, calc, role, qty, label=None):
    if qty <= 0:
        return None
    item = prices.hardware.get(role)
    if not item:
        calc.warnings.append(f"مفيش إكسسوار مسجل للدور «{role}» — السعر ناقص.")
        return None
    return CostLine(label or item.name, q2(qty), item.unit, money(item.price))


def price(lay: Layout, prices: Prices, kind="window"):
    """يبني Calc كامل للألوميتال: قطاعات + هالك + زجاج + جوان + إكسسوار + مصنعية + هامش."""
    calc = Calc(kind=kind)
    rules = lay.rules
    calc.warnings.extend(lay.warnings)

    profiles_total = D("0")
    for profile_kind in PROFILE_ORDER:
        metres = lay.metres(profile_kind)
        if metres <= 0:
            continue
        entry = prices.profiles.get(profile_kind)
        if not entry:
            calc.warnings.append(f"مفيش سعر مسجل لـ{PROFILE_LABELS[profile_kind]} في النظام ده.")
            continue
        name, price_m = entry[0], entry[1]
        label = PROFILE_LABELS[profile_kind]
        calc.cost_lines.append(CostLine(f"{label} — {name}", q2(metres), "م.ط", money(price_m)))
        profiles_total += metres * D(price_m)

        pieces = [BarPiece(p.label, p.length_mm, p.qty) for p in lay.pieces if p.kind == profile_kind]
        plan = cut_bars(pieces, stock_length_mm=rules.bar_length_mm)
        lost_m = D(plan.lost_mm) / D(1000)
        if lost_m > 0:
            calc.cost_lines.append(CostLine(
                f"هالك {label} ({round(plan.waste_ratio * 100, 1)}%)",
                q2(lost_m), "م.ط", money(price_m),
            ))
        calc.linear.extend(
            LinearPart(p.label, p.length_mm, p.qty, name)
            for p in lay.pieces if p.kind == profile_kind
        )

    calc.weight_kg = q2(lay.weight_kg(prices.profiles))
    _apply_color(calc, profiles_total, prices.color)

    glass_area = lay.glass_area_m2()
    if glass_area > 0:
        if prices.glass:
            name, glass_price = prices.glass
            calc.cost_lines.append(CostLine(f"زجاج — {name}", q2(glass_area), "م²", money(glass_price)))
            for pane in lay.panes:
                calc.glass.append(GlassPart(pane.label, pane.width_mm, pane.height_mm, 1, name))
        else:
            calc.warnings.append("مفيش زجاج مسجل للقطعة.")

    glazing_m = lay.glazing_perimeter_m()
    if glazing_m > 0 and prices.gaskets.get("glazing"):
        name, gasket_price = prices.gaskets["glazing"]
        calc.cost_lines.append(CostLine(f"جوان زجاج — {name}", q2(glazing_m), "م.ط", money(gasket_price)))

    sashes = len(lay.sashes)
    corners = 4 * (1 + sashes) * max(1, rules.corner_cleats_per_corner)
    wool_m = lay.sash_perimeter_m()
    hw_lines = [
        _hw_line(prices, calc, "corner", corners),
        _hw_line(prices, calc, "wool", wool_m) if wool_m > 0 else None,
    ]
    if sashes:
        if lay.opening == "sliding":
            hw_lines += [
                _hw_line(prices, calc, "roller", 2 * sashes),
                _hw_line(prices, calc, "handle", sashes),
                _hw_line(prices, calc, "lock", sashes) if kind == "door" else None,
            ]
        else:
            hinges = 3 * sashes if (lay.opening in ("door", "double", "tilt_turn") or kind == "door") else 2 * sashes
            hw_lines += [
                _hw_line(prices, calc, "hinge", hinges),
                _hw_line(prices, calc, "handle", sashes),
                _hw_line(prices, calc, "espag", sashes) if kind != "door" else None,
                _hw_line(prices, calc, "lock", sashes) if kind == "door" else None,
            ]
    calc.hardware = [line for line in hw_lines if line]
    for line in calc.hardware:
        calc.cost_lines.append(line)

    area = lay.area_m2
    if area > 0 and prices.labor_rate > 0:
        calc.cost_lines.append(CostLine("مصنعية تصنيع", q2(area), "م²", money(prices.labor_rate)))

    subtotal = sum((line.total for line in calc.cost_lines), D("0"))
    if prices.margin_percent and prices.margin_percent > 0:
        margin = q2(subtotal * D(prices.margin_percent) / D("100"))
        calc.cost_lines.append(CostLine(
            f"هامش ربح ({q2(prices.margin_percent)}%)", margin, "قيمة", D("1"),
        ))

    calc.area_m2 = q2(area)
    return calc
