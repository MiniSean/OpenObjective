from .base import Model, Text


class Project(Model):
    """Configuration of one project."""

    name: Text
    """Display name."""

    description: str = ""
    """What the project is about."""


class Settings(Model):
    """Personal settings of a data repository."""

    default_project: Text | None = None
    """Folder name of the project to use when none is given. None: no default chosen."""
