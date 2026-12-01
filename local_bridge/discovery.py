"""Find the account-wide Forever Command Center SavedVariables file."""

import os
import stat
from pathlib import Path


_FOREVER_DIRECTORY = "_forever_"
_WOW_DIRECTORY = "World of Warcraft"
_SAVED_VARIABLES_FILE = "ForeverCommandCenter.lua"


class DiscoveryError(ValueError):
    """Source selection failed without exposing account names or file paths."""


def discover_saved_variables(
    *, explicit_path: Path | None = None, wow_root: Path | None = None
) -> Path:
    """Select an explicit source or the only matching Forever account file."""
    if explicit_path is not None:
        try:
            source = _local_path(explicit_path)
            if source.is_file() or (not source.exists() and source.parent.is_dir()):
                return source
        except (OSError, RuntimeError, ValueError):
            pass
        raise DiscoveryError(
            "--saved-variables must point to a local file in an existing directory."
        )

    hints = {wow_root} if wow_root is not None else (
        _registry_install_paths() | _standard_install_paths()
    )
    matches = set()
    for hint in hints:
        try:
            matches.update(_account_files(_forever_client(hint)))
        except (OSError, RuntimeError, ValueError):
            if wow_root is not None:
                raise DiscoveryError(
                    "Could not inspect the local WoW installation. "
                    "Pass --saved-variables explicitly."
                ) from None

    if not matches:
        raise DiscoveryError(
            "FCC SavedVariables was not found. Run /reload in Forever or pass "
            "--saved-variables explicitly."
        )
    if len(matches) > 1:
        raise DiscoveryError(
            f"Found {len(matches)} FCC SavedVariables files. Pass --saved-variables "
            "to choose the account."
        )
    return matches.pop()


def _forever_client(hint: Path) -> Path:
    name = hint.name.lower()
    if name == _FOREVER_DIRECTORY:
        return hint
    # Blizzard's shared registry path may point to a different WoW client.
    if name.startswith("_") and name.endswith("_"):
        hint = hint.parent
    return hint / _FOREVER_DIRECTORY


def _account_files(client: Path) -> set[Path]:
    accounts = _local_path(client / "WTF" / "Account")
    matches = set()
    if accounts.is_dir():
        for account in accounts.iterdir():
            try:
                candidate = _local_path(account / "SavedVariables" / _SAVED_VARIABLES_FILE)
                if candidate.is_file():
                    matches.add(candidate)
            except OSError:
                continue
    return matches


def _local_path(path: Path) -> Path:
    path = path.expanduser()
    if os.name != "nt":
        return path.resolve()

    text = str(path)
    if text.startswith("\\\\?\\") and text[5:7] == ":\\":
        path = Path(text[4:])
    if str(path).startswith("\\\\"):
        raise OSError("A Windows share or device path is not a local drive.")

    path = Path(os.path.abspath(path))
    # Removable, fixed, optical, and RAM drives are local. Unknown and network
    # drives are rejected before probing any file or directory on them.
    if path.drive.startswith("\\\\") or _windows_drive_type(path.anchor) not in (2, 3, 5, 6):
        raise OSError("The path is not on a local Windows drive.")

    # Check each component before traversing it so a junction cannot redirect
    # a directory probe to a share.
    for entry in (*reversed(path.parents), path):
        try:
            attributes = entry.lstat().st_file_attributes
        except (FileNotFoundError, NotADirectoryError):
            break
        if attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise OSError("The path traverses a Windows reparse point.")
    # Treat a short 8.3 path and its long spelling as the same source.
    return path.resolve()


def _windows_drive_type(root: str) -> int:
    import ctypes

    return ctypes.windll.kernel32.GetDriveTypeW(root)


def _registry_install_paths() -> set[Path]:
    if os.name != "nt":
        return set()

    import winreg

    paths = set()
    registry_key = r"SOFTWARE\Blizzard Entertainment\World of Warcraft"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
            try:
                with winreg.OpenKey(
                    hive, registry_key, 0, winreg.KEY_QUERY_VALUE | view
                ) as key:
                    value, _ = winreg.QueryValueEx(key, "InstallPath")
            except OSError:
                continue
            if isinstance(value, str) and value.strip():
                path = Path(os.path.expandvars(value.strip().strip('"')))
                if path.is_absolute():
                    paths.add(path)
    return paths


def _standard_install_paths() -> set[Path]:
    if os.name != "nt":
        return set()

    import ctypes
    import string

    paths = {
        Path(base) / _WOW_DIRECTORY
        for name in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432")
        if (base := os.environ.get(name))
    }
    kernel = ctypes.windll.kernel32
    drive_mask = kernel.GetLogicalDrives()
    for index, letter in enumerate(string.ascii_uppercase):
        if drive_mask & (1 << index):
            drive = Path(f"{letter}:\\")
            if _windows_drive_type(str(drive)) == 3:  # DRIVE_FIXED
                paths.add(drive / _WOW_DIRECTORY)
                paths.add(drive / "Games" / _WOW_DIRECTORY)
    return paths
