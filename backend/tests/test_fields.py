"""Field rules of node configs: check=, regex=, hint=, and the shared vectors the browser also runs."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError, create_model

from bluenode import fields
from bluenode.fields import Field, FieldRuleError, portability_problem
from bluenode.node import Field as NodeField
from bluenode.node import Node

VECTORS: list[dict[str, Any]] = json.loads(
    (Path(__file__).parent / "fixtures" / "field_checks.json").read_text(encoding="utf-8")
)


def _case_id(case: dict[str, Any]) -> str:
    return f"{case['kwargs']}={case['value']!r}"


def _model(**kwargs: Any) -> type[Node.Config]:
    return create_model("C", __base__=Node.Config, f=(str, Field("", **kwargs)))  # type: ignore[return-value]


def _error_text(exc: pytest.ExceptionInfo[ValidationError]) -> str:
    return str(exc.value.errors()[0]["ctx"]["error"])


@pytest.mark.parametrize("case", VECTORS, ids=_case_id)
def test_vectors_validate(case: dict[str, Any]) -> None:
    model = _model(**case["kwargs"])
    if case.get("placeholder"):
        # "${HOST}" is checked after expansion at deploy: the raw value is never valid
        with pytest.raises(ValidationError):
            model.model_validate({"f": case["value"]})
    elif case["ok"]:
        assert model.model_validate({"f": case["value"]}).f == case["value"]
    else:
        with pytest.raises(ValidationError):
            model.model_validate({"f": case["value"]})


@pytest.mark.parametrize("case", VECTORS, ids=_case_id)
def test_vectors_schema(case: dict[str, Any]) -> None:
    prop = _model(**case["kwargs"]).model_json_schema()["properties"]["f"]
    assert {k: v for k, v in prop.items() if k not in ("title", "default")} == case["schema"]


def test_unknown_check_lists_names() -> None:
    with pytest.raises(FieldRuleError) as exc:
        Field("", check="nope")
    assert "nope" in str(exc.value)
    assert "lowercase" in str(exc.value)
    assert "slug" in str(exc.value)


@pytest.mark.parametrize(
    "regex",
    [r"(?P<a>x)", r"(?P=a)", r"\Ax", r"x\Z", r"\s", r"[\s]", r"(?i)x", r"(?-i:x)", r"(?<=a)b", r"(a)\1", r"a{,3}", r"(?#c)x"],
)
def test_non_portable_regex_refused(regex: str) -> None:
    assert portability_problem(regex) is not None
    with pytest.raises(FieldRuleError):
        Field("", regex=regex)


@pytest.mark.parametrize("regex", [r"(?=a)a", r"a{2,}", r"\d+\.\d*", r"[^,]+?", r"[(?i)]x", r"[{,]", r"[\]]"])
def test_portable_regex_allowed(regex: str) -> None:
    assert portability_problem(regex) is None
    Field("", regex=regex)


def test_invalid_regex_refused() -> None:
    with pytest.raises(FieldRuleError):
        Field("", regex="(")


def test_check_on_int_field_refused() -> None:
    with pytest.raises(FieldRuleError, match="'n'"):

        class C(Node.Config):
            n: int = Field(0, check="digits")


def test_regex_on_int_field_refused() -> None:
    with pytest.raises(FieldRuleError, match="'n'"):

        class C(Node.Config):
            n: int = Field(0, regex="[0-9]+")


def test_hint_alone_allowed_on_any_field() -> None:
    class C(Node.Config):
        n: int = Field(3, hint="a whole number")

    assert C.model_json_schema()["properties"]["n"]["x-hint"] == "a whole number"


def test_pydantic_kwargs_pass_through() -> None:
    class C(Node.Config):
        n: int = Field(3, ge=1, le=5, title="T")

    prop = C.model_json_schema()["properties"]["n"]
    assert prop["minimum"] == 1
    assert prop["maximum"] == 5
    assert prop["title"] == "T"


def test_pydantic_bounds_still_apply_with_a_check() -> None:
    model = _model(check="lowercase", min_length=3)
    for value in ("", "ab"):
        with pytest.raises(ValidationError):
            model.model_validate({"f": value})
    assert model.model_validate({"f": "abc"}).f == "abc"


def test_regex_failure_message_is_the_hint() -> None:
    hint = "Two capitals, a dash, three digits (AB-123)"
    with pytest.raises(ValidationError) as exc:
        _model(regex=r"[A-Z]{2}-\d{3}", hint=hint).model_validate({"f": "ab-123"})
    assert _error_text(exc) == hint


def test_check_failure_message_is_the_shortcut_hint() -> None:
    model = _model(check=["lowercase", "required"])
    with pytest.raises(ValidationError) as exc:
        model.model_validate({"f": "ABC"})
    assert _error_text(exc) == "lowercase letters only"
    with pytest.raises(ValidationError) as exc:
        model.model_validate({"f": ""})
    assert _error_text(exc) == "required"


def test_json_schema_extra_is_kept_next_to_the_rules() -> None:
    class C(Node.Config):
        code: str = Field("ab", check="lowercase", json_schema_extra={"format": "code"})

    prop = C.model_json_schema()["properties"]["code"]
    assert prop["format"] == "code"
    assert prop["pattern"] == "^(?:[a-z]+)?$"


def test_node_exports_the_same_field() -> None:
    assert NodeField is fields.Field
