from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from .errors import CertificationDataError, ParameterError


@dataclass(frozen=True, slots=True)
class MaterialSpec:
    name: str
    density_kg_m3: float
    youngs_modulus_gpa: float
    poisson_ratio: float
    yield_strength_mpa: float


@dataclass(frozen=True, slots=True)
class MechanismSpec:
    floor_depth_mm: float
    roof_depth_mm: float
    wall_cassette_thickness_mm: float
    end_carrier_thickness_mm: float
    operating_clearance_mm: float
    side_skin_thickness_mm: float
    roof_skin_thickness_mm: float
    floor_plate_equivalent_mm: float
    frame_equivalent_area_mm2: float
    corner_lock_mass_kg_each: float
    safety_catch_mass_kg_each: float
    deployment_stage_fraction: float

    def __post_init__(self) -> None:
        positive = {
            "floor_depth_mm": self.floor_depth_mm,
            "roof_depth_mm": self.roof_depth_mm,
            "wall_cassette_thickness_mm": self.wall_cassette_thickness_mm,
            "end_carrier_thickness_mm": self.end_carrier_thickness_mm,
            "operating_clearance_mm": self.operating_clearance_mm,
            "side_skin_thickness_mm": self.side_skin_thickness_mm,
            "roof_skin_thickness_mm": self.roof_skin_thickness_mm,
            "floor_plate_equivalent_mm": self.floor_plate_equivalent_mm,
            "frame_equivalent_area_mm2": self.frame_equivalent_area_mm2,
            "corner_lock_mass_kg_each": self.corner_lock_mass_kg_each,
            "safety_catch_mass_kg_each": self.safety_catch_mass_kg_each,
        }
        for name, value in positive.items():
            if value <= 0:
                raise ParameterError(f"{name} must be positive, got {value}")
        if not 0 < self.deployment_stage_fraction < 1:
            raise ParameterError("deployment_stage_fraction must be strictly between 0 and 1")


@dataclass(frozen=True, slots=True)
class VariantSpec:
    variant_id: str
    display_name: str
    length_mm: float
    width_mm: float
    height_mm: float
    max_gross_kg: float
    side_leaf_count: int

    def __post_init__(self) -> None:
        for name, value in (
            ("length_mm", self.length_mm),
            ("width_mm", self.width_mm),
            ("height_mm", self.height_mm),
            ("max_gross_kg", self.max_gross_kg),
        ):
            if value <= 0:
                raise ParameterError(f"{self.variant_id}.{name} must be positive")
        if self.side_leaf_count < 2 or self.side_leaf_count % 2:
            raise ParameterError(
                f"{self.variant_id}.side_leaf_count must be an even integer >= 2"
            )

    @property
    def envelope_mm(self) -> tuple[float, float, float]:
        return (self.length_mm, self.width_mm, self.height_mm)


@dataclass(frozen=True, slots=True)
class EngineeringProfile:
    profile_id: str
    controlled_standard_revision: str
    certification_release: bool
    material: MaterialSpec
    mechanism: MechanismSpec
    variants: Mapping[str, VariantSpec]
    source_path: Path

    def require_certification_release(self) -> None:
        if not self.certification_release or not self.controlled_standard_revision.strip():
            raise CertificationDataError(
                "Certification release requires certification_release=true and a "
                "non-empty controlled_standard_revision in a controlled profile"
            )


def _require_mapping(value: Any, context: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise ParameterError(f"{context} must be a JSON object")
    return value


def _required(mapping: Mapping[str, Any], key: str, context: str) -> Any:
    if key not in mapping:
        raise ParameterError(f"missing required field {context}.{key}")
    return mapping[key]


def _float(mapping: Mapping[str, Any], key: str, context: str) -> float:
    value = _required(mapping, key, context)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ParameterError(f"{context}.{key} must be numeric")
    return float(value)


def _string(mapping: Mapping[str, Any], key: str, context: str) -> str:
    value = _required(mapping, key, context)
    if not isinstance(value, str):
        raise ParameterError(f"{context}.{key} must be a string")
    return value


def load_profile(path: str | Path) -> EngineeringProfile:
    source = Path(path)
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ParameterError(f"profile not found: {source}") from exc
    except json.JSONDecodeError as exc:
        raise ParameterError(f"invalid JSON profile {source}: {exc}") from exc

    root = _require_mapping(raw, "profile")
    material_raw = _require_mapping(_required(root, "material", "profile"), "material")
    mechanism_raw = _require_mapping(_required(root, "mechanism", "profile"), "mechanism")
    variants_raw = _require_mapping(_required(root, "variants", "profile"), "variants")

    material = MaterialSpec(
        name=_string(material_raw, "name", "material"),
        density_kg_m3=_float(material_raw, "density_kg_m3", "material"),
        youngs_modulus_gpa=_float(material_raw, "youngs_modulus_gpa", "material"),
        poisson_ratio=_float(material_raw, "poisson_ratio", "material"),
        yield_strength_mpa=_float(material_raw, "yield_strength_mpa", "material"),
    )
    mechanism = MechanismSpec(
        floor_depth_mm=_float(mechanism_raw, "floor_depth_mm", "mechanism"),
        roof_depth_mm=_float(mechanism_raw, "roof_depth_mm", "mechanism"),
        wall_cassette_thickness_mm=_float(
            mechanism_raw, "wall_cassette_thickness_mm", "mechanism"
        ),
        end_carrier_thickness_mm=_float(
            mechanism_raw, "end_carrier_thickness_mm", "mechanism"
        ),
        operating_clearance_mm=_float(
            mechanism_raw, "operating_clearance_mm", "mechanism"
        ),
        side_skin_thickness_mm=_float(
            mechanism_raw, "side_skin_thickness_mm", "mechanism"
        ),
        roof_skin_thickness_mm=_float(
            mechanism_raw, "roof_skin_thickness_mm", "mechanism"
        ),
        floor_plate_equivalent_mm=_float(
            mechanism_raw, "floor_plate_equivalent_mm", "mechanism"
        ),
        frame_equivalent_area_mm2=_float(
            mechanism_raw, "frame_equivalent_area_mm2", "mechanism"
        ),
        corner_lock_mass_kg_each=_float(
            mechanism_raw, "corner_lock_mass_kg_each", "mechanism"
        ),
        safety_catch_mass_kg_each=_float(
            mechanism_raw, "safety_catch_mass_kg_each", "mechanism"
        ),
        deployment_stage_fraction=_float(
            mechanism_raw, "deployment_stage_fraction", "mechanism"
        ),
    )

    variants: dict[str, VariantSpec] = {}
    for variant_id, variant_value in variants_raw.items():
        if not isinstance(variant_id, str):
            raise ParameterError("variant identifiers must be strings")
        entry = _require_mapping(variant_value, f"variants.{variant_id}")
        leaf_count = _required(entry, "side_leaf_count", f"variants.{variant_id}")
        if isinstance(leaf_count, bool) or not isinstance(leaf_count, int):
            raise ParameterError(f"variants.{variant_id}.side_leaf_count must be an integer")
        variants[variant_id] = VariantSpec(
            variant_id=variant_id,
            display_name=_string(entry, "display_name", f"variants.{variant_id}"),
            length_mm=_float(entry, "length_mm", f"variants.{variant_id}"),
            width_mm=_float(entry, "width_mm", f"variants.{variant_id}"),
            height_mm=_float(entry, "height_mm", f"variants.{variant_id}"),
            max_gross_kg=_float(entry, "max_gross_kg", f"variants.{variant_id}"),
            side_leaf_count=leaf_count,
        )

    required_ids = {"20std", "40std", "40hc"}
    if set(variants) != required_ids:
        raise ParameterError(
            f"profile must contain exactly {sorted(required_ids)}, got {sorted(variants)}"
        )

    certification_release = _required(root, "certification_release", "profile")
    if not isinstance(certification_release, bool):
        raise ParameterError("profile.certification_release must be boolean")

    return EngineeringProfile(
        profile_id=_string(root, "profile_id", "profile"),
        controlled_standard_revision=_string(
            root, "controlled_standard_revision", "profile"
        ),
        certification_release=certification_release,
        material=material,
        mechanism=mechanism,
        variants=MappingProxyType(variants),
        source_path=source.resolve(),
    )


def get_variant(profile: EngineeringProfile, variant_id: str) -> VariantSpec:
    try:
        return profile.variants[variant_id]
    except KeyError as exc:
        raise ParameterError(
            f"unknown variant {variant_id!r}; expected one of {sorted(profile.variants)}"
        ) from exc
