"""Structured input for the tax calculator (all amounts are annual, in rupees)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
import math


@dataclass
class TaxInput:
    age: int                          # taxpayer age on 31 March of the FY
    basic_salary: float               # basic + DA (forming part of retirement benefits)
    hra_received: float = 0.0         # HRA component of salary
    other_salary: float = 0.0         # special allowance, bonus, other taxable salary
    rent_paid: float = 0.0            # annual rent actually paid
    metro: bool = False               # lives in Delhi / Mumbai / Kolkata / Chennai
    inv_80c: float = 0.0              # PF, PPF, ELSS, LIC, tuition fees, principal repaid ...
    nps_80ccd_1b: float = 0.0         # own extra NPS contribution
    health_ins_self: float = 0.0      # mediclaim for self / spouse / children
    health_ins_parents: float = 0.0   # mediclaim for parents
    parents_senior: bool = False      # at least one parent insured is 60+
    home_loan_interest: float = 0.0   # interest on loan for self-occupied house
    fy: str = "2024-25"

    def __post_init__(self):
        if type(self.age) is not int or not 0 <= self.age <= 120:
            raise ValueError("Age must be an integer between 0 and 120.")

        if self.fy not in ("2024-25", "2025-26"):
            raise ValueError(f"Unsupported financial year: {self.fy}")

        monetary_fields = (
            "basic_salary", "hra_received", "other_salary",
            "rent_paid", "inv_80c", "nps_80ccd_1b",
            "health_ins_self", "health_ins_parents",
            "home_loan_interest"
        )

        for name in monetary_fields:
            value = getattr(self, name)

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value < 0
            ):
                raise ValueError(
                    f"{name} must be a finite, non-negative number."
                )

        for name in ("metro", "parents_senior"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} must be a boolean.")

    @property
    def gross_salary(self) -> float:
        return self.basic_salary + self.hra_received + self.other_salary

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "TaxInput":
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names and v is not None})


REQUIRED_FIELDS = ["age", "basic_salary"]
