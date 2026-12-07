import keyring

SERVICE_NAME = "PromptLab"


def save_api_key(credential_ref: str, api_key: str) -> None:
    keyring.set_password(SERVICE_NAME, credential_ref, api_key)


def get_api_key(credential_ref: str) -> str | None:
    return keyring.get_password(SERVICE_NAME, credential_ref)


def delete_api_key(credential_ref: str) -> None:
    try:
        keyring.delete_password(SERVICE_NAME, credential_ref)
    except keyring.errors.PasswordDeleteError:
        pass
