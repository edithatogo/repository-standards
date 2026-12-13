"""Confined, regular-file inputs and output preflight for publication packaging."""

import os
import stat
from contextlib import contextmanager
from pathlib import Path


def confined_path(path: Path, root: Path) -> Path:
    """Reject lexical escapes and every existing symlink component."""
    path, root = Path(path), Path(root)
    if ".." in path.parts or ".." in root.parts:
        raise ValueError("Parent traversal is not a package path")
    path, root = path.absolute(), root.absolute()
    if not path.is_relative_to(root):
        raise ValueError(f"Package path is outside its declared root: {path}")
    for component in (*reversed(path.parents), path):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode):
            raise ValueError(f"Symlink is not a package path: {component}")
        if component != path and not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"Package ancestor is not a directory: {component}")
    return path


def regular_file(path: Path, root: Path) -> Path:
    path = confined_path(path, root)
    try:
        info = path.lstat()
    except OSError as error:
        raise ValueError(f"Package source is missing or unreadable: {path}") from error
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"Package source must be an unaliased regular file: {path}")
    return path


def directory(path: Path, root: Path) -> Path:
    path = confined_path(path, root)
    try:
        info = path.lstat()
    except OSError as error:
        raise ValueError(f"Package directory is missing or unreadable: {path}") from error
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError(f"Package path is not a directory: {path}")
    return path


def regular_files(path: Path, root: Path) -> list[Path]:
    """Inventory first; reject directory, leaf, dangling and special-file aliases."""
    path = directory(path, root)
    result = []
    for child in sorted(path.iterdir()):
        child = confined_path(child, root)
        if stat.S_ISDIR(child.lstat().st_mode):
            result.extend(regular_files(child, root))
        else:
            result.append(regular_file(child, root))
    return result


def output_directory(path: Path, root: Path, protected: tuple[Path, ...]) -> Path:
    path = confined_path(path, root)
    if path == Path(root).absolute():
        raise ValueError("The project root cannot be a package output")
    for source in protected:
        source = confined_path(source, root)
        if path.is_relative_to(source) or source.is_relative_to(path):
            raise ValueError("Package output overlaps its source")
    if path.exists():
        regular_files(path, root)
    return path


def output_file(path: Path, root: Path) -> Path:
    path = confined_path(path, root)
    if path.exists():
        regular_file(path, root)
    return path


def identity(info):
    return (
        info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
        info.st_uid, info.st_gid, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
    )


@contextmanager
def read_regular(path: Path, root: Path):
    """Read one checked inode; reject replacements and mutation during the read."""
    path = regular_file(path, root)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError(f"Package source changed type before opening: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as error:
        raise ValueError(f"Package source changed before opening: {path}") from error
    with os.fdopen(descriptor, "rb") as stream:
        if identity(os.fstat(stream.fileno())) != identity(before):
            raise ValueError(f"Package source changed before reading: {path}")
        confined_path(path, root)
        yield stream, before
        if identity(os.fstat(stream.fileno())) != identity(before):
            raise ValueError(f"Package source changed while reading: {path}")
