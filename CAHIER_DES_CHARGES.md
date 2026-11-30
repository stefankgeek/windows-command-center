# PROJET : WINDOWS COMMAND CENTER
## Développement d'une application Windows native de gestion, diagnostic et administration système

Tu es un développeur senior spécialisé dans les applications Windows, l'administration système, PowerShell, CMD, les interfaces graphiques modernes et la création de logiciels exécutables Windows.

Je veux que tu développes un véritable logiciel Windows installable et utilisable quotidiennement.

Le logiciel doit s'appeler :

**WINDOWS COMMAND CENTER**

Son objectif est de réunir dans une seule interface graphique un maximum de commandes natives Windows 10 et Windows 11, organisées par catégories, avec des explications, des paramètres, des exemples et la possibilité d'exécuter directement les commandes.

Ne crée pas une simple interface décorative. Toutes les fonctionnalités doivent réellement fonctionner.

# 1. TECHNOLOGIE

Choisis une architecture fiable et adaptée à la création d'un logiciel Windows.

Technologies privilégiées :
- Python 3
- PySide6 pour l'interface graphique
- QProcess pour l'exécution des commandes
- PowerShell et CMD intégrés à Windows
- JSON pour stocker le catalogue de commandes
- PyInstaller pour générer le fichier EXE

Le logiciel doit fonctionner sans connexion Internet.

Toutes les dépendances nécessaires doivent être intégrées ou documentées.

Génère un EXE Windows autonome.

# 2. DESIGN DE L'INTERFACE

Créer une interface moderne, professionnelle et ergonomique.

Style graphique :
- Thème sombre gris anthracite.
- Couleurs discrètes et professionnelles.
- Boutons modernes avec coins légèrement arrondis.
- Interface sans surcharge visuelle.
- Police moderne et lisible.
- Icônes cohérentes.
- Animations discrètes.
- Fenêtre redimensionnable.
- Compatible avec les écrans Full HD et 4K.

Structure générale :

BARRE LATÉRALE :
- Tableau de bord
- CMD
- PowerShell
- Système
- Matériel
- Réseau
- Disques et partitions
- Fichiers et dossiers
- Processus
- Services Windows
- Utilisateurs et permissions
- Registre Windows
- Sécurité
- Pare-feu
- Réparation Windows
- Diagnostic
- Gestion des pilotes
- Automatisation
- Outils graphiques
- DISKPART
- NETSH
- WMI / CIM
- Paramètres
- Favoris

Chaque catégorie doit être accessible par un bouton dans la barre latérale.

# 3. ORGANISATION DES COMMANDES

Dans chaque catégorie, afficher les commandes sous forme de boutons ou de cartes organisées proprement.

Exemple pour la catégorie RÉSEAU :

- ipconfig
- ipconfig /all
- ipconfig /flushdns
- ipconfig /release
- ipconfig /renew
- ping
- tracert
- pathping
- nslookup
- netstat
- arp
- route
- getmac
- netsh
- curl
- ssh

Chaque bouton doit disposer d'une INFO-BULLE personnalisée.

Exemple :

Bouton : IPConfig /all

Info-bulle au survol :
« Affiche toutes les informations détaillées des interfaces réseau : adresse IP, passerelle, DNS, DHCP, adresse MAC et configuration réseau. »

Au clic :
- Afficher la description complète.
- Afficher la syntaxe.
- Afficher les paramètres disponibles.
- Afficher un exemple d'utilisation.
- Afficher les précautions éventuelles.
- Proposer un bouton EXÉCUTER.
- Proposer un bouton COPIER.
- Proposer un bouton AJOUTER AUX FAVORIS.

# 4. FICHE DÉTAILLÉE DE CHAQUE COMMANDE

Chaque commande doit posséder une fiche comprenant :

1. Nom de la commande.
2. Description courte.
3. Description technique complète.
4. Syntaxe exacte.
5. Paramètres disponibles.
6. Description de chaque paramètre.
7. Exemple d'utilisation.
8. Résultat attendu.
9. Niveau de privilège requis.
10. Compatibilité Windows 10 / Windows 11.
11. Risques éventuels.
12. Catégorie.
13. Type : CMD, PowerShell ou outil Windows.
14. Bouton Copier.
15. Bouton Exécuter.

# 5. TERMINAL INTÉGRÉ

Créer une zone d'exécution intégrée au logiciel.

Elle doit permettre :
- D'exécuter une commande CMD.
- D'exécuter une commande PowerShell.
- D'afficher les résultats en temps réel.
- D'afficher les erreurs.
- De conserver l'historique des commandes.
- De copier les résultats.
- D'effacer la console.
- D'interrompre une commande en cours.
- D'exporter les résultats dans un fichier TXT.

Utiliser QProcess pour éviter de bloquer l'interface.

Ne jamais exécuter une commande sans confirmation lorsqu'elle est identifiée comme destructive ou sensible.

# 6. RECHERCHE INTELLIGENTE

Ajouter une barre de recherche globale.

Elle doit rechercher :
- Le nom de la commande.
- Les alias.
- Les descriptions.
- Les paramètres.
- Les exemples.
- Les catégories.

Exemple :

Si l'utilisateur recherche « réparer Windows », proposer :
- sfc /scannow
- DISM /Online /Cleanup-Image /RestoreHealth
- chkdsk
- DISM /Online /Cleanup-Image /ScanHealth

Ajouter des filtres :
- Toutes les commandes.
- CMD.
- PowerShell.
- Administration.
- Diagnostic.
- Réparation.
- Réseau.
- Sécurité.

# 7. TABLEAU DE BORD

Créer un tableau de bord présentant :

- Nom du PC.
- Version Windows.
- Architecture 32 ou 64 bits.
- Processeur.
- Mémoire RAM.
- Carte graphique.
- Disques installés.
- Adresse IP.
- Nom de l'utilisateur.
- État du pare-feu.
- État de Windows Defender lorsque disponible.
- Temps de fonctionnement du système.

Ajouter des boutons d'accès rapide :
- Informations système.
- Gestionnaire de périphériques.
- Gestion des disques.
- Gestionnaire des tâches.
- Observateur d'événements.
- Services Windows.
- Gestion du réseau.
- PowerShell.
- CMD.

# 8. CATALOGUE DES COMMANDES

Je veux un catalogue très complet, pas seulement les quelques commandes classiques.

Inclure notamment :

A. CMD :
- Commandes générales.
- Gestion fichiers et dossiers.
- Réseau.
- Processus.
- Services.
- Utilisateurs.
- Permissions.
- Disques.
- Réparation.
- Registre.
- Sécurité.
- Variables d'environnement.
- Démarrage et arrêt.

B. POWERSHELL :
- Cmdlets.
- Fonctions.
- Alias.
- Modules Microsoft.
- Gestion système.
- Gestion matérielle.
- Réseau.
- Fichiers.
- Services.
- Processus.
- Automatisation.
- Registre.
- Sécurité.
- Journaux Windows.

C. OUTILS SPÉCIALISÉS :
- DISKPART.
- NETSH.
- REG.
- SC.
- BCDEDIT.
- SCHTASKS.
- PNPUtil.
- PowerCFG.
- NET.
- ROBOCOPY.
- WMI.
- CIM.
- SFC.
- DISM.
- CHKDSK.
- BOOTREC (en environnement de récupération compatible).
- BCDBOOT.
- WEVTUTIL.
- ICACLS.

D. OUTILS GRAPHIQUES :
- Tous les fichiers MSC.
- Les fichiers CPL.
- Les outils de diagnostic.
- Les outils d'administration Windows.

Pour chaque outil, intégrer ses sous-commandes, options et paramètres lorsque disponibles.

Ne pas inventer de commandes ou d'options.

Distinguer les commandes disponibles sur Windows 10 et Windows 11, celles dépendant d'une édition et celles qui peuvent nécessiter l'installation d'une fonctionnalité facultative.

# 9. DÉTECTION AUTOMATIQUE DU SYSTÈME

Au démarrage, détecter :
- Version de Windows.
- Build.
- Édition.
- Architecture.
- Droits administrateur.
- Présence des exécutables.
- Modules PowerShell disponibles.
- Commandes réellement accessibles.

Afficher les commandes indisponibles en gris avec une explication.

# 10. SÉCURITÉ

Mettre en place une classification des commandes :

- Information : lecture seule.
- Standard : modification non destructive.
- Sensible : nécessite une confirmation.
- Destructif : confirmation renforcée.

Exemples :
- systeminfo : information.
- ipconfig : information.
- sfc /scannow : réparation.
- sc stop : sensible.
- diskpart clean : destructif.
- reg delete : destructif.

Ne jamais exécuter automatiquement une commande destructive.

Ne pas demander de désactiver Windows Defender ou le pare-feu pour faire fonctionner le logiciel.

Ne pas stocker de mots de passe.

# 11. FAVORIS ET HISTORIQUE

Permettre :
- D'ajouter des commandes aux favoris.
- De créer ses propres catégories.
- De créer ses propres commandes.
- De modifier les descriptions.
- De supprimer des favoris.
- De retrouver les dernières commandes utilisées.
- D'exporter et importer ses favoris en JSON.

# 12. BASE DE DONNÉES

Créer une architecture organisée :

/WindowsCommandCenter
    /src
    /ui
    /data
        cmd.json
        powershell.json
        diskpart.json
        netsh.json
        registry.json
        system.json
        network.json
        security.json
        diagnostics.json
        graphical_tools.json
    /icons
    /assets
    /logs
    /exports
    /build
    /dist

Le catalogue doit être indépendant du programme pour permettre de l'enrichir facilement.

Prévoir un système de validation des données JSON.

# 13. GÉNÉRATION DU LOGICIEL

Créer :
- Un exécutable Windows Command Center.exe.
- Une icône personnalisée.
- Un système de version.
- Un fichier README.
- Un script de compilation.
- Un script de lancement en développement.
- Un système de journalisation des erreurs.

Prévoir la possibilité de créer ultérieurement un installateur Windows.

# 14. EXIGENCES DE DÉVELOPPEMENT

Travaille réellement sur les fichiers du projet.

Ne te contente pas de me fournir des extraits de code.

Développe progressivement toutes les fonctionnalités.

Après chaque grande étape :
- Vérifie le code.
- Corrige les erreurs.
- Teste les boutons.
- Teste les commandes.
- Vérifie la compatibilité.
- Vérifie que l'interface ne se bloque jamais.

Ne laisse aucun bouton décoratif sans fonctionnalité.

Ne simule jamais les résultats des commandes.

Si une commande n'est pas disponible sur le système, afficher un message explicatif.

# 15. LIVRABLE FINAL

Je veux obtenir un logiciel Windows réellement fonctionnel.

Le résultat final doit être :

WINDOWS COMMAND CENTER.exe

Un véritable centre de contrôle Windows, avec un catalogue très complet des commandes natives, des explications accessibles, des info-bulles sur chaque bouton, un terminal intégré et une organisation par onglets.

Commence par analyser l'environnement de développement, puis construis le projet complet. Ne t'arrête pas après la création de l'interface graphique.