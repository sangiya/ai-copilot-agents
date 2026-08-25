"""Locates and loads the bundled Power Automate flows and Copilot Studio topics.

Uses ``importlib.resources`` rather than a path relative to the current
working directory, so the bundled artifacts are found correctly whether the
package is run from a source checkout, an installed wheel, or a zipped
package.
"""

from __future__ import annotations

from importlib import resources
from typing import Any

from .dialog_validator import load_topic
from .flow_validator import load_flow

__all__ = ["FLOW_NAMES", "TOPIC_NAMES", "load_bundled_flow", "load_bundled_topic"]


def _dir(subpackage: str) -> Any:
    # importlib.resources.abc.Traversable only exists from Python 3.11; this
    # package supports 3.10, so the precise type is left as Any rather than
    # importing a type that would break on the oldest supported version.
    return resources.files("ai_copilot_agents") / subpackage


def _discover_names(subpackage: str) -> tuple[str, ...]:
    directory = _dir(subpackage)
    if not directory.is_dir():
        return ()
    names = (
        entry.name.removesuffix(".json")
        for entry in directory.iterdir()
        if entry.name.endswith(".json")
    )
    return tuple(sorted(names))


FLOW_NAMES: tuple[str, ...] = _discover_names("flows")
TOPIC_NAMES: tuple[str, ...] = _discover_names("topics")


def load_bundled_flow(name: str) -> dict[str, Any]:
    """Load and parse a bundled Power Automate flow by name."""
    if name not in FLOW_NAMES:
        raise KeyError(f"unknown flow {name!r}; expected one of {list(FLOW_NAMES)}")
    with resources.as_file(_dir("flows") / f"{name}.json") as path:
        return load_flow(path)


def load_bundled_topic(name: str) -> dict[str, Any]:
    """Load and parse a bundled Copilot Studio topic by name."""
    if name not in TOPIC_NAMES:
        raise KeyError(f"unknown topic {name!r}; expected one of {list(TOPIC_NAMES)}")
    with resources.as_file(_dir("topics") / f"{name}.json") as path:
        return load_topic(path)
