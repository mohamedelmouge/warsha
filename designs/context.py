"""متغيرات القوالب: القسم النشط في القائمة عشان يبان مكانه."""

SECTIONS = {
    "dashboard": "dashboard",
    "projects": "projects",
    "customers": "customers",
    "invoices": "invoices",
    "catalog": "catalog",
    "settings": "settings",
}

PREFIXES = (
    ("shop_settings", "settings"),
    ("project", "projects"),
    ("item", "projects"),
    ("customer", "customers"),
    ("invoice", "invoices"),
    ("catalog", "catalog"),
    ("material", "catalog"),
    ("hardware", "catalog"),
    ("template", "catalog"),
    ("offcut", "catalog"),
)


def nav(request):
    """يرجع القسم النشط (nav_section) من اسم الرابط الحالي."""
    match = getattr(request, "resolver_match", None)
    name = (getattr(match, "url_name", "") or "") if match else ""
    section = SECTIONS.get(name, "")
    if not section:
        for prefix, key in PREFIXES:
            if name.startswith(prefix):
                section = key
                break
    return {"nav_section": section}
