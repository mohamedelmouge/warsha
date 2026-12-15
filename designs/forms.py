from django import forms

from catalog.models import AluSystem, Color, Material, ProductTemplate, ProfileSystem

from .models import Customer, Item, Project


class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ["name", "phone", "email", "address", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 2})}


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["customer", "title", "site_address", "status", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 2})}


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = [
            "kind", "name", "template", "width_mm", "height_mm", "depth_mm", "qty",
            "leaf_count", "panes_rows", "panes_cols", "opening", "system", "alu_system",
            "fixed_panes", "module_mm", "frame_spacing_mm",
            "unit_type", "doors", "drawers", "shelves",
            "color", "frame_material", "glass_material", "panel_material", "worktop_material", "back_material",
            "notes",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["template"].queryset = ProductTemplate.objects.filter(is_active=True)
        self.fields["template"].required = False
        self.fields["template"].help_text = "اختار قالب جاهز وهيتنسخ المقاس والخامات."
        self.fields["system"].queryset = ProfileSystem.objects.filter(is_active=True)
        self.fields["system"].required = False
        self.fields["system"].help_text = "لو بتشتغل UPVC: اختار نظام القطاعات، والحساب هيستخدم قص UPVC."
        self.fields["alu_system"].queryset = AluSystem.objects.filter(is_active=True)
        self.fields["alu_system"].required = False
        self.fields["alu_system"].help_text = "لو بتشتغل ألوميتال: اختار النظام، والحساب بيستخدم تخصيمته (من غير لحام)."
        self.fields["module_mm"].help_text = "للكلادنج: عرض الشريحة. صفر = عرض اللوح."
        self.fields["frame_spacing_mm"].help_text = "للكلادنج: كل قد إيه قائم رأسي."
        self.fields["fixed_panes"].help_text = "الضلف اللي مش بتتفتح (ملهاش إكسسوار ولا زجاج ضلفة)."
        self.fields["color"].queryset = Color.objects.filter(is_active=True)
        self.fields["color"].required = False
        self.fields["color"].help_text = "لو القطاع أو اللوح بلون غير الأبيض، فرق سعره بيتحسب من الألوان."
        for field in ("frame_material", "glass_material", "panel_material", "worktop_material", "back_material"):
            self.fields[field].queryset = Material.objects.filter(is_active=True)
            self.fields[field].required = False

    def clean(self):
        data = super().clean()
        kind = data.get("kind")
        if kind == Item.KIND_CLADDING:
            if not data.get("panel_material"):
                self.add_error("panel_material", "وجهة الكلادنج محتاجة لوح ACP.")
        elif kind == Item.KIND_KITCHEN:
            if not data.get("panel_material"):
                self.add_error("panel_material", "وحدة المطبخ محتاجة لوح.")
            if not (data.get("doors") or data.get("drawers")):
                self.add_error("doors", "الوحدة من غير أبواب ولا أدراج — ضيف واحد على الأقل.")
        else:
            if not (data.get("frame_material") or data.get("system") or data.get("alu_system")):
                self.add_error("frame_material", "الباب/الشباك محتاج قطاع، أو نظام UPVC، أو نظام ألوميتال.")
        return data

    def save(self, commit=True):
        item = super().save(commit=False)
        template = self.cleaned_data.get("template")
        if template:
            if not item.width_mm:
                item.width_mm = template.width_mm
            if not item.height_mm:
                item.height_mm = template.height_mm
            if not item.depth_mm:
                item.depth_mm = template.depth_mm
            item.leaf_count = item.leaf_count or template.leaf_count
            item.panes_rows = item.panes_rows or template.panes_rows
            item.panes_cols = item.panes_cols or template.panes_cols
            item.opening = item.opening or template.opening
            item.unit_type = item.unit_type or template.unit_type
            item.doors = item.doors or template.doors
            item.drawers = item.drawers or template.drawers
            item.frame_material = item.frame_material or template.frame_material
            item.glass_material = item.glass_material or template.glass_material
            item.panel_material = item.panel_material or template.panel_material
            item.worktop_material = item.worktop_material or template.worktop_material
        item.apply_defaults()
        if commit:
            item.save()
        return item
