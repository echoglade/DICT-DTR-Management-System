from __future__ import annotations

import configparser
from pathlib import Path
import sys

import mysql.connector
from mysql.connector import Error, MySQLConnection


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _runtime_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return _project_root()


def _candidate_config_paths() -> list[Path]:
    paths: list[Path] = []
    runtime_root = _runtime_root()
    paths.append(runtime_root / ".editorconfig")

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        paths.append(Path(meipass) / ".editorconfig")

    project_root = _project_root()
    if project_root != runtime_root:
        paths.append(project_root / ".editorconfig")

    return paths


def _required_str(section: configparser.SectionProxy, key: str) -> str:
    value = section.get(key, "").strip()
    if not value:
        raise RuntimeError(f"Missing mysql config value: {key}")
    return value


def _resolve_config_path() -> Path:
    for path in _candidate_config_paths():
        if path.is_file():
            return path

    searched = ", ".join(str(path) for path in _candidate_config_paths())
    raise RuntimeError(
        "MySQL config file '.editorconfig' was not found. "
        f"Searched: {searched}"
    )


def _load_mysql_config() -> dict[str, str | int]:
    config_path = _resolve_config_path()
    parser = configparser.ConfigParser()
    parser.read(config_path, encoding="utf-8")

    if "mysql" not in parser:
        raise RuntimeError(f"Missing [mysql] section in {config_path}")

    mysql = parser["mysql"]
    return {
        "host": _required_str(mysql, "host"),
        "port": mysql.getint("port"),
        "database": _required_str(mysql, "schema"),
        "user": _required_str(mysql, "user"),
        "password": _required_str(mysql, "password"),
        "connection_timeout": mysql.getint("timeout"),
    }


def get_connection() -> MySQLConnection:
    """Create and return a MySQL connection using values from .editorconfig."""
    settings = _load_mysql_config()
    return mysql.connector.connect(**settings)


def test_connection() -> bool:
    """Quick health check for database connectivity."""
    connection = None
    try:
        connection = get_connection()
        return bool(connection and connection.is_connected())
    except Error:
        return False
    finally:
        if connection and connection.is_connected():
            connection.close()
