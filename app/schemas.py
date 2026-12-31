"""Strict Pydantic request schemas for FastAPI endpoints."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .design.sheets import KERF_MM, SHEET_H_MM, SHEET_W_MM


class FlexibleModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class OptimizeRequest(FlexibleModel):
    cabinet: dict[str, Any] = Field(default_factory=dict)
    sim: dict[str, Any] = Field(default_factory=dict)
    budget_eur_pair: float = Field(default=600.0, gt=0)
    ways: Literal["2", "3", "any"] = "3"
    crossover_mode: Literal["active", "passive"] = "active"
    box: Literal["auto", "sealed", "vented"] = "auto"
    port_location: Literal["front", "rear", "bottom"] = "front"
    min_tier: int = Field(default=1, ge=1, le=5)
    allow_dual_woofers: bool = True
    priorities: dict[str, float] = Field(default_factory=dict)
    in_stock_only: bool = False
    top_n: int = Field(default=8, ge=1, le=30)


class ReverseRequest(FlexibleModel):
    woofer: str
    woofer_count: int = Field(default=1, ge=1, le=4)
    mid: Optional[str] = None
    tweeter: str
    wall_t: float = Field(default=18.0, gt=0)
    alignment: Literal["auto", "sealed", "vented"] = "auto"
    crossover_mode: Literal["active", "passive"] = "active"
    port_location: Literal["front", "rear", "bottom"] = "front"
    layout_style: str = "vertical"
    fixed: dict[str, float] = Field(default_factory=dict)


class SubReverseRequest(FlexibleModel):
    woofer: str
    woofer_count: int = Field(default=1, ge=1, le=4)
    wall_t: float = Field(default=18.0, gt=0)
    alignment: Literal["auto", "sealed", "vented"] = "auto"
    fixed: dict[str, float] = Field(default_factory=dict)


class LayoutCheckRequest(FlexibleModel):
    design: dict[str, Any] = Field(default_factory=dict)
    port: Optional[dict[str, Any]] = None


class ShopLink(BaseModel):
    name: str = ""
    url: str = Field(pattern=r"^https?://")
    price_eur: float = Field(default=0.0, ge=0)
    in_stock: bool = True
    checked: str = ""


class DriverCreateRequest(BaseModel):
    """A user's own driver: everything the simulator divides by must be a real, positive number."""

    model_config = ConfigDict(allow_inf_nan=False)

    id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
    brand: str = Field(min_length=1)
    model: str = Field(min_length=1)
    role: Literal["woofer", "midwoofer", "subwoofer", "mid", "tweeter", "fullrange"]
    nominal_mm: float = Field(gt=0)
    price_eur: float = Field(default=0.0, ge=0)
    Re: float = Field(gt=0)
    Le_mH: float = Field(ge=0)
    Fs: float = Field(gt=0)
    Qms: float = Field(gt=0)
    Qes: float = Field(gt=0)
    Sd_cm2: float = Field(gt=0)
    sens_db: float = Field(gt=0)
    Z_nom: float = Field(gt=0)
    outer_d_mm: float = Field(gt=0)
    cutout_d_mm: float = Field(gt=0)
    depth_mm: float = Field(gt=0)
    Vas_L: Optional[float] = Field(default=None, gt=0)
    Xmax_mm: float = Field(default=0.5, gt=0)
    Pe_W: float = Field(default=50.0, gt=0)
    flange_mm: float = Field(default=5.0, ge=0)
    bolt_circle_mm: Optional[float] = Field(default=None, gt=0)
    bolt_count: int = Field(default=4, ge=1, le=24)
    bolt_hole_mm: float = Field(default=4.5, gt=0)
    fmin: float = Field(default=20.0, gt=0)
    fmax: float = Field(default=20000.0, gt=0)
    tier: int = Field(default=3, ge=1, le=5)
    sealed_back: bool = False
    notes: str = ""
    verified: bool = False
    dims_verified: bool = False
    shop: Optional[ShopLink] = None

    @model_validator(mode="after")
    def _bass_driver_needs_vas(self) -> "DriverCreateRequest":
        if self.role in ("woofer", "midwoofer", "subwoofer") and self.Vas_L is None:
            raise ValueError("Vas_L is required for a woofer: the box cannot be calculated without it")
        return self


class DriverImportRequest(BaseModel):
    id: str
    fetch_price: bool = True


class FetchPricesRequest(BaseModel):
    ids: list[str] = Field(default_factory=list)
    force: bool = False


class SheetPlanRequest(BaseModel):
    design: dict[str, Any]
    sheet_w: float = SHEET_W_MM
    sheet_h: float = SHEET_H_MM
    kerf: float = KERF_MM
    rotate: bool = True


class MeasurementUploadRequest(BaseModel):
    text: str = ""
    source: str = "upload"
    filename: Optional[str] = None
    setup: Literal["infinite_baffle", "in_cabinet"] = "infinite_baffle"
