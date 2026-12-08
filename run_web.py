# -*- coding: utf-8 -*-
"""Запуск веб-версии трекера расходов."""

import uvicorn

from money_tracker.web.server import create_app


if __name__ == "__main__":
    uvicorn.run(create_app(), host="127.0.0.1", port=8002)
