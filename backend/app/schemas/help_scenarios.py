"""Pydantic Schemas fuer DB-gestuetzte Hilfe-Szenarien & Spotlight-Wizards (Pillar 4)."""
from __future__ import annotations

from datetime import datetime
import re
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, Field, field_validator, model_validator

HelpActionType = Literal["observe", "click", "fill", "navigate"]
HelpArrowPlacement = Literal["auto", "top", "bottom", "left", "right", "none"]

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,79}$")
_HTML_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")


def _clean_text(value: str) -> str:
    return _HTML_TAG_RE.sub("", value).strip()


def slugify_scenario_title(title: str) -> str:
    txt = (title or "").strip().lower()
    for src, dst in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        txt = txt.replace(src, dst)
    txt = re.sub(r"[^a-z0-9]+", "-", txt).strip("-")
    if len(txt) < 2:
        txt = f"szenario-{txt or 'neu'}"
    return txt[:80]


class HelpWizardStepInput(BaseModel):
    step_order: int = Field(..., ge=1, le=500)
    title: str = Field(..., min_length=1, max_length=200)
    body: str = Field(..., min_length=1, max_length=4000)
    route: str = Field(..., min_length=1, max_length=255)
    target_selectors: List[str] = Field(default_factory=list, max_length=20)
    action_type: HelpActionType = "observe"
    action_payload: Optional[Dict[str, Any]] = None
    arrow_placement: HelpArrowPlacement = "auto"
    mobile_hint: Optional[str] = Field(None, max_length=600)

    @field_validator("title", "body")
    @classmethod
    def _validate_nonempty_text(cls, v: str) -> str:
        cleaned = _clean_text(v)
        if not cleaned:
            raise ValueError("Text darf nicht leer sein")
        return cleaned

    @field_validator("route")
    @classmethod
    def _validate_route(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned.startswith("/"):
            raise ValueError("route muss mit '/' beginnen")
        return cleaned

    @field_validator("target_selectors")
    @classmethod
    def _clean_selectors(cls, v: List[str]) -> List[str]:
        return [s.strip() for s in v if isinstance(s, str) and s.strip()]

    @field_validator("mobile_hint")
    @classmethod
    def _clean_mobile_hint(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = _clean_text(v)
        return cleaned or None


class HelpWizardStepResponse(BaseModel):
    id: uuid.UUID
    scenario_id: uuid.UUID
    step_order: int
    title: str
    body: str
    route: str
    target_selectors: List[str]
    action_type: HelpActionType
    action_payload: Optional[Dict[str, Any]] = None
    arrow_placement: HelpArrowPlacement
    mobile_hint: Optional[str] = None


class HelpScenarioCreateRequest(BaseModel):
    slug: Optional[str] = Field(None, max_length=80)
    title: str = Field(..., min_length=1, max_length=200)
    category: str = Field(..., min_length=1, max_length=64)
    role_scope: List[str] = Field(default_factory=list, max_length=20)
    module_flag: Optional[str] = Field(None, max_length=64)
    description: str = Field("", max_length=2000)
    estimated_sec: int = Field(120, ge=10, le=7200)
    sort_order: int = Field(0, ge=0, le=10000)
    is_active: bool = True
    steps: List[HelpWizardStepInput] = Field(default_factory=list, max_length=100)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str) -> str:
        cleaned = _clean_text(v)
        if not cleaned:
            raise ValueError("title darf nicht leer sein")
        return cleaned

    @field_validator("category")
    @classmethod
    def _clean_category(cls, v: str) -> str:
        cleaned = _clean_text(v).lower()
        if not cleaned:
            raise ValueError("category darf nicht leer sein")
        return cleaned

    @field_validator("description")
    @classmethod
    def _clean_description(cls, v: str) -> str:
        return _clean_text(v)

    @field_validator("slug")
    @classmethod
    def _clean_slug(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().lower()
        if not cleaned:
            return None
        if not _SLUG_RE.match(cleaned):
            raise ValueError("slug muss ^[a-z0-9][a-z0-9_-]{1,79}$ entsprechen")
        return cleaned

    @field_validator("module_flag")
    @classmethod
    def _clean_module_flag(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().lower()
        return cleaned or None

    @field_validator("role_scope")
    @classmethod
    def _clean_role_scope(cls, v: List[str]) -> List[str]:
        return list(dict.fromkeys(r.strip() for r in v if isinstance(r, str) and r.strip()))

    @model_validator(mode="after")
    def _check_steps_and_slug(self) -> "HelpScenarioCreateRequest":
        if not self.slug:
            self.slug = slugify_scenario_title(self.title)
        orders = [s.step_order for s in self.steps]
        if len(orders) != len(set(orders)):
            raise ValueError("step_order muss innerhalb eines Szenarios eindeutig sein")
        return self


class HelpScenarioUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    category: Optional[str] = Field(None, min_length=1, max_length=64)
    role_scope: Optional[List[str]] = Field(None, max_length=20)
    module_flag: Optional[str] = Field(None, max_length=64)
    description: Optional[str] = Field(None, max_length=2000)
    estimated_sec: Optional[int] = Field(None, ge=10, le=7200)
    sort_order: Optional[int] = Field(None, ge=0, le=10000)
    is_active: Optional[bool] = None

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = _clean_text(v)
        if not cleaned:
            raise ValueError("title darf nicht leer sein")
        return cleaned

    @field_validator("category")
    @classmethod
    def _clean_category(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = _clean_text(v).lower()
        if not cleaned:
            raise ValueError("category darf nicht leer sein")
        return cleaned

    @field_validator("description")
    @classmethod
    def _clean_description(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _clean_text(v)

    @field_validator("module_flag")
    @classmethod
    def _clean_module_flag(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().lower()
        return cleaned or None

    @field_validator("role_scope")
    @classmethod
    def _clean_role_scope(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        return list(dict.fromkeys(r.strip() for r in v if isinstance(r, str) and r.strip()))


class HelpWizardStepsReplaceRequest(BaseModel):
    steps: List[HelpWizardStepInput] = Field(..., max_length=100)

    @model_validator(mode="after")
    def _check_unique_order(self) -> "HelpWizardStepsReplaceRequest":
        orders = [s.step_order for s in self.steps]
        if len(orders) != len(set(orders)):
            raise ValueError("step_order muss innerhalb eines Szenarios eindeutig sein")
        return self


class HelpScenarioSummaryResponse(BaseModel):
    id: uuid.UUID
    slug: str
    tenant_id: Optional[uuid.UUID] = None
    title: str
    category: str
    role_scope: List[str]
    module_flag: Optional[str] = None
    description: str
    estimated_sec: int
    sort_order: int
    is_active: bool
    version: int
    step_count: int = 0
    created_at: datetime
    updated_at: datetime


class HelpScenarioDetailResponse(HelpScenarioSummaryResponse):
    steps: List[HelpWizardStepResponse]


class HelpScenarioDeleteResponse(BaseModel):
    deleted: bool
    id: uuid.UUID
