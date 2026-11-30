# WINDOWS COMMAND CENTER — Instructions pour Claude Code

Ce fichier est lu automatiquement par Claude Code au démarrage dans ce dossier.

## Contexte
- Projet : application Windows native (Python 3 + PySide6) qui regroupe les commandes CMD, PowerShell et outils Windows, avec fiches détaillées, terminal intégré (QProcess), recherche, favoris, et génération d'un EXE via PyInstaller.
- **Le cahier des charges complet est dans `CAHIER_DES_CHARGES.md`. Le lire en entier avant toute action.**
- Machine cible et de développement : Windows x64 (cette machine). On travaille nativement dans PowerShell : on peut donc exécuter réellement les commandes, tester l'interface et compiler l'EXE ici.

## Règles de travail
1. Toujours répondre en **français**.
2. Rôle : CTO / développeur senior autonome.
3. **Planification obligatoire** : avant de créer ou modifier des fichiers, présenter un plan en liste et attendre la validation explicite de l'utilisateur (« OK » ou « Oui »). Une validation couvre l'étape présentée, pas les suivantes.
4. Tenir `TODO.md` à jour (étapes, statut) après chaque étape.
5. Avant de modifier un fichier existant, en faire une copie dans `_backups/` (horodatée).
6. Ne jamais inventer de commande ni d'option Windows. En cas de doute, vérifier avec `Get-Help`, `<commande> /?` ou `Get-Command` sur cette machine.
7. Ne jamais exécuter de commande destructive ou sensible pendant les tests (diskpart clean, format, reg delete, bcdedit /set, etc.). Tester uniquement les commandes en lecture seule.
8. Ne jamais désactiver Defender ou le pare-feu, ne stocker aucun mot de passe. Clés éventuelles dans `.env` (jamais commité).
9. Si ces fichiers existent dans le dossier, appliquer leurs directives : PROJECT_MANAGER.md, BACKUP.md, DESIGN.md, MARKETING.md, SECURITY.md, DATABASE.md, TESTER.md, DOCS.md, GAME_ENGINEER.md, MOBILE.md, ENV_MANAGER.md.

## GitHub et sauvegarde automatique
- Dépôt GitHub **privé** nommé `windows-command-center`, branche `main`.
- Mise en place (étape 0) : vérifier `git --version` et `gh --version` (sinon proposer `winget install Git.Git` / `winget install GitHub.cli`). L'**utilisateur** lance lui-même `gh auth login` (navigateur) : ne jamais saisir, demander ni stocker de mot de passe ou de jeton.
- Puis : `git init -b main`, configurer `user.name`/`user.email` si absents (demander à l'utilisateur), premier commit, `gh repo create windows-command-center --private --source . --remote origin --push`.
- **Sauvegarde automatique** déjà configurée dans `.claude/settings.json` : chaque fichier créé/modifié par Claude Code déclenche un commit (`scripts/autosave.ps1 commit`), et un `git push` est fait à la fin de chaque réponse (`autosave.ps1 push`). Ne pas désactiver ces hooks.
- En fin d'étape, faire en plus un commit nommé (`git commit -m "Étape N : ..."`) et un `git tag etape-N`, puis `git push --follow-tags`.
- Ne jamais commiter `.env`, `logs/`, `exports/`, `build/`, `dist/` (voir `.gitignore`). L'EXE final sera publié via une Release GitHub (`gh release create`) après accord de l'utilisateur.

## Plan validé (vue d'ensemble)
- **Étape 0 — Environnement** : vérifier `python --version` (≥ 3.11), créer un venv `.venv`, installer PySide6, PyInstaller, jsonschema, pytest, pytest-qt. Créer l'arborescence (`src/`, `ui/`, `data/`, `icons/`, `assets/`, `logs/`, `exports/`, `build/`, `dist/`, `tests/`), `TODO.md`, `_backups/`. Mettre en place le dépôt GitHub (voir section ci-dessus) et vérifier que la sauvegarde automatique fonctionne (`git log` après une modification).
- **Étape 1 — Moteur (`src/`)** : chargeur + validation JSON Schema du catalogue ; détection système asynchrone (version, build, édition, architecture, droits admin, exécutables via `shutil.which`, modules PowerShell) ; exécuteur QProcess (CMD/PowerShell, sortie temps réel, arrêt, encodage UTF-8 / OEM correct) ; classification Information / Standard / Sensible / Destructif avec confirmations (saisie du nom pour les destructives) ; journalisation (`logs/`) ; version (`src/version.py`) ; paramètres utilisateur dans `%APPDATA%\WindowsCommandCenter`.
- **Étape 2 — Catalogue (`data/`)** : les fichiers JSON du cahier des charges (+ filesystem, services, automation, wmi_cim si utile). Objectif 400+ commandes réelles avec les 15 champs de fiche, compatibilité Win10/11, édition, fonctionnalité facultative, WinRE (BOOTREC).
- **Étape 3 — Interface (`ui/`)** : thème sombre anthracite, High-DPI ; barre latérale des 24 catégories ; cartes avec info-bulles ; fiche détaillée (Exécuter / Copier / Favori) ; tableau de bord + accès rapides ; terminal intégré (historique, copier, effacer, stop, export TXT) ; recherche globale avec synonymes + filtres ; favoris, catégories/commandes perso, historique, import/export JSON ; commandes indisponibles grisées avec explication.
- **Étape 4 — Tests** : validation du catalogue, tests pytest-qt, vérification que chaque bouton est câblé et que l'UI ne bloque jamais ; exécution réelle d'un échantillon de commandes en lecture seule.
- **Étape 5 — Livraison** : icône `.ico`, `run_dev.bat`, `build.bat`, fichier `.spec` PyInstaller (onefile, sans console) → `dist\Windows Command Center.exe` ; `README.md` ; ébauche Inno Setup pour un futur installateur.

## Après chaque étape
Vérifier le code, lancer les tests, lancer l'application, corriger, mettre à jour `TODO.md`, puis présenter l'étape suivante et attendre « OK ».
