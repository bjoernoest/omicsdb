"""add fs_uniquifier to user (required by Flask-Security-Too)

Revision ID: e1a0c0de0001
Revises: cbb5c090fee4
"""
import uuid
from alembic import op
import sqlalchemy as sa

revision = 'e1a0c0de0001'
down_revision = 'cbb5c090fee4'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user') as batch:
        batch.add_column(sa.Column('fs_uniquifier', sa.String(64), nullable=True))
    conn = op.get_bind()
    for (uid,) in conn.execute(sa.text('SELECT id FROM "user"' if conn.dialect.name == 'sqlite' else 'SELECT id FROM `user`')).fetchall():
        conn.execute(sa.text('UPDATE ' + ('"user"' if conn.dialect.name == 'sqlite' else '`user`') + ' SET fs_uniquifier=:u WHERE id=:i'),
                     {'u': uuid.uuid4().hex, 'i': uid})
    with op.batch_alter_table('user') as batch:
        batch.alter_column('fs_uniquifier', existing_type=sa.String(64), nullable=False)
        batch.create_unique_constraint('uq_user_fs_uniquifier', ['fs_uniquifier'])


def downgrade():
    with op.batch_alter_table('user') as batch:
        batch.drop_constraint('uq_user_fs_uniquifier', type_='unique')
        batch.drop_column('fs_uniquifier')
