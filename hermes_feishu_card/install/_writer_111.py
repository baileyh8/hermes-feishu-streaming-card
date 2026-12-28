"""Exact v1.1.1 source hashes for the private writer and launcher."""
from __future__ import annotations

from ._writer_110 import FAMILY_SOURCES as _FAMILY_110
from ._writer_110 import LAUNCH_SOURCES as _LAUNCH_110

COMMIT = "4f19896848cf7d09d934ec99c12f1c2e6c7de6ec"

LAUNCH_SOURCES: dict[str, str] = dict(_LAUNCH_110)

FAMILY_SOURCES: dict[str, str] = dict(_FAMILY_110)
FAMILY_SOURCES.update({
    "agent/skill_utils.py": "eba1dc5ffce18af748f68a68bec2b7f04ba704af6e6312b59cbf98ec307bfb6b",
    "gateway/session_authority.py": "0a431a5544ee821b6ed287979addb0ed5b12c3829c5090184c022f4fdb1a5f20",
    "hermes_cli/config_defaults.py": "47a25727e7e6c47f6b6ac8fedd5e58890ad16bb09e481b756fd50773d0e62df5",
})
