"""Central Test-Case Registry for PeriodBio Selenium Automation.

Every executable Selenium test decorates itself with `@register_test(...)`,
guaranteeing a single authoritative 1:1 mapping between executable pytest tests
and the metadata rendered in JSON, HTML, Master Excel, and GitHub summaries.
"""

from __future__ import annotations

import importlib
import pkgutil
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Literal

import pytest

Priority = Literal["Critical", "High", "Medium", "Low"]
TestType = Literal["Browser (Selenium)", "API (HTTP)"]

MODULE_MARKERS: dict[str, str] = {
    "Authentication": "authentication",
    "Authorization": "authorization",
    "Navigation": "navigation",
    "UI Validation": "ui_validation",
    "Forms": "forms",
    "CRUD Operations": "crud",
    "Input Validation": "input_validation",
    "Error Handling": "error_handling",
    "Session Management": "session_management",
    "Accessibility": "accessibility",
    "Responsive Design": "responsive",
    "Performance Smoke": "performance",
    "Regression": "regression",
}


@dataclass(frozen=True)
class TestCaseDefinition:
    """Authoritative metadata for a single executable test case."""

    test_id: str
    module: str
    name: str
    priority: Priority
    preconditions: str
    steps: list[str]
    expected_result: str
    test_type: TestType = "Browser (Selenium)"
    pytest_node_hint: str = ""
    tags: list[str] = field(default_factory=list)

    def steps_formatted(self) -> str:
        return "\n".join(f"{idx}. {step}" for idx, step in enumerate(self.steps, start=1))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class TestCaseRegistry:
    """In-memory registry populated automatically as test modules are imported."""

    def __init__(self) -> None:
        self._cases: dict[str, TestCaseDefinition] = {}

    def register(self, definition: TestCaseDefinition) -> None:
        existing = self._cases.get(definition.test_id)
        if existing is not None and existing.pytest_node_hint != definition.pytest_node_hint:
            raise ValueError(
                f"Duplicate Test ID {definition.test_id!r} registered by "
                f"{definition.pytest_node_hint} (already registered by {existing.pytest_node_hint})."
            )
        self._cases[definition.test_id] = definition

    def get(self, test_id: str) -> TestCaseDefinition | None:
        return self._cases.get(test_id)

    def all_cases(self) -> list[TestCaseDefinition]:
        return sorted(self._cases.values(), key=lambda c: c.test_id)

    def count(self) -> int:
        return len(self._cases)

    def counts_by_module(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for case in self._cases.values():
            counts[case.module] = counts.get(case.module, 0) + 1
        return counts

    def counts_by_type(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for case in self._cases.values():
            counts[case.test_type] = counts.get(case.test_type, 0) + 1
        return counts


REGISTRY = TestCaseRegistry()


def register_test(
    *,
    test_id: str,
    module: str,
    name: str,
    priority: Priority,
    preconditions: str,
    steps: list[str],
    expected_result: str,
    test_type: TestType = "Browser (Selenium)",
    tags: list[str] | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator that registers a pytest function in REGISTRY and applies standard markers."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        node_hint = f"{func.__module__}.{func.__qualname__}"
        definition = TestCaseDefinition(
            test_id=test_id,
            module=module,
            name=name,
            priority=priority,
            preconditions=preconditions,
            steps=list(steps),
            expected_result=expected_result,
            test_type=test_type,
            pytest_node_hint=node_hint,
            tags=list(tags or []),
        )
        REGISTRY.register(definition)
        setattr(func, "_pb_test_case", definition)

        # Attach pytest markers for priority, module, and execution type filtering
        marked = getattr(pytest.mark, priority.lower())(func)
        mod_marker = MODULE_MARKERS.get(module)
        if mod_marker:
            marked = getattr(pytest.mark, mod_marker)(marked)
        if test_type == "API (HTTP)":
            marked = pytest.mark.api_check(marked)
        for tag in tags or []:
            marked = getattr(pytest.mark, tag)(marked)
        if any(t in (tags or []) for t in ("mutating", "biopulse_ai")):
            marked = pytest.mark.xdist_group("crud_serial")(marked)
        return marked

    return decorator


def discover_all_registered_tests() -> list[TestCaseDefinition]:
    """Import every module under automation/tests/ so the full catalogue is populated."""
    import tests as tests_pkg

    for module_info in pkgutil.iter_modules(tests_pkg.__path__):
        if module_info.name.startswith("test_"):
            importlib.import_module(f"tests.{module_info.name}")
    return REGISTRY.all_cases()
