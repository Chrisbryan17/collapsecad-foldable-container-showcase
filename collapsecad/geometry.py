from __future__ import annotations

from dataclasses import dataclass
from math import cos, radians, sin
from typing import Iterable, Iterator, Sequence

from .errors import ParameterError


@dataclass(frozen=True, slots=True)
class Vec3:
    x: float
    y: float
    z: float

    def __add__(self, other: "Vec3") -> "Vec3":
        return Vec3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: "Vec3") -> "Vec3":
        return Vec3(self.x - other.x, self.y - other.y, self.z - other.z)

    def scaled(self, factor: float) -> "Vec3":
        return Vec3(self.x * factor, self.y * factor, self.z * factor)


@dataclass(frozen=True, slots=True)
class Mat4:
    values: tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.values) != 16:
            raise ParameterError("Mat4 requires exactly 16 values")

    @staticmethod
    def identity() -> "Mat4":
        return Mat4((1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1))

    def __matmul__(self, other: "Mat4") -> "Mat4":
        a = self.values
        b = other.values
        result = []
        for row in range(4):
            for col in range(4):
                result.append(
                    sum(a[row * 4 + k] * b[k * 4 + col] for k in range(4))
                )
        return Mat4(tuple(result))

    def apply(self, point: Vec3) -> Vec3:
        x, y, z = point.x, point.y, point.z
        v = self.values
        rx = v[0] * x + v[1] * y + v[2] * z + v[3]
        ry = v[4] * x + v[5] * y + v[6] * z + v[7]
        rz = v[8] * x + v[9] * y + v[10] * z + v[11]
        rw = v[12] * x + v[13] * y + v[14] * z + v[15]
        if abs(rw) < 1e-12:
            raise ParameterError("homogeneous transform produced zero w coordinate")
        if abs(rw - 1.0) > 1e-12:
            rx, ry, rz = rx / rw, ry / rw, rz / rw
        return Vec3(rx, ry, rz)


def translation(x: float, y: float, z: float) -> Mat4:
    return Mat4((1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z, 0, 0, 0, 1))


def rotation_x(angle_deg: float) -> Mat4:
    angle = radians(angle_deg)
    c = cos(angle)
    s = sin(angle)
    return Mat4((1, 0, 0, 0, 0, c, -s, 0, 0, s, c, 0, 0, 0, 0, 1))


def rotation_y(angle_deg: float) -> Mat4:
    angle = radians(angle_deg)
    c = cos(angle)
    s = sin(angle)
    return Mat4((c, 0, s, 0, 0, 1, 0, 0, -s, 0, c, 0, 0, 0, 0, 1))


def rotation_z(angle_deg: float) -> Mat4:
    angle = radians(angle_deg)
    c = cos(angle)
    s = sin(angle)
    return Mat4((c, -s, 0, 0, s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1))


def compose(*transforms: Mat4) -> Mat4:
    result = Mat4.identity()
    for transform in transforms:
        result = result @ transform
    return result


def transform_points(points: Iterable[Vec3], transform: Mat4) -> tuple[Vec3, ...]:
    return tuple(transform.apply(point) for point in points)


@dataclass(frozen=True, slots=True)
class AABB:
    minimum: Vec3
    maximum: Vec3

    @property
    def size(self) -> Vec3:
        return self.maximum - self.minimum

    def contains(self, point: Vec3, tolerance: float = 0.0) -> bool:
        return (
            self.minimum.x - tolerance <= point.x <= self.maximum.x + tolerance
            and self.minimum.y - tolerance <= point.y <= self.maximum.y + tolerance
            and self.minimum.z - tolerance <= point.z <= self.maximum.z + tolerance
        )


@dataclass(frozen=True, slots=True)
class Box:
    name: str
    length_x: float
    width_y: float
    height_z: float
    transform: Mat4 = Mat4((1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1))

    def __post_init__(self) -> None:
        for label, value in (
            ("length_x", self.length_x),
            ("width_y", self.width_y),
            ("height_z", self.height_z),
        ):
            if value <= 0:
                raise ParameterError(f"{self.name}.{label} must be positive")

    def local_vertices(self) -> tuple[Vec3, ...]:
        lx, wy, hz = self.length_x, self.width_y, self.height_z
        return tuple(
            Vec3(x, y, z)
            for x in (0.0, lx)
            for y in (0.0, wy)
            for z in (0.0, hz)
        )

    def vertices(self) -> tuple[Vec3, ...]:
        return transform_points(self.local_vertices(), self.transform)

    def aabb(self) -> AABB:
        vertices = self.vertices()
        return AABB(
            Vec3(
                min(point.x for point in vertices),
                min(point.y for point in vertices),
                min(point.z for point in vertices),
            ),
            Vec3(
                max(point.x for point in vertices),
                max(point.y for point in vertices),
                max(point.z for point in vertices),
            ),
        )


def aabb_overlap_axes(left: AABB, right: AABB) -> Vec3:
    return Vec3(
        max(0.0, min(left.maximum.x, right.maximum.x) - max(left.minimum.x, right.minimum.x)),
        max(0.0, min(left.maximum.y, right.maximum.y) - max(left.minimum.y, right.minimum.y)),
        max(0.0, min(left.maximum.z, right.maximum.z) - max(left.minimum.z, right.minimum.z)),
    )


def aabb_overlap_depth(left: AABB, right: AABB) -> float:
    axes = aabb_overlap_axes(left, right)
    if axes.x <= 0.0 or axes.y <= 0.0 or axes.z <= 0.0:
        return 0.0
    return min(axes.x, axes.y, axes.z)


def _dot(left: Vec3, right: Vec3) -> float:
    return left.x * right.x + left.y * right.y + left.z * right.z


def _cross(left: Vec3, right: Vec3) -> Vec3:
    return Vec3(
        left.y * right.z - left.z * right.y,
        left.z * right.x - left.x * right.z,
        left.x * right.y - left.y * right.x,
    )


def _norm(vector: Vec3) -> float:
    return (_dot(vector, vector)) ** 0.5


def _unit(vector: Vec3) -> Vec3:
    magnitude = _norm(vector)
    if magnitude <= 1e-12:
        raise ParameterError("cannot normalize a zero-length vector")
    return vector.scaled(1.0 / magnitude)


def box_local_axes(box: Box) -> tuple[Vec3, Vec3, Vec3]:
    origin = box.transform.apply(Vec3(0.0, 0.0, 0.0))
    return tuple(
        _unit(box.transform.apply(direction) - origin)
        for direction in (
            Vec3(1.0, 0.0, 0.0),
            Vec3(0.0, 1.0, 0.0),
            Vec3(0.0, 0.0, 1.0),
        )
    )  # type: ignore[return-value]


def obb_penetration_depth(left: Box, right: Box, tolerance: float = 1e-6) -> float:
    """Return minimum separating-axis penetration for two oriented boxes.

    A zero result means the boxes are separated or merely touching within the
    supplied tolerance. A positive result means their interiors overlap.
    """

    left_axes = box_local_axes(left)
    right_axes = box_local_axes(right)
    axes: list[Vec3] = [*left_axes, *right_axes]
    for left_axis in left_axes:
        for right_axis in right_axes:
            candidate = _cross(left_axis, right_axis)
            if _norm(candidate) > 1e-10:
                axes.append(_unit(candidate))

    left_vertices = left.vertices()
    right_vertices = right.vertices()
    minimum_overlap = float("inf")
    for axis in axes:
        left_projection = [_dot(vertex, axis) for vertex in left_vertices]
        right_projection = [_dot(vertex, axis) for vertex in right_vertices]
        overlap = min(max(left_projection), max(right_projection)) - max(
            min(left_projection), min(right_projection)
        )
        if overlap <= tolerance:
            return 0.0
        minimum_overlap = min(minimum_overlap, overlap)
    return minimum_overlap


def bounding_box(boxes: Sequence[Box]) -> AABB:
    if not boxes:
        raise ParameterError("at least one box is required")
    aabbs = [box.aabb() for box in boxes]
    return AABB(
        Vec3(
            min(item.minimum.x for item in aabbs),
            min(item.minimum.y for item in aabbs),
            min(item.minimum.z for item in aabbs),
        ),
        Vec3(
            max(item.maximum.x for item in aabbs),
            max(item.maximum.y for item in aabbs),
            max(item.maximum.z for item in aabbs),
        ),
    )
