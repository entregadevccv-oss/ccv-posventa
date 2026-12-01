"""
tests/unit/test_services_base.py

WHY: Verifica que el BaseService funciona — create, list, count.
      Define un modelo SQLAlchemy mínimo en este archivo para no depender
      de modelos de dominio que aún no existen en la plantilla.
"""

from __future__ import annotations

import pytest
from pydantic import BaseModel
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base
from src.services.base import BaseService


class _TestModel(Base):
    __tablename__ = "_test_service_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


class _TestModelCreate(BaseModel):
    name: str


class _TestModelUpdate(BaseModel):
    name: str | None = None


class _TestService(BaseService[_TestModel, _TestModelCreate, _TestModelUpdate]):
    pass


@pytest.mark.asyncio
async def test_base_service_create(test_session):
    service = _TestService(_TestModel, test_session)
    obj_in = _TestModelCreate(name="test-item")
    result = await service.create(obj_in)
    assert result is not None
    assert result.name == "test-item"


@pytest.mark.asyncio
async def test_base_service_list_filters(test_session):
    service = _TestService(_TestModel, test_session)

    await service.create(_TestModelCreate(name="foo"))
    await service.create(_TestModelCreate(name="bar"))
    await service.create(_TestModelCreate(name="foo"))

    foos = await service.list(filters={"name": "foo"})
    assert len(foos) == 2

    all_items = await service.list()
    assert len(all_items) == 3


@pytest.mark.asyncio
async def test_base_service_count(test_session):
    service = _TestService(_TestModel, test_session)

    await service.create(_TestModelCreate(name="a"))
    await service.create(_TestModelCreate(name="b"))

    total = await service.count()
    assert total == 2

    a_count = await service.count(filters={"name": "a"})
    assert a_count == 1
