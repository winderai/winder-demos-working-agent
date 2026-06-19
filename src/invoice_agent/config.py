"""Immutable run configuration.

Every value here is concrete by the time it reaches this object. Defaults live at the
entry point (``run.py``), not in this constructor or in the call chain, so there is a
single source of truth for them.
"""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    api_key: str
    model: str
    base_url: str
    max_extract_attempts: int
    max_post_attempts: int
    cache_dir: Path
    prompt_version: str
    erp_failures_before_success: int
