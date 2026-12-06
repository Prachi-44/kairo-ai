.PHONY: backend-install test api schemas frontend-install frontend

backend-install:
	cd backend && python -m pip install -e ".[dev]"

test:
	cd backend && python -m pytest

api:
	cd backend && python -m kairo

schemas:
	cd backend && python scripts/export_schemas.py ../schemas

frontend-install:
	cd frontend && npm install

frontend:
	cd frontend && npm run dev
