"""Barcha modellar shu yerda yuklanadi: API, worker va alembic bir xil to'liq sxemani ko'radi."""

import importlib
import pkgutil

for _module in pkgutil.iter_modules(__path__):
    importlib.import_module(f"{__name__}.{_module.name}")
