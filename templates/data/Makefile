.PHONY: verify

verify:
	uv sync --locked --extra test
	uv run --locked --extra test python -m pytest --cov --cov-report=xml
	uv build --no-sources
