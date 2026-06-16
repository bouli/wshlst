.PHONY: tests build prepare

build:
	uv sync
	rm -rf dist
	uv build

prepare:
	rm -rf dist
	rm -rf build
	git log v0.1.1..HEAD --oneline --format="* %h %s (%an)" > CHANGELOG.md

tests:
	uv run pytest
