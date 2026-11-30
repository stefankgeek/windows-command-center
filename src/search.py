"""Recherche dans le catalogue : nom, alias, descriptions, paramètres, exemples, catégories,
avec synonymes (data/synonyms.json) et filtres."""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from src import paths
from src.categories import label as category_label
from src.logger import get_logger

log = get_logger("search")

FILTERS: dict[str, str] = {
    "all": "Toutes les commandes",
    "cmd": "CMD",
    "powershell": "PowerShell",
    "admin": "Administration",
    "diagnostic": "Diagnostic",
    "repair": "Réparation",
    "network": "Réseau",
    "security": "Sécurité",
}

# Poids des champs : un mot trouvé dans le nom compte plus que dans la description.
_WEIGHTS = (("name", 10), ("aliases", 8), ("command", 7), ("short", 5), ("tags", 4),
            ("categories", 4), ("params", 2), ("description", 2), ("example", 2), ("syntax", 1))
_WORD = re.compile(r"[\w/\-.%:$]+", re.UNICODE)


def normalize(text: str) -> str:
    """Minuscules sans accents, apostrophes typographiques uniformisées."""
    text = unicodedata.normalize("NFKD", text or "").replace("’", "'")
    return "".join(ch for ch in text if not unicodedata.combining(ch)).lower()


def load_synonyms(path: Path | None = None) -> dict[str, list[str]]:
    path = path or (paths.data_dir() / "synonyms.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return {normalize(k): [normalize(v) for v in vals] for k, vals in data.get("synonyms", {}).items()}
    except (OSError, ValueError) as exc:
        log.warning("Synonymes indisponibles : %s", exc)
        return {}


def matches_filter(cmd, filter_id: str) -> bool:
    cats = set(cmd.categories)
    tags = {normalize(t) for t in cmd.tags}
    if filter_id in ("", "all"):
        return True
    if filter_id == "cmd":
        return cmd.type in ("cmd", "diskpart")
    if filter_id == "powershell":
        return cmd.type == "powershell"
    if filter_id == "admin":
        return cmd.privilege == "admin"
    if filter_id == "diagnostic":
        return "diagnostics" in cats or "diagnostic" in tags
    if filter_id == "repair":
        return "repair" in cats or "reparation" in tags
    if filter_id == "network":
        return bool(cats & {"network", "netsh", "firewall"}) or "reseau" in tags
    if filter_id == "security":
        return bool(cats & {"security", "firewall"}) or "securite" in tags
    return True


@dataclass
class SearchResult:
    command: object
    score: float


class SearchIndex:
    def __init__(self, commands: Iterable, synonyms: dict[str, list[str]] | None = None) -> None:
        self.synonyms = synonyms if synonyms is not None else load_synonyms()
        self._entries = []
        for cmd in commands:
            fields = {
                "name": normalize(cmd.name),
                "aliases": normalize(" | ".join(cmd.aliases)),
                "command": normalize(cmd.command),
                "short": normalize(cmd.short_description),
                "tags": normalize(" | ".join(cmd.tags)),
                "categories": normalize(" | ".join(category_label(c) for c in cmd.categories) + " | " + " ".join(cmd.categories)),
                "params": normalize(" | ".join(f"{p.name} {p.description}" for p in cmd.parameters)),
                "description": normalize(cmd.description),
                "example": normalize(cmd.example),
                "syntax": normalize(cmd.syntax),
            }
            self._entries.append((cmd, fields))

    def _expand(self, query: str) -> list[str]:
        """Termes de synonymes déclenchés par la requête (expression contenue dans la requête)."""
        terms: list[str] = []
        padded = f" {query} "
        for key, values in self.synonyms.items():
            if f" {key} " in padded:
                terms.extend(values)
        return list(dict.fromkeys(terms))

    def filter_only(self, filter_id: str) -> list:
        """Toutes les commandes d'un filtre (sans texte de recherche), triées par nom."""
        cmds = [cmd for cmd, _f in self._entries if matches_filter(cmd, filter_id)]
        return sorted(cmds, key=lambda c: c.name.lower())

    def search(self, query: str, filter_id: str = "all", limit: int = 200) -> list[SearchResult]:
        q = normalize(query).strip()
        if not q:
            return []
        tokens = [t for t in _WORD.findall(q) if len(t) > 1 or t.isdigit()] or [q]
        extra = self._expand(q)
        results = []
        for cmd, fields in self._entries:
            if not matches_filter(cmd, filter_id):
                continue
            base = 0.0
            all_found = True
            for tok in tokens:
                best = max((w for f, w in _WEIGHTS if tok in fields[f]), default=0)
                if not best:
                    all_found = False
                    break
                base += best
                if fields["name"].startswith(tok):
                    base += 4
            if not all_found:
                base = 0.0
            elif fields["name"] == q or fields["command"] == q:
                base += 40  # la requête entière correspond exactement à la commande
            elif q in fields["name"]:
                base += 10
            syn = 0.0
            for term in extra:
                if term in fields["name"] or term in fields["aliases"]:
                    syn += 9
                elif term in fields["command"]:
                    syn += 6
                elif term in fields["tags"] or term in fields["short"]:
                    syn += 2
            score = base + syn
            if score > 0:
                results.append(SearchResult(cmd, score))
        results.sort(key=lambda r: (-r.score, r.command.name.lower()))
        return results[:limit]
