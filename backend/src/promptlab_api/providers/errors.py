class ProviderError(Exception):
    """Base exception for provider-related failures."""


class ProviderAuthenticationError(ProviderError):
    """The provider rejected the supplied credentials."""


class ProviderRateLimitError(ProviderError):
    """The provider rate limit was exceeded."""


class ProviderConnectionError(ProviderError):
    """The application could not connect to the provider."""


class ProviderTimeoutError(ProviderError):
    """The provider did not respond within the configured timeout."""


class ProviderResponseError(ProviderError):
    """The provider returned an invalid or unexpected response."""


class ProviderNotFoundError(ProviderError):
    """The requested provider connection does not exist."""
