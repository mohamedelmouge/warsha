"""حساب شبابيك وأبواب UPVC: القص، الزجاج، الإكسسوار، والسعر.

القواعد مأخوذة من طريقة تصنيع UPVC نفسها:

- الإطار والضلفة بيتلحموا 45°، واللحام بياكل حوالي 3 مم من كل طرف، فكل قطعة
  متلحومة بتتقص أطول من مقاسها النهائي بـ 2 × سُمك اللحام (6 مم للبارة).
- الضلفة اللي بتتفتح بتبقى أكبر من الفتحة بتراكب بسيط (16 مم في مثال سلسلة 60)،
  والزجاج بيبقى أصغر من الضلفة بخصم الزجاج (86 مم)، والبيد بيبقى الضلفة − 76.
- الزجاج الثابت = الفتحة − 10 مم، والبيد بتاعه = الفتحة نفسها.
- حديد التسليح بيتقص أقصر من القطعة اللي جواه بـ 100 مم (رجوع 10-15 مم من كل
  طرف عن منطقة اللحام).

المصادر: طريقة القص والخصومات من دليل تصنيع UPVC (Inbecto / FabLayout)،
وسُمك اللحام من دليل RAL للّحام الحراري (2020، §4.1).

الوحدة هنا بايثون خالص من غير Django عشان تتختبر لوحدها.
"""
from dataclasses import dataclass, field
from decimal import Decimal

from .bars import BarPiece, cut_bars
from .calc import Calc, CostLine, GlassPart, Hw, LinearPart, _apply_color, money, q2

D = Decimal

FRAME = "frame"
SASH = "sash"
MULLION = "mullion"
BEAD = "bead"

PROFILE_LABELS = {
    FRAME: "قطاع إطار",
    SASH: "قطاع ضلفة",
    MULLION: "قطاع قائم/عارضة",
    BEAD: "بيد زجاج",
}

# أنواع الفتح اللي المحسوب بالتفصيل دلوقتي
SUPPORTED_OPENINGS = ("fixed", "casement", "tilt_turn", "door", "sliding")


@dataclass(frozen=True)
class SystemRules:
    """قواعد القص لنظام ونوع منتج واحد.

    مفيش رقم افتراضي هنا: كل قيمة بتيجي من صف التخصيمة (catalog.CutRule) اللي
    الورشة بتعدّله من شاشة «الخامات والأسعار».
    """

    name: str
    depth_mm: int
    bar_length_mm: int
    weld_mm: int  # لكل طرف متلحوم
    frame_sightline_mm: int  # عرض الإطار الظاهر
    mullion_mm: int  # عرض القائم/العارضة
    sash_overlap_mm: int  # زيادة الضلفة عن الفتحة
    glass_sash_deduction_mm: int  # الضلفة − الزجاج
    glass_fixed_deduction_mm: int  # الفتحة − الزجاج الثابت
    bead_sash_deduction_mm: int
    steel_setback_mm: int
    steel_required: bool
    sliding_sash_width_deduction_mm: int
    sliding_sash_height_deduction_mm: int
    interlock_overlap_mm: int

    @property
    def weld_allowance_mm(self):
        return 2 * self.weld_mm


@dataclass
class CutPiece:
    """قطعة قطاع واحدة بالطول اللي بيتقص فعلاً."""

    kind: str
    label: str
    length_mm: int
    qty: int = 1
    welded: bool = False
    steel: bool = False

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
    rules: SystemRules
    width_mm: int = 0
    height_mm: int = 0
    opening: str = "fixed"
    pieces: list = field(default_factory=list)
    panes: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def metres(self, kind):
        """أمتار القطاع نفسه (من غير حديد التسليح، ليه حسابه لوحده)."""
        return sum((p.metres for p in self.pieces if p.kind == kind and not p.steel), D("0"))

    def steel_metres(self):
        return sum((p.metres for p in self.pieces if p.steel), D("0"))

    def bead_metres(self):
        return self.metres(BEAD)

    @property
    def frame_perimeter_m(self):
        return D(2 * (self.width_mm + self.height_mm)) / D(1000)

    def sash_perimeter_m(self):
        return sum((D(2 * (p.width_mm + p.height_mm)) / D(1000) for p in self.panes if p.opens), D("0"))

    def glazing_perimeter_m(self):
        return sum((D(2 * (p.width_mm + p.height_mm)) / D(1000) for p in self.panes), D("0"))

    @property
    def sashes(self):
        return [p for p in self.panes if p.opens]

    @property
    def area_m2(self):
        return D(self.width_mm) * D(self.height_mm) / D(1_000_000)

    def glass_area_m2(self):
        return sum((D(p.width_mm) * D(p.height_mm) / D(1_000_000) for p in self.panes), D("0"))


def _add(pieces, kind, label, finished_mm, qty, rules, welded=False, steel=False):
    """يضيف قطعة بالطول النهائي، ويحوّله لطول قص لو متلحومة، وطول حديد لو ليها تسليح."""
    finished_mm = int(round(finished_mm))
    cut = finished_mm + (rules.weld_allowance_mm if welded else 0)
    pieces.append(CutPiece(kind, label, cut, qty, welded=welded))
    if steel and rules.steel_required:
        steel_len = finished_mm - rules.steel_setback_mm
        if steel_len > 0:
            pieces.append(CutPiece(kind, f"تسليح {label}", steel_len, qty, steel=True))


def layout(
    rules: SystemRules,
    width_mm: int,
    height_mm: int,
    opening: str = "fixed",
    cols: int = 1,
    rows: int = 1,
    fixed_panes: int = 0,
    leaves: int = 2,
) -> Layout:
    """يرجع القطع والزجاج لنافذة/باب UPVC واحد.

    `fixed_panes` = كام ضلفة من الأول ثابتة (مش بتتفتح)، والباقي حسب `opening`.
    """
    lay = Layout(rules=rules, width_mm=int(width_mm), height_mm=int(height_mm), opening=opening)
    w, h = lay.width_mm, lay.height_mm
    sight = rules.frame_sightline_mm
    inner_w = w - 2 * sight
    inner_h = h - 2 * sight
    if inner_w <= 0 or inner_h <= 0:
        lay.warnings.append("المقاس أصغر من الإطار نفسه. كبّر المقاس أو صغّر عرض القطاع.")
        return lay
    if opening not in SUPPORTED_OPENINGS:
        lay.warnings.append("نوع الفتح ده لسه مش محسوب بالتفصيل في UPVC.")

    cols = max(1, int(cols))
    rows = max(1, int(rows))

    # ===== السحاب: التخصيمة بتتحسب من مقاس الحلق على عدد الدرف =====
    if opening == "sliding":
        leaves = max(2, int(leaves or 2))
        _add(lay.pieces, FRAME, "حلق أفقي", w, 2, rules, welded=True, steel=True)
        _add(lay.pieces, FRAME, "حلق رأسي", h, 2, rules, welded=True, steel=True)
        # مجرى علوي وسفلي بعرض الحلق
        _add(lay.pieces, MULLION, "مجرى علوي", w, 1, rules, steel=True)
        _add(lay.pieces, MULLION, "مجرى سفلي", w, 1, rules, steel=True)
        interlock_points = leaves - 1
        sash_w = (w - rules.sliding_sash_width_deduction_mm
                  + interlock_points * rules.interlock_overlap_mm) / leaves
        sash_h = h - rules.sliding_sash_height_deduction_mm
        if sash_w < 200 or sash_h < 200:
            lay.warnings.append("عدد الدرف كبير على المقاس: الدرفة أقل من 200 مم.")
        for idx in range(1, leaves + 1):
            sw, sh = int(sash_w), int(sash_h)
            _add(lay.pieces, SASH, f"درفة {idx} أفقية", sw, 2, rules, welded=True, steel=True)
            _add(lay.pieces, SASH, f"درفة {idx} رأسية", sh, 2, rules, welded=True, steel=True)
            glass_w = sw - rules.glass_sash_deduction_mm
            glass_h = sh - rules.glass_sash_deduction_mm
            lay.panes.append(Pane(f"زجاج درفة {idx}", glass_w, glass_h, opens=True))
            bead_w = sw - rules.bead_sash_deduction_mm
            bead_h = sh - rules.bead_sash_deduction_mm
            _add(lay.pieces, BEAD, f"بيد درفة {idx} أفقي", bead_w, 2, rules)
            _add(lay.pieces, BEAD, f"بيد درفة {idx} رأسي", bead_h, 2, rules)
        return lay

    # الإطار: قطعتين بالعرض وقطعتين بالارتفاع، متلحومة
    _add(lay.pieces, FRAME, "إطار أفقي", w, 2, rules, welded=True, steel=True)
    _add(lay.pieces, FRAME, "إطار رأسي", h, 2, rules, welded=True, steel=True)

    # القوائم والعارضات: نهاياتها متفريزة مش متلحومة
    if cols > 1:
        _add(lay.pieces, MULLION, "قائم داخلي", inner_h, cols - 1, rules, steel=True)
    if rows > 1:
        _add(lay.pieces, MULLION, "عارضة داخلية", inner_w, rows - 1, rules, steel=True)

    pane_w = (inner_w - (cols - 1) * rules.mullion_mm) / cols
    pane_h = (inner_h - (rows - 1) * rules.mullion_mm) / rows
    if pane_w < 200 or pane_h < 200:
        lay.warnings.append("عدد الضلف/الأعمدة كبير على المقاس: الفتحة أقل من 200 مم.")

    opens = opening in ("casement", "tilt_turn", "door")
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
                _add(lay.pieces, BEAD, f"بيد ثابت {idx} أفقي", pw, 2, rules)
                _add(lay.pieces, BEAD, f"بيد ثابت {idx} رأسي", ph, 2, rules)
                continue

            sash_w = pw + rules.sash_overlap_mm
            sash_h = ph + rules.sash_overlap_mm
            _add(lay.pieces, SASH, f"ضلفة {idx} أفقية", sash_w, 2, rules, welded=True, steel=True)
            _add(lay.pieces, SASH, f"ضلفة {idx} رأسية", sash_h, 2, rules, welded=True, steel=True)
            glass_w = sash_w - rules.glass_sash_deduction_mm
            glass_h = sash_h - rules.glass_sash_deduction_mm
            lay.panes.append(Pane(f"زجاج ضلفة {idx}", glass_w, glass_h, opens=True))
            bead_w = sash_w - rules.bead_sash_deduction_mm
            bead_h = sash_h - rules.bead_sash_deduction_mm
            _add(lay.pieces, BEAD, f"بيد ضلفة {idx} أفقي", bead_w, 2, rules)
            _add(lay.pieces, BEAD, f"بيد ضلفة {idx} رأسي", bead_h, 2, rules)

    return lay


@dataclass
class Prices:
    """أسعار النظام: قطاعات لكل نوع، حديد، زجاج، جوانات، إكسسوارات."""

    profiles: dict = field(default_factory=dict)  # kind -> (اسم, سعر المتر)
    steel: tuple | None = None  # (اسم, سعر المتر)
    glass: tuple | None = None  # (اسم, سعر الم²)
    gaskets: dict = field(default_factory=dict)  # frame/sash/glazing -> (اسم, سعر المتر)
    hardware: dict = field(default_factory=dict)  # role -> Hw
    labor_rate: D = D("0")
    margin_percent: D = D("0")
    color: tuple | None = None  # (اسم اللون، نسبة فرق السعر)


def _hw_lines(hw, opening, kind, sash_count, calc):
    """الإكسسوارات بعدد الضلف (مش لكل ضلفة لو نفس النوع)."""

    def line(role, qty, label=None):
        if qty <= 0:
            return None
        item = hw.get(role)
        if not item:
            calc.warnings.append(f"مفيش إكسسوار مسجل للدور «{role}» — السعر ناقص.")
            return None
        return CostLine(label or item.name, q2(qty), item.unit, money(item.price))

    if sash_count <= 0:
        return []
    if opening == "door" or kind == "door":
        out = [line("hinge", 3 * sash_count), line("handle", sash_count),
               line("espag", sash_count), line("lock", sash_count)]
    elif opening == "tilt_turn":
        out = [line("hinge", 2 * sash_count), line("handle", sash_count),
               line("espag", sash_count), line("tilt_gear", sash_count)]
    elif opening == "sliding":
        out = [line("roller", 2 * sash_count), line("handle", sash_count)]
        if kind == "door":
            out.append(line("lock", sash_count))
    elif opening == "casement":
        out = [line("hinge", 2 * sash_count), line("handle", sash_count),
               line("espag", sash_count)]
    else:
        out = []
    return [x for x in out if x]


def price(lay: Layout, prices: Prices, kind="window"):
    """يبني Calc كامل: قطاعات + تسليح + زجاج + جوانات + إكسسوار + مصنعية + هامش."""
    calc = Calc(kind=kind)
    rules = lay.rules
    calc.warnings.extend(lay.warnings)

    # القطاعات: كل نوع ليه باره وسعره، والهالك من خطة القص
    profiles_total = D("0")
    for profile_kind in (FRAME, SASH, MULLION, BEAD):
        metres = lay.metres(profile_kind)
        if metres <= 0:
            continue
        entry = prices.profiles.get(profile_kind)
        if not entry:
            calc.warnings.append(f"مفيش سعر مسجل لـ{PROFILE_LABELS[profile_kind]} في النظام ده.")
            continue
        name, price_m = entry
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

    _apply_color(calc, profiles_total, prices.color)

    # حديد التسليح
    steel_m = lay.steel_metres()
    if steel_m > 0:
        if prices.steel:
            name, steel_price = prices.steel
            calc.cost_lines.append(CostLine(f"حديد تسليح — {name}", q2(steel_m), "م.ط", money(steel_price)))
        else:
            calc.warnings.append("النظام بيستخدم حديد تسليح، بس مفيش سعر مسجل للحديد.")

    # الزجاج
    glass_area = lay.glass_area_m2()
    if glass_area > 0:
        if prices.glass:
            name, glass_price = prices.glass
            calc.cost_lines.append(CostLine(f"زجاج — {name}", q2(glass_area), "م²", money(glass_price)))
            for pane in lay.panes:
                calc.glass.append(GlassPart(pane.label, pane.width_mm, pane.height_mm, 1, name))
        else:
            calc.warnings.append("مفيش زجاج مسجل للقطعة.")

    # الجوانات: إطار + ضلفة + زجاج
    gasket_runs = {
        "frame": lay.frame_perimeter_m,
        "sash": lay.sash_perimeter_m(),
        "glazing": lay.glazing_perimeter_m(),
    }
    for key, metres in gasket_runs.items():
        if metres <= 0:
            continue
        entry = prices.gaskets.get(key)
        if not entry:
            continue
        name, gasket_price = entry
        calc.cost_lines.append(CostLine(f"جوان {name}", q2(metres), "م.ط", money(gasket_price)))

    # الإكسسوارات
    calc.hardware = _hw_lines(prices.hardware, lay.opening, kind, len(lay.sashes), calc)
    for line in calc.hardware:
        calc.cost_lines.append(line)

    # المصنعية على المساحة
    area = lay.area_m2
    if area > 0 and prices.labor_rate > 0:
        calc.cost_lines.append(CostLine("مصنعية تصنيع", q2(area), "م²", money(prices.labor_rate)))

    # هامش ربح كنسبة من التكلفة
    subtotal = sum((line.total for line in calc.cost_lines), D("0"))
    if prices.margin_percent and prices.margin_percent > 0:
        margin = q2(subtotal * D(prices.margin_percent) / D("100"))
        calc.cost_lines.append(CostLine(
            f"هامش ربح ({q2(prices.margin_percent)}%)", margin, "قيمة", D("1"),
        ))

    calc.area_m2 = q2(area)
    return calc
