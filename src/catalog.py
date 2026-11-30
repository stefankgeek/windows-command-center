"""Chargement et validation du catalogue de commandes (data/*.json).

Chaque fichier JSON du dossier data/ (sauf schema.json et les fichiers
commençant par « _ ») contient {"file_version": 1, "commands": [...]}.
Le format est décrit par data/schema.json.

Validation en ligne de commande :
    python -m src.catalog            (dossier data/ du projet)
    python -m src.catalog <dossier>
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator

from src import paths
from src.categories import COMMAND_CATEGORY_IDS
from src.logger import get_logger
from src.security import RiskLevel, effective_level

log = get_logger("catalog")

SCHEMA_FILE = "schema.json"
EXCLUDED_FILES = {SCHEMA_FILE, "synonyms.json"}

TYPE_LABELS = {
    "cmd": "CMD",
    "powershell": "PowerShell",
    "gui": "Outil Windows",
    "diskpart": "DISKPART (script)",
}
PRIVILEGE_LABELS = {"user": "Utilisateur standard", "admin": "Administrateur"}


@dataclass(frozen=True)
class Parameter:
    name: str
    description: str


@dataclass
class Command:
    id: str
    name: str
    category: str
    type: str
    command: str
    short_description: str
    description: str
    syntax: str
    parameters: list[Parameter]
    example: str
    expected_result: str
    privilege: str
    windows10: bool
    windows11: bool
    risk: RiskLevel
    risks: str
    also_in: list[str] = field(default_factory=list)
    needs_input: bool = False      # contient des <paramètres> à remplacer avant exécution
    interactive: bool = False      # demande une saisie clavier : à lancer dans une vraie console
    min_build: int | None = None
    compatibility_notes: str = ""
    editions: list[str] = field(default_factory=list)
    optional_feature: str = ""
    environment: str = "windows"
    requires_executables: list[str] = field(default_factory=list)
    requires_ps_modules: list[str] = field(default_factory=list)
    requires_ps_commands: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    source_file: str = ""

    @classmethod
    def from_dict(cls, d: dict[str, Any], source_file: str = "") -> "Command":
        compat = d["compatibility"]
        req = d.get("requires", {})
        return cls(
            id=d["id"],
            name=d["name"],
            category=d["category"],
            type=d["type"],
            command=d["command"],
            short_description=d["short_description"],
            description=d["description"],
            syntax=d["syntax"],
            parameters=[Parameter(p["name"], p["description"]) for p in d["parameters"]],
            example=d["example"],
            expected_result=d["expected_result"],
            privilege=d["privilege"],
            windows10=compat["windows10"],
            windows11=compat["windows11"],
            min_build=compat.get("min_build"),
            compatibility_notes=compat.get("notes", ""),
            risk=RiskLevel.from_name(d["risk"]),
            risks=d["risks"],
            also_in=list(d.get("also_in", [])),
            needs_input=bool(d.get("needs_input", False)),
            interactive=bool(d.get("interactive", False)),
            editions=list(d.get("editions", [])),
            optional_feature=d.get("optional_feature", ""),
            environment=d.get("environment", "windows"),
            requires_executables=list(req.get("executables", [])),
            requires_ps_modules=list(req.get("ps_modules", [])),
            requires_ps_commands=list(req.get("ps_commands", [])),
            aliases=list(d.get("aliases", [])),
            tags=list(d.get("tags", [])),
            source_file=source_file,
        )

    @classmethod
    def from_custom(cls, d: dict[str, Any]) -> "Command":
        """Commande personnelle de l'utilisateur (champs réduits) → Command affichable et exécutable."""
        risk = d.get("risk") or "standard"
        short = d.get("short_description") or "Commande personnelle."
        return cls(
            id=d["id"], name=d["name"], category="favorites", type=d["type"], command=d["command"],
            short_description=short, description=d.get("description") or short,
            syntax=d["command"], parameters=[], example=d["command"],
            expected_result="Le résultat de la commande s'affiche dans le terminal.",
            privilege="user", windows10=True, windows11=True, risk=RiskLevel.from_name(risk),
            risks="Commande créée par l'utilisateur : vérifiez-la avant de l'exécuter.",
            needs_input="<" in d["command"], tags=["personnelle"], source_file="favorites.json",
        )

    @property
    def is_custom(self) -> bool:
        return self.id.startswith("custom.")

    @property
    def categories(self) -> list[str]:
        return [self.category, *[c for c in self.also_in if c != self.category]]

    @property
    def effective_risk(self) -> RiskLevel:
        """Niveau retenu pour la confirmation (déclaré ou détecté, le plus élevé)."""
        return effective_level(self.risk, self.command)

    @property
    def type_label(self) -> str:
        return TYPE_LABELS.get(self.type, self.type)

    @property
    def privilege_label(self) -> str:
        return PRIVILEGE_LABELS.get(self.privilege, self.privilege)

    @property
    def compatibility_label(self) -> str:
        parts = []
        if self.windows10:
            parts.append("Windows 10")
        if self.windows11:
            parts.append("Windows 11")
        text = " / ".join(parts) or "Non compatible"
        if self.min_build:
            text += f" (build {self.min_build} minimum)"
        return text


@dataclass
class CatalogIssue:
    file: str
    location: str
    message: str

    def __str__(self) -> str:
        loc = f" [{self.location}]" if self.location else ""
        return f"{self.file}{loc} : {self.message}"


@dataclass
class Catalog:
    commands: dict[str, Command] = field(default_factory=dict)
    issues: list[CatalogIssue] = field(default_factory=list)
    files: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.issues

    def __len__(self) -> int:
        return len(self.commands)

    def get(self, command_id: str) -> Command | None:
        return self.commands.get(command_id)

    def all(self) -> list[Command]:
        return list(self.commands.values())

    def by_category(self, category_id: str) -> list[Command]:
        return [c for c in self.commands.values() if category_id in c.categories]

    def count_by_category(self) -> dict[str, int]:
        counts = {cid: 0 for cid in COMMAND_CATEGORY_IDS}
        for c in self.commands.values():
            for cid in c.categories:
                counts[cid] = counts.get(cid, 0) + 1
        return counts


def _load_schema(folder: Path) -> dict[str, Any]:
    schema_path = folder / SCHEMA_FILE
    if not schema_path.is_file():
        schema_path = paths.data_dir() / SCHEMA_FILE
    with open(schema_path, encoding="utf-8") as fh:
        return json.load(fh)


def catalog_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.glob("*.json")
                  if p.name not in EXCLUDED_FILES and not p.name.startswith("_"))


def _location(error) -> str:
    parts = [str(p) for p in error.absolute_path]
    return "/".join(parts)


def _extra_checks(cmd: dict[str, Any]) -> Iterable[str]:
    if not cmd.get("compatibility", {}).get("windows10") and not cmd.get("compatibility", {}).get("windows11"):
        yield "compatibilité : ni Windows 10 ni Windows 11"
    names = [p["name"] for p in cmd.get("parameters", [])]
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        yield f"paramètres en double : {', '.join(sorted(dupes))}"
    if cmd.get("type") == "gui" and cmd.get("risk") == "destructive":
        yield "un outil graphique ne peut pas être classé destructif"


def load_catalog(folder: Path | None = None) -> Catalog:
    """Charge et valide tous les fichiers du catalogue. Les commandes invalides sont ignorées
    et signalées dans Catalog.issues ; les commandes valides restent utilisables."""
    folder = Path(folder) if folder else paths.data_dir()
    catalog = Catalog()
    try:
        validator = Draft202012Validator(_load_schema(folder))
    except (OSError, json.JSONDecodeError) as exc:
        catalog.issues.append(CatalogIssue(SCHEMA_FILE, "", f"schéma illisible : {exc}"))
        log.error("Schéma du catalogue illisible : %s", exc)
        return catalog

    for path in catalog_files(folder):
        catalog.files.append(path.name)
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except json.JSONDecodeError as exc:
            catalog.issues.append(CatalogIssue(path.name, f"ligne {exc.lineno}", f"JSON invalide : {exc.msg}"))
            continue
        except OSError as exc:
            catalog.issues.append(CatalogIssue(path.name, "", f"lecture impossible : {exc}"))
            continue

        # Une erreur sur une commande n'écarte que cette commande ;
        # une erreur sur la structure du fichier écarte tout le fichier.
        invalid_indexes: set[int] = set()
        file_broken = False
        for err in validator.iter_errors(doc):
            p = list(err.absolute_path)
            if len(p) >= 2 and p[0] == "commands" and isinstance(p[1], int):
                invalid_indexes.add(p[1])
                item = doc["commands"][p[1]]
                ident = item.get("id", f"#{p[1]}") if isinstance(item, dict) else f"#{p[1]}"
                where = "/".join(map(str, p[2:]))
                catalog.issues.append(CatalogIssue(path.name, f"{ident} {where}".strip(), err.message))
            else:
                catalog.issues.append(CatalogIssue(path.name, _location(err), err.message))
                if not p or p == ["commands"]:
                    file_broken = True
        if file_broken:
            continue

        for index, raw in enumerate(doc.get("commands", [])):
            if index in invalid_indexes:
                continue
            extra = list(_extra_checks(raw))
            if extra:
                for msg in extra:
                    catalog.issues.append(CatalogIssue(path.name, raw["id"], msg))
                continue
            if raw["id"] in catalog.commands:
                other = catalog.commands[raw["id"]].source_file
                catalog.issues.append(CatalogIssue(path.name, raw["id"], f"identifiant déjà utilisé dans {other}"))
                continue
            catalog.commands[raw["id"]] = Command.from_dict(raw, path.name)

    if catalog.issues:
        for issue in catalog.issues:
            log.warning("Catalogue : %s", issue)
    log.info("Catalogue chargé : %d commandes, %d fichiers, %d problème(s)",
             len(catalog.commands), len(catalog.files), len(catalog.issues))
    return catalog


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    folder = Path(argv[0]) if argv else paths.data_dir()
    cat = load_catalog(folder)
    out = sys.stdout
    try:
        out.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass
    print(f"Dossier : {folder}", file=out)
    print(f"Fichiers : {len(cat.files)}  |  Commandes valides : {len(cat)}", file=out)
    for cid, n in cat.count_by_category().items():
        print(f"  {cid:<12} {n}", file=out)
    if cat.issues:
        print(f"\n{len(cat.issues)} problème(s) :", file=out)
        for issue in cat.issues:
            print(f"  - {issue}", file=out)
        return 1
    print("\nCatalogue valide.", file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
