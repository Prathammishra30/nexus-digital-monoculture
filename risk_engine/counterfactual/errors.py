"""Errors for bounded counterfactual analysis."""


class CounterfactualError(ValueError):
    """Invalid input or graph semantics."""


class UnknownDependencyError(CounterfactualError):
    """Requested identifier is not in the snapshot."""


class DependencyCycleError(CounterfactualError):
    """Availability dependencies contain a cycle."""


class ComputationLimitExceeded(CounterfactualError):
    """A configured resource bound was exceeded."""
