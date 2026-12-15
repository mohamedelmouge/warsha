"""حساب القطعة: البنود، الخامات، الإكسسوارات، والسعر.

الملف ده بايثون خالص من غير أي اعتماد على Django، عشان يتختبر لوحده.
"""
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP

D = Decimal


def money(value):
    return D(value).quantize(D("0.01"), rounding=ROUND_HALF_UP)


def q2(value):
    return D(value).quantize(D("0.01"), rounding=ROUND_HALF_UP)


def waste_ratio_for(spec, material):
    """نسبة الهالك لخامة: من خطة القص الحقيقية لو موجودة، وإلا نسبة الورشة."""
    if material is None:
        return D("0")
    if spec.waste_by_material:
        return D(str(spec.waste_by_material.get(material.pk, 0)))
    return D(spec.waste_percent) / D("100")


def _add_waste(calc, spec, material, qty, label):
    """يضيف بند هالك بنفس كمية الخامة ونسبتها الحقيقية."""
    ratio = waste_ratio_for(spec, material)
    if ratio <= 0 or qty <= 0:
        return
    pct = q2(ratio * 100)
    shown = f"{pct:.1f}" if pct < 1 else f"{pct:.0f}"
    calc.cost_lines.append(CostLine(
        f"{label} — {material.name} ({shown}%)",
        q2(D(qty) * ratio),
        material.unit,
        money(material.price),
    ))


def _apply_margin(calc, margin_percent):
    """هامش ربح كنسبة من التكلفة — نفس طريقة UPVC، عشان كل الأنواع تتحسب بنفس القاعدة."""
    subtotal = sum((line.total for line in calc.cost_lines), D("0"))
    if margin_percent and D(margin_percent) > 0 and subtotal > 0:
        calc.cost_lines.append(CostLine(
            f"هامش ربح ({q2(margin_percent)}%)",
            q2(subtotal * D(margin_percent) / D("100")), "قيمة", D("1"),
        ))
    return calc


def _apply_color(calc, base_amount, color):
    """فرق سعر اللون: نسبة على تكلفة الخامة (قطاعات أو ألواح)."""
    if not color or base_amount <= 0:
        return
    name, percent = color
    percent = D(percent)
    if percent <= 0:
        return
    calc.cost_lines.append(CostLine(
        f"فرق لون — {name} ({q2(percent)}%)",
        q2(D(base_amount) * percent / D("100")), "قيمة", D("1"),
    ))


@dataclass
class Mat:
    """نسخة بسيطة من الخامة تدخل الحساب."""

    name: str
    price: D
    unit: str = "m2"
    thickness_mm: int = 18
    profile_width_mm: int = 60
    sheet_width_mm: int = 2440
    sheet_height_mm: int = 1220
    pk: int | None = None


@dataclass
class Hw:
    name: str
    price: D
    unit: str = "pcs"
    role: str = ""


@dataclass
class Spec:
    kind: str
    width_mm: int
    height_mm: int
    depth_mm: int = 0
    qty: int = 1
    leaf_count: int = 1
    panes_rows: int = 1
    panes_cols: int = 1
    opening: str = "fixed"
    unit_type: str = "base"
    doors: int = 0
    drawers: int = 0
    shelves: int = 1
    color: tuple | None = None  # (اسم اللون، نسبة فرق السعر)
    module_mm: int = 0  # عرض شريحة الكلادنج (صفر = عرض اللوح)
    frame_spacing_mm: int = 600  # مسافة القوائم الرأسية في الكلادنج
    rivets_per_m2: int = 8
    frame: Mat | None = None
    glass: Mat | None = None
    panel: Mat | None = None
    worktop: Mat | None = None
    back: Mat | None = None
    labor_rate: D = D("150")
    margin_percent: D = D("0")
    waste_percent: D = D("8")  # احتياطي لما مفيش خطة قص
    waste_by_material: dict = field(default_factory=dict)  # material_pk -> نسبة الهالك الحقيقية
    hardware: dict = field(default_factory=dict)  # role -> Hw
    extra_hardware: list = field(default_factory=list)  # [(name, qty, price)]


@dataclass
class Part:
    name: str
    width_mm: int
    height_mm: int
    qty: int
    material: str
    thickness_mm: int = 18
    material_pk: int | None = None
    grain: bool = False  # اتجاه العرق في اتجاه الطول، فممنوع تدويرها ٩٠ درجة

    @property
    def area_m2(self):
        return D(self.width_mm) * D(self.height_mm) * D(self.qty) / D(1_000_000)


@dataclass
class GlassPart:
    name: str
    width_mm: int
    height_mm: int
    qty: int
    material: str

    @property
    def area_m2(self):
        return D(self.width_mm) * D(self.height_mm) * D(self.qty) / D(1_000_000)


@dataclass
class LinearPart:
    name: str
    length_mm: int
    qty: int
    material: str


@dataclass
class CostLine:
    label: str
    qty: D
    unit: str
    unit_price: D

    @property
    def total(self):
        return money(self.qty * self.unit_price)


@dataclass
class Calc:
    kind: str
    cost_lines: list = field(default_factory=list)
    parts: list = field(default_factory=list)
    glass: list = field(default_factory=list)
    linear: list = field(default_factory=list)
    hardware: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    area_m2: D = D("0")
    weight_kg: D = D("0")  # وزن القطاعات (للألوميتال المسعّر بالكيلو)

    @property
    def unit_price(self):
        return money(sum((line.total for line in self.cost_lines), D("0")))

    @property
    def total(self):
        return self.unit_price

    @property
    def hardware_total(self):
        return money(sum((line.total for line in self.hardware), D("0")))

    @property
    def sheets_area_m2(self):
        return sum((p.area_m2 for p in self.parts), D("0"))


def _hw_line(spec, role, qty, label=None):
    """يبني بند إكسسوار من الدور. لو القطعة مش مسجلة، بيرجع None وبيسجل تحذير."""
    hw = spec.hardware.get(role)
    if not hw or qty <= 0:
        return None
    return CostLine(label or hw.name, q2(qty), hw.unit, money(hw.price))


def _calc_frame_and_glass(spec):
    calc = Calc(kind=spec.kind)
    w, h = spec.width_mm, spec.height_mm
    fw = spec.frame.profile_width_mm if spec.frame else 60
    cols = max(1, spec.panes_cols)
    rows = max(1, spec.panes_rows)
    inner_w = w - 2 * fw
    inner_h = h - 2 * fw
    if inner_w <= 0 or inner_h <= 0:
        calc.warnings.append("المقاس أصغر من الإطار نفسه. كبّر المقاس أو صغّر عرض القطاع.")
        return calc

    mullion = fw
    pane_w = (inner_w - (cols - 1) * mullion) / cols
    pane_h = (inner_h - (rows - 1) * mullion) / rows
    if pane_w < 80 or pane_h < 80:
        calc.warnings.append("عدد الضلف/الأعمدة كبير على المقاس: الضلفة أقل من 80 مم.")
    pane_w = max(pane_w, 0)
    pane_h = max(pane_h, 0)

    # طول القطاع: الإطار + القوائم + العارضات
    perimeter = 2 * (w + h)
    mullions_len = (cols - 1) * h + (rows - 1) * w
    frame_len_m = D(perimeter + mullions_len) / D(1000)
    glass_area = D(pane_w) * D(pane_h) * cols * rows / D(1_000_000)
    area = D(w) * D(h) / D(1_000_000)
    calc.area_m2 = q2(area)

    frame_cost = D("0")
    if spec.frame:
        calc.cost_lines.append(CostLine(f"قطاع — {spec.frame.name}", q2(frame_len_m), "م.ط", money(spec.frame.price)))
        _add_waste(calc, spec, spec.frame, frame_len_m, "هالك قطاع")
        frame_cost = frame_len_m * D(spec.frame.price)
        calc.linear.append(LinearPart("قطاع رأسي (إطار)", h, 2, spec.frame.name))
        calc.linear.append(LinearPart("قطاع أفقي (إطار)", w, 2, spec.frame.name))
        if cols > 1:
            calc.linear.append(LinearPart("قائم داخلي", h, cols - 1, spec.frame.name))
        if rows > 1:
            calc.linear.append(LinearPart("عارضة داخلية", w - 2 * fw, rows - 1, spec.frame.name))

    if spec.glass and glass_area > 0:
        calc.cost_lines.append(CostLine(f"زجاج — {spec.glass.name}", q2(glass_area), "م²", money(spec.glass.price)))
        idx = 0
        for r in range(rows):
            for c in range(cols):
                idx += 1
                calc.glass.append(
                    GlassPart(f"زجاج {idx}", int(pane_w), int(pane_h), 1, spec.glass.name)
                )

    # ضلفة/حشو للباب
    if spec.kind == "door" and spec.panel and spec.opening != "sliding":
        panel_area = D(inner_w) * D(inner_h) / D(1_000_000)
        calc.cost_lines.append(CostLine(f"حشو/ضلفة — {spec.panel.name}", q2(panel_area), "م²", money(spec.panel.price)))
        _add_waste(calc, spec, spec.panel, panel_area, "هالك لوح")
        calc.parts.append(Part("ضلفة الباب", inner_w, inner_h, 1, spec.panel.name, spec.panel.thickness_mm, spec.panel.pk, grain=True))

    leaves = max(1, spec.leaf_count)
    opening = spec.opening
    hw_lines = []
    if opening in ("casement", "tilt_turn"):
        hinges = 3 * leaves if opening == "tilt_turn" else 2 * leaves
        hw_lines.append(_hw_line(spec, "hinge", hinges))
        hw_lines.append(_hw_line(spec, "handle", leaves))
    elif opening == "sliding":
        hw_lines.append(_hw_line(spec, "roller", 2 * leaves))
        hw_lines.append(_hw_line(spec, "handle", leaves))
        if spec.kind == "door":
            hw_lines.append(_hw_line(spec, "lock", 1))
    elif opening == "double":
        hw_lines.append(_hw_line(spec, "hinge", 6))
        hw_lines.append(_hw_line(spec, "handle", 1))
        hw_lines.append(_hw_line(spec, "lock", 1))
    if spec.kind == "door" and opening not in ("sliding", "double", "fixed"):
        hw_lines.append(_hw_line(spec, "lock", 1))

    gasket_m = D(perimeter) / D(1000)
    hw_lines.append(_hw_line(spec, "gasket", gasket_m))

    calc.hardware = [line for line in hw_lines if line]
    for line in calc.hardware:
        calc.cost_lines.append(line)

    for name, qty, price in spec.extra_hardware:
        calc.cost_lines.append(CostLine(name, q2(qty), "قطعة", money(price)))

    _apply_color(calc, frame_cost, spec.color)
    calc.cost_lines.append(CostLine("مصنعية", q2(area), "م²", money(spec.labor_rate)))
    _apply_margin(calc, spec.margin_percent)
    return calc


def _calc_kitchen(spec):
    calc = Calc(kind=spec.kind)
    w, h, d = spec.width_mm, spec.height_mm, spec.depth_mm or 600
    t = spec.panel.thickness_mm if spec.panel else 18
    area = D(w) * D(h) / D(1_000_000)
    calc.area_m2 = q2(area)

    if not spec.panel:
        calc.warnings.append("مفيش لوح متسجل للوحدة، فالحساب ناقص.")
        return calc

    inner_w = max(w - 2 * t, 0)
    parts = [
        Part("جانب", d, h, 2, spec.panel.name, t, spec.panel.pk),
        Part("أرضية/قمة", inner_w, d, 2, spec.panel.name, t, spec.panel.pk),
    ]
    if spec.shelves:
        parts.append(Part("رف", inner_w, max(d - 60, 100), spec.shelves, spec.panel.name, t, spec.panel.pk))
    if spec.back and spec.back.pk != (spec.panel.pk if spec.panel else None):
        calc.parts.append(Part("ظهر", w, h, 1, spec.back.name, spec.back.thickness_mm, spec.back.pk))

    if spec.doors:
        door_w = int(w / spec.doors)
        door_h = h - 120 if h > 400 else h
        parts.append(Part("باب الوحدة", door_w, door_h, spec.doors, spec.panel.name, t, spec.panel.pk, grain=True))
    if spec.drawers:
        parts.append(Part("واجهة درج", w, 200, spec.drawers, spec.panel.name, t, spec.panel.pk, grain=True))

    calc.parts = parts + calc.parts
    panel_area = sum((p.area_m2 for p in calc.parts if p.material_pk == spec.panel.pk), D("0"))
    panel_cost = D("0")
    if panel_area > 0:
        calc.cost_lines.append(CostLine(f"لوح — {spec.panel.name}", q2(panel_area), "م²", money(spec.panel.price)))
        _add_waste(calc, spec, spec.panel, panel_area, "هالك لوح")
        panel_cost = panel_area * D(spec.panel.price)

    back_parts = [p for p in calc.parts if spec.back and p.material_pk == spec.back.pk]
    if back_parts and spec.back:
        back_area = sum((p.area_m2 for p in back_parts), D("0"))
        calc.cost_lines.append(CostLine(f"ظهر — {spec.back.name}", q2(back_area), "م²", money(spec.back.price)))
        _add_waste(calc, spec, spec.back, back_area, "هالك ظهر")

    if spec.worktop and spec.unit_type == "base":
        run_m = D(w) / D(1000)
        calc.cost_lines.append(CostLine(f"سطح عمل — {spec.worktop.name}", q2(run_m), "م.ط", money(spec.worktop.price)))

    edge_m = D(0)
    if spec.doors:
        door_w = D(w) / D(spec.doors)
        edge_m += D(spec.doors) * (2 * (door_w + D(h - 120))) / D(1000)
    if spec.drawers:
        edge_m += D(spec.drawers) * (2 * (D(w) + D(200))) / D(1000)
    if edge_m > 0:
        calc.linear.append(LinearPart("شريط حرف (حرف الأبواب والأدراج)", int(edge_m * 1000), 1, "شريط لصق"))

    hw_lines = [
        _hw_line(spec, "hinge", 2 * spec.doors),
        _hw_line(spec, "handle", spec.doors + spec.drawers),
        _hw_line(spec, "slide", spec.drawers),
        _hw_line(spec, "leg", 4 if spec.unit_type == "base" else 0),
        _hw_line(spec, "pin", 4 * spec.shelves),
    ]
    calc.hardware = [line for line in hw_lines if line]
    for line in calc.hardware:
        calc.cost_lines.append(line)

    for name, qty, price in spec.extra_hardware:
        calc.cost_lines.append(CostLine(name, q2(qty), "قطعة", money(price)))

    _apply_color(calc, panel_cost, spec.color)
    calc.cost_lines.append(CostLine("مصنعية", q2(area), "م²", money(spec.labor_rate)))
    _apply_margin(calc, spec.margin_percent)
    return calc


def _calc_cladding(spec):
    """وجهة كلادنج: شرايح لوح ACP على قوائم ألوميتال، ببرشام وسيلكون وزاوية ترميم."""
    import math

    calc = Calc(kind=spec.kind)
    w, h = spec.width_mm, spec.height_mm
    area = D(w) * D(h) / D(1_000_000)
    calc.area_m2 = q2(area)
    if not spec.panel:
        calc.warnings.append("مفيش لوح كلادنج متسجل للقطعة، فالحساب ناقص.")
        return calc

    sheet_w = spec.panel.sheet_width_mm or 1220
    sheet_h = spec.panel.sheet_height_mm or 2440
    module = spec.module_mm or sheet_w
    cols = max(1, math.ceil(w / module))
    rows = max(1, math.ceil(h / sheet_h))

    # الألواح: عمود بعرض الشريحة، ومقسوم على ارتفاع اللوح
    x = 0
    for c in range(cols):
        col_w = min(module, w - x)
        if col_w <= 0:
            break
        for r in range(rows):
            y = r * sheet_h
            piece_h = min(sheet_h, h - y)
            if piece_h <= 0:
                break
            calc.parts.append(Part(
                f"لوح كلادنج {c + 1}-{r + 1}", int(col_w), int(piece_h), 1,
                spec.panel.name, spec.panel.thickness_mm, spec.panel.pk,
            ))
        x += col_w

    panel_area = sum((p.area_m2 for p in calc.parts), D("0"))
    calc.cost_lines.append(CostLine(f"لوح كلادنج — {spec.panel.name}", q2(panel_area), "م²", money(spec.panel.price)))
    _add_waste(calc, spec, spec.panel, panel_area, "هالك لوح")
    colour_base = panel_area * D(spec.panel.price)

    # القوائم: رأسية كل مسافة + أفقية فوق وتحت + عارضات بين صفوف الألواح
    if spec.frame:
        spacing = spec.frame_spacing_mm or 600
        verticals = max(1, int(w // spacing) + 1)
        frame_m = D(verticals * h + 2 * w + max(0, rows - 1) * w) / D(1000)
        calc.cost_lines.append(CostLine(f"قوائم ألوميتال — {spec.frame.name}", q2(frame_m), "م.ط", money(spec.frame.price)))
        _add_waste(calc, spec, spec.frame, frame_m, "هالك قوائم")
        calc.linear.append(LinearPart("قائم رأسي", h, verticals, spec.frame.name))
        calc.linear.append(LinearPart("عارضة أفقية", w, 2 + max(0, rows - 1), spec.frame.name))

        # زاوية ترميم على المحيط: قطعتين بالعرض وقطعتين بالارتفاع
        trim_m = D(2 * (w + h)) / D(1000)
        calc.cost_lines.append(CostLine(f"زاوية ترميم — {spec.frame.name}", q2(trim_m), "م.ط", money(spec.frame.price)))
        colour_base += (frame_m + trim_m) * D(spec.frame.price)
        calc.linear.append(LinearPart("زاوية ترميم أفقية", w, 2, spec.frame.name))
        calc.linear.append(LinearPart("زاوية ترميم رأسية", h, 2, spec.frame.name))

    # الإكسسوارات: برشام تثبيت لكل م²، وسيلكون على خطوط الوصل
    joints_m = D((cols - 1) * h + max(0, rows - 1) * w) / D(1000)
    rivets = int(round(float(area) * max(1, spec.rivets_per_m2)))
    hw_lines = []
    for role, qty in (("rivet", rivets), ("silicone", joints_m)):
        if qty <= 0:
            continue
        line = _hw_line(spec, role, qty)
        if line is None:
            calc.warnings.append(f"مفيش إكسسوار مسجل للدور «{role}» — السعر ناقص.")
        else:
            hw_lines.append(line)
    calc.hardware = [line for line in hw_lines if line]
    for line in calc.hardware:
        calc.cost_lines.append(line)

    for name, qty, price in spec.extra_hardware:
        calc.cost_lines.append(CostLine(name, q2(qty), "قطعة", money(price)))

    _apply_color(calc, colour_base, spec.color)
    calc.cost_lines.append(CostLine("مصنعية تركيب", q2(area), "م²", money(spec.labor_rate)))
    _apply_margin(calc, spec.margin_percent)
    return calc


def calculate(spec):
    """نقطة الدخول الوحيدة: حسب النوع."""
    if spec.kind == "kitchen_unit":
        return _calc_kitchen(spec)
    if spec.kind == "cladding":
        return _calc_cladding(spec)
    return _calc_frame_and_glass(spec)


def calculate_item(item, plan=None):
    """حساب القطعة من قاعدة البيانات.

    كل عائلة ليها طريقها: كلادنج، ألوميتال (تخصيمة نظام)، UPVC (قص باللحام)،
    وأي حاجة تانية على الطريقة العامة.
    """
    if item.kind == "cladding":
        return calculate(spec_from_item(item, plan))
    if item.kind in ("window", "door") and item.alu_system_id:
        return alu_calc_from_item(item)
    if item.kind in ("window", "door") and item.system_id:
        return upvc_calc_from_item(item)
    return calculate(spec_from_item(item, plan))


PRODUCT_TYPE_BY_OPENING = {
    "fixed": "fixed",
    "casement": "casement",
    "tilt_turn": "tilt_turn",
    "sliding": "sliding",
    "door": "door",
    "double": "door",
}


def product_type_for(item):
    """نوع المنتج اللي التخصيمة بتتقرا بيه: من طريقة الفتح، والباب بيفضل باب."""
    if item.kind == "door":
        return "door"
    return PRODUCT_TYPE_BY_OPENING.get(item.opening or "fixed", "fixed")


def cut_rule_for(system, product_type, family):
    """صف التخصيمة من الداتا بيز: نظام + نوع منتج. مفيش أرقام في الكود."""
    from catalog.models import CutRule

    if system is None:
        return None
    if family == CutRule.FAMILY_ALU:
        return CutRule.objects.filter(alu_system=system, product_type=product_type, is_active=True).first()
    return CutRule.objects.filter(upvc_system=system, product_type=product_type, is_active=True).first()


def _missing_rule_calc(item, system, product_type):
    from catalog.models import CutRule

    calc = Calc(kind=item.kind)
    label = dict(CutRule.PRODUCT_TYPE_CHOICES).get(product_type, product_type)
    calc.warnings.append(
        f"مفيش تخصيمة مسجلة لنوع «{label}» في النظام «{system.name}». "
        "سجّلها من «الخامات والأسعار» قبل التسعير."
    )
    return calc


def _item_color(item):
    if item.color_id and item.color and item.color.surcharge_percent:
        return (item.color.name, item.color.surcharge_percent)
    return None


def upvc_calc_from_item(item):
    """يحوّل قطعة UPVC لخطة قص وحساب كامل من تخصيمة النظام (designs/upvc.py)."""
    from catalog.models import Hardware, ShopSettings

    from . import upvc

    system = item.system
    product_type = product_type_for(item)
    rule = cut_rule_for(system, product_type, "upvc")
    if rule is None:
        return _missing_rule_calc(item, system, product_type)

    rules = upvc.SystemRules(
        name=system.name,
        depth_mm=system.depth_mm,
        bar_length_mm=system.bar_length_mm,
        weld_mm=int(rule.weld_mm),
        frame_sightline_mm=rule.frame_sightline_mm,
        mullion_mm=rule.mullion_mm,
        sash_overlap_mm=rule.sash_overlap_mm,
        glass_sash_deduction_mm=rule.glass_sash_deduction_mm,
        glass_fixed_deduction_mm=rule.glass_fixed_deduction_mm,
        bead_sash_deduction_mm=rule.bead_sash_deduction_mm,
        steel_setback_mm=rule.steel_setback_mm,
        steel_required=system.steel_required,
        sliding_sash_width_deduction_mm=rule.sliding_sash_width_deduction_mm,
        sliding_sash_height_deduction_mm=rule.sliding_sash_height_deduction_mm,
        interlock_overlap_mm=rule.interlock_overlap_mm,
    )
    lay = upvc.layout(
        rules, item.width_mm, item.height_mm, item.opening or "fixed",
        cols=item.panes_cols, rows=item.panes_rows, fixed_panes=item.fixed_panes,
        leaves=item.leaf_count or 2,
    )

    profiles = {}
    for profile in system.profiles.filter(is_active=True):
        profiles.setdefault(profile.kind, (profile.name, profile.price_per_m))

    steel = None
    if system.steel_material_id:
        steel = (system.steel_material.name, system.steel_material.price)

    glass = None
    if item.glass_material_id:
        glass = (item.glass_material.name, item.glass_material.price)

    gaskets = {}
    for key, mat in (("frame", system.frame_gasket), ("sash", system.sash_gasket),
                     ("glazing", system.glazing_gasket)):
        if mat is not None:
            gaskets[key] = (mat.name, mat.price)

    hw = {h.role: Hw(h.name, h.price, h.unit, h.role) for h in Hardware.objects.filter(is_active=True)}
    shop = ShopSettings.get()
    prices = upvc.Prices(
        profiles=profiles, steel=steel, glass=glass, gaskets=gaskets, hardware=hw,
        labor_rate=shop.labor_rate_m2, margin_percent=shop.margin_percent,
        color=_item_color(item),
    )
    return upvc.price(lay, prices, kind=item.kind)


def alu_calc_from_item(item):
    """يحوّل قطعة ألوميتال لتخصيمة النظام وحساب كامل (designs/alu.py)."""
    from catalog.models import Hardware, ShopSettings

    from . import alu

    system = item.alu_system
    product_type = product_type_for(item)
    rule = cut_rule_for(system, product_type, "alu")
    if rule is None:
        return _missing_rule_calc(item, system, product_type)

    rules = alu.AluRules(
        name=system.name,
        depth_mm=system.depth_mm,
        bar_length_mm=system.bar_length_mm,
        frame_sightline_mm=rule.frame_sightline_mm,
        track_mm=rule.track_mm,
        mullion_mm=rule.mullion_mm,
        sash_overlap_mm=rule.sash_overlap_mm,
        glass_sash_deduction_mm=rule.glass_sash_deduction_mm,
        glass_fixed_deduction_mm=rule.glass_fixed_deduction_mm,
        bead_sash_deduction_mm=rule.bead_sash_deduction_mm,
        sliding_sash_width_deduction_mm=rule.sliding_sash_width_deduction_mm,
        sliding_sash_height_deduction_mm=rule.sliding_sash_height_deduction_mm,
        interlock_overlap_mm=rule.interlock_overlap_mm,
        corner_cleats_per_corner=rule.corner_cleats_per_corner,
    )
    lay = alu.layout(
        rules, item.width_mm, item.height_mm, item.opening or "fixed",
        cols=item.panes_cols, rows=item.panes_rows, fixed_panes=item.fixed_panes,
        leaves=item.leaf_count or 2,
    )

    profiles = {}
    for profile in system.profiles.filter(is_active=True):
        profiles.setdefault(profile.kind, (profile.name, profile.effective_price_per_m,
                                           profile.weight_kg_per_m))

    glass = None
    if item.glass_material_id:
        glass = (item.glass_material.name, item.glass_material.price)

    gaskets = {}
    if system.glazing_gasket_id:
        gaskets["glazing"] = (system.glazing_gasket.name, system.glazing_gasket.price)

    hw = {h.role: Hw(h.name, h.price, h.unit, h.role) for h in Hardware.objects.filter(is_active=True)}
    shop = ShopSettings.get()
    prices = alu.Prices(
        profiles=profiles, glass=glass, gaskets=gaskets, hardware=hw,
        labor_rate=shop.labor_rate_m2, margin_percent=shop.margin_percent,
        color=_item_color(item),
    )
    return alu.price(lay, prices, kind=item.kind)


def spec_from_item(item, plan=None):
    """يبني Spec من قطعة محفوظة في قاعدة البيانات.

    لو اتبعتت خطة المشروع (designs/plan.py) بيتحسب هالك كل خامة من القص الحقيقي،
    وإلا بيرجع لنسبة الهالك العامة في إعدادات الورشة.
    """
    from catalog.models import Hardware, ShopSettings

    def mat(m):
        if not m:
            return None
        return Mat(m.name, m.price, m.unit, m.thickness_mm, m.profile_width_mm,
                   m.sheet_width_mm, m.sheet_height_mm, m.pk)

    shop = ShopSettings.get()
    hw = {
        h.role: Hw(h.name, h.price, h.unit, h.role)
        for h in Hardware.objects.filter(is_active=True)
    }

    frame = mat(item.frame_material)
    if frame is None and item.alu_system_id:
        # قطعة ألوميتال من غير خامة «قطاع» مسجلة: الرسم محتاج عرض الحلق من التخصيمة
        rule = cut_rule_for(item.alu_system, product_type_for(item), "alu")
        sightline = rule.frame_sightline_mm if rule else 0
        frame = Mat(item.alu_system.name, D("0"), "m", 0, sightline)
    return Spec(
        kind=item.kind,
        width_mm=item.width_mm,
        height_mm=item.height_mm,
        depth_mm=item.depth_mm,
        qty=item.qty,
        leaf_count=item.leaf_count,
        panes_rows=item.panes_rows,
        panes_cols=item.panes_cols,
        opening=item.opening,
        unit_type=item.unit_type or "base",
        doors=item.doors,
        drawers=item.drawers,
        shelves=item.shelves,
        color=_item_color(item),
        module_mm=item.module_mm or 0,
        frame_spacing_mm=item.frame_spacing_mm or 600,
        frame=frame,
        glass=mat(item.glass_material),
        panel=mat(item.panel_material),
        worktop=mat(item.worktop_material),
        back=mat(item.back_material),
        labor_rate=shop.labor_rate_m2,
        margin_percent=shop.margin_percent,
        waste_percent=shop.waste_percent,
        waste_by_material=plan.waste_by_material if plan is not None else {},
        hardware=hw,
        extra_hardware=[(eh.hardware.name, eh.qty, eh.hardware.price) for eh in item.extra_hardware.select_related("hardware")],
    )
