"""Catégories de la barre latérale (ordre du cahier des charges)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    id: str
    label: str
    holds_commands: bool = True  # False pour les pages spéciales


CATEGORIES: tuple[Category, ...] = (
    Category("dashboard", "Tableau de bord", False),
    Category("cmd", "CMD"),
    Category("powershell", "PowerShell"),
    Category("system", "Système"),
    Category("hardware", "Matériel"),
    Category("network", "Réseau"),
    Category("disks", "Disques et partitions"),
    Category("files", "Fichiers et dossiers"),
    Category("processes", "Processus"),
    Category("services", "Services Windows"),
    Category("users", "Utilisateurs et permissions"),
    Category("registry", "Registre Windows"),
    Category("security", "Sécurité"),
    Category("firewall", "Pare-feu"),
    Category("repair", "Réparation Windows"),
    Category("diagnostics", "Diagnostic"),
    Category("drivers", "Gestion des pilotes"),
    Category("automation", "Automatisation"),
    Category("gui_tools", "Outils graphiques"),
    Category("diskpart", "DISKPART"),
    Category("netsh", "NETSH"),
    Category("wmi", "WMI / CIM"),
    Category("settings", "Paramètres", False),
    Category("favorites", "Favoris", False),
)

BY_ID = {c.id: c for c in CATEGORIES}
COMMAND_CATEGORY_IDS: tuple[str, ...] = tuple(c.id for c in CATEGORIES if c.holds_commands)


def label(category_id: str) -> str:
    cat = BY_ID.get(category_id)
    return cat.label if cat else category_id
