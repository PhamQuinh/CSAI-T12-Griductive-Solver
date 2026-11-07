"""Resolve structured regions to distinct cells in row-major order."""

from .models import Region


def resolve_region(region: Region, size: int) -> tuple[str, ...]:
    """Validate coordinates; neighbors include diagonals and exclude the center."""
    raise NotImplementedError("Implement region validation and resolution")
