"""ينقل أرقام التخصيمة من حقول النظام لجداول التخصيمات (صف لكل نوع منتج).

قبل الترحيل ده كانت الأرقام محفوظة على النظام نفسه، والقواعد الافتراضية في بايثون.
بعد الترحيل: الحساب بيقرا التخصيمة من صف في الداتا بيز، وبيعدّلها من شاشة
«الخامات والأسعار».
"""
from decimal import Decimal

from django.db import migrations

PRODUCT_TYPES = ["fixed", "casement", "tilt_turn", "door", "sliding"]


def forwards(apps, schema_editor):
    ProfileSystem = apps.get_model("catalog", "ProfileSystem")
    AluSystem = apps.get_model("catalog", "AluSystem")
    CutRule = apps.get_model("catalog", "CutRule")

    for system in ProfileSystem.objects.all():
        for product_type in PRODUCT_TYPES:
            CutRule.objects.get_or_create(
                upvc_system=system, product_type=product_type,
                defaults=dict(
                    family="upvc",
                    frame_sightline_mm=system.frame_sightline_mm,
                    mullion_mm=system.mullion_mm,
                    sash_overlap_mm=system.sash_overlap_mm,
                    glass_sash_deduction_mm=system.glass_sash_deduction_mm,
                    glass_fixed_deduction_mm=system.glass_fixed_deduction_mm,
                    bead_sash_deduction_mm=system.bead_sash_deduction_mm,
                    sliding_sash_width_deduction_mm=system.sliding_sash_width_deduction_mm,
                    sliding_sash_height_deduction_mm=system.sliding_sash_height_deduction_mm,
                    interlock_overlap_mm=system.interlock_overlap_mm,
                    weld_mm=system.weld_mm,
                    steel_setback_mm=system.steel_setback_mm,
                    notes="اتنقلت من أرقام النظام القديمة — ظبّطها على كتالوج المصنّع.",
                ),
            )

    for system in AluSystem.objects.all():
        for product_type in PRODUCT_TYPES:
            CutRule.objects.get_or_create(
                alu_system=system, product_type=product_type,
                defaults=dict(
                    family="alu",
                    frame_sightline_mm=system.frame_sightline_mm,
                    mullion_mm=system.interlock_mm,
                    sash_overlap_mm=Decimal(system.hinged_sash_overlap_mm) * 2,
                    glass_sash_deduction_mm=system.hinged_glass_deduction_mm,
                    glass_fixed_deduction_mm=system.fixed_glass_deduction_mm,
                    bead_sash_deduction_mm=system.hinged_bead_deduction_mm,
                    sliding_sash_width_deduction_mm=system.sliding_sash_width_deduction_mm,
                    sliding_sash_height_deduction_mm=system.sliding_sash_height_deduction_mm,
                    interlock_overlap_mm=system.interlock_overlap_mm,
                    track_mm=system.track_mm,
                    corner_cleats_per_corner=system.corner_cleats_per_corner,
                    notes="اتنقلت من أرقام النظام القديمة — ظبّطها على كتالوج المصنّع.",
                ),
            )


def backwards(apps, schema_editor):
    CutRule = apps.get_model("catalog", "CutRule")
    CutRule.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0006_cut_rules_and_colors"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
