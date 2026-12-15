"""رسم القطع بالـ SVG من نفس بيانات الحساب.

مفيش أي مكتبة رسم: نص SVG بيتولد في بايثون، فالشكل على الشاشة هو نفس المقاسات
اللي بتتحسب منها الفاتورة.
"""


def _esc(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _dim_h(x1, x2, y, label, fs):
    return (
        f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="#a3947e" stroke-width="{max(2, fs / 12)}"/>'
        f'<line x1="{x1}" y1="{y - fs / 3}" x2="{x1}" y2="{y + fs / 3}" stroke="#a3947e" stroke-width="{max(2, fs / 12)}"/>'
        f'<line x1="{x2}" y1="{y - fs / 3}" x2="{x2}" y2="{y + fs / 3}" stroke="#a3947e" stroke-width="{max(2, fs / 12)}"/>'
        f'<text x="{(x1 + x2) / 2}" y="{y + fs * 1.1}" font-size="{fs}" fill="#6d5f4d" text-anchor="middle">{_esc(label)}</text>'
    )


def _dim_v(y1, y2, x, label, fs):
    return (
        f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="#a3947e" stroke-width="{max(2, fs / 12)}"/>'
        f'<line x1="{x - fs / 3}" y1="{y1}" x2="{x + fs / 3}" y2="{y1}" stroke="#a3947e" stroke-width="{max(2, fs / 12)}"/>'
        f'<line x1="{x - fs / 3}" y1="{y2}" x2="{x + fs / 3}" y2="{y2}" stroke="#a3947e" stroke-width="{max(2, fs / 12)}"/>'
        f'<text x="{x + fs * 0.95}" y="{(y1 + y2) / 2}" font-size="{fs}" fill="#6d5f4d" '
        f'text-anchor="middle" transform="rotate(-90 {x + fs * 0.95} {(y1 + y2) / 2})">{_esc(label)}</text>'
    )


def frame_svg(spec, calc=None, title=None):
    """واجهة باب أو شباك: إطار، قوائم، زجاج، اتجاه الفتح، ومقاسات."""
    w, h = spec.width_mm, spec.height_mm
    fw = spec.frame.profile_width_mm if spec.frame else 60
    fs = max(28, int(min(w, h) * 0.055))
    pad = int(fs * 3.2)
    vb_w, vb_h = w + pad * 2, h + int(pad * 1.5)
    cols = max(1, spec.panes_cols)
    rows = max(1, spec.panes_rows)
    inner_w = max(w - 2 * fw, 10)
    inner_h = max(h - 2 * fw, 10)
    pane_w = (inner_w - (cols - 1) * fw) / cols
    pane_h = (inner_h - (rows - 1) * fw) / rows

    out = [
        f'<svg viewBox="0 0 {vb_w} {vb_h}" xmlns="http://www.w3.org/2000/svg" class="drawing" role="img">',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#e8e0d4" stroke="#4a3f35" stroke-width="{max(2, fw / 6)}"/>',
        f'<rect x="{fw}" y="{fw}" width="{inner_w}" height="{inner_h}" fill="#f7f4ef"/>',
    ]

    glass_color = "#bfdcea" if spec.glass else "#efe9df"
    for r in range(rows):
        for c in range(cols):
            x = fw + c * (pane_w + fw)
            y = fw + r * (pane_h + fw)
            out.append(
                f'<rect x="{x:.0f}" y="{y:.0f}" width="{pane_w:.0f}" height="{pane_h:.0f}" '
                f'fill="{glass_color}" stroke="#4a3f35" stroke-width="2"/>'
            )
    if spec.kind == "door" and spec.panel and spec.opening != "sliding":
        out.append(
            f'<rect x="{fw + 10}" y="{fw + 10}" width="{inner_w - 20}" height="{inner_h - 20}" fill="#d9c9ae" stroke="#8a7455" stroke-width="2"/>'
        )

    # اتجاه الفتح
    if spec.opening in ("casement", "tilt_turn"):
        out.append(
            f'<path d="M {fw} {fw} L {fw + inner_w * 0.9:.0f} {fw} A {inner_w * 0.9:.0f} {inner_w * 0.9:.0f} 0 0 1 {fw} {fw + inner_w * 0.9:.0f}" '
            f'fill="none" stroke="#b4651f" stroke-width="2" stroke-dasharray="7 5"/>'
        )
    elif spec.opening == "sliding":
        out.append(f'<line x1="{fw}" y1="{h / 2}" x2="{w - fw}" y2="{h / 2}" stroke="#b4651f" stroke-width="2" stroke-dasharray="9 6"/>')
        out.append(f'<text x="{w / 2}" y="{h / 2 - 10}" class="dimtext" text-anchor="middle">سحاب</text>')
    elif spec.opening == "double":
        out.append(
            f'<path d="M {fw} {h - fw} A {inner_w / 2:.0f} {inner_w / 2:.0f} 0 0 1 {w / 2:.0f} {fw}" fill="none" stroke="#b4651f" stroke-width="2" stroke-dasharray="7 5"/>'
        )

    out.append(_dim_h(0, w, h + pad * 0.45, f"{w} مم", fs))
    out.append(_dim_v(0, h, w + pad * 0.45, f"{h} مم", fs))
    label = title or ("باب" if spec.kind == "door" else "شباك")
    out.append(f'<text x="0" y="{h + pad * 1.25}" font-size="{int(fs * 1.15)}" font-weight="700" fill="#2b2520">{_esc(label)}</text>')
    out.append("</svg>")
    return "".join(out)


def cladding_svg(spec, title=None):
    """وجهة كلادنج: شرايح اللوح والقوائم الرأسية بمقاساتها."""
    w, h = spec.width_mm, spec.height_mm
    fs = max(28, int(min(w, h) * 0.05))
    pad = int(fs * 3.2)
    sheet_w = spec.panel.sheet_width_mm if spec.panel else 1220
    sheet_h = spec.panel.sheet_height_mm if spec.panel else 2440
    module = spec.module_mm or sheet_w
    spacing = spec.frame_spacing_mm or 600
    import math
    cols = max(1, math.ceil(w / module))
    rows = max(1, math.ceil(h / sheet_h))
    out = [
        f'<svg viewBox="0 0 {w + pad * 2} {h + int(pad * 1.5)}" xmlns="http://www.w3.org/2000/svg" class="drawing" role="img">',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#eef1f4" stroke="#4a3f35" stroke-width="{max(3, fs / 8)}"/>',
    ]
    x = 0
    for c in range(cols):
        col_w = min(module, w - x)
        if col_w <= 0:
            break
        y = 0
        for r in range(rows):
            piece_h = min(sheet_h, h - y)
            if piece_h <= 0:
                break
            fill = "#dfe6ec" if (c + r) % 2 == 0 else "#cdd8e1"
            out.append(f'<rect x="{x}" y="{y}" width="{col_w}" height="{piece_h}" fill="{fill}" stroke="#7d8a95" stroke-width="2"/>')
            y += piece_h
        x += col_w
    # القوائم الرأسية
    fx = 0
    while fx <= w:
        out.append(f'<line x1="{fx}" y1="0" x2="{fx}" y2="{h}" stroke="#8a7455" stroke-width="4" stroke-dasharray="12 8"/>')
        fx += spacing
    out.append(_dim_h(0, w, h + pad * 0.45, f"{w} مم", fs))
    out.append(_dim_v(0, h, w + pad * 0.45, f"{h} مم", fs))
    label = title or "وجهة كلادنج"
    out.append(f'<text x="0" y="{h + pad * 1.2}" font-size="{int(fs * 1.1)}" font-weight="700" fill="#2b2520">{_esc(label)}</text>')
    out.append(f'<text x="{w}" y="{h + pad * 1.2}" font-size="{int(fs * 0.85)}" fill="#6d5f4d" text-anchor="end">شريحة {module} مم · قوائم كل {spacing} مم</text>')
    out.append("</svg>")
    return "".join(out)


def kitchen_svg(spec, title=None):
    """واجهة وحدة مطبخ: أبواب وأدراج بمقاساتها."""
    w, h = spec.width_mm, spec.height_mm
    fs = max(28, int(min(w, h) * 0.055))
    pad = int(fs * 3.2)
    out = [
        f'<svg viewBox="0 0 {w + pad * 2} {h + int(pad * 1.6)}" xmlns="http://www.w3.org/2000/svg" class="drawing" role="img">',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#e8e0d4" stroke="#4a3f35" stroke-width="4"/>',
    ]
    band = 0
    if spec.unit_type == "base":
        band = int(fs * 1.7)
        out.append(f'<rect x="-6" y="0" width="{w + 12}" height="{band}" fill="#8d8377" stroke="#4a3f35" stroke-width="2"/>')
        out.append(f'<text x="{w / 2}" y="{band * 0.74}" font-size="{int(fs * 0.7)}" text-anchor="middle" fill="#fff">سطح عمل</text>')
    body_y = band + 6
    body_h = h - body_y - 10
    out.append(f'<rect x="8" y="{body_y}" width="{w - 16}" height="{body_h}" fill="#f7f4ef" stroke="#4a3f35" stroke-width="2"/>')

    drawers_h = min(spec.drawers * 200, body_h * 0.7) if spec.drawers else 0
    if spec.drawers:
        dh = drawers_h / spec.drawers
        for i in range(spec.drawers):
            y = body_y + i * dh
            out.append(f'<rect x="14" y="{y + 3:.0f}" width="{w - 28}" height="{dh - 6:.0f}" fill="#e6dbc7" stroke="#8a7455" stroke-width="1.5"/>')
            out.append(f'<line x1="{w / 2 - 40}" y1="{y + dh / 2:.0f}" x2="{w / 2 + 40}" y2="{y + dh / 2:.0f}" stroke="#6b5a45" stroke-width="5"/>')
    if spec.doors:
        dw = (w - 28) / spec.doors
        top = body_y + drawers_h + 4
        dh2 = body_h - drawers_h - 8
        for i in range(spec.doors):
            x = 14 + i * dw
            out.append(f'<rect x="{x:.0f}" y="{top:.0f}" width="{dw - 6:.0f}" height="{dh2:.0f}" fill="#efe6d6" stroke="#8a7455" stroke-width="1.5"/>')
            hx = x + (dw - 6) * 0.82 if i % 2 == 0 else x + (dw - 6) * 0.12
            out.append(f'<rect x="{hx:.0f}" y="{top + dh2 * 0.35:.0f}" width="10" height="{dh2 * 0.3:.0f}" rx="4" fill="#6b5a45"/>')
    out.append(_dim_h(0, w, h + pad * 0.45, f"{w} مم", fs))
    out.append(_dim_v(0, h, w + pad * 0.45, f"{h} مم", fs))
    depth = spec.depth_mm or 0
    if depth:
        out.append(f'<text x="0" y="{h + pad * 1.3}" font-size="{int(fs * 1.1)}" font-weight="700" fill="#2b2520">العمق {depth} مم</text>')
    out.append("</svg>")
    return "".join(out)


def kitchen_plan_svg(items, title="تخطيط المطبخ"):
    """مسقط أفقي: الوحدات على الحيطة بطولها الحقيقي."""
    if not items:
        return ""
    run = []
    for item in items:
        run.extend([item] * max(1, item.qty))
    items = run
    total_w = sum(i.width_mm for i in items)
    max_d = max((i.depth_mm or 600) for i in items)
    fs = max(30, int(min(total_w, max_d * 3) * 0.045))
    pad = int(fs * 3)
    scale_h = max_d + int(fs * 3)
    out = [
        f'<svg viewBox="0 0 {total_w + pad * 2} {scale_h + pad}" xmlns="http://www.w3.org/2000/svg" class="drawing" role="img">',
        f'<line x1="0" y1="0" x2="{total_w}" y2="0" stroke="#4a3f35" stroke-width="14"/>',
    ]
    x = 0
    for item in items:
        d = item.depth_mm or 600
        fill = {"base": "#d9c9ae", "wall": "#cbd8cf", "tall": "#c9c2b6"}.get(item.unit_type, "#d9c9ae")
        out.append(
            f'<rect x="{x}" y="7" width="{item.width_mm}" height="{d}" fill="{fill}" stroke="#4a3f35" stroke-width="2"/>'
        )
        out.append(
            f'<text x="{x + item.width_mm / 2}" y="{d / 2}" font-size="{fs}" fill="#4a3f35" text-anchor="middle">{_esc(item.name[:14])}</text>'
        )
        out.append(f'<text x="{x + item.width_mm / 2}" y="{d / 2 + fs * 1.2}" font-size="{int(fs * 0.85)}" fill="#6d5f4d" text-anchor="middle">{item.width_mm}</text>')
        x += item.width_mm
    out.append(_dim_h(0, total_w, max_d + fs * 1.4, f"طول الوحدات {total_w} مم", fs))
    out.append(f'<text x="0" y="{max_d + fs * 3}" font-size="{int(fs * 1.15)}" font-weight="700" fill="#2b2520">{_esc(title)}</text>')
    out.append("</svg>")
    return "".join(out)


def sheet_svg(sheet, sheet_w=None, sheet_h=None):
    """رسم لوح واحد بقطعه، بمقاسات وخط مقروء."""
    w = sheet.width_mm
    h = sheet.height_mm
    fs = max(30, int(min(w, h) * 0.035))
    pad = int(fs * 1.2)
    out = [
        f'<svg viewBox="0 0 {w + pad * 2} {h + pad * 2}" xmlns="http://www.w3.org/2000/svg" class="drawing drawing-sheet" role="img">',
        f'<rect x="{pad}" y="{pad}" width="{w}" height="{h}" fill="#fbf8f2" stroke="#4a3f35" stroke-width="{max(3, fs / 8)}"/>',
    ]
    for p in sheet.placements:
        out.append(
            f'<rect x="{pad + p.x}" y="{pad + p.y}" width="{p.w}" height="{p.h}" fill="#d9c9ae" stroke="#8a7455" stroke-width="2"/>'
        )
        cx = pad + p.x + p.w / 2
        cy = pad + p.y + p.h / 2
        out.append(f'<text x="{cx}" y="{cy - fs * 0.1}" font-size="{fs}" fill="#4a3f35" text-anchor="middle">{_esc(p.name[:22])}</text>')
        out.append(
            f'<text x="{cx}" y="{cy + fs * 1.1}" font-size="{int(fs * 0.9)}" fill="#6d5f4d" text-anchor="middle">{p.w}×{p.h}</text>'
        )
    out.append(
        f'<text x="{pad}" y="{pad - fs * 0.35}" font-size="{fs}" fill="#6d5f4d">لوح {sheet.index} — {w}×{h} مم</text>'
    )
    out.append("</svg>")
    return "".join(out)


def bars_svg(bar_plan, title="بارات القطاع"):
    """رسم بارات القطاع: كل بار شريط أفقي والقطع عليه بمقاساتها."""
    if not bar_plan.bars:
        return ""
    stock = bar_plan.stock_length_mm
    row_h = 70
    gap = 18
    fs = max(20, int(stock * 0.012))
    height = len(bar_plan.bars) * (row_h + gap) + gap + fs * 2
    out = [
        f'<svg viewBox="0 0 {stock + 40} {height}" xmlns="http://www.w3.org/2000/svg" class="drawing drawing-sheet" role="img">'
    ]
    y = gap
    for bar in bar_plan.bars:
        out.append(f'<rect x="10" y="{y}" width="{stock}" height="{row_h}" fill="#fbf8f2" stroke="#4a3f35" stroke-width="3"/>')
        for i, p in enumerate(bar.placements):
            fill = "#d9c9ae" if i % 2 == 0 else "#cbb894"
            out.append(
                f'<rect x="{10 + p.start_mm}" y="{y + 4}" width="{p.length_mm}" height="{row_h - 8}" fill="{fill}" stroke="#8a7455" stroke-width="1.5"/>'
            )
            if p.length_mm > stock * 0.08:
                out.append(
                    f'<text x="{10 + p.start_mm + p.length_mm / 2}" y="{y + row_h / 2 + fs / 3}" font-size="{fs}" fill="#4a3f35" text-anchor="middle">{p.length_mm}</text>'
                )
        if bar.waste_mm > 0:
            out.append(
                f'<text x="{10 + bar.used_mm + bar.waste_mm / 2}" y="{y + row_h / 2 + fs / 3}" font-size="{fs}" fill="#8c3225" text-anchor="middle">{bar.waste_mm}</text>'
            )
        out.append(f'<text x="10" y="{y - 3}" font-size="{fs}" fill="#6d5f4d">بار {bar.index}</text>')
        y += row_h + gap
    out.append(f'<text x="10" y="{y + fs}" font-size="{fs}" fill="#6d5f4d">{title} — {stock} مم</text>')
    out.append("</svg>")
    return "".join(out)
