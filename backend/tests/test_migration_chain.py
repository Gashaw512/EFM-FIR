"""Integration assertions for the schema produced by the Alembic head migration."""
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint, inspect, text

import app.models  # noqa: F401 - populate Base.metadata for schema comparison
from app.db.base import Base
from app.db.session import engine


def test_fresh_migration_matches_application_metadata():
    inspector = inspect(engine)
    actual_tables = set(inspector.get_table_names(schema="public")) - {"alembic_version"}
    assert actual_tables == set(Base.metadata.tables)

    for table_name, model_table in Base.metadata.tables.items():
        actual_columns = {column["name"]: column for column in inspector.get_columns(table_name, schema="public")}
        assert set(actual_columns) == set(model_table.columns.keys()), table_name
        for column in model_table.columns:
            assert actual_columns[column.name]["nullable"] is column.nullable, (table_name, column.name)

        actual_pk = inspector.get_pk_constraint(table_name, schema="public")
        assert actual_pk["constrained_columns"] == [column.name for column in model_table.primary_key.columns]
        actual_uniques = {item["name"]: item["column_names"] for item in inspector.get_unique_constraints(table_name, schema="public")}
        actual_checks = {item["name"]: item["sqltext"] for item in inspector.get_check_constraints(table_name, schema="public")}
        actual_foreign_keys = {item["name"]: item for item in inspector.get_foreign_keys(table_name, schema="public")}
        expected_constraints = {constraint.name for constraint in model_table.constraints if constraint.name}
        actual_constraint_names = {actual_pk.get("name"), *actual_uniques, *actual_checks, *actual_foreign_keys}
        # SQLAlchemy/PostgreSQL omit a redundant UNIQUE constraint when it covers the
        # exact same columns as the primary key (e.g. user_roles). The primary key itself
        # provides the required uniqueness guarantee.
        expected_unique = {
            constraint.name: [column.name for column in constraint.columns]
            for constraint in model_table.constraints
            if isinstance(constraint, UniqueConstraint) and constraint.name
        }
        pk_columns = [column.name for column in model_table.primary_key.columns]
        expected_constraints -= {name for name, columns in expected_unique.items() if columns == pk_columns}
        assert expected_constraints <= actual_constraint_names, (table_name, expected_constraints - actual_constraint_names)
        for constraint in model_table.constraints:
            if isinstance(constraint, UniqueConstraint) and constraint.name:
                columns = [column.name for column in constraint.columns]
                if columns == pk_columns:
                    continue
                assert actual_uniques[constraint.name] == columns
            elif isinstance(constraint, CheckConstraint) and constraint.name:
                # PostgreSQL normalizes expressions (for example `IN (...)` to `= ANY(...)`);
                # presence by the expected stable name is checked above.
                assert actual_checks[constraint.name]
            elif isinstance(constraint, ForeignKeyConstraint) and constraint.name:
                actual_fk = actual_foreign_keys[constraint.name]
                assert actual_fk["constrained_columns"] == [element.parent.name for element in constraint.elements]
                assert actual_fk["referred_table"] == constraint.elements[0].column.table.name
                assert actual_fk["referred_columns"] == [element.column.name for element in constraint.elements]

        actual_indexes = {item["name"] for item in inspector.get_indexes(table_name, schema="public")}
        expected_indexes = {index.name for index in model_table.indexes if index.name}
        assert expected_indexes <= actual_indexes, (table_name, expected_indexes - actual_indexes)

    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0007"
        duplicate_names = connection.execute(text("""
            SELECT conname FROM pg_constraint
            WHERE connamespace = 'public'::regnamespace
            GROUP BY conname HAVING count(*) > 1
        """)).scalars().all()
        assert not duplicate_names
