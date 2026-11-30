"""Classification des commandes et règles de confirmation.

Niveaux : Information (lecture seule) < Standard (modification non destructive)
< Sensible (confirmation) < Destructif (confirmation renforcée : saisie du nom).

Le niveau effectif d'une commande est le plus élevé entre le niveau déclaré
dans le catalogue et celui détecté par analyse du texte : une commande saisie
librement dans le terminal est donc aussi protégée.
"""
from __future__ import annotations

import re
from enum import Enum, IntEnum


class RiskLevel(IntEnum):
    INFORMATION = 0
    STANDARD = 1
    SENSITIVE = 2
    DESTRUCTIVE = 3

    @classmethod
    def from_name(cls, name: str) -> "RiskLevel":
        return {
            "information": cls.INFORMATION,
            "standard": cls.STANDARD,
            "sensitive": cls.SENSITIVE,
            "destructive": cls.DESTRUCTIVE,
        }[name]

    @property
    def key(self) -> str:
        return self.name.lower()

    @property
    def label(self) -> str:
        return {
            RiskLevel.INFORMATION: "Information",
            RiskLevel.STANDARD: "Standard",
            RiskLevel.SENSITIVE: "Sensible",
            RiskLevel.DESTRUCTIVE: "Destructif",
        }[self]

    @property
    def explanation(self) -> str:
        return {
            RiskLevel.INFORMATION: "Lecture seule : n'apporte aucune modification au système.",
            RiskLevel.STANDARD: "Modification non destructive du système.",
            RiskLevel.SENSITIVE: "Peut modifier le fonctionnement du système : confirmation requise.",
            RiskLevel.DESTRUCTIVE: "Peut supprimer des données ou rendre le système inutilisable : "
                                   "confirmation renforcée requise.",
        }[self]


class Confirmation(Enum):
    NONE = "none"          # exécution directe
    CONFIRM = "confirm"    # boîte Oui / Non
    TYPE_NAME = "type"     # saisie du nom de la commande


def confirmation_for(level: RiskLevel) -> Confirmation:
    if level >= RiskLevel.DESTRUCTIVE:
        return Confirmation.TYPE_NAME
    if level >= RiskLevel.SENSITIVE:
        return Confirmation.CONFIRM
    return Confirmation.NONE


# --- Analyse du texte --------------------------------------------------------
# Les motifs sont appliqués sur le texte en minuscules. Le niveau retenu est le
# plus élevé trouvé. Volontairement prudents : mieux vaut une confirmation de trop.

_D = RiskLevel.DESTRUCTIVE
_S = RiskLevel.SENSITIVE
_ST = RiskLevel.STANDARD

_PATTERNS: list[tuple[RiskLevel, str]] = [
    # --- Destructif ---
    (_D, r"\bformat(\.com)?\s+[a-z]:"),
    (_D, r"\bformat-volume\b"),
    (_D, r"\bclear-disk\b"),
    (_D, r"\binitialize-disk\b"),
    (_D, r"\bremove-partition\b"),
    (_D, r"\bresize-partition\b"),
    (_D, r"\bdiskpart\b"),                      # tout script diskpart
    (_D, r"(^|[\s&|;])clean(\s+all)?\s*($|[\r\n&|;])"),  # contenu de script diskpart
    (_D, r"\bdelete\s+(partition|volume|disk)\b"),
    (_D, r"\breg(\.exe)?\s+delete\b"),
    (_D, r"\breg(\.exe)?\s+(restore|import|unload)\b"),
    (_D, r"\bremove-item(property)?\b"),
    (_D, r"\bremove-[a-z]+"),
    (_D, r"(^|[\s&|;(])(del|erase)\s"),
    (_D, r"(^|[\s&|;(])(rd|rmdir)\s"),
    (_D, r"\bcipher(\.exe)?\b.*\s/w"),
    (_D, r"\bbcdedit(\.exe)?\b.*\s/(delete|deletevalue|set|import|createstore|default|bootsequence)\b"),
    (_D, r"\bbcdboot\b"),
    (_D, r"\bbootrec(\.exe)?\b.*/(fixmbr|fixboot|rebuildbcd)\b"),
    (_D, r"\bbootsect\b"),
    (_D, r"\bvssadmin\b.*\b(delete|resize)\b"),
    (_D, r"\bwmic\b.*\bshadowcopy\b.*\bdelete\b"),
    (_D, r"\bwbadmin\b.*\b(delete|start\s+recovery|start\s+sysrecovery)\b"),
    (_S, r"\bsystemreset\b"),                   # ouvre l'assistant de réinitialisation
    (_D, r"\bdism(\.exe)?\b.*/(remove-package|remove-driver|resetbase|revert-pendingactions|apply-image)"),
    (_D, r"\bnet(\.exe)?\s+user\b.*\s/del(ete)?\b"),
    (_D, r"\bnet(\.exe)?\s+localgroup\b.*\s/del(ete)?\b"),
    (_D, r"\bpnputil(\.exe)?\b.*(/delete-driver|\s-d\s)"),
    (_D, r"\bmanage-bde\b.*\s-(off|forcerecovery)\b"),
    (_D, r"\bschtasks(\.exe)?\b.*\s/delete\b"),
    (_D, r"\bsc(\.exe)?\s+(\\\\\S+\s+)?delete\b"),
    (_D, r"\bwevtutil(\.exe)?\s+(cl|clear-log)\b"),
    (_D, r"\bclear-eventlog\b"),
    (_D, r"\brobocopy\b.*\s/(mir|purge)\b"),
    (_D, r"\breset-computermachinepassword\b"),
    (_D, r"\bnetsh\b.*\bdelete\b"),
    (_D, r"\bsetx\b.*\s/m\b"),
    # --- Sensible ---
    (_S, r"\bshutdown(\.exe)?\b"),
    (_S, r"\b(restart|stop)-computer\b"),
    (_S, r"\blogoff\b"),
    (_S, r"\bsc(\.exe)?\s+(\\\\\S+\s+)?(stop|start|pause|continue|config|failure|create|sdset|privs)\b"),
    (_S, r"\bnet(\.exe)?\s+(stop|start|pause|continue)\s+\S"),  # « net start » seul = liste
    (_S, r"\bnet(\.exe)?\s+(user|localgroup|accounts|share)\b.*(\s/(add|active|expires|passwordreq|maxpwage|minpwlen)|=)"),
    (_S, r"\b(stop|restart|suspend|set)-service\b"),
    (_S, r"\b(stop-process|taskkill)\b"),
    (_S, r"\btskill\b"),
    (_S, r"\breg(\.exe)?\s+(add|load|copy|save|export)\b"),
    (_S, r"\b(set|clear)-item(property)?\b"),
    (_S, r"\bnew-itemproperty\b"),
    (_S, r"\bicacls\b.*\s/(grant|deny|remove|reset|setowner|setintegritylevel|restore|inheritance)"),
    (_S, r"\btakeown\b"),
    (_S, r"\bcacls\b"),
    (_S, r"\bschtasks(\.exe)?\b.*\s/(create|change|run|end)\b"),
    (_S, r"\bpowercfg(\.exe)?\b.*\s[-/](change|setactive|s|h|hibernate|delete|d|import|setacvalueindex|setdcvalueindex|x|duplicatescheme|changename|restoredefaultschemes)\b"),
    (_S, r"\bnetsh\b.*\b(set|add|reset|import|install|uninstall|start|stop)\b"),
    (_S, r"\bipconfig\b.*\s/(release|release6|renew|renew6|setclassid)\b"),
    (_S, r"\broute(\.exe)?\s+(-f\s+)?(add|delete|change|-f)\b"),
    (_S, r"\barp(\.exe)?\s+-(d|s)\b"),
    (_S, r"\bset-executionpolicy\b"),
    (_S, r"\b(set|add)-mppreference\b"),
    (_S, r"\b(disable|enable|uninstall|unregister|reset|clear|install|register|restore|restart|stop|suspend)-[a-z]+"),
    (_S, r"\bdism(\.exe)?\b.*/(restorehealth|enable-feature|disable-feature|add-package|add-capability|remove-capability|add-driver|startcomponentcleanup|set-edition)"),
    (_S, r"\bchkdsk(\.exe)?\b.*\s/(f|r|x|b|spotfix|offlinescanandfix)\b"),
    (_S, r"\bchkntfs\b.*\s/(x|c|d|t)\b"),
    (_S, r"\bfsutil\b.*\b(set|setzerodata|createnew|deletejournal|repair|resource)\b"),
    (_S, r"\bbcdedit(\.exe)?\b.*\s/(create|copy|displayorder|timeout|toolsdisplayorder|bootems|ems|debug|hypervisorsettings)\b"),
    (_S, r"\bmanage-bde\b.*\s-(on|lock|unlock|pause|resume)\b"),
    (_S, r"\bmanage-bde\b.*\s-protectors\s+-(add|delete|disable|enable|adbackup|aadbackup)\b"),
    # Affichage de secrets (clé de récupération, mot de passe Wi-Fi) : confirmation demandée.
    (_S, r"\bmanage-bde\b.*\s-protectors\s+-get\b"),
    (_S, r"\bkey\s*=\s*clear\b"),
    (_S, r"\bpnputil(\.exe)?\b.*(/add-driver|/disable-device|/remove-device|/restart-device|-a\s|-i\s)"),
    (_S, r"\bw32tm\b.*\s/(config|resync|register|unregister)\b"),
    (_S, r"\bwinrm\b.*\b(quickconfig|set|delete|create)\b"),
    (_S, r"\bwsreset\b"),
    (_S, r"\bgpupdate\b.*\s/(force|boot|logoff)\b"),
    (_S, r"\bmountvol\b.*\s/(d|p|r|n|e)\b"),
    (_S, r"\b(move|ren|rename)\s"),
    (_S, r"\b(move|rename)-item\b"),
    (_S, r"\b(lodctr|unlodctr)\b"),
    (_S, r"\bvssadmin\b.*\b(add|create)\b"),
    (_S, r"\bsfc(\.exe)?\b.*\s/(scannow|scanfile|offbootdir)"),
    (_S, r"\bcompact(\.exe)?\b.*\s/(c|u)\b"),
    (_S, r"\bcompact(\.exe)?\b.*\s/compactos:(always|never)\b"),
    (_S, r"\bdefrag(\.exe)?\b"),
    (_S, r"\boptimize-volume\b"),
    (_S, r"\bcleanmgr\b"),
    # --- Standard ---
    (_ST, r"\bipconfig\b.*\s/(flushdns|registerdns)\b"),
    (_ST, r"\b(copy|xcopy|robocopy|mkdir|md|attrib|setx|start-process)\b"),
    (_ST, r"(?<!\bnet )(?<!\bnet\.exe )\bstart\b(?!-)"),   # commande cmd « start », pas Start-Xxx
    (_ST, r"\b(new|add|set|start|copy|enable|install|update)-(?!sleep\b)[a-z]+"),
]
# Redirection vers un fichier (« > fichier ») : recherchée hors texte entre guillemets,
# pour ne pas confondre avec une comparaison dans une requête (« WHERE x > 5 »).
_REDIRECT = re.compile(r"(^|[^>-])>{1,2}\s*[^&\s]")
_QUOTED = re.compile(r"\"[^\"]*\"|'[^']*'")

_COMPILED = [(lvl, re.compile(rx, re.IGNORECASE | re.MULTILINE)) for lvl, rx in _PATTERNS]
_NUL_REDIRECT = re.compile(r"\d?>{1,2}\s*nul\b|\d>&\d", re.IGNORECASE)
# Paramètre à remplacer dans le catalogue, ex. <NomService> ou <programme ou fichier>.
# Une vraie redirection (« sort < a.txt > b.txt ») a un espace après < ou avant > : non concernée.
_PLACEHOLDER = re.compile(r"<[^\s<>](?:[^<>\r\n]{0,60}[^\s<>])?>")


def classify_text(text: str) -> RiskLevel:
    """Niveau de risque détecté dans le texte d'une commande (ou d'un script)."""
    cleaned = _PLACEHOLDER.sub("X", text or "")
    cleaned = _NUL_REDIRECT.sub(" ", cleaned)
    level = RiskLevel.INFORMATION
    if _REDIRECT.search(_QUOTED.sub("Q", cleaned)):
        level = RiskLevel.STANDARD
    for lvl, rx in _COMPILED:
        if lvl > level and rx.search(cleaned):
            level = lvl
            if level == RiskLevel.DESTRUCTIVE:
                break
    return level


def effective_level(declared: RiskLevel | str, text: str) -> RiskLevel:
    if isinstance(declared, str):
        declared = RiskLevel.from_name(declared)
    return max(declared, classify_text(text))


def confirmation_word(command_text: str) -> str:
    """Mot à saisir pour confirmer une commande destructive (premier mot, sans extension)."""
    first = (command_text or "").strip().split()
    word = first[0] if first else "CONFIRMER"
    word = word.strip("\"'")
    if word.lower().endswith(".exe"):
        word = word[:-4]
    return word.upper()
