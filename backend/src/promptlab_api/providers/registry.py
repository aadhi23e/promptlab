from promptlab_api.providers.base import ChatProvider
from promptlab_api.providers.errors import ProviderNotFoundError


class ProviderRegistry:
    """Register and retrieve configured chat providers."""

    def __init__(self, default_connection_id: str) -> None:
        self._providers: dict[str, ChatProvider] = {}
        self.default_connection_id = default_connection_id

    def register(
        self,
        connection_id: str,
        provider: ChatProvider,
    ) -> None:
        if not connection_id.strip():
            raise ValueError("Connection ID cannot be empty.")

        self._providers[connection_id] = provider

    def get(self, connection_id: str) -> ChatProvider:
        provider = self._providers.get(connection_id)

        if provider is None:
            raise ProviderNotFoundError(
                f"Provider connection '{connection_id}' was not found."
            )

        return provider

    def get_default(self) -> ChatProvider:
        return self.get(self.default_connection_id)

    def remove(self, connection_id: str) -> None:
        if connection_id == self.default_connection_id:
            raise ValueError("Cannot remove the default provider connection.")

        if connection_id not in self._providers:
            raise ProviderNotFoundError(
                f"Provider connection '{connection_id}' was not found."
            )

        del self._providers[connection_id]

    def list_connection_ids(self) -> list[str]:
        return list(self._providers.keys())
