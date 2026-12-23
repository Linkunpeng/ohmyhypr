REPO := $(abspath .)

.PHONY: verify dev shell doctor ctx install-cli themes

verify:        ## static checks: Lua config, Python, tests, themes
	@scripts/verify.sh

dev:           ## nested Hyprland running this repo's config
	@scripts/dev-nested.sh

shell:         ## run the Quickshell UI on the current desktop
	qs -p $(REPO)/shell

doctor:        ## check dependencies and services
	@bin/omh doctor

ctx:           ## print current desktop context
	@bin/omh ctx --no-clipboard

install-cli:   ## put `omh` on PATH (editable)
	uv tool install --editable ./brain

themes:        ## list themes
	@bin/omh theme list

.PHONY: verify-qml
verify-qml:
	@scripts/verify-qml.sh

.PHONY: verify-shell bench-preview
verify-shell:   ## optional full Quickshell component compilation, no live windows
	@python3 scripts/verify-shell.py

bench-preview:  ## compare CLI previews with / without the session cache
	@python3 scripts/bench-preview.py
