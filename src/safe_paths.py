"""Publish generated files only after successful writes, without overwriting."""

from contextlib import contextmanager
import os
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory


def checked_output(path, protected=()):
    candidate = Path(path).absolute()
    target = candidate.parent.resolve() / candidate.name
    if any(target.is_relative_to(Path(root).resolve()) for root in protected):
        raise ValueError("Choose an output path outside protected source directories.")
    if os.path.lexists(target):
        raise FileExistsError(f"Output already exists: {target}")
    return target


@contextmanager
def new_file(path, protected=()):
    target = checked_output(path, protected)
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, prefix=".smart-basket-", delete=False) as stage:
        staged = Path(stage.name)
    try:
        yield staged
        with staged.open("rb") as file:
            os.fsync(file.fileno())
        os.link(staged, target)
    finally:
        staged.unlink(missing_ok=True)


@contextmanager
def new_directory(path, protected=()):
    target = checked_output(path, protected)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".smart-basket-") as stage:
        staged = Path(stage)
        yield staged
        target.mkdir()
        published = []
        try:
            # The manifest is a completion marker and is published last.
            for member in sorted(staged.iterdir(), key=lambda f: (f.name == "manifest.json", f.name)):
                output = target / member.name
                os.link(member, output)
                published.append(output)
        except BaseException:
            for output in reversed(published):
                output.unlink(missing_ok=True)
            target.rmdir()
            raise
