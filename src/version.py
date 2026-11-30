"""Nom et version de l'application (source unique : utilisée par l'interface, l'EXE et l'installateur)."""

APP_NAME = "WindowsCommandCenter"
APP_DISPLAY_NAME = "Windows Command Center"
APP_DESCRIPTION = "Centre de commandes et d'administration Windows"
APP_PUBLISHER = "Windows Command Center"
__version__ = "1.0.3"
VERSION_TUPLE = tuple(int(p) for p in __version__.split("."))
