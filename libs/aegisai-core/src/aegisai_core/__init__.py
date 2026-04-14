"""AegisAI shared library.

Exposes the public surface used by every service in the monorepo:

    from aegisai_core.schemas import UnifiedFinding, Severity
    from aegisai_core.taxonomy import TaxonomyIndex
    from aegisai_core.db import get_session, set_tenant_context
    from aegisai_core.bus import Kafka, Topics
    from aegisai_core.storage import EncryptedS3
    from aegisai_core.auth import TenantContext, current_tenant
"""

from __future__ import annotations

__version__ = "2026.4.0"
