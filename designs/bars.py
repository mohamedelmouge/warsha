"""قص بارات القطاع (٦ متر) — first fit مع knapsack، سُمك المنشار، والبواقي المفيدة.

زي designs/nesting.py بس في بعد واحد: القطاع بييجي بارات ٦ متر، والقطع بتتوزع
عليها. البقية اللي أطول من حد معيّن بتتسجل «قابلة للاستخدام» مش هالك.

الطريقة: القطع بتترتب من الأطول للأقصر، وكل قطعة بتتحط في أقرب بار فيه مكان
بأقل بقية ممكنة (best fit على ترتيب تنازلي). ده نفس فكر أول-ملاءمة مع knapsack
الجشع: بيملا البار بالقطع الأكبر اللي تدخل قبل ما يفتح بار جديد.
"""
from dataclasses import dataclass, field

DEFAULT_STOCK_MM = 6000
DEFAULT_KERF_MM = 3
DEFAULT_MIN_REUSABLE_MM = 300


@dataclass
class BarPiece:
    name: str
    length_mm: int
    qty: int = 1


@dataclass
class BarPlacement:
    name: str
    start_mm: int
    length_mm: int


@dataclass
class Bar:
    index: int
    length_mm: int
    placements: list = field(default_factory=list)

    @property
    def used_mm(self):
        return sum(p.length_mm for p in self.placements)

    @property
    def waste_mm(self):
        return self.length_mm - self.used_mm


@dataclass
class BarPlan:
    bars: list = field(default_factory=list)
    too_long: list = field(default_factory=list)
    reusable: list = field(default_factory=list)  # أطوال البواقي المفيدة
    stock_length_mm: int = DEFAULT_STOCK_MM
    min_reusable_mm: int = DEFAULT_MIN_REUSABLE_MM

    @property
    def used_mm(self):
        return sum(b.used_mm for b in self.bars)

    @property
    def bought_mm(self):
        return len(self.bars) * self.stock_length_mm

    @property
    def waste_mm(self):
        """كل اللي فاضل من البارات، سواء اتحفظ أو راح."""
        return self.bought_mm - self.used_mm

    @property
    def reusable_mm(self):
        return sum(self.reusable)

    @property
    def lost_mm(self):
        """الهالك اللي بيتحمل على العميل: البواقي القصيرة اللي مش هتنفع."""
        return max(0, self.waste_mm - self.reusable_mm)

    @property
    def waste_ratio(self):
        if not self.used_mm:
            return 0.0
        return self.lost_mm / self.used_mm

    @property
    def waste_percent(self):
        return round(self.waste_ratio * 100, 1)


def cut_bars(pieces, stock_length_mm=DEFAULT_STOCK_MM, kerf_mm=DEFAULT_KERF_MM,
             min_reusable_mm=DEFAULT_MIN_REUSABLE_MM):
    """يرجع BarPlan: البارات، القطع الأطول من البار، والبواقي القابلة للاستخدام."""
    plan = BarPlan(stock_length_mm=stock_length_mm, min_reusable_mm=min_reusable_mm)

    queue = []
    for piece in pieces:
        if piece.length_mm <= 0:
            continue
        for _ in range(max(1, piece.qty)):
            if piece.length_mm > stock_length_mm:
                plan.too_long.append(piece)
            else:
                queue.append(piece)
    queue.sort(key=lambda p: p.length_mm, reverse=True)

    for piece in queue:
        best = None
        best_left = None
        for bar in plan.bars:
            space = bar.length_mm - bar.used_mm - (kerf_mm if bar.placements else 0)
            if piece.length_mm <= space:
                left = space - piece.length_mm
                if best_left is None or left < best_left:
                    best, best_left = bar, left
        if best is None:
            best = Bar(index=len(plan.bars) + 1, length_mm=stock_length_mm)
            plan.bars.append(best)
            start = 0
        else:
            start = best.used_mm + kerf_mm
        best.placements.append(BarPlacement(piece.name, start, piece.length_mm))

    for bar in plan.bars:
        remaining = bar.length_mm - bar.used_mm
        if remaining >= min_reusable_mm:
            plan.reusable.append(remaining)

    return plan


def plan_from_parts(linear_parts, qty=1, **kwargs):
    """يبني قطع البارات من LinearPart اللي في designs/calc.py."""
    pieces = [BarPiece(p.name, p.length_mm, p.qty * max(1, qty)) for p in linear_parts]
    return cut_bars(pieces, **kwargs)
