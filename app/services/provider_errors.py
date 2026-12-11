"""Sanitized provider failures for destination and weather integrations."""


class ProviderFailure(Exception):
    """Base class for upstream failures safe to classify at the API boundary."""


class GeoapifyFailure(ProviderFailure):
    pass


class OpenMeteoStatusFailure(ProviderFailure):
    pass


class ProviderNetworkFailure(ProviderFailure):
    pass


class InvalidProviderResponse(ProviderFailure):
    pass
