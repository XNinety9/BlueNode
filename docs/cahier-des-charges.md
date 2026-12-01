# BlueNode — Cahier des charges

> Statut : **v1.1** : validé, en cours d'implémentation
> Dernière mise à jour : 2026-11-13

## 1. Vision

BlueNode est un outil de programmation par flux (*flow-based programming*) inspiré de Node-RED :
des nœuds reliés entre eux dans un éditeur graphique web, qui s'échangent des messages.

Ce qui le distingue de Node-RED :

- **Python** à la place de JavaScript, pour le runtime comme pour les nœuds utilisateur.
- **Une UI moderne**, belle et soignée, pour l'éditeur comme pour le dashboard.
- **Un dashboard natif** de première classe, sans plugin à installer.
- **Une création de nœuds accessible aux débutants.**

## 2. Cas d'usage

- Usage principal : **IoT, MQTT, domotique**, soit le cœur de cible de Node-RED.
- Ambition : rester **universel** (automatisation, APIs, webhooks, traitement de données, IA…).
  Le noyau ne doit rien supposer d'un domaine particulier.

## 3. Choix techniques arrêtés

| Sujet | Décision | Justification |
| --- | --- | --- |
| Runtime | **Python 3.12+**, 100 % Python, asyncio | Simple, et largement suffisant pour des charges de type IoT. Une réécriture partielle en Rust reste possible plus tard. |
| Serveur | **FastAPI** : API REST et WebSocket temps réel | Asynchrone, rapide, et intégré à Pydantic. |
| Validation / schémas | **Pydantic v2** | Sert aussi à générer automatiquement les formulaires de configuration. |
| Gestion des paquets | **uv** | Rapide, avec une gestion d'environnements fiable. |
| Frontend | **Svelte 5 + Svelte Flow**, build statique servi par FastAPI | Léger (adapté aux tablettes modestes), compile nativement en Web Components, éditeur de graphes moderne. |
| Éditeur de code | **Monaco** | Le même éditeur que VS Code. |
| Interface | **Web** | Accessible depuis n'importe quel navigateur, indispensable sur un serveur ou un Pi. |
| Déploiement | **Docker** en priorité (un seul conteneur) ; installation native sur Raspberry Pi souhaitable | |
| Multi-utilisateur | **Non** : pas d'édition collaborative | Pas de vrai besoin. |
| Authentification | **Oui, plus tard** (hors v1) | L'architecture doit permettre de l'ajouter facilement. |
| Licence | **Apache-2.0** (avec NOTICE) | Ouverte ; les forks doivent conserver le NOTICE qui crédite le projet d'origine. |

## 4. Modèle de message

- Un message est un **dict Python** limité à des types « JSON-compatibles » : `dict`, `list`, `str`,
  `int`, `float`, `bool`, `None`, **plus `bytes`** pour les données binaires.
- Au sein du runtime, les messages circulent **en mémoire, sans sérialisation**.
- Sérialisation seulement aux frontières :
  - **vers l'UI** (panneau de debug) : JSON, les `bytes` étant encodés `{"$bytes": "<base64>", "size": n}`
    et tronqués au-delà d'un seuil ;
  - **entre processus** (si un jour nécessaire) : MessagePack, qui gère le binaire nativement.
- **Convention Node-RED conservée** : `msg["payload"]`, `msg["topic"]`, plus des propriétés libres.
  Objectif : qu'un utilisateur de Node-RED ne soit pas perdu.
- **Fan-out avec copie paresseuse** (*copy-on-write*) : quand une sortie alimente plusieurs nœuds,
  le message n'est copié que si un nœud le modifie. Cela évite de dupliquer inutilement de gros `bytes`.

## 5. Modèle de nœud

- Un nœud est une **classe Python** qui hérite de `Node`.
- Sa configuration est décrite par un **modèle Pydantic** (`Config`). L'UI **génère automatiquement**
  le formulaire d'édition à partir du schéma JSON de ce modèle. Pas de HTML à écrire, sauf pour une UI sur mesure.
- Traitement **asynchrone** : `async def on_message(self, msg, send)`.

```python
class Multiply(Node):
    class Config(BaseModel):
        factor: float = 2.0

    async def on_message(self, msg, send):
        msg["payload"] *= self.config.factor
        await send(msg)
```

### Nœud « function »

- Code Python édité dans l'UI avec **Monaco** (coloration, autocomplétion).
- Exécuté dans le runtime : le code est **de confiance**, sans sandbox (même modèle que Node-RED).
- Peut importer **n'importe quel paquet** installé dans l'environnement.

### Contexte (v1)

- Variables partagées à trois niveaux : **nœud**, **flow** et **global** (même modèle que Node-RED).
- Stockage en mémoire par défaut, avec une **persistance optionnelle** sur disque.

### Sous-flows (v1.1)

- Un flow réutilisable, encapsulé en un seul nœud, avec ses propres paramètres.
- Implémentation : voir « Sous-flows » dans la section 15.

## 6. Persistance des flows

- Un **dossier de projet** lisible et versionnable avec git, à la place d'un `flows.json` monolithique :
  - **un fichier YAML par onglet** de flow ;
  - le code des nœuds function dans de **vrais fichiers `.py`**, référencés depuis le YAML.
- Objectif : des diffs git lisibles et la possibilité d'éditer à la main.

## 7. Plugins

- Les nœuds tiers sont des **paquets pip**, découverts automatiquement (via des *entry points*).
- Un **gestionnaire de palette** dans l'UI permet de les chercher, de les installer et de les mettre à jour.
- On fait simple pour commencer ; métadonnées et propriétés supplémentaires seulement si le besoin apparaît.
- **Exigence forte : un débutant doit pouvoir créer un nœud simple facilement**, y compris un nœud doté d'un widget (voir 8.4).

## 8. Dashboard (dans le périmètre de la v1)

Le dashboard est une **fonctionnalité native de première classe**, pas un plugin.
Exigence : il doit être **beau et moderne nativement**.

### 8.1 Widgets portés par les nœuds

- **Chaque type de nœud peut fournir un widget de dashboard** (facultatif).
  - Avec widget : `Button`, `Gauge`, `Chart`, `Slider`, `Switch`, `Text`…
  - Sans widget : `Switch/IF`, `Change`, `Function`…
- Les échanges sont bidirectionnels :
  - **du nœud vers le widget** : un message reçu met à jour l'affichage (la valeur d'une jauge, par exemple) ;
  - **du widget vers le nœud** : une interaction (clic, déplacement d'un slider) émet un message dans le flow.

### 8.2 Mise en page

- **Grille avec placement libre et aimanté** : on déplace et redimensionne les widgets à la souris.
- La mise en page se fait **dans un mode « édition » du dashboard lui-même**, pas dans l'éditeur de flows.
- **Plusieurs pages**, mise en page **responsive** (ordinateur, tablette murale, mobile).
- Thèmes **clair et sombre**.

### 8.3 État

- **L'état est partagé entre tous les clients** : un slider déplacé sur le téléphone bouge aussi sur la tablette.
- À la connexion, un client reçoit la **dernière valeur connue** de chaque widget, donc aucun widget n'apparaît vide.

### 8.4 Créer un widget : trois niveaux de difficulté

Objectif : un débutant obtient un widget correct sans écrire de JavaScript, et un expert garde une liberté totale.

| Niveau | Pour qui | Comment |
| --- | --- | --- |
| **1. Déclaratif Python** | Débutant | Le widget est assemblé **en Python** à partir de primitives natives (valeur, libellé, icône, bouton, jauge, sparkline…). Aucun code frontend. |
| **2. Template HTML** | Intermédiaire | Un fichier `.html` placé à côté du `.py`, avec une syntaxe de liaison simple (`{{ payload }}`, `@click="send(...)"`). |
| **3. Web Component** | Expert | Un composant complet (Svelte, Lit ou vanilla JS), chargé dynamiquement, sans recompiler l'UI. |

- Les **design tokens** (variables CSS : couleurs, espacements, rayons) sont exposés à tous les niveaux.
  Un widget custom adopte ainsi automatiquement le style natif et le thème clair ou sombre.
- Une **commande de génération de squelette**, par exemple `bluenode new node mon_noeud --widget`, crée un plugin prêt à l'emploi.

## 9. Nœuds fournis en v1

| Catégorie | Nœuds |
| --- | --- |
| Commun | inject, debug, function, comment, catch, status |
| Logique | switch, change, range, template (Jinja2), delay, trigger, filter (RBE) |
| Réseau | MQTT in/out, HTTP in/response/request, WebSocket in/out |
| Dashboard | button, switch, slider, text, gauge, chart, notification |
| Stockage | fichier in/out |

## 10. Éditeur de flows

### 10.1 Ergonomie (v1)

- **Palette de commandes** (`Ctrl+K`) : ajouter un nœud, chercher dans les flows, lancer une action, le tout au clavier.
- **Messages visibles sur les fils** : le fil s'anime quand un message passe ; au survol, on voit le dernier message.
- **Panneau latéral** pour configurer le nœud sélectionné (pas de fenêtres modales).
- **Annuler/rétablir** illimité, **minimap**, **alignement automatique** des nœuds.
- **Panneau de debug** avec filtres et JSON dépliable.
- Plusieurs flows organisés en **onglets**.

### 10.2 Déploiement des modifications

- On garde le **bouton « Deploy »** : tant qu'on ne l'a pas actionné, les modifications n'affectent pas le flow en cours d'exécution.
- Au déploiement, **seuls les nœuds modifiés sont redémarrés**.

### 10.3 Node Studio : créer un nœud dans l'application

Une troisième vue, à côté de Flows et Dashboard, pour écrire, voir et tester un nœud sans quitter BlueNode.

- **Nœuds du projet** : les nœuds custom vivent dans le dossier du projet (`nodes/<nom>.py`) et sont versionnés
  avec les flows. Un bouton **« Export as plugin »** produit un paquet pip prêt à partager.
- **Création guidée** : « New node » propose des modèles (transformation, source avec timer, connexion à un service…).
- **Éditeur** : Monaco, autocomplétion de l'API BlueNode, erreurs soulignées dans le code à chaque validation.
- **Preview en direct** : le nœud tel qu'il apparaîtra sur le canvas, et son formulaire de configuration
  généré depuis `Config`.
- **Banc de test** : config + suite d'étapes (message d'entrée, attente, interaction widget) → messages émis par
  sortie, statuts, logs, erreurs avec traceback.
- **Cas de test sauvegardés** : un résultat validé devient un cas de test (fichier YAML à côté du nœud), rejouable
  en un clic ; BlueNode en **génère un fichier pytest**.
- **Isolation** : la validation et le banc de test s'exécutent dans un **processus séparé** avec un délai maximum ;
  une boucle infinie ou un plantage ne touche pas le runtime.
- **Rechargement à chaud** : à la sauvegarde, le nœud apparaît dans la palette sans redémarrage ; les nœuds de ce
  type présents dans les flows redémarrent au prochain Deploy.
- **Plus tard** : édition des widgets de dashboard dans le Studio ; réservé aux administrateurs une fois
  l'authentification en place.

## 11. Langue

- Interface **en anglais uniquement** pour l'instant.
- Les textes de l'interface restent centralisés, pour permettre une traduction plus tard.

## 12. Hors périmètre de la v1

- Import de flows Node-RED (`flows.json`) — finalement livré en v1.1 (voir section 15). Les nœuds
  function en JS ne sont pas convertibles automatiquement.
- Authentification.
- Sous-flows — livrés en v1.1.
- Édition collaborative (non prévue).

## 13. Feuille de route

- **v0** : prototype cliquable de l'UI (éditeur et dashboard) pour valider le design.
- **v1** : runtime, éditeur, dashboard, contexte, nœuds de base, plugins pip.
- **v1.1** : sous-flows, import Node-RED, CI (livrés).
- **Plus tard** : authentification, i18n, licence et ouverture du dépôt.

## 14. Organisation du développement

- **Opus** joue le rôle de chef d'orchestre : conception, architecture, tâches complexes, intégration et relecture.
- Des **sous-agents Haiku** se chargent des tâches unitaires et bien délimitées : boilerplate, nœuds simples
  suivant un modèle existant, tests, modifications mécaniques, recherches dans le code.
- Chaque tâche déléguée reçoit une consigne précise et autonome, et son résultat est vérifié par Opus avant d'être intégré.

## 15. Décisions d'implémentation

Décisions prises pendant le développement du runtime :

- **Port par défaut : 1890**, pour ne pas entrer en conflit avec un Node-RED existant (1880).
- **Fan-out** : le premier destinataire reçoit le message original, les suivants une copie profonde.
  Les `bytes` étant immuables, ils ne sont jamais dupliqués en mémoire.
- **Exécution** : chaque nœud a sa propre file d'attente (1000 messages max), ce qui garantit l'ordre
  des messages par nœud et évite qu'un nœud lent bloque les autres.
- **Déploiement différentiel** : seuls les nœuds dont le type ou la configuration (normalisée par Pydantic)
  a changé sont redémarrés ; un simple recâblage ne redémarre rien.
- **Erreurs** : une exception dans un nœud est affichée dans la console et transmise aux nœuds `catch`
  du même flow.
- **Nœud function** : le code définit `on_message(msg, send)` (sync ou async), éventuellement `on_start()`
  et `on_stop()` ; `return msg` envoie le message. Noms disponibles : `context`, `flow`, `global_`, `node`.
- **MQTT** : une connexion partagée par broker, avec reconnexion automatique. Pendant une coupure, les
  publications sont mises en file (100 max) et envoyées au retour du broker.
- **Fichiers de projet** : seules les valeurs différentes des valeurs par défaut sont écrites dans le YAML.
- **Temps réel** : un WebSocket (`/api/ws`) envoie un instantané à la connexion, puis les événements
  (messages sur les fils, statuts, console, valeurs des widgets) regroupés par lots.
- **Tests** : chaque nœud est testé selon la checklist de `backend/tests/README.md`.
- **Formulaires conditionnels** : un champ peut déclarer `show_if(champ=valeur)` ; l'éditeur ne
  l'affiche que si la condition est vraie (ex. « Interval » seulement quand Repeat = interval).
- **Catch / Status** : portée « all nodes » ou « selected nodes », avec sélection des nœuds du flow.
- **WebSocket** : un seul nœud, en mode serveur (endpoint sur le runtime, réponse à la session
  d'origine via `msg._session` ou diffusion à tous) ou client (reconnexion, file pendant la coupure).
- **Éditeur** : annuler/rétablir par onglet (100 étapes), copier/couper/coller via le presse-papiers
  du système (JSON, donc collable dans un autre onglet ou une autre fenêtre), sélection multiple
  avec Maj ou Ctrl.
- **Sous-flows** : un sous-flow est un petit flow avec un port d'entrée (`subflow-in`, au plus un
  en pratique) et des ports de sortie (`subflow-out`, chacun alimentant la sortie n° `port`). Ses
  paramètres (texte, nombre, oui/non) forment le formulaire de chaque instance ; à l'intérieur, ils
  s'utilisent comme `${nom}` (prioritaires sur les variables d'environnement) et comme `env` dans
  le code function. Au déploiement, chaque instance est **expandée** en ses nœuds internes (ids
  `<instance>~<nœud>`, fils réécrits à travers les ports) : le runtime ne voit jamais d'instance.
  Chaque instance a sa propre portée (contexte `flow`, Catch et Status internes) ; une erreur non
  attrapée remonte aux Catch du flow parent qui surveillent l'instance. Un sous-flow qui se contient
  lui-même est refusé par l'API et signalé sur l'instance. Stockage : `subflows/<id>.yaml`.
  Création depuis une sélection (Ctrl+Maj+G). Limite actuelle : les widgets de dashboard à
  l'intérieur d'un sous-flow ne sont pas affichés sur le dashboard.
- **CI** : GitHub Actions — tests backend, vérification et build du frontend, image Docker
  multi-arch (amd64 + arm64) publiée sur ghcr.io depuis `main`, fuzzing approfondi chaque nuit.
- **Import Node-RED** : `POST /api/import/node-red` convertit un export (rien n'est déployé ;
  l'éditeur ajoute les onglets et sous-flows, l'utilisateur relit le rapport puis déploie). Nœuds
  du cœur → équivalents BlueNode ; Switch/Change à plusieurs règles → nœud function en Python
  généré ; nœuds function JS → code d'origine en commentaire, à porter (le nœud ignore les messages
  en attendant) ; link/junction dissous en fils directs (pas entre onglets) ; sous-flows Node-RED →
  sous-flows BlueNode ; le reste → nœud function « à réécrire » conservant ses réglages. Les
  positions sont étirées (nœuds Node-RED plus petits) et les ids assainis, sans collision avec ceux
  du projet.
