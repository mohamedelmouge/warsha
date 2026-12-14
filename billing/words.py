"""تفقيط المبلغ بالعربي: 1250.50 -> فقط ألف ومائتان وخمسون جنيهًا مصريًا و 50 قرشًا لا غير."""

ONES = ["", "واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة"]
TEENS = ["عشرة", "أحد عشر", "اثنا عشر", "ثلاثة عشر", "أربعة عشر", "خمسة عشر",
         "ستة عشر", "سبعة عشر", "ثمانية عشر", "تسعة عشر"]
TENS = ["", "", "عشرون", "ثلاثون", "أربعون", "خمسون", "ستون", "سبعون", "ثمانون", "تسعون"]
HUNDREDS = ["", "مائة", "مائتان", "ثلاثمائة", "أربعمائة", "خمسمائة", "ستمائة", "سبعمائة", "ثمانمائة", "تسعمائة"]


def _below_thousand(n):
    parts = []
    h, rest = divmod(n, 100)
    if h:
        parts.append(HUNDREDS[h])
    if 10 <= rest < 20:
        parts.append(TEENS[rest - 10])
    else:
        t, o = divmod(rest, 10)
        if o:
            parts.append(ONES[o])
        if t:
            parts.append(TENS[t])
    return " و".join(parts)


def _scales(n, singular, dual, plural):
    """يمثل خانة (ألف/مليون) بصيغة عربية سليمة."""
    if n == 1:
        return singular
    if n == 2:
        return dual
    if 3 <= n <= 10:
        return f"{_below_thousand(n)} {plural}"
    return f"{_below_thousand(n)} {singular}"


def integer_words(n):
    if n == 0:
        return "صفر"
    parts = []
    millions, rest = divmod(n, 1_000_000)
    thousands, rest = divmod(rest, 1000)
    if millions:
        parts.append(_scales(millions, "مليون", "مليونان", "ملايين"))
    if thousands:
        parts.append(_scales(thousands, "ألف", "ألفان", "آلاف"))
    if rest:
        parts.append(_below_thousand(rest))
    return " و".join(p for p in parts if p)


def tafqeet(amount, currency="جنيهًا مصريًا", sub="قرشًا"):
    from decimal import Decimal, ROUND_HALF_UP

    value = Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    pounds = int(value)
    piasters = int((value - pounds) * 100)
    text = f"فقط {integer_words(pounds)} {currency}"
    if piasters:
        text += f" و{integer_words(piasters)} {sub}"
    return text + " لا غير"
