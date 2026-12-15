"""Postgres-native ENUMs speichern Werte (z. B. 'running'), nicht Python-Namen ('RUNNING')."""
from enum import Enum as PyEnum
from typing import Type

from sqlalchemy import Enum as SAEnum


def pg_enum(enum_class: Type[PyEnum]) -> SAEnum:
    return SAEnum(
        enum_class,
        values_callable=lambda members: [member.value for member in members],
    )
