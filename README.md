# Windows Command Center

Centre de commandes et d'administration pour **Windows 10 et Windows 11** : plus de 600 commandes natives
(CMD, PowerShell, DISKPART, NETSH, outils graphiques) organisées en 21 catégories, avec une fiche détaillée
pour chacune, un terminal intégré, une recherche intelligente et des favoris. Fonctionne entièrement hors ligne.

## Démarrage rapide

- **Utilisateur** : lancez `Windows Command Center.exe` (aucune installation requise).
- **Commandes administrateur** : bouton « Relancer en administrateur » en haut à droite, ou clic droit sur
  l'EXE > « Exécuter en tant qu'administrateur ».

## Fonctionnalités

| Zone | Ce qu'elle fait |
|---|---|
| Barre latérale | 24 entrées : tableau de bord, 21 catégories de commandes, paramètres, favoris |
| Cartes | Info-bulle, type, niveau de risque, badge Admin / Console ; clic droit : exécuter, copier, favori, terminal |
| Fiche détaillée | Nom, descriptions, syntaxe, paramètres, exemple, résultat attendu, privilège, compatibilité Windows 10/11, risques, catégorie, type ; boutons Exécuter / Copier / Favori |
| Terminal intégré | CMD, PowerShell ou script DISKPART ; sortie en temps réel, erreurs en rouge, historique (↑/↓), copier, effacer, arrêter, export TXT, ouverture dans une console séparée |
| Recherche (Ctrl+F) | Nom, alias, descriptions, paramètres, exemples, catégories + synonymes (« réparer Windows » → sfc, DISM, chkdsk) ; filtres CMD, PowerShell, Administration, Diagnostic, Réparation, Réseau, Sécurité |
| Tableau de bord | Nom du PC, Windows, architecture, processeur, RAM, carte graphique, disques, IP, utilisateur, pare-feu, Defender, temps de fonctionnement + 9 accès rapides |
| Favoris | Catégories personnelles, commandes personnelles, descriptions modifiables, dernières commandes, import/export JSON |
| Paramètres | Interpréteur par défaut, tailles de texte, commandes indisponibles, délai maximal, dossiers, validation du catalogue |

Au démarrage, le programme détecte la version, le build, l'édition, l'architecture, les droits, les exécutables et
les modules PowerShell : les commandes indisponibles sur le PC sont **grisées avec une explication**
(édition, fonctionnalité facultative, Windows 11 uniquement, environnement WinRE...).

## Sécurité

Chaque commande est classée :

| Niveau | Signification | Avant exécution |
|---|---|---|
| Information | Lecture seule | Aucune question |
| Standard | Modification non destructive | Aucune question |
| Sensible | Peut modifier le fonctionnement du système | Confirmation Oui / Non |
| Destructif | Peut supprimer des données | Saisie obligatoire du nom de la commande |

- Le niveau retenu est le plus élevé entre celui du catalogue et celui détecté dans le texte : les commandes tapées
  à la main dans le terminal sont aussi protégées.
- Aucune commande destructive n'est jamais exécutée automatiquement ; l'exécuteur refuse toute commande sensible non confirmée.
- Les commandes contenant des paramètres `<...>` sont placées dans le terminal pour être complétées, jamais lancées telles quelles.
- Les commandes qui demandent une saisie (mot de passe, O/N) s'ouvrent dans une console Windows séparée.
- Le programme ne stocke aucun mot de passe et ne demande jamais de désactiver Defender ou le pare-feu.

## Emplacement des données

| Données | Emplacement |
|---|---|
| Paramètres, favoris, historique | `%APPDATA%\WindowsCommandCenter\` |
| Journal des erreurs | `logs\wcc.log` à côté du programme (ou `%LOCALAPPDATA%\WindowsCommandCenter\logs`) |
| Exports (TXT, JSON) | `exports\` à côté du programme (ou `%LOCALAPPDATA%\WindowsCommandCenter\exports`) |
| Catalogue | intégré à l'EXE ; un dossier `data\` placé à côté de l'EXE est prioritaire |

## Enrichir le catalogue

Les commandes sont décrites dans `data\*.json` (format défini par `data\schema.json`). Pour ajouter des commandes
sans recompiler : copiez le dossier `data\` à côté de l'EXE, modifiez ou ajoutez un fichier JSON, puis
« Paramètres > Recharger le catalogue ». Vérification : « Paramètres > Valider le catalogue JSON » ou
`python -m src.catalog`. Une commande invalide est ignorée et signalée, les autres restent utilisables.

Champs principaux d'une commande : `id`, `name`, `category`, `type` (cmd, powershell, gui, diskpart), `command`,
`short_description`, `description`, `syntax`, `parameters`, `example`, `expected_result`, `privilege`,
`compatibility`, `risk`, `risks` ; facultatifs : `also_in`, `aliases`, `tags`, `editions`, `optional_feature`,
`environment` (winre), `requires` (executables, ps_modules, ps_commands), `needs_input`, `interactive`.
Les synonymes de recherche sont dans `data\synonyms.json`.

## Développement

Prérequis : Windows 10/11 x64, Python 3.12.

```bat
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
run_dev.bat                      :: lance l'application
.venv\Scripts\python -m pytest   :: lance les tests (~4 min)
```

Arborescence : `src\` (moteur : catalogue, sécurité, exécuteur QProcess, détection système, recherche, données
utilisateur, journal), `ui\` (interface PySide6), `data\` (catalogue JSON), `tests\`, `tools\` (icône, version),
`installer\` (Inno Setup).

Contrôle des commandes administrateur en lecture seule (à lancer en administrateur) :
`tests\run_admin_checks.bat` (rapide) ou `tests\run_admin_checks.bat --complet` (inclut sfc et DISM, ~30 min).

## Compilation

```bat
build.bat              :: tests + validation du catalogue + icône + version + PyInstaller + autotest
build.bat --notests    :: sans les tests
```

Résultat : `dist\Windows Command Center.exe` (fichier unique, sans console). L'autotest
(`"Windows Command Center.exe" --self-test`) vérifie le catalogue, la détection système et l'exécution
CMD / PowerShell ; le résultat est écrit dans `logs\selftest.txt`.

Version : `src\version.py` (source unique, reportée dans les propriétés de l'EXE).
Installateur : ouvrir `installer\WindowsCommandCenter.iss` dans Inno Setup 6 après `build.bat`.
