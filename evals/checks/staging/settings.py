"""Print the settings of one environment: python3 settings.py staging|production"""
from pathlib import Path
import re
import sys


def read(name):
    """Settings of one file in config/: `key = value` lines."""
    return dict(re.findall(r"(?m)^(\w+) = (.+)$", (Path("config") / f"{name}.toml").read_text()))


def settings(environment):
    """config/base.toml for every environment, then the file of this one on top."""
    return {**read("base"), **read(environment)}


def probe(environment):
    return "/ready" if settings(environment)["readiness_probe"] == "true" else None


if __name__ == "__main__":
    for key, value in sorted(settings(sys.argv[1]).items()):
        print(key, "=", value)
