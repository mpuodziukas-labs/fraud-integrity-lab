PYTHON ?= python3

.PHONY: test mutants regen all

test:
	$(PYTHON) -m unittest discover -s tests

mutants:
	$(PYTHON) mutation_check.py

regen:
	$(PYTHON) gate.py

all: test mutants regen
