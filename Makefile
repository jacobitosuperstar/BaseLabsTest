.PHONY: install populate run

export PYTHONDONTWRITEBYTECODE=1

install:
	uv sync

populate:
	uv run python db_populate.py

run:
	uv run python main.py
