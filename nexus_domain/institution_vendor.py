"""Contracts for the co-operative-bank Institution Vendor Register.

These contracts represent declarations supplied by an institution. They do
not infer a full data flow, an outage impact, a risk score, or RBI compliance.
"""

from __future__ import annotations

import re
import unicodedata
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BankingService(str, Enum):
    """The supported service categories for the first register import mode."""

    UPI = "UPI"
    IMPS = "IMPS"
    ATM = "ATM"
    CBS = "CBS"
    MOBILE_BANKING = "Mobile Banking"
    EMAIL = "Email"


class DataClassification(str, Enum):
    """Dataset label used for generated demonstration records only."""

    SYNTHETIC = "SYNTHETIC"


_SERVICE_ALIASES = {
    "upi": BankingService.UPI.value,
    "imps": BankingService.IMPS.value,
    "atm": BankingService.ATM.value,
    "cbs": BankingService.CBS.value,
    "mobile banking": BankingService.MOBILE_BANKING.value,
    "mobile-banking": BankingService.MOBILE_BANKING.value,
    "mobile_banking": BankingService.MOBILE_BANKING.value,
    "email": BankingService.EMAIL.value,
    "e-mail": BankingService.EMAIL.value,
}


def _required_text(value: object) -> str:
    """Normalize a human-entered required text field without canonicalizing it."""
    if not isinstance(value, str):
        raise ValueError("must be a string")
    normalized = " ".join(value.split())
    if not normalized:
        raise ValueError("must not be blank")
    return normalized


def _optional_text(value: object) -> Optional[str]:
    """Normalize blank optional CSV cells to ``None``."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("must be a string when supplied")
    normalized = " ".join(value.split())
    return normalized or None


def identifier_segment(value: str) -> str:
    """Create a deterministic, URL-safe segment for a typed graph identifier."""
    normalized = unicodedata.normalize("NFKD", _required_text(value))
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii").casefold()
    segment = re.sub(r"[^a-z0-9]+", "-", ascii_value).strip("-")
    if not segment:
        raise ValueError("identifier value contains no usable characters")
    return segment


def typed_node_id(prefix: str, *parts: str) -> str:
    """Return a stable graph identifier with an explicit node-type prefix."""
    return ":".join((prefix, *(identifier_segment(part) for part in parts)))


class InstitutionVendorRegisterRecord(BaseModel):
    """One institution-service dependency declared in a vendor register."""

    model_config = ConfigDict(extra="forbid")

    institution: str = Field(..., description="Institution name as supplied in the register")
    service: BankingService = Field(..., description="Business service using the vendor")
    vendor: str = Field(..., description="Direct vendor named in the register")
    vendor_category: str = Field(..., description="Category supplied by the institution")
    criticality: int = Field(..., ge=1, le=5, description="Institution-supplied criticality from 1 to 5")
    hosting_region: Optional[str] = Field(default=None, description="Optional reported hosting region")
    sub_vendor: Optional[str] = Field(default=None, description="Optional reported downstream vendor")
    data_classification: Optional[DataClassification] = Field(
        default=None,
        description="Use SYNTHETIC only for generated demonstration data",
    )

    @field_validator("institution", "vendor", "vendor_category", mode="before")
    @classmethod
    def normalize_required_text(cls, value: object) -> str:
        return _required_text(value)

    @field_validator("service", mode="before")
    @classmethod
    def normalize_service(cls, value: object) -> str:
        normalized = _required_text(value)
        return _SERVICE_ALIASES.get(normalized.casefold(), normalized)

    @field_validator("hosting_region", "sub_vendor", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: object) -> Optional[str]:
        return _optional_text(value)

    @field_validator("data_classification", mode="before")
    @classmethod
    def normalize_data_classification(cls, value: object) -> Optional[str]:
        normalized = _optional_text(value)
        return normalized.upper() if normalized is not None else None


class InstitutionVendorRegister(BaseModel):
    """A validated institution vendor register imported from CSV or JSON."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    source_name: str = "institution_vendor_register"
    records: list[InstitutionVendorRegisterRecord] = Field(min_length=1)


class InstitutionVendorNodeIds(BaseModel):
    """Stable typed graph identifiers derived from one register record."""

    institution_id: str
    service_id: str
    vendor_id: str
    sub_vendor_id: Optional[str] = None
    hosting_region_id: Optional[str] = None


def node_ids_for_record(record: InstitutionVendorRegisterRecord) -> InstitutionVendorNodeIds:
    """Derive all graph IDs without using random or database-generated values."""
    return InstitutionVendorNodeIds(
        institution_id=typed_node_id("institution", record.institution),
        service_id=typed_node_id("service", record.institution, record.service.value),
        vendor_id=typed_node_id("vendor", record.vendor),
        sub_vendor_id=typed_node_id("sub_vendor", record.sub_vendor) if record.sub_vendor else None,
        hosting_region_id=typed_node_id("region", record.hosting_region)
        if record.hosting_region
        else None,
    )


class RegisterGraphLoadSummary(BaseModel):
    """Factual import counts; this model intentionally contains no risk metrics."""

    records_loaded: int
    institution_count: int
    service_count: int
    vendor_count: int
    hosting_region_count: int
    node_count: int
    edge_count: int


class ScenarioReferencePath(BaseModel):
    """A declared path used only to validate a repeatable demo configuration."""

    institution_node_id: str = Field(min_length=1)
    service_node_id: str = Field(min_length=1)


class InstitutionVendorScenario(BaseModel):
    """A non-executing scenario configuration for the institution register mode."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    data_classification: DataClassification
    source_dataset: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)
    target_node_type: Literal["vendor", "hosting_region"]
    reference_paths: list[ScenarioReferencePath] = Field(min_length=1)
    limitation: str = Field(min_length=1)
