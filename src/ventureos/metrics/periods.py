"""Period arithmetic for financial inputs.

Intake accepts four period formats: `2026-06` (month), `2026-Q2` (quarter),
`2026` (calendar year) and `FY2026` (fiscal year). The calculators need to
know how long a period is, what came just before it, and which periods
describe the same moment in time. That's what `Period` answers.

Months are numbered on one continuous scale (`index`) so that comparisons
are plain integer maths: 2026-06 is index 2026*12 + 6.

Fiscal years are special: we don't know when a company's fiscal year ends,
so an FY period only ever lines up with the identical FY period.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

PeriodKind = Literal["month", "quarter", "year", "fiscal_year"]

_MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_QUARTER = re.compile(r"^(\d{4})-Q([1-4])$")
_YEAR = re.compile(r"^(\d{4})$")
_FISCAL = re.compile(r"^FY(\d{4})$")

_LENGTH: dict[str, int] = {"month": 1, "quarter": 3, "year": 12, "fiscal_year": 12}


def month_index(year: int, month: int) -> int:
    """A continuous month number: Jan 2026 and Dec 2025 differ by exactly 1."""
    return year * 12 + month


def month_label(index: int) -> str:
    """Inverse of month_index: 24318 -> '2026-06'."""
    year, month = divmod(index - 1, 12)
    return f"{year:04d}-{month + 1:02d}"


@dataclass(frozen=True)
class Period:
    kind: PeriodKind
    year: int
    start_month: int  # 1–12. For a fiscal year we assume January only to have an ordering.

    @classmethod
    def parse(cls, text: str) -> "Period":
        if m := _MONTH.match(text):
            return cls("month", int(m[1]), int(m[2]))
        if m := _QUARTER.match(text):
            return cls("quarter", int(m[1]), (int(m[2]) - 1) * 3 + 1)
        if m := _YEAR.match(text):
            return cls("year", int(m[1]), 1)
        if m := _FISCAL.match(text):
            return cls("fiscal_year", int(m[1]), 1)
        raise ValueError(f"period '{text}' must look like 2026, 2026-06, 2026-Q2 or FY2026")

    # --- size and position -----------------------------------------------------

    @property
    def months(self) -> int:
        """How many months the period covers: 1, 3 or 12."""
        return _LENGTH[self.kind]

    @property
    def start_index(self) -> int:
        return month_index(self.year, self.start_month)

    @property
    def end_index(self) -> int:
        """The period's last month on the continuous scale."""
        return self.start_index + self.months - 1

    @property
    def end_label(self) -> str:
        return month_label(self.end_index)

    def sort_key(self) -> tuple[int, int]:
        """Order by last month, then shortest first, so mixed formats sort correctly.

        2026-05 < 2026-06 < 2026-Q2 < 2026: the month and the quarter both end
        in June, and the month comes first because it's shorter. Plain text
        sorting would put '2026-Q2' after '2026-12'."""
        return (self.end_index, self.months)

    # --- neighbours ------------------------------------------------------------

    def previous(self) -> "Period":
        """The period of the same kind immediately before: 2026-01 -> 2025-12, 2026-Q1 -> 2025-Q4."""
        return self._from_start(self.start_index - self.months)

    def shift_years(self, years: int) -> "Period":
        """Same period N years later (negative = earlier): 2026-06 -> 2025-06 for -1."""
        return Period(self.kind, self.year + years, self.start_month)

    def _from_start(self, start_index: int) -> "Period":
        year, month = divmod(start_index - 1, 12)
        return Period(self.kind, year, month + 1)

    # --- display -----------------------------------------------------------------

    def __str__(self) -> str:
        if self.kind == "month":
            return f"{self.year:04d}-{self.start_month:02d}"
        if self.kind == "quarter":
            return f"{self.year:04d}-Q{(self.start_month - 1) // 3 + 1}"
        if self.kind == "year":
            return f"{self.year:04d}"
        return f"FY{self.year:04d}"


def lines_up(a: Period, b: Period, *, a_is_flow: bool, b_is_flow: bool) -> bool:
    """Can two inputs be combined in one calculation?

    - Two *flows* (amounts over a period, e.g. revenue and COGS) must cover
      exactly the same period.
    - A *point* value (a level at the end of a period, e.g. cash or customers)
      lines up with anything that ends in the same month. So cash at 2026-09
      lines up with burn for 2026-Q3.
    - Fiscal years only line up with the identical fiscal year, because we
      don't know when the fiscal year ends.
    """
    if a.kind == "fiscal_year" or b.kind == "fiscal_year":
        return a == b
    if a_is_flow and b_is_flow:
        return a == b
    return a.end_index == b.end_index
