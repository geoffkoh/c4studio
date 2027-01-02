"""What Structurizr has removed and c4studio is retiring.

Said the same of DSL and of workspace JSON. ``docs/compatibility.md`` has the
rule: a warning that names the replacement, for at least a minor release.
"""

from __future__ import annotations

from c4studio.models import Branding

#: The code every such warning carries.
DEPRECATED = "deprecated"


def branding_message(branding: Branding) -> str:
    """Say that ``branding`` is going, and what to write for each part of it."""
    message = "'branding' is deprecated, not drawn, and will be removed in 1.0"
    if branding.logo or not branding.font.name:
        message += (
            "; for a logo, use a style: "
            'element "Workspace:Icon" { icon "<file or URL>" }'
        )
    if branding.font.name:
        message += "; nothing replaces its font"
    return message
