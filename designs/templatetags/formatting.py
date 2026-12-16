"""تنسيق الأرقام والتواريخ في الشاشات.

قواعد مأخوذة من أخطاء شائعة في لوحات المعلومات: رقم كبير من غير فواصل بيكسر
البطاقة، والشهر برقم بيتلخبط (12/08 أغسطس ولا ديسمبر؟).
"""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django import template
from django.utils.html import format_html

register = template.Library()

AR_MONTHS = {
    1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل", 5: "مايو", 6: "يونيو",
    7: "يوليو", 8: "أغسطس", 9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر",
}


def _decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _trim(text):
    return text.rstrip("0").rstrip(".") if "." in text else text


@register.filter
def thousands(value, decimals=0):
    """فواصل الآلاف: 1284950.75 -> 1,284,951 (بصفر خانة) أو 1,284,950.75 (بخانتين)."""
    number = _decimal(value)
    if number is None:
        return value
    places = int(decimals or 0)
    return f"{number:,.{places}f}"


@register.filter
def money_short(value):
    """اختصار المبالغ الكبيرة للبطاقات: 1.28 مليون / 128.5 ألف / 9,500."""
    number = _decimal(value)
    if number is None:
        return value
    sign = "-" if number < 0 else ""
    number = abs(number)
    if number >= 1_000_000:
        return f"{sign}{_trim(f'{number / 1_000_000:.2f}')} مليون"
    if number >= 10_000:
        return f"{sign}{_trim(f'{number / 1_000:.1f}')} ألف"
    return f"{sign}{number:,.0f}"


@register.filter
def date_ar(value):
    """15 ديسمبر 2026 — الشهر باسمه، مش رقم يلتبس."""
    if not value:
        return "—"
    moment = value
    if isinstance(moment, datetime):
        moment = moment.date()
    if not isinstance(moment, date):
        return value
    return f"{moment.day} {AR_MONTHS.get(moment.month, moment.month)} {moment.year}"


PROJECT_TONES = {"draft": "tag-amber", "approved": "tag-green", "invoiced": "tag-blue"}
INVOICE_TONES = {"draft": "", "sent": "tag-amber", "paid": "tag-green"}


@register.simple_tag
def status_tag(status, label, kind="project"):
    """شارة الحالة بلون معناه ثابت: مستني = أصفر، خلص/مدفوع = أخضر، اتفوتر = أزرق، مسودة = رمادي."""
    tones = INVOICE_TONES if kind == "invoice" else PROJECT_TONES
    tone = tones.get(status, "")
    return format_html('<span class="tag {}">{}</span>', tone, label)
