"""Semver version negotiation for mesh capabilities.

Supports semver range matching for capability discovery:
- Exact: "1.0.0"
- Caret: "^1.0.0" (>=1.0.0, <2.0.0)
- Tilde: "~1.2.0" (>=1.2.0, <1.3.0)
- Ranges: "1.0.0 - 2.0.0", ">=1.0.0 <2.0.0"
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional, Tuple

from loguru import logger


@dataclass
class Version:
    """Semantic version representation."""

    major: int
    minor: int
    patch: int
    prerelease: Optional[str] = None
    metadata: Optional[str] = None

    @classmethod
    def parse(cls, version_str: str) -> Version:
        """Parse semver version string.

        Args:
            version_str: Version string (e.g., "1.2.3", "1.0.0-alpha", "1.0.0+build.1").

        Returns:
            Parsed Version object.

        Raises:
            ValueError: If version string is invalid.
        """
        version_str = version_str.strip()

        # Pattern: major.minor.patch[-prerelease][+metadata]
        pattern = r"^(\d+)\.(\d+)\.(\d+)(?:-([a-zA-Z0-9.-]+))?(?:\+([a-zA-Z0-9.-]+))?$"
        match = re.match(pattern, version_str)

        if not match:
            raise ValueError(f"Invalid semver format: {version_str}")

        major, minor, patch, prerelease, metadata = match.groups()

        return cls(
            major=int(major),
            minor=int(minor),
            patch=int(patch),
            prerelease=prerelease,
            metadata=metadata,
        )

    def __str__(self) -> str:
        """Convert to string representation."""
        version = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            version += f"-{self.prerelease}"
        if self.metadata:
            version += f"+{self.metadata}"
        return version

    def __eq__(self, other: object) -> bool:
        """Check equality (ignoring metadata)."""
        if not isinstance(other, Version):
            return NotImplemented
        return (
            self.major == other.major
            and self.minor == other.minor
            and self.patch == other.patch
            and self.prerelease == other.prerelease
        )

    def __lt__(self, other: Version) -> bool:
        """Check if less than (ignoring metadata)."""
        if self.major != other.major:
            return self.major < other.major
        if self.minor != other.minor:
            return self.minor < other.minor
        if self.patch != other.patch:
            return self.patch < other.patch

        # Prerelease: empty > non-empty
        if self.prerelease is None and other.prerelease is None:
            return False
        if self.prerelease is None:
            return False  # self is greater
        if other.prerelease is None:
            return True  # other is greater

        # Both have prerelease: lexicographic comparison
        return self.prerelease < other.prerelease

    def __le__(self, other: Version) -> bool:
        """Check if less than or equal."""
        return self < other or self == other

    def __gt__(self, other: Version) -> bool:
        """Check if greater than."""
        return other < self

    def __ge__(self, other: Version) -> bool:
        """Check if greater than or equal."""
        return other <= self


class VersionRange:
    """Semver range specification."""

    def __init__(self, spec: str) -> None:
        """Initialize version range from specification.

        Args:
            spec: Version range spec (e.g., "^1.0.0", "~1.2.0", ">=1.0.0 <2.0.0").
        """
        self.spec = spec.strip()
        self.min_version: Optional[Version] = None
        self.max_version: Optional[Version] = None
        self.min_inclusive = True
        self.max_inclusive = True

        self._parse_spec()

    def _parse_spec(self) -> None:
        """Parse the version range specification."""
        spec = self.spec

        # Caret range: ^1.0.0 -> >=1.0.0, <2.0.0
        if spec.startswith("^"):
            version_str = spec[1:].strip()
            version = Version.parse(version_str)
            self.min_version = version
            self.min_inclusive = True
            # Max is next major version
            self.max_version = Version(version.major + 1, 0, 0)
            self.max_inclusive = False
            return

        # Tilde range: ~1.2.0 -> >=1.2.0, <1.3.0
        if spec.startswith("~"):
            version_str = spec[1:].strip()
            version = Version.parse(version_str)
            self.min_version = version
            self.min_inclusive = True
            # Max is next minor version
            self.max_version = Version(version.major, version.minor + 1, 0)
            self.max_inclusive = False
            return

        # Dash range: 1.0.0 - 2.0.0
        if " - " in spec:
            parts = spec.split(" - ")
            if len(parts) == 2:
                self.min_version = Version.parse(parts[0].strip())
                self.max_version = Version.parse(parts[1].strip())
                self.min_inclusive = True
                self.max_inclusive = True
                return

        # Complex range: >=1.0.0 <2.0.0
        # Split by whitespace but keep operators
        pattern = (
            r"(>=|>|<=|<|=)(\d+\.\d+\.\d+(?:-[a-zA-Z0-9.-]+)?(?:\+[a-zA-Z0-9.-]+)?)"
        )
        matches = re.findall(pattern, spec)

        if matches:
            for operator, version_str in matches:
                version = Version.parse(version_str)

                if operator in (">=", "="):
                    self.min_version = version
                    self.min_inclusive = True
                elif operator == ">":
                    self.min_version = version
                    self.min_inclusive = False
                elif operator == "<=":
                    self.max_version = version
                    self.max_inclusive = True
                elif operator == "<":
                    self.max_version = version
                    self.max_inclusive = False
            return

        # Exact version: 1.0.0
        version = Version.parse(spec)
        self.min_version = version
        self.max_version = version
        self.min_inclusive = True
        self.max_inclusive = True

    def matches(self, version: Version) -> bool:
        """Check if version matches this range.

        Args:
            version: Version to check.

        Returns:
            True if version is in range.
        """
        if self.min_version:
            if self.min_inclusive:
                if version < self.min_version:
                    return False
            else:
                if version <= self.min_version:
                    return False

        if self.max_version:
            if self.max_inclusive:
                if version > self.max_version:
                    return False
            else:
                if version >= self.max_version:
                    return False

        return True

    def matches_string(self, version_str: str) -> bool:
        """Check if version string matches this range.

        Args:
            version_str: Version string to check.

        Returns:
            True if version matches range.
        """
        try:
            version = Version.parse(version_str)
            return self.matches(version)
        except ValueError:
            return False


class VersionResolver:
    """Resolve capability versions using semver matching."""

    @staticmethod
    def find_compatible(
        requested_spec: str,
        available_versions: list[str],
    ) -> Optional[str]:
        """Find best compatible version from available versions.

        Args:
            requested_spec: Requested version spec (e.g., "^1.0.0").
            available_versions: List of available version strings.

        Returns:
            Best matching version, or None if no match.
        """
        try:
            range_spec = VersionRange(requested_spec)
        except ValueError as e:
            logger.warning(f"Invalid version spec {requested_spec}: {e}")
            return None

        # Filter matching versions
        matching = [v for v in available_versions if range_spec.matches_string(v)]

        if not matching:
            return None

        # Return highest matching version
        try:
            versions = [(v, Version.parse(v)) for v in matching]
            versions.sort(key=lambda x: x[1], reverse=True)
            return versions[0][0]
        except ValueError:
            return matching[0]  # Fallback to first match

    @staticmethod
    def is_compatible(requirement: str, available_version: str) -> bool:
        """Check if available version satisfies requirement.

        Args:
            requirement: Version requirement spec.
            available_version: Version to check.

        Returns:
            True if compatible.
        """
        try:
            range_spec = VersionRange(requirement)
            return range_spec.matches_string(available_version)
        except ValueError:
            logger.warning(f"Invalid version spec {requirement}")
            return False
