"""خطة خامات المشروع: القص على الألواح، قص بارات القطاع، والهالك الحقيقي.

الخطة هي المصدر الوحيد للهالك اللي بيدخل في السعر: كل خامة بيتحسب لها هالك
حقيقي من القص الفعلي (ألواح أو بارات ٦ متر)، وبعدين سعر كل قطعة بياخد نفس
نسبة الهالك بتاعة خامتها. مجموع أسعار القطع = تكلفة الخامة اللي لازم تشتريها.
"""
from dataclasses import dataclass, field
from decimal import Decimal

from catalog.models import AluSystem, Material, Offcut, ProfileSystem

from .bars import BarPiece, cut_bars
from .calc import calculate, spec_from_item
from .nesting import OffcutBin, Piece, nest_with_offcuts, sheet_leftovers

KERF_MM = 4
SHEET_KERF_MM = 4
BAR_STOCK_MM = 6000
BAR_KERF_MM = 3
BAR_MIN_REUSABLE_MM = 300
MIN_LEFTOVER_MM = 200

D = Decimal


@dataclass
class PanelGroup:
    material: Material
    pieces: list
    sheets: list
    offcut_uses: list
    too_big: list
    leftovers: list
    used_m2: float
    new_m2: float
    bought_m2: float
    lost_m2: float = 0.0  # خام قبل التقريب، عشان النسبة متطلعش من فرق تقريب

    @property
    def waste_ratio(self):
        """الهالك اللي بيتحمل على العميل: اللي بيتقص ويتشال فعلاً.

        البواقي الكبيرة اللي بتتحفظ في المخزون مش هالك — دي خامة هتستخدم في
        شغل تاني — فبتتخصم من الهالك. اللي بيفضل هو القص الصغير اللي بيروح.
        """
        if not self.used_m2:
            return 0.0
        return max(0.0, self.lost_m2 / self.used_m2)

    @property
    def waste_percent(self):
        return round(self.waste_ratio * 100, 1)

    @property
    def leftover_m2(self):
        return round(sum(w * h for w, h in self.leftovers) / 1_000_000, 3)


@dataclass
class BarGroup:
    material: Material
    plan: object

    @property
    def waste_ratio(self):
        if not self.plan.used_mm:
            return 0.0
        return max(0.0, self.plan.waste_ratio)

    @property
    def waste_percent(self):
        return round(self.waste_ratio * 100, 1)


@dataclass
class ProfileGroup:
    """بارات قطاع UPVC لبروفيل واحد (إطار/ضلفة/قائم/بيد) في المشروع كله."""

    name: str
    system: object
    plan: object

    @property
    def waste_ratio(self):
        return max(0.0, self.plan.waste_ratio)

    @property
    def waste_percent(self):
        return round(self.waste_ratio * 100, 1)


@dataclass
class ProjectPlan:
    panel_groups: list = field(default_factory=list)
    bar_groups: list = field(default_factory=list)
    profile_groups: list = field(default_factory=list)

    @property
    def waste_by_material(self):
        out = {}
        for group in self.panel_groups:
            out[group.material.pk] = group.waste_ratio
        for group in self.bar_groups:
            out[group.material.pk] = group.waste_ratio
        return out

    @property
    def sheets(self):
        return sum(len(g.sheets) for g in self.panel_groups)

    @property
    def bars(self):
        return (sum(len(g.plan.bars) for g in self.bar_groups)
                + sum(len(g.plan.bars) for g in self.profile_groups))

    @property
    def panel_used_m2(self):
        return round(sum(g.used_m2 for g in self.panel_groups), 3)

    @property
    def panel_bought_m2(self):
        return round(sum(g.bought_m2 for g in self.panel_groups), 3)

    @property
    def bar_used_m(self):
        return round(sum(g.plan.used_mm for g in self.bar_groups) / 1000, 3)

    @property
    def bar_bought_m(self):
        return round(sum(g.plan.bought_mm for g in self.bar_groups) / 1000, 3)

    @property
    def offcuts_used(self):
        return [use for g in self.panel_groups for use in g.offcut_uses]

    @property
    def leftovers(self):
        out = []
        for group in self.panel_groups:
            for w, h in group.leftovers:
                out.append({"material": group.material, "width_mm": int(w), "height_mm": int(h)})
        return out


def _items(project):
    return list(project.items.select_related(
        "panel_material", "back_material", "frame_material", "glass_material", "worktop_material",
        "system", "alu_system",
    ))


def plan_project(project):
    """يبني خطة الخامات للمشروع كله: قطع، ألواح، بارات، هالك، وبواقي."""
    from .calc import calculate_item

    items = _items(project)
    panel_pieces = {}
    bar_pieces = {}
    profile_pieces = {}
    item_names = {}

    for item in items:
        item_names[item.pk] = item.name
        # قطاعات بنظام (UPVC أو ألوميتال): خطة قص بارات لكل بروفيل على حدة
        if item.kind in ("window", "door") and (item.system_id or item.alu_system_id):
            system_kind = "alu" if item.alu_system_id else "upvc"
            system_id = item.alu_system_id or item.system_id
            calc = calculate_item(item)
            for line in calc.linear:
                profile_pieces.setdefault((system_kind, system_id, line.material), []).append(
                    BarPiece(line.name, line.length_mm, line.qty * max(1, item.qty))
                )
            continue
        # الكلادنج: ألواح على القوائم، والقوائم على بارات الألوميتال
        if item.kind == "cladding":
            calc = calculate_item(item)
            for part in calc.parts:
                if part.material_pk is None:
                    continue
                panel_pieces.setdefault(part.material_pk, []).append(
                    Piece(f"{part.name} — {item.name[:18]}", part.width_mm, part.height_mm,
                          part.qty * max(1, item.qty), part.grain)
                )
            if item.frame_material_id:
                for line in calc.linear:
                    bar_pieces.setdefault(item.frame_material_id, []).append(
                        BarPiece(line.name, line.length_mm, line.qty * max(1, item.qty))
                    )
            continue
        calc = calculate(spec_from_item(item))
        for part in calc.parts:
            if part.material_pk is None:
                continue
            panel_pieces.setdefault(part.material_pk, []).append(
                Piece(f"{part.name} — {item.name[:18]}", part.width_mm, part.height_mm,
                      part.qty * max(1, item.qty), part.grain)
            )
        if item.frame_material_id and calc.linear:
            for line in calc.linear:
                bar_pieces.setdefault(item.frame_material_id, []).append(
                    BarPiece(line.name, line.length_mm, line.qty * max(1, item.qty))
                )

    plan = ProjectPlan()
    if not panel_pieces and not bar_pieces and not profile_pieces:
        return plan

    materials = {m.pk: m for m in Material.objects.filter(
        pk__in=set(panel_pieces) | set(bar_pieces)
    )}

    offcuts_by_material = {}
    for offcut in Offcut.objects.filter(material_id__in=list(panel_pieces), is_active=True):
        offcuts_by_material.setdefault(offcut.material_id, []).append(offcut)

    for material_pk, pieces in panel_pieces.items():
        material = materials.get(material_pk)
        if material is None:
            continue
        sheet_w = material.sheet_width_mm or 2440
        sheet_h = material.sheet_height_mm or 1220
        bins = []
        for o in offcuts_by_material.get(material_pk, []):
            for n in range(max(1, o.qty)):
                bins.append(OffcutBin(f"{o.pk}-{n}", o.width_mm, o.height_mm))
        sheets, uses, too_big = nest_with_offcuts(pieces, sheet_w, sheet_h, SHEET_KERF_MM, bins)
        new_m2 = sum(p.area for s in sheets for p in s.placements) / 1_000_000
        offcut_m2 = sum(u.used_area for u in uses) / 1_000_000
        sheet_left = [rect for s in sheets for rect in sheet_leftovers(s, MIN_LEFTOVER_MM, MIN_LEFTOVER_MM, SHEET_KERF_MM)]
        # بقية البقية: اللي فضل من بقية المخزون بعد القص يرجع للمخزون تاني
        stock_left = [rect for u in uses for rect in sheet_leftovers(u, MIN_LEFTOVER_MM, MIN_LEFTOVER_MM, SHEET_KERF_MM)]
        bought_m2 = len(sheets) * sheet_w * sheet_h / 1_000_000
        # الهالك = اللي اتشترى + اللي اتاخد من المخزون - اللي اتقص - اللي رجع مخزون
        lost_m2 = bought_m2 - new_m2 - sum(w * h for w, h in sheet_left + stock_left) / 1_000_000
        plan.panel_groups.append(PanelGroup(
            material=material,
            pieces=pieces,
            sheets=sheets,
            offcut_uses=uses,
            too_big=too_big,
            leftovers=sheet_left + stock_left,
            used_m2=round(new_m2 + offcut_m2, 3),
            new_m2=round(new_m2, 3),
            bought_m2=round(bought_m2, 3),
            lost_m2=max(0.0, lost_m2),
        ))

    systems = {}
    for (system_kind, system_id, name), pieces in profile_pieces.items():
        if not pieces:
            continue
        if (system_kind, system_id) not in systems:
            model = AluSystem if system_kind == "alu" else ProfileSystem
            systems[(system_kind, system_id)] = model.objects.filter(pk=system_id).first()
        system = systems[(system_kind, system_id)]
        if system is None:
            continue
        plan.profile_groups.append(ProfileGroup(
            name=name, system=system,
            plan=cut_bars(pieces, system.bar_length_mm, BAR_KERF_MM, BAR_MIN_REUSABLE_MM),
        ))

    for material_pk, pieces in bar_pieces.items():
        material = materials.get(material_pk)
        if material is None:
            continue
        bar_plan = cut_bars(pieces, BAR_STOCK_MM, BAR_KERF_MM, BAR_MIN_REUSABLE_MM)
        plan.bar_groups.append(BarGroup(material=material, plan=bar_plan))

    return plan
