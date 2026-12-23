from __future__ import annotations

from dataclasses import dataclass
from math import cos, radians, sin

from .errors import ParameterError
from .geometry import Box, compose, rotation_x, rotation_y, rotation_z, translation
from .parameters import MechanismSpec, VariantSpec


@dataclass(frozen=True, slots=True)
class ComponentPose:
    name: str
    group: str
    box: Box
    adjacent_to: tuple[str, ...] = ()
    engineering_role: str = "enclosure"


@dataclass(frozen=True, slots=True)
class FoldState:
    variant_id: str
    progress: float
    end_frame_angle_deg: float
    side_fold_angle_deg: float
    roof_bottom_z_mm: float
    roof_top_z_mm: float
    collapsed_height_mm: float
    components: tuple[ComponentPose, ...]

    def component(self, name: str) -> ComponentPose:
        for component in self.components:
            if component.name == name:
                return component
        raise KeyError(name)


def _validate_progress(progress: float) -> float:
    if progress < -1e-12 or progress > 1.0 + 1e-12:
        raise ParameterError(f"fold progress must be in [0, 1], got {progress}")
    return min(1.0, max(0.0, progress))


def _motion_angles(progress: float, stage_fraction: float) -> tuple[float, float]:
    if progress <= stage_fraction:
        end_angle = 90.0 * (1.0 - progress / stage_fraction)
        side_angle = 90.0
    else:
        end_angle = 0.0
        side_fraction = (progress - stage_fraction) / (1.0 - stage_fraction)
        side_angle = 90.0 * (1.0 - side_fraction)
    return end_angle, side_angle


def _collapsed_height(mechanism: MechanismSpec, leaf_count: int) -> float:
    return (
        mechanism.floor_depth_mm
        + mechanism.end_carrier_thickness_mm
        + mechanism.operating_clearance_mm
        + leaf_count * mechanism.wall_cassette_thickness_mm
        + mechanism.roof_depth_mm
    )


def _roof_bottom(
    variant: VariantSpec, mechanism: MechanismSpec, side_angle_deg: float
) -> float:
    deployed_bottom = variant.height_mm - mechanism.roof_depth_mm
    collapsed_bottom = (
        _collapsed_height(mechanism, variant.side_leaf_count)
        - mechanism.roof_depth_mm
    )
    fraction = sin(radians(side_angle_deg))
    return collapsed_bottom + (deployed_bottom - collapsed_bottom) * fraction


def _end_frames(
    variant: VariantSpec,
    mechanism: MechanismSpec,
    angle_deg: float,
) -> tuple[ComponentPose, ComponentPose]:
    wall_height = variant.height_mm - mechanism.floor_depth_mm - mechanism.roof_depth_mm
    thickness = mechanism.end_carrier_thickness_mm
    y_margin = mechanism.wall_cassette_thickness_mm + mechanism.operating_clearance_mm
    panel_width = variant.width_mm - 2.0 * y_margin
    fold_rotation = 90.0 - angle_deg
    base_z = mechanism.floor_depth_mm + thickness * sin(radians(fold_rotation))

    front_transform = compose(
        translation(0.0, y_margin, base_z),
        rotation_y(fold_rotation),
    )
    side_names = tuple(
        f"side_{side}_leaf_{index + 1}"
        for side in ("left", "right")
        for index in range(variant.side_leaf_count)
    )
    front = ComponentPose(
        name="front_end_carrier",
        group="FrontEnd",
        box=Box(
            "front_end_carrier",
            thickness,
            panel_width,
            wall_height,
            front_transform,
        ),
        adjacent_to=("underframe", "roof", *side_names),
        engineering_role="locked-end-frame",
    )

    door_transform = compose(
        translation(variant.length_mm, variant.width_mm - y_margin, base_z),
        rotation_z(180.0),
        rotation_y(fold_rotation),
    )
    door = ComponentPose(
        name="door_end_carrier",
        group="DoorEnd",
        box=Box(
            "door_end_carrier",
            thickness,
            panel_width,
            wall_height,
            door_transform,
        ),
        adjacent_to=("underframe", "roof", *side_names),
        engineering_role="locked-door-end-frame",
    )
    return front, door


def _side_leaves(
    variant: VariantSpec,
    mechanism: MechanismSpec,
    side_angle_deg: float,
) -> tuple[ComponentPose, ...]:
    active_height = variant.height_mm - mechanism.floor_depth_mm - mechanism.roof_depth_mm
    leaf_height = active_height / variant.side_leaf_count
    thickness = mechanism.wall_cassette_thickness_mm
    x_margin = mechanism.operating_clearance_mm + mechanism.end_carrier_thickness_mm
    leaf_length = variant.length_mm - 2.0 * x_margin
    alpha = radians(side_angle_deg)
    horizontal = leaf_height * cos(alpha)
    vertical = leaf_height * sin(alpha)
    collapse_fraction = 1.0 - sin(alpha)

    components: list[ComponentPose] = []
    inward_offset = 0.0
    for index in range(variant.side_leaf_count):
        sign = 1.0 if index % 2 == 0 else -1.0
        theta = sign * (side_angle_deg - 90.0)
        stack_offset = collapse_fraction * (
            mechanism.end_carrier_thickness_mm
            + mechanism.operating_clearance_mm
            + index * thickness
        )
        thickness_correction = collapse_fraction * (
            thickness if sign > 0.0 else 0.0
        )
        z = (
            mechanism.floor_depth_mm
            + index * vertical
            + stack_offset
            + thickness_correction
        )

        left_transform = compose(
            translation(x_margin, inward_offset, z),
            rotation_x(theta),
        )
        right_transform = compose(
            translation(
                variant.length_mm - x_margin,
                variant.width_mm - inward_offset,
                z,
            ),
            rotation_z(180.0),
            rotation_x(theta),
        )
        left_name = f"side_left_leaf_{index + 1}"
        right_name = f"side_right_leaf_{index + 1}"
        neighbor_names: list[str] = ["front_end_carrier", "door_end_carrier"]
        if index == 0:
            neighbor_names.append("underframe")
        if index + 1 == variant.side_leaf_count:
            neighbor_names.append("roof")
        if index > 0:
            neighbor_names.extend(
                (f"side_left_leaf_{index}", f"side_right_leaf_{index}")
            )
        if index + 1 < variant.side_leaf_count:
            neighbor_names.extend(
                (f"side_left_leaf_{index + 2}", f"side_right_leaf_{index + 2}")
            )
        components.append(
            ComponentPose(
                name=left_name,
                group="SideLeft",
                box=Box(left_name, leaf_length, thickness, leaf_height, left_transform),
                adjacent_to=tuple(
                    name for name in neighbor_names if "right" not in name
                ),
                engineering_role="folding-wall-leaf",
            )
        )
        components.append(
            ComponentPose(
                name=right_name,
                group="SideRight",
                box=Box(right_name, leaf_length, thickness, leaf_height, right_transform),
                adjacent_to=tuple(
                    name for name in neighbor_names if "left" not in name
                ),
                engineering_role="folding-wall-leaf",
            )
        )
        inward_offset += sign * horizontal
    return tuple(components)


def _fixed_components(
    variant: VariantSpec,
    mechanism: MechanismSpec,
    roof_bottom_z_mm: float,
) -> tuple[ComponentPose, ...]:
    underframe = ComponentPose(
        name="underframe",
        group="Underframe",
        box=Box(
            "underframe",
            variant.length_mm,
            variant.width_mm,
            mechanism.floor_depth_mm,
        ),
        adjacent_to=(
            "front_end_carrier",
            "door_end_carrier",
            "side_left_leaf_1",
            "side_right_leaf_1",
        ),
        engineering_role="primary-load-path",
    )
    roof = ComponentPose(
        name="roof",
        group="Roof",
        box=Box(
            "roof",
            variant.length_mm,
            variant.width_mm,
            mechanism.roof_depth_mm,
            translation(0.0, 0.0, roof_bottom_z_mm),
        ),
        adjacent_to=(
            "front_end_carrier",
            "door_end_carrier",
            f"side_left_leaf_{variant.side_leaf_count}",
            f"side_right_leaf_{variant.side_leaf_count}",
        ),
        engineering_role="primary-load-path",
    )

    lock_size = 80.0
    lock_z = max(mechanism.floor_depth_mm, roof_bottom_z_mm - lock_size)
    locks = []
    for label, x, y in (
        ("fl", 0.0, 0.0),
        ("fr", 0.0, variant.width_mm - lock_size),
        ("dl", variant.length_mm - lock_size, 0.0),
        ("dr", variant.length_mm - lock_size, variant.width_mm - lock_size),
    ):
        locks.append(
            ComponentPose(
                name=f"corner_lock_{label}",
                group="CornerLocks",
                box=Box(
                    f"corner_lock_{label}",
                    lock_size,
                    lock_size,
                    lock_size,
                    translation(x, y, lock_z),
                ),
                adjacent_to=(
                    "roof",
                    "front_end_carrier"
                    if label.startswith("f")
                    else "door_end_carrier",
                ),
                engineering_role="locked-corner-post-cartridge",
            )
        )
    return (underframe, roof, *locks)


def evaluate_state(
    variant: VariantSpec, mechanism: MechanismSpec, progress: float
) -> FoldState:
    p = _validate_progress(progress)
    end_angle, side_angle = _motion_angles(p, mechanism.deployment_stage_fraction)
    roof_bottom = _roof_bottom(variant, mechanism, side_angle)
    collapsed = _collapsed_height(mechanism, variant.side_leaf_count)
    fixed = _fixed_components(variant, mechanism, roof_bottom)
    ends = _end_frames(variant, mechanism, end_angle)
    sides = _side_leaves(variant, mechanism, side_angle)
    return FoldState(
        variant_id=variant.variant_id,
        progress=p,
        end_frame_angle_deg=end_angle,
        side_fold_angle_deg=side_angle,
        roof_bottom_z_mm=roof_bottom,
        roof_top_z_mm=roof_bottom + mechanism.roof_depth_mm,
        collapsed_height_mm=collapsed,
        components=tuple((*fixed, *ends, *sides)),
    )
