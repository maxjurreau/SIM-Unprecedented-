"""Baseline revision for the initial Portal-OS schema.

There are no application ORM tables yet. Applying this migration establishes
Alembic's version table, which is checked by the /ready endpoint. Add future
application schema objects in subsequent revisions.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Establish the baseline migration version in alembic_version."""
    # Alembic creates/updates alembic_version while running this revision.
    pass


def downgrade() -> None:
    """Remove the baseline version marker; Alembic drops its version table."""
    # There is no application schema in this baseline to remove.
    pass
