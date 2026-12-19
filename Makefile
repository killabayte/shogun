SKILLS_DIR ?= $(or $(CLAUDE_CONFIG_DIR),$(HOME)/.claude)/skills

.PHONY: install test
install:
	@python3 install.py "$(SKILLS_DIR)"

test:
	@python3 -m unittest discover -s tests -v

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
