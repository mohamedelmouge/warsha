from django import forms

from .models import (AluProfile, AluSystem, Color, CutRule, Hardware, Material, Offcut,
                     ProductTemplate, ProfileSystem, ShopSettings)


class MaterialForm(forms.ModelForm):
    class Meta:
        model = Material
        fields = ["name", "kind", "unit", "price", "thickness_mm", "profile_width_mm",
                  "sheet_width_mm", "sheet_height_mm", "color", "is_active"]


class HardwareForm(forms.ModelForm):
    class Meta:
        model = Hardware
        fields = ["name", "role", "unit", "price", "is_active"]


class ShopSettingsForm(forms.ModelForm):
    class Meta:
        model = ShopSettings
        fields = ["shop_name", "phone", "address", "currency", "vat_rate", "labor_rate_m2", "waste_percent"]


class ProductTemplateForm(forms.ModelForm):
    class Meta:
        model = ProductTemplate
        fields = ["name", "kind", "width_mm", "height_mm", "depth_mm", "leaf_count", "panes_rows",
                  "panes_cols", "opening", "unit_type", "doors", "drawers", "shelves",
                  "frame_material", "glass_material", "panel_material", "worktop_material", "is_active"]


class OffcutForm(forms.ModelForm):
    class Meta:
        model = Offcut
        fields = ["material", "width_mm", "height_mm", "qty", "note"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["material"].queryset = Material.objects.filter(is_active=True)


class AluSystemForm(forms.ModelForm):
    class Meta:
        model = AluSystem
        fields = ["name", "depth_mm", "bar_length_mm", "price_basis", "glazing_gasket", "notes", "is_active"]


class UpvcSystemForm(forms.ModelForm):
    class Meta:
        model = ProfileSystem
        fields = ["name", "depth_mm", "chambers", "bar_length_mm", "steel_required", "steel_material",
                  "frame_gasket", "sash_gasket", "glazing_gasket", "notes", "is_active"]


class CutRuleForm(forms.ModelForm):
    """شاشة التخصيمة: كل أرقام القص لنظام ونوع منتج واحد."""

    class Meta:
        model = CutRule
        fields = ["product_type", "name", "frame_sightline_mm", "mullion_mm", "sash_overlap_mm",
                  "glass_sash_deduction_mm", "glass_fixed_deduction_mm", "bead_sash_deduction_mm",
                  "sliding_sash_width_deduction_mm", "sliding_sash_height_deduction_mm",
                  "interlock_overlap_mm", "weld_mm", "steel_setback_mm", "track_mm",
                  "corner_cleats_per_corner", "notes", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if not field.required:
                field.widget.attrs.setdefault("placeholder", "0")


class ColorForm(forms.ModelForm):
    class Meta:
        model = Color
        fields = ["name", "code", "hex_code", "surcharge_percent", "is_active"]


class AluProfileForm(forms.ModelForm):
    class Meta:
        model = AluProfile
        fields = ["system", "kind", "name", "price_per_m", "weight_kg_per_m", "price_per_kg",
                  "sightline_mm", "is_active"]
