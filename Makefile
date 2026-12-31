.PHONY: help test demo repro export-dict mozc-fetch mozc-patch mozc-deps mozc-build-qt mozc-build-minimal mozc-build-server-app mozc-build mozc-restart mozc-install mozc-install-pkg

PYTHON ?= python3
MOZC_DIR ?= third_party/mozc
MOZC_REPO ?= https://github.com/google/mozc.git
MOZC_COMMIT ?= 83e3c2bc7dd937cdfaeefc12dffce68a1e4a58bb
BAZELISK ?= bazelisk
MOZC_BAZEL_ENV = env -u ANDROID_HOME -u ANDROID_SDK_ROOT
MOZC_PKG = $(MOZC_DIR)/src/bazel-bin/mac/Mozc.pkg
MOZC_PKG_FILES_ZIP = $(MOZC_DIR)/src/bazel-bin/mac/package_files.zip
MOZC_INSTALL_APP = /Library/Input Methods/Mozc.app

help:
	@echo "DRAFT - minimal prototype and Mozc build commands"
	@echo "  make test                   Run unit tests"
	@echo "  make demo                   Run sample Viterbi conversion demo"
	@echo "  make repro                  Verify repro Japanese cases (data/repro_cases.tsv)"
	@echo "  make export-dict            Print sample user dictionary in TSV format"
	@echo "  make mozc-fetch             Shallow clone upstream Mozc into $(MOZC_DIR) at pinned commit"
	@echo "  make mozc-patch             Apply patches/*.patch to $(MOZC_DIR)"
	@echo "  make mozc-deps              Download Qt 6.9.1 and Ninja (skips Android NDK)"
	@echo "  make mozc-build-qt          Build Qt 6.9.1 (release, static)"
	@echo "  make mozc-build-minimal     Build Qt-free //server:mozc_server (release_build)"
	@echo "  make mozc-build-server-app  Build Qt-free //server:mozc_server_macos (release_build)"
	@echo "  make mozc-build             Build full macOS package (//mac:package -> Mozc.pkg)"
	@echo "  make mozc-restart           Restart running Mozc / MozcConverter / MozcRenderer"
	@echo "  make mozc-install           Replace Mozc.app from package_files.zip and restart (uses sudo)"
	@echo "  make mozc-install-pkg       Install Mozc.pkg to / (uses sudo)"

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

mozc-deps:
	@if [ ! -d "$(MOZC_DIR)/src" ]; then \
		echo "Error: $(MOZC_DIR)/src not found. Run 'make mozc-fetch' first." >&2; \
		exit 1; \
	fi
	cd "$(MOZC_DIR)/src" && $(PYTHON) build_tools/update_deps.py --nondk

mozc-build-qt:
	@if [ ! -d "$(MOZC_DIR)/src" ]; then \
		echo "Error: $(MOZC_DIR)/src not found. Run 'make mozc-fetch' first." >&2; \
		exit 1; \
	fi
	cd "$(MOZC_DIR)/src" && $(PYTHON) build_tools/build_qt.py --release --confirm_license

mozc-build:
	@if [ ! -d "$(MOZC_DIR)/src" ]; then \
		echo "Error: $(MOZC_DIR)/src not found. Run 'make mozc-fetch' first." >&2; \
		exit 1; \
	fi
	cd "$(MOZC_DIR)/src" && $(MOZC_BAZEL_ENV) $(BAZELISK) build package --config release_build

mozc-restart:
	-killall MozcConverter MozcRenderer Mozc 2>/dev/null || true

mozc-install:
	@if [ ! -f "$(MOZC_PKG_FILES_ZIP)" ]; then \
		echo "Error: $(MOZC_PKG_FILES_ZIP) not found. Run 'make mozc-build' first." >&2; \
		exit 1; \
	fi
	@echo "Replacing $(MOZC_INSTALL_APP) from $(MOZC_PKG_FILES_ZIP) (requires sudo)..."
	@tmpdir=$$(mktemp -d); \
	trap 'rm -rf "$$tmpdir"' EXIT; \
	/usr/bin/ditto -x -k "$(MOZC_PKG_FILES_ZIP)" "$$tmpdir"; \
	src_app="$$tmpdir/installer/root/Library/Input Methods/Mozc.app"; \
	if [ ! -d "$$src_app" ]; then \
		echo "Error: Mozc.app not found in $(MOZC_PKG_FILES_ZIP)" >&2; \
		exit 1; \
	fi; \
	sudo /usr/bin/ditto "$$src_app" "$(MOZC_INSTALL_APP)" && \
	(killall MozcConverter MozcRenderer Mozc 2>/dev/null || true) && \
	("$(MOZC_INSTALL_APP)/Contents/MacOS/Mozc" --register_input_source >/dev/null 2>&1 || true) && \
	echo "Installed. If switching for the first time, add Mozc in System Settings > Keyboard > Input Sources or re-login."

mozc-install-pkg:
	@if [ ! -f "$(MOZC_PKG)" ]; then \
		echo "Error: $(MOZC_PKG) not found. Run 'make mozc-build' first." >&2; \
		exit 1; \
	fi
	sudo /usr/sbin/installer -pkg "$(MOZC_PKG)" -target /
