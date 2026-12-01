export PATH := $(CURDIR)/node_modules/.bin:$(PATH)

.PHONY: venv_check
venv_check:
	@if [ -d "venv" ]; then \
		echo "Virtual environment found."; \
	else \
		echo "Virtual environment not found. Please run 'make install' first."; \
		exit 1; \
	fi

.PHONY: install
install:
	@echo "Creating virtual environment..."
	@python3 -m venv venv
	@echo "Installing Python dependencies..."
	@venv/bin/pip install -r requirements.txt
	@echo "Installing mapshaper..."
	@npx --yes yarn@1.22.22 install --frozen-lockfile
	@echo "Done."

.PHONY: update
update: venv_check
	@echo "Running update.py..."
	@OPENSSL_CONF=config/openssl.cnf venv/bin/python3 ./update.py

.PHONY: diff
diff: venv_check
	@echo "Running diff.py..."
	@venv/bin/python3 ./diff.py

.PHONY: image
image:
	docker build -t area-updater .

.PHONY: auto
auto: image
	@echo "Running updater with Docker..."
	docker run --rm -v "$$PWD":/app -e OPENSSL_CONF=config/openssl.cnf -w /app area-updater python3 update.py
	docker run --rm -v "$$PWD":/app -w /app area-updater python3 diff.py
