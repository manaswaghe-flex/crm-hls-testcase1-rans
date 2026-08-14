PYTHON ?= python
PYTHON_DIRS = scripts hrles/scripts tests

.PHONY: check compile format format-check test

check: format-check compile test

format:
	find $(PYTHON_DIRS) -type f -name '*.py' -exec $(PYTHON) -m black --quiet {} \;

format-check:
	find $(PYTHON_DIRS) -type f -name '*.py' -exec $(PYTHON) -m black --quiet --check {} \;

compile:
	$(PYTHON) -m compileall -q $(PYTHON_DIRS)

test:
	$(PYTHON) -m pytest
