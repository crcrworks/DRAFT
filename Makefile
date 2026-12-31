.PHONY: help test demo repro export-dict

PYTHON ?= python3

help:
	@echo "DRAFT - minimal prototype commands"
	@echo "  make test         Run unit tests"
	@echo "  make demo         Run sample Viterbi conversion demo"
	@echo "  make repro        Verify repro Japanese cases (data/repro_cases.tsv)"
	@echo "  make export-dict  Print sample user dictionary in TSV format"

test:
	$(PYTHON) -m unittest discover -s tests -v

demo:
	$(PYTHON) -m prototype.viterbi_ime demo

repro:
	$(PYTHON) -m prototype.viterbi_ime repro

export-dict:
	$(PYTHON) -m prototype.viterbi_ime dict-export
