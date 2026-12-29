"""Start the container with a one-time synthetic database initialization."""

import os
import tempfile
from pathlib import Path

from app.tools.database import DEFAULT_DB_PATH, initialize_database


def ensure_database(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Create the fixture database atomically without replacing existing data."""

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        return

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".pg02-init-", suffix=".db", dir=db_path.parent
    )
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        initialize_database(temporary_path)
        try:
            os.link(temporary_path, db_path)
        except FileExistsError:
            pass  # Another process completed initialization first.
    finally:
        temporary_path.unlink(missing_ok=True)


def main() -> None:
    from app.config import get_client_config, validate_client_database_isolation
    from app.demo_security import validate_configuration

    validate_configuration()
    get_client_config()
    validate_client_database_isolation()
    ensure_database()
    port = os.getenv("PORT", "8000")
    if not port.isascii() or not port.isdigit() or not 1 <= int(port) <= 65535:
        raise ValueError("PORT must be a valid TCP port")
    os.execvp(
        "uvicorn",
        ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", port],
    )


if __name__ == "__main__":
    main()
