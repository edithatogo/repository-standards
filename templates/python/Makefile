.PHONY: verify test-fast

verify:
	uv sync --locked --extra test
	uv run --locked --extra test python -m pytest --cov --cov-report=xml
	uv build --no-sources

test-fast:
	uv run --locked --extra test python -m pytest -m "not slow"
