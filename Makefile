SKILLS_DIR ?= $(HOME)/.claude/skills

.PHONY: install test
install:
	@python3 install.py "$(SKILLS_DIR)"

test:
	@python3 -m unittest discover -s tests -v
