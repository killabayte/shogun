SKILLS_DIR ?= $(or $(CLAUDE_CONFIG_DIR),$(HOME)/.claude)/skills

FAMILY ?= ..

.PHONY: install test test-callers test-family
install:
	@python3 install.py "$(SKILLS_DIR)"

test:
	@python3 -m unittest discover -s tests -v

# Test the callers with this checkout as Shogun: the suites of Shinobi, Niten, Kagami and Kurama, from their clones
# in FAMILY. Kurama's memory test also needs the Omokage clone and its cryptography package.
test-callers:
	@set -eu; family=$$(mktemp -d); trap 'rm -rf "$$family"' EXIT; \
	for name in shinobi niten kagami kurama omokage; do ln -s "$(abspath $(FAMILY))/$$name" "$$family/$$name"; done; \
	ln -s "$(CURDIR)" "$$family/shogun"; \
	test "$$(cd "$$family/shogun" && pwd -P)" = "$$(pwd -P)"; \
	shogun="$$family/shogun/.claude/skills/shogun/shogun.py"; niten="$$family/niten/skills/niten/scripts/niten.py"; \
	(cd "$$family/shinobi" && SHINOBI_TEST_SHOGUN="$$shogun" SHINOBI_TEST_NITEN="$$niten" \
	  SHINOBI_TEST_KAGAMI="$$family/kagami" python3 -m unittest discover -s tests -v); \
	(cd "$$family/niten" && NITEN_TEST_SHOGUN="$$shogun" python3 -m unittest discover -s tests -v); \
	(cd "$$family/kagami" && KAGAMI_TEST_SHOGUN="$$shogun" KAGAMI_TEST_NITEN="$$niten" \
	  python3 -m unittest discover -s tests -v); \
	(cd "$$family/kurama" && TEST_FAMILY="$$family" python3 -m unittest discover -s tests -v)

test-family: test test-callers

# Live model calls (4 per run): never part of `make test` or CI.
.PHONY: eval
eval:
	@test -n "$(SKILL)" -a -n "$(LABEL)" || { echo "usage: make eval SKILL=<skill folder> LABEL=<name>"; exit 2; }
	@python3 evals/run.py --skill "$(SKILL)" --label "$(LABEL)"

# Publish just the committed static files; concurrent updates fail a normal fast-forward push.
.PHONY: publish-site
publish-site:
	@set -eu; \
	git fetch --quiet origin refs/heads/gh-pages; \
	parent=$$(git rev-parse FETCH_HEAD); \
	tree=$$(git rev-parse HEAD:site); \
	if test "$$tree" = "$$(git rev-parse "$$parent^{tree}")"; then echo "Site is already published."; exit 0; fi; \
	commit=$$(git commit-tree "$$tree" -p "$$parent" -m "Publish field guide from $$(git rev-parse --short HEAD)"); \
	git push origin "$$commit:refs/heads/gh-pages"
