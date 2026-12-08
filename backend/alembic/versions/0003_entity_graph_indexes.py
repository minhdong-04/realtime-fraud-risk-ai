"""
{
    module : 0003_entity_graph_indexes.py
    desc   : Bổ sung chỉ mục tổ hợp trên transactions(device_id, created_at) và (merchant_id, created_at) cho đồ thị thực thể.
}
"""

from alembic import op

revision = "0003_entity_graph_indexes"
down_revision = "0002_business_rules"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Tạo chỉ mục phục vụ truy vấn cửa sổ 24h thiết bị và 1h merchant."""
    op.create_index("ix_transactions_device_created", "transactions", ["device_id", "created_at"])
    op.create_index("ix_transactions_merchant_created", "transactions", ["merchant_id", "created_at"])


def downgrade() -> None:
    """Gỡ chỉ mục đồ thị thực thể."""
    op.drop_index("ix_transactions_merchant_created", table_name="transactions")
    op.drop_index("ix_transactions_device_created", table_name="transactions")
