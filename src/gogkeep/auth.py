import os

import click
import gpsoauth

DEFAULT_CREDS_PATH = os.path.expanduser("REDACTED_CREDS_DIR/google_oauth_master_token")


def get_master_token():
    if not os.path.exists(DEFAULT_CREDS_PATH):
        return None
    with open(DEFAULT_CREDS_PATH) as f:
        return f.read().strip()


def save_master_token(token):
    os.makedirs(os.path.dirname(DEFAULT_CREDS_PATH), exist_ok=True)
    with open(DEFAULT_CREDS_PATH, "w") as f:
        f.write(token)
    os.chmod(DEFAULT_CREDS_PATH, 0o600)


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
            save_master_token(master_token)
            click.echo(f"Successfully saved Master Token to {DEFAULT_CREDS_PATH}")
            return master_token
        else:
            click.echo("Failed to exchange token. Response from Google:")
            click.echo(response)
            return None
    except Exception as e:
        click.echo(f"An error occurred: {e}")
        return None
