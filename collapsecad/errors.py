class EngineeringError(RuntimeError):
    """Base exception for deterministic engineering-model failures."""


class ParameterError(EngineeringError):
    """Raised when a controlled parameter set is internally inconsistent."""


class CertificationDataError(EngineeringError):
    """Raised when a certification-only operation lacks controlled data."""
