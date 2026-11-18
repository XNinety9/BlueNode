# Nœud dashboard « Light » (voyant d'état) — conception courte

Date : 2026-11-18 · Statut : validée par l'utilisateur

## Intention

Voir **instantanément**, sur le dashboard, si une action précédente (par exemple un ping) s'est
bien passée : un voyant qui prend une couleur, avec un texte.

## Comportement

- **Nœud** :
  - `type = "ui-light"`, `label = "Light"`, `category = "dashboard"`, `icon = "circle"` ;
  - `outputs = 0`, `widget = "light"`.
- **Config** :

  | Champ | Rôle | Défaut |
  | --- | --- | --- |
  | **Dashboard page** | `page_field()`, comme les autres widgets | — |
  | **Label** | texte sous le voyant | `Status` |
  | **Property** | propriété du message lue | `payload` |
  | **OK color** | couleur pour une valeur « OK » | `#22c55e` |
  | **KO color** | couleur pour une valeur « KO » | `#ef4444` |

  - **Property** accepte un chemin pointé simple (`payload`, `ok`, `result.state`), avec
    `check`/`regex` et une `hint`.
  - **OK color** et **KO color** utilisent le format `color`, avec
    `regex=r"#[0-9a-fA-F]{6}"` et une `hint`.
- **Valeur lue → couleur** :
  - `true`, `"ok"`, `"on"`, `1` → **OK color** ;
  - `false`, `"ko"`, `"off"`, `0` → **KO color** ;
  - une couleur CSS (`#rgb`, `#rrggbb` ou un nom CSS comme `orange`) → affichée telle quelle ;
  - `null` ou une propriété absente → voyant éteint (gris) ;
  - toute autre valeur → `ValueError` claire (interceptable par Catch), statut rouge, et le voyant ne
    change pas.
  - Les textes `"ok"`, `"ko"`, `"on"`, `"off"` et les noms de couleur ne tiennent pas compte de la
    casse.
- **Texte** (demande de l'utilisateur) : si le message contient `msg.label` (une chaîne non vide),
  ce texte remplace le **Label** pour ce message. Sinon, c'est le Label de la config qui s'affiche.
  Exemple : `{"payload": "orange", "label": "Défaut non critique"}`.
- **Valeur du widget** envoyée au dashboard : `{"color": "<css>" | null, "label": "<texte>"}`.
- **Statut sous le nœud dans l'éditeur** : un point de la couleur la plus proche parmi celles
  qu'accepte le statut, et le texte affiché.
- **Rendu** :
  - un disque coloré centré, gris neutre quand il est éteint ;
  - le texte en dessous ;
  - une brève pulsation à chaque mise à jour, comme le flash du widget Text ;
  - lisible en thème clair comme en sombre.

## Ping (exemple, branche `sim` uniquement)

`examples/home/nodes/ping.py` ajoute `msg["ok"] = True` sur la sortie *alive* et `False` sur la
sortie *dead*, et le documente dans sa docstring. On branche les deux sorties sur un Light dont
**Property** vaut `ok`.

## Approches

Le choix « quoi » s'est fait entre :
- A, la couleur reçue seulement ;
- B, la couleur ou des valeurs OK/KO avec des couleurs réglables.

L'utilisateur a choisi **B**. La propriété réglable et le `msg.ok` du Ping sont *mon choix* : ils
évitent les nœuds Change. Pour le « comment », il n'y a qu'une voie sensée : le modèle du widget Text
(`dashboard.py` + `TextWidget.svelte`).

## Hors périmètre

- Retour au gris après un délai.
- Historique.
- Clignotement continu.

## Laissé au constructeur

- La liste exacte des noms de couleurs CSS acceptés : les noms CSS standard, ou une liste raisonnable.
- Le style précis du rendu.
- Les détails de la lecture d'un chemin pointé.

## Branches

- Développement sur `ui-light`, créée depuis `main`, puis fusion dans `main` et dans `sim`.
- La modification du Ping se fait sur `sim`.
- Tests selon `backend/tests/README.md` (les 11 points) ; `tests/test_help.py` impose le format de
  l'aide.
