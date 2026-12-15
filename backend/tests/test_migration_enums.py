"""Testlar sqlite'da yuradi, u enum qiymatini tekshirmaydi. PostgreSQL esa bazadagi enum turida yo'q
qiymatni rad etib 500 beradi. Shuning uchun modeldagi har bir qiymat migratsiyalarda o'sha turga
qo'shilgan bo'lishi shart (native_enum=False ustunlar oddiy matn, ular tekshirilmaydi)."""
import re
from pathlib import Path

from sqlalchemy import Enum

import app.models  # noqa: F401
from app.models.user import User

VERSIONS = Path(__file__).resolve().parents[1] / "alembic" / "versions"
QUOTED = re.compile(r"""["']([^"']+)["']""")


def _migrated_values() -> dict[str, set[str]]:
    """Enum turi nomi → migratsiyalarda unga berilgan barcha qiymatlar."""
    found: dict[str, set[str]] = {}
    for path in sorted(VERSIONS.glob("*.py")):
        source = path.read_text()
        # sa.Enum("a", "b", name="x") yoki postgresql.ENUM(..., name="x")
        for args, name in re.findall(r"""(?:Enum|ENUM)\(([^()]*?)name\s*=\s*["'](\w+)["']""", source, re.S):
            found.setdefault(name, set()).update(QUOTED.findall(args))
        # CREATE TYPE x AS ENUM ('a', 'b')
        for name, args in re.findall(r"CREATE TYPE (\w+) AS ENUM\s*\(([^)]*)\)", source):
            found.setdefault(name, set()).update(QUOTED.findall(args))
        # ALTER TYPE x ADD VALUE [IF NOT EXISTS] 'a'
        for name, value in re.findall(r"ALTER TYPE (\w+) ADD VALUE (?:IF NOT EXISTS )?'([^']+)'", source):
            # qiymat o'zgaruvchidan qo'yilgan bo'lsa ('{value}'), fayldagi qo'shtirnoqli so'zlar olinadi
            found.setdefault(name, set()).update(re.findall(r'"(\w+)"', source) if "{" in value else {value})
        # ALTER TYPE x RENAME VALUE 'a' TO 'b'
        for name, value in re.findall(r"ALTER TYPE (\w+) RENAME VALUE '[^']+' TO '([^']+)'", source):
            found.setdefault(name, set()).add(value)
    return found


def test_every_enum_value_is_in_a_migration():
    migrated = _migrated_values()
    missing = {
        (column.type.name, value)
        for table in User.metadata.tables.values()
        for column in table.columns
        if isinstance(column.type, Enum) and column.type.native_enum
        for value in column.type.enums
        if value not in migrated.get(column.type.name, set())
    }
    assert not missing
