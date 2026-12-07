"""
{
    module : 0002_business_rules.py
    desc   : Migration bổ sung bảng business_rules cho Dynamic Rule Engine cấu hình trực tiếp trên UI.
}
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_business_rules"
down_revision = "0001_core_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Tạo bảng business_rules và chỉ mục theo trạng thái enabled."""
    op.create_table(
        "business_rules",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("field", sa.String(50), nullable=False),
        sa.Column("operator", sa.String(10), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("action", sa.String(30), nullable=False, server_default="FORCE_HIGH"),
        sa.Column("score_delta", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("updated_by", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_business_rules_enabled", "business_rules", ["enabled"])


def downgrade() -> None:
    """Gỡ bảng business_rules."""
    op.drop_index("ix_business_rules_enabled", table_name="business_rules")
    op.drop_table("business_rules")
