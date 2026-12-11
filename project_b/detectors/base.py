"""Shared types for all detector families."""
from __future__ import annotations

from dataclasses import dataclass, field

PROBLEMS = {
    "a_column_renamed_dropped": "Renamed or dropped column",
    "b_type_change": "Column type change (numbers arriving as strings)",
    "c_date_format_switch": "Date format switch partway through a batch",
    "d_latlon_swap": "Latitude and longitude swapped",
    "e_exact_duplicates": "Exact duplicates",
    "f_near_duplicates": "Near-duplicates (timestamp/text slightly altered)",
    "g_null_spike_agency": "Null spike in one agency's records",
    "h_closed_before_created": "Closed date earlier than created date",
    "i_zip_borough_mismatch": "ZIP code inconsistent with borough",
    "j_complaint_descriptor_mismatch": "Complaint Type inconsistent with Descriptor",
    "k_resolution_status_contradiction": "Resolution Description contradicting Status",
    "l_pii_in_text": "Personal data inside free-text fields",
}
# problems where the unit of truth is the whole batch (schema/agency level)
BATCH_LEVEL = {"a_column_renamed_dropped", "b_type_change", "g_null_spike_agency"}


@dataclass
class Alert:
    problem: str
    detector: str                     # "rules" | "stats" | "llm" | "hybrid"
    batch_flag: bool = False
    rows: set = field(default_factory=set)
    messages: list = field(default_factory=list)

    @property
    def fired(self) -> bool:
        return self.batch_flag or bool(self.rows)

    def explain(self, k: int = 3) -> str:
        return " | ".join(self.messages[:k])
