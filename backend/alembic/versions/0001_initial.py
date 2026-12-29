"""initial schema"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("github_id", sa.Integer(), nullable=False),
        sa.Column("login", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_users"),
        sa.UniqueConstraint('github_id', name="uq_users_github_id"),
    )
    op.create_table(
        "repositories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("owner", sa.String(100), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("url", sa.String(300), nullable=False),
        sa.Column("default_branch", sa.String(200), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("active_snapshot_id", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id', name="pk_repositories"),
        sa.UniqueConstraint('url', name="uq_repositories_url"),
    )
    op.create_table(
        "user_repositories",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("repository_id", sa.Integer(), nullable=False),
        sa.Column("added_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_user_repositories_user_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"], name="fk_user_repositories_repository_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint('user_id', 'repository_id', name="pk_user_repositories"),
    )
    op.create_table(
        "snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("repository_id", sa.Integer(), nullable=False),
        sa.Column("commit_sha", sa.String(40), nullable=False),
        sa.Column("pipeline_version", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("stats", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"], name="fk_snapshots_repository_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint('id', name="pk_snapshots"),
        sa.UniqueConstraint('repository_id', 'commit_sha', 'pipeline_version', name="uq_snapshots_repository_id"),
    )
    op.create_table(
        "indexing_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("repository_id", sa.Integer(), nullable=False),
        sa.Column("snapshot_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("stage", sa.String(30)),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text()),
        sa.Column("locked_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.id"], name="fk_indexing_jobs_repository_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["snapshot_id"], ["snapshots.id"], name="fk_indexing_jobs_snapshot_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint('id', name="pk_indexing_jobs"),
    )
    op.create_index("ix_indexing_jobs_status", "indexing_jobs", ["status"])
    op.create_foreign_key("fk_repositories_active_snapshot_id", "repositories", "snapshots",
                          ["active_snapshot_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint("fk_repositories_active_snapshot_id", "repositories", type_="foreignkey")
    op.drop_table("indexing_jobs")
    op.drop_table("snapshots")
    op.drop_table("user_repositories")
    op.drop_table("repositories")
    op.drop_table("users")
