# TODO — Windows Command Center

| Étape | Description | Statut |
|---|---|---|
| 0 | Environnement, venv, arborescence, dépôt GitHub privé + sauvegarde auto | ✅ Terminé (venv Python 3.12 + PySide6, arborescence, dépôt privé stefankgeek/windows-command-center, sauvegarde auto vérifiée) |
| 1 | Moteur (catalogue, détection, exécuteur QProcess, sécurité, logs) | ✅ Terminé (56 tests OK) |
| 2 | Catalogue JSON (400+ commandes) | ✅ Terminé (638 commandes, 21 fichiers, 95 tests OK) |
| 3 | Interface PySide6 complète | ✅ Terminé (main.py, ui/, 123 tests OK, lancement réel vérifié) |
| 4 | Tests (catalogue, UI, commandes réelles en lecture seule) | ✅ Terminé (131 tests, couverture 81 %) — reste : `tests\run_admin_checks.bat` à lancer par l'utilisateur |
| 5 | Build EXE, icône, README, scripts | ✅ Terminé (dist\Windows Command Center.exe 1.0.0, 47,6 Mo, autotest OK) |

## Restant / idées
- [ ] Lancer `tests\run_admin_checks.bat` (en administrateur) et corriger le catalogue si besoin.
- [ ] Publier l'EXE en Release GitHub v1.0.0 (après accord).
- [ ] Compiler l'installateur `installer\WindowsCommandCenter.iss` avec Inno Setup 6 (optionnel).

## Notes pour l'étape 3 (interface)
- `needs_input` : la commande contient des `<paramètres>` → l'envoyer dans le terminal pour édition, jamais l'exécuter telle quelle.
- `interactive` : la commande attend une saisie clavier → proposer « Ouvrir dans une console » (fenêtre cmd/PowerShell externe).
- Recherche : utiliser `data/synonyms.json` (clés sans accents, en minuscules).
- Commandes Wi-Fi : sur un PC sans Wi-Fi, netsh renvoie « wlansvc n'est pas en cours d'exécution » (message affiché tel quel).
