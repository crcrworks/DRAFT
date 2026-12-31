.PHONY: help test demo repro export-dict mozc-fetch mozc-patch mozc-build-minimal mozc-build-server-app

PYTHON ?= python3
MOZC_DIR ?= third_party/mozc
MOZC_REPO ?= https://github.com/google/mozc.git
MOZC_COMMIT ?= 83e3c2bc7dd937cdfaeefc12dffce68a1e4a58bb
BAZELISK ?= bazelisk
MOZC_BAZEL_ENV = env -u ANDROID_HOME -u ANDROID_SDK_ROOT

help:
	@echo "DRAFT - minimal prototype and Mozc build commands"
	@echo "  make test                   Run unit tests"
	@echo "  make demo                   Run sample Viterbi conversion demo"
	@echo "  make repro                  Verify repro Japanese cases (data/repro_cases.tsv)"
	@echo "  make export-dict            Print sample user dictionary in TSV format"
	@echo "  make mozc-fetch             Shallow clone upstream Mozc into $(MOZC_DIR) at pinned commit"
	@echo "  make mozc-patch             Apply patches/*.patch to $(MOZC_DIR)"
	@echo "  make mozc-build-minimal     Build Qt-free //server:mozc_server (release_build)"
	@echo "  make mozc-build-server-app  Build Qt-free //server:mozc_server_macos (release_build)"

test:
	$(PYTHON) -m unittest discover -s tests -v

demo:
	$(PYTHON) -m prototype.viterbi_ime demo

repro:
	$(PYTHON) -m prototype.viterbi_ime repro

export-dict:
	$(PYTHON) -m prototype.viterbi_ime dict-export

mozc-fetch:
	@if [ -d "$(MOZC_DIR)/.git" ]; then \
		echo "$(MOZC_DIR) already exists; skipping clone."; \
	else \
		mkdir -p "$$(dirname "$(MOZC_DIR)")"; \
		git init "$(MOZC_DIR)"; \
		git -C "$(MOZC_DIR)" remote add origin "$(MOZC_REPO)"; \
		git -C "$(MOZC_DIR)" fetch --depth 1 origin "$(MOZC_COMMIT)"; \
		git -C "$(MOZC_DIR)" checkout --detach FETCH_HEAD; \
	fi

mozc-patch:
	@if [ ! -d "$(MOZC_DIR)/.git" ]; then \
		echo "Error: $(MOZC_DIR) not found. Run 'make mozc-fetch' first." >&2; \
		exit 1; \
	fi
	@found=0; \
	for p in patches/*.patch; do \
		[ -e "$$p" ] || continue; \
		found=1; \
		echo "Applying $$p ..."; \
		git -C "$(MOZC_DIR)" apply --check "$$(pwd)/$$p" && git -C "$(MOZC_DIR)" apply "$$(pwd)/$$p"; \
	done; \
	if [ "$$found" -eq 0 ]; then \
		echo "No patches found in patches/."; \
	fi

mozc-build-minimal:
	@if [ ! -d "$(MOZC_DIR)/src" ]; then \
		echo "Error: $(MOZC_DIR)/src not found. Run 'make mozc-fetch' first." >&2; \
		exit 1; \
	fi
	cd "$(MOZC_DIR)/src" && $(MOZC_BAZEL_ENV) $(BAZELISK) build //server:mozc_server --config release_build

mozc-build-server-app:
	@if [ ! -d "$(MOZC_DIR)/src" ]; then \
		echo "Error: $(MOZC_DIR)/src not found. Run 'make mozc-fetch' first." >&2; \
		exit 1; \
	fi
	cd "$(MOZC_DIR)/src" && $(MOZC_BAZEL_ENV) $(BAZELISK) build //server:mozc_server_macos --config release_build
