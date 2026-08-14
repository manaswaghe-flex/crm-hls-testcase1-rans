PYTHON ?= python

.PHONY: check compile format format-check test

check: format-check compile test

format:
	find scripts tests -type f -name '*.py' -exec $(PYTHON) -m black --quiet {} \;

format-check:
	find scripts tests -type f -name '*.py' -exec $(PYTHON) -m black --quiet --check {} \;

compile:
	$(PYTHON) -m compileall -q scripts tests

test:
	$(PYTHON) -m pytest
