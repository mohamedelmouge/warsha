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
    frame: Mat | None = None
    glass: Mat | None = None
    panel: Mat | None = None
    worktop: Mat | None = None
    back: Mat | None = None
    labor_rate: D = D("150")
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

    if spec.frame:
        calc.cost_lines.append(CostLine(f"قطاع — {spec.frame.name}", q2(frame_len_m), "م.ط", money(spec.frame.price)))
        _add_waste(calc, spec, spec.frame, frame_len_m, "هالك قطاع")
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

    calc.cost_lines.append(CostLine("مصنعية", q2(area), "م²", money(spec.labor_rate)))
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
    if panel_area > 0:
        calc.cost_lines.append(CostLine(f"لوح — {spec.panel.name}", q2(panel_area), "م²", money(spec.panel.price)))
        _add_waste(calc, spec, spec.panel, panel_area, "هالك لوح")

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

    calc.cost_lines.append(CostLine("مصنعية", q2(area), "م²", money(spec.labor_rate)))
    return calc


def calculate(spec):
    """نقطة الدخول الوحيدة: حسب النوع."""
    if spec.kind == "kitchen_unit":
        return _calc_kitchen(spec)
    return _calc_frame_and_glass(spec)


def calculate_item(item, plan=None):
    """حساب القطعة من قاعدة البيانات: UPVC لو ليها نظام قطاعات، وإلا الطريقة العامة."""
    if item.kind in ("window", "door") and item.system_id:
        return upvc_calc_from_item(item)
    return calculate(spec_from_item(item, plan))


def upvc_calc_from_item(item):
    """يحوّل قطعة UPVC لخطة قص وحساب كامل (designs/upvc.py)."""
    from catalog.models import Hardware, ShopSettings

    from . import upvc

    system = item.system
    rules = upvc.SystemRules(
        name=system.name,
        depth_mm=system.depth_mm,
        bar_length_mm=system.bar_length_mm,
        weld_mm=int(system.weld_mm),
        frame_sightline_mm=system.frame_sightline_mm,
        mullion_mm=system.mullion_mm,
        sash_overlap_mm=system.sash_overlap_mm,
        glass_sash_deduction_mm=system.glass_sash_deduction_mm,
        glass_fixed_deduction_mm=system.glass_fixed_deduction_mm,
        bead_sash_deduction_mm=system.bead_sash_deduction_mm,
        steel_setback_mm=system.steel_setback_mm,
        steel_required=system.steel_required,
        sliding_sash_width_deduction_mm=system.sliding_sash_width_deduction_mm,
        sliding_sash_height_deduction_mm=system.sliding_sash_height_deduction_mm,
        interlock_overlap_mm=system.interlock_overlap_mm,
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
    )
    return upvc.price(lay, prices, kind=item.kind)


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
        frame=mat(item.frame_material),
        glass=mat(item.glass_material),
        panel=mat(item.panel_material),
        worktop=mat(item.worktop_material),
        back=mat(item.back_material),
        labor_rate=shop.labor_rate_m2,
        waste_percent=shop.waste_percent,
        waste_by_material=plan.waste_by_material if plan is not None else {},
        hardware=hw,
        extra_hardware=[(eh.hardware.name, eh.qty, eh.hardware.price) for eh in item.extra_hardware.select_related("hardware")],
    )
