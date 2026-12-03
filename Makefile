SKILLS_DIR ?= $(HOME)/.claude/skills

.PHONY: install test
install:
	@python3 install.py "$(SKILLS_DIR)"

test:
	@python3 -m unittest discover -s tests -v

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
