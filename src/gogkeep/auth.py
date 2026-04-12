import os
import base64
import hashlib

import click
import gpsoauth
import keyring
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SERVICE_NAME = "gogkeep"

def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))

def get_master_token(email: str):
    password_env = os.environ.get("GOG_KEYRING_PASSWORD")
    stored_value = keyring.get_password(SERVICE_NAME, email)
    
    if not stored_value:
        return None

    if password_env:
        try:
            salt_hex, encrypted_token_b64 = stored_value.split(":", 1)
            salt = bytes.fromhex(salt_hex)
            key = _derive_key(password_env, salt)
            f = Fernet(key)
            return f.decrypt(encrypted_token_b64.encode()).decode()
        except Exception as e:
            click.echo(f"Error decrypting master token: {e}")
            return None
    
    return stored_value

def save_master_token(email: str, token: str):
    password_env = os.environ.get("GOG_KEYRING_PASSWORD")
    
    if password_env:
        salt = os.urandom(16)
        key = _derive_key(password_env, salt)
        f = Fernet(key)
        encrypted_token = f.encrypt(token.encode()).decode()
        stored_value = f"{salt.hex()}:{encrypted_token}"
    else:
        stored_value = token

    keyring.set_password(SERVICE_NAME, email, stored_value)
    # Also save this email as the last used account
    keyring.set_password(SERVICE_NAME, "last_used", email)

def login_flow(email):
    click.echo("--- Google Keep Authentication (Master Token Auth workflow) ---")
    click.echo("1. Visit https://accounts.google.com/EmbeddedSetup in your browser.")
    click.echo("2. Log in to your Google account.")
    click.echo("3. Open Developer Tools (F12) -> Application/Storage -> Cookies.")
    click.echo("4. Find the 'oauth_token' cookie (starts with 'oauth2_4/').")
    click.echo("5. Copy its value.")

    oauth_token = click.prompt("Enter the 'oauth_token' (oauth2_4/...)")

    # We need an android_id. A random 16-char hex string is usually enough.
    # To be consistent, we could generate one based on the email.
    import hashlib

    android_id = hashlib.md5(email.encode()).hexdigest()[:16]

    click.echo(f"Exchanging token for Master Token (using android_id: {android_id})...")

    try:
        response = gpsoauth.exchange_token(email, oauth_token, android_id)
        if "Token" in response:
            master_token = response["Token"]
            save_master_token(email, master_token)
            click.echo(f"Successfully saved Master Token in keyring for {email}")
            return master_token
        else:
            click.echo("Failed to exchange token. Response from Google:")
            click.echo(response)
            return None
    except Exception as e:
        click.echo(f"An error occurred: {e}")
        return None
