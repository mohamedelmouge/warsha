from django import forms

from .models import Hardware, Material, Offcut, ProductTemplate, ShopSettings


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
