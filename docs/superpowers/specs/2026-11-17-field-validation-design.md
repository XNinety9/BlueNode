# Vérification des champs de configuration des nœuds — conception

Date : 2026-11-17 · Statut : à valider

## Intention

Quand on écrit un nœud (à la main ou dans le Node Studio), l'auteur doit pouvoir dire, **dans le
code**, ce qu'un champ de configuration accepte : un entier, un nombre dans un intervalle, une
chaîne en minuscules uniquement… et, pour les cas plus fins, une expression régulière.
L'utilisateur qui remplit le champ dans l'éditeur doit **savoir ce qu'il doit y mettre avant de se
tromper**, et voir tout de suite pourquoi une valeur est refusée.

## Ce qui existe aujourd'hui

- Les champs sont des `pydantic.Field` dans `class Config(Node.Config)`. Le schéma JSON
  (`Config.model_json_schema()`, `node.py` `describe()`) part vers l'éditeur
  (`GET /api/node-types`).
- Le formulaire (`frontend/src/lib/editor/SchemaForm.svelte`) n'exploite que `type`, `title`, `enum`,
  `examples`, `format`, `x-show-if`, et `minimum`/`maximum` comme attributs HTML. Il ne vérifie
  **rien** : `pattern`, `minLength`, `maxLength`, `exclusiveMinimum` sont ignorés, et un champ entier
  accepte `2.5`. La `description` s'affiche sous le champ, sauf pour les cases à cocher.
- La seule vérification a lieu **au déploiement** (`runtime.py` `_start_node`,
  `Config.model_validate`). Seule la **première** erreur est gardée, en anglais pydantic brut
  (« Input should be greater than or equal to 1 »). Elle apparaît dans le statut rouge du nœud et
  dans une notification. Le nœud ne démarre pas, et la config est quand même enregistrée.
- Les validateurs Python sur mesure (`field_validator`, par exemple les URL en `/api/` refusées par
  HTTP in, `http.py`) ne sont visibles qu'au déploiement.

## Objectifs

1. L'auteur déclare les règles d'un champ dans son code, en une ligne lisible :
   - un **raccourci** pour les cas simples (`check="lowercase"`) ;
   - une **regex** pour les cas complexes (`regex=r"…"`) ;
   - un **texte d'aide** (`hint="…"`).
2. L'éditeur **affiche ce qui est attendu** sous chaque champ. Ce texte est généré à partir des règles
   (« lowercase letters only, 3–20 characters ») et complété par la `hint` de l'auteur.
3. L'éditeur **vérifie pendant la saisie** tout ce que le schéma décrit et affiche l'erreur sur le
   champ concerné.
4. Une **validation serveur**, différée, attrape le reste (validateurs Python sur mesure) et renvoie
   **toutes** les erreurs, **champ par champ**.
5. Au déploiement, toutes les erreurs de config sont remontées, et plus seulement la première. Elles
   s'affichent sur les champs dans l'Inspector.
6. Les messages d'erreur sont **lisibles**, en anglais (interface en anglais, textes centralisés,
   cahier des charges §11).

## Non-objectifs

- Une interface sans code pour définir les règles : tout vit dans le code (décision de
  l'utilisateur).
- Changer le moteur des flows ou le format des fichiers du projet.
- Traduire l'interface.
- Valider les champs `code` (Monaco) : ils ont déjà leur propre retour d'erreurs.

## Anti-objectifs (ce qui rendrait la fonction ratée même si elle « marche »)

- Deux sources de vérité : une règle déclarée une fois doit valoir dans le navigateur, au serveur et
  au déploiement, sans recopie.
- Bloquer une saisie légitime : une valeur contenant `${VAR}` (variable d'environnement ou paramètre
  de sous-flow, résolue au démarrage du nœud) ne doit pas être signalée comme invalide pendant
  l'édition.
- Casser les nœuds existants : un nœud qui n'utilise aucune des nouvelles options doit se comporter
  exactement comme avant, en dehors des messages, qui deviennent meilleurs.
- Une regex acceptée dans le navigateur et refusée par le serveur, ou l'inverse.

## Contraintes

- Python ≥ 3.13, pydantic v2, Svelte 5 ; interface en anglais (§11).
- Les valeurs `${…}` sont résolues par `expand_env` au démarrage du nœud. Leur vraie valeur n'est
  donc pas connue pendant l'édition.
- Les nœuds de plugins et ceux du Studio utilisent la même API : rien de réservé aux nœuds intégrés.
- La checklist de tests par nœud (`backend/tests/README.md`) s'applique. Le fuzzing
  (`tests/fuzz/test_fuzz_nodes.py`) génère des configs à partir du schéma : les nouvelles règles
  doivent rester compatibles avec lui, ou il doit apprendre à les respecter.

## Approches envisagées

Pour tous, les règles vivent dans le code Python. La question était : *qui vérifie, et quand ?*

1. **Tout dans le navigateur, à partir du schéma.** Instantané et simple, mais les validateurs
   Python sur mesure restent invisibles jusqu'au déploiement.
2. **Tout côté serveur** (validation différée à chaque modification). Une seule logique, mais un
   aller-retour par frappe et pas de retour instantané.
3. **Les deux** — *retenue*. Le navigateur vérifie instantanément ce que décrit le schéma, et une
   validation serveur différée couvre le reste en renvoyant toutes les erreurs par champ. C'est la
   seule approche qui donne un retour immédiat sur les règles déclarées tout en couvrant les
   validateurs sur mesure.

Raison du choix : l'utilisateur doit être guidé pendant la saisie (objectif 2-3), et les nœuds
intégrés ont déjà des validateurs Python qu'une vérification purement navigateur ne verrait pas.

## Conception

### 1. Côté auteur : `bluenode.node.Field`

`bluenode.node` expose un `Field`, sur-ensemble de `pydantic.Field`. Il accepte tout ce que
pydantic accepte, plus trois options :

| Option | Rôle |
| --- | --- |
| `check="<nom>"` | raccourci nommé (voir le tableau suivant) ; une liste est permise : `check=["lowercase", "letters"]` |
| `regex=r"…"` | la valeur **entière** doit correspondre (correspondance complète, pas une recherche) |
| `hint="…"` | texte d'aide affiché sous le champ ; quand une `regex` échoue, c'est aussi le message d'erreur |

Exemples :

```python
from bluenode.node import Field, Node

class Config(Node.Config):
    name: str = Field("main", title="Name", check="lowercase", min_length=3, max_length=20)
    port: int = Field(1883, title="Port", ge=1, le=65535)
    code: str = Field("AB-123", title="Code", regex=r"[A-Z]{2}-\d{3}",
                      hint="Two capitals, a dash, three digits (AB-123)")
```

- Les vérifications **simples de type** passent par le type Python : `int` pour un entier, `float`
  pour un nombre. Les **bornes** passent par les options pydantic habituelles (`ge`, `gt`, `le`,
  `lt`, `min_length`, `max_length`).
- `pydantic.Field` continue de fonctionner. Seules les nouvelles options exigent le `Field` de
  BlueNode.
- `hint` remplace `description` pour l'aide. Une `description` existante reste affichée comme
  aujourd'hui.

**Raccourcis `check=` de départ** (liste fermée, extensible plus tard) :

| Nom | Accepte | Aide générée |
| --- | --- | --- |
| `lowercase` | `[a-z]+` | lowercase letters only |
| `uppercase` | `[A-Z]+` | capital letters only |
| `letters` | `[A-Za-z]+` | letters only |
| `digits` | `[0-9]+` | digits only |
| `alphanumeric` | `[A-Za-z0-9]+` | letters and digits only |
| `slug` | `[a-z0-9]+(-[a-z0-9]+)*` | lowercase letters, digits and dashes (my-name-2) |
| `identifier` | `[A-Za-z_][A-Za-z0-9_]*` | a name: letters, digits, _ — not starting with a digit |
| `hostname` | nom d'hôte RFC 1123 ou IPv4 | a host name or IPv4 address |
| `ipv4` | adresse IPv4 (chaque octet 0–255) | an IPv4 address (192.168.1.10) |
| `required` | toute chaîne non vide | required |

**Chaîne vide** (*mon choix*) : `""` échappe aux raccourcis et à la regex, sauf `required`. Beaucoup
de champs utilisent `""` pour dire « non renseigné », comme **Host** du nœud Ping. Les bornes
pydantic, elles, s'appliquent normalement : `min_length=3` refuse `""`. Pour un champ obligatoire,
on écrit `check="required"`. Une valeur par défaut doit respecter ses propres règles (le Studio le
vérifie, §6).

### 2. Schéma JSON

Le `Field` de BlueNode traduit les options en schéma standard plus quelques clés `x-` :

- Chaque règle `check` ou `regex` devient un `pattern` standard ancré `^(?:…)$`. Une seule règle se
  place directement sur le champ. Plusieurs règles vont dans un `allOf: [{pattern}, {pattern}…]`,
  qui en fait un ET (*mon choix* : du JSON Schema standard, sans lookahead). Le cas de la chaîne
  vide (§1) est intégré à chaque pattern sous la forme `^(?:…)?$`, sauf pour `required`. Les clés
  `x-check: [...]` et `x-regex` gardent la forme d'origine, pour l'aide et pour les messages.
- `hint` devient `x-hint`.
- Le schéma reste du JSON Schema valide : un outil tiers qui ignore les `x-` vérifie quand même le
  `pattern`.

### 3. Dialecte des regex

Une même regex est évaluée par Python (serveur) et par JavaScript (navigateur). Elle doit donner la
même réponse des deux côtés (*mon choix*, pour tenir cet anti-objectif) :

- **Sémantique ASCII des deux côtés.** Le serveur compile avec `re.ASCII`, et le navigateur sans le
  drapeau `u`. `\d`, `\w` et `\b` veulent alors dire la même chose. `\s` est interdit ; on écrit
  `[ \t]` ou la classe voulue, parce que ses ensembles diffèrent.
- **Constructions refusées**, avec un message qui donne l'équivalent :
  - `(?P<nom>…)` et `(?P=nom)` ;
  - `\A`, `\Z` ;
  - les drapeaux en ligne `(?x)`, `(?i)`… ;
  - le lookbehind `(?<=…)` / `(?<!…)` ;
  - les références arrière `\1` ;
  - les quantificateurs `{,n}`.
- **Le reste est permis** : classes, quantificateurs `* + ? {n} {n,} {n,m}` (et leur forme
  paresseuse), groupes, alternatives, lookahead `(?=…)` / `(?!…)`.
- **Vérifié à la définition du nœud** (chargement de la classe et validation du Studio) : la regex
  est compilée avec `re`, puis analysée pour les constructions refusées. En cas d'échec, une erreur
  claire est signalée, avec la ligne dans le Studio.

Côté serveur, la vérification passe par `re.fullmatch` (Python), et non par le moteur Rust par
défaut de pydantic, qui ne connaît pas toute la syntaxe.

### 4. Vérification côté serveur

- **Messages.** Un échec de `check` ou de `regex` produit un message lisible et localisé sur le
  champ : « lowercase letters only » ou la `hint`, et non « String should match pattern … ». Les
  erreurs pydantic courantes (bornes, type, longueur) sont réécrites en anglais simple
  (« must be at least 1 », « must be a whole number »). Tous ces textes sont regroupés dans un seul
  module (§11).
- **Toutes les erreurs.** Une fonction unique `validate_config(cls, config) -> list[FieldError]`
  (`{"field": "port", "message": "must be at most 65535"}`) sert à trois endroits : le déploiement,
  le nouvel endpoint et le Studio.
- **Endpoint** `POST /api/node-types/{type}/validate`, corps `{"config": {...}}`, réponse
  `{"errors": [{"field": ..., "message": ...}]}`. Il fait la même chose que le déploiement, mais à
  blanc. Un champ dont la valeur contient `${` n'est pas vérifié : sa vraie valeur n'est connue qu'au
  démarrage.
- **Déploiement.** `_start_node` utilise `validate_config`. Le statut rouge du nœud garde un résumé
  court (première erreur et nombre d'erreurs). Le résultat du déploiement porte **toutes** les
  erreurs par nœud et par champ, pour que l'Inspector les affiche.
- **Comportement inchangé**, pour ne pas tout mélanger : un nœud invalide ne démarre pas, les autres
  si, et le projet est enregistré.

### 5. Éditeur (SchemaForm / Inspector)

- **Aide sous chaque champ**, construite à partir du schéma, dans cet ordre :
  1. `x-hint` ou `description` ;
  2. puis les règles en clair : « lowercase letters only · 3–20 characters », « 1–65535 »,
     « a whole number ».

  Elle est aussi affichée pour les cases à cocher, qui ne la montraient pas.
- **Vérification instantanée** (à la saisie) :
  - `pattern`, avec le message de `x-check` ou de `x-hint`, sinon un message générique ;
  - `minLength` et `maxLength` ;
  - `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum` ;
  - un entier pour les champs `integer` (le formulaire refuse `2.5`, qu'il acceptait jusqu'ici).

  Une valeur texte contenant `${` est acceptée telle quelle, avec la mention « checked when the
  node starts ». Les champs **numériques** restent des champs nombre, et ne peuvent donc pas
  contenir `${…}`, comme aujourd'hui (*mon choix* : hors du périmètre).
- **Valeur invalide** (*mon choix*) : elle est **enregistrée** dans la config, telle que saisie, et
  l'erreur est affichée. Ça vaut pour un nombre hors bornes comme pour `2.5` dans un champ entier.
  C'est le même modèle que les champs texte : on ne perd jamais ce que l'utilisateur a tapé, et le
  déploiement refuse ce nœud, comme aujourd'hui.
- **Validation serveur différée**, environ 400 ms après la dernière frappe, sur le nœud
  sélectionné. Ses erreurs s'ajoutent sur les champs ; une erreur sans champ s'affiche en tête du
  formulaire.
- **Affichage d'une erreur** : le champ est entouré en rouge et le message remplace l'aide. La
  valeur saisie est **gardée** (on ne revient pas en arrière), comme aujourd'hui.
- **Erreurs du déploiement** : elles s'affichent aussi sur les champs du nœud quand on le
  sélectionne. La notification de déploiement donne le nombre de nœuds en erreur.
- **Champs masqués par `x-show-if`** : ils ne sont pas vérifiés dans le formulaire. Le serveur les
  vérifie comme aujourd'hui. Une erreur serveur sur un champ masqué s'affiche **en tête du
  formulaire**, avec le titre du champ et le réglage qui le fait apparaître (*mon choix* :
  l'utilisateur voit toujours ce qui bloque son nœud).
- **Nœuds dans un sous-flow** (*mon choix*) : une erreur de config d'un nœud intérieur, identifiant
  déployé `<instance>~<nœud>`, se rattache au **nœud intérieur**. Dans l'onglet du sous-flow,
  l'Inspector l'affiche sur ses champs, une seule fois même si plusieurs instances échouent, avec la
  liste des instances concernées. Comme aujourd'hui, l'instance a aussi un statut rouge sur le
  canvas du flow parent. Une erreur causée par un paramètre d'instance (`${nom}`) est donc visible
  dans l'onglet du sous-flow, et la liste des instances dit lesquelles.

### 6. Node Studio

- L'aperçu du formulaire (`studio/Preview.svelte`, qui réutilise SchemaForm) montre l'aide et la
  vérification instantanée des règles du schéma, sans rien de plus à faire. Il n'y a **pas** de
  validation serveur différée sur un brouillon (*mon choix*) : le brouillon n'est pas enregistré, et
  ses validateurs Python sur mesure s'exercent par le banc de test, qui renvoie déjà les erreurs de
  config.
- La validation de la définition du nœud signale :
  - une regex invalide ou non portable (§3) ;
  - un nom de `check` inconnu, en listant les noms permis ;
  - une valeur par défaut qui viole ses propres règles.
- Le banc de test rapporte les erreurs de config avec le même format par champ.
- Le modèle « Transform » montre un exemple de `check=` et de `hint=`.

### 7. Documentation et tests

- README, section « Writing a node » : un court paragraphe et l'exemple ci-dessus.
- `backend/tests/README.md` : la checklist « Config validation » mentionne `check` et `regex`.
- Tests :
  - chaque raccourci, avec ses cas limites (vide, unicode, espaces) ;
  - le refus des regex non portables ;
  - les messages ;
  - l'endpoint et le cas `${…}` ;
  - le déploiement avec plusieurs erreurs.

  Le fuzzing des nœuds doit continuer à passer.

## Laissé au constructeur

- Le mécanisme pydantic exact pour attacher la vérification `re.fullmatch` et produire une erreur
  localisée sur le champ : `Annotated` avec un `AfterValidator`, un hook dans `Node.Config`,
  `json_schema_extra`, etc.
- La forme exacte de `FieldError` et la manière de transporter les erreurs dans le résultat de
  déploiement et l'événement WebSocket.
- Le style visuel des erreurs, dans le langage visuel existant de l'éditeur.
- Le délai précis de la validation différée et l'annulation des requêtes dépassées.
- La regex exacte de `hostname` et d'`ipv4`, dans le sous-ensemble portable.
- L'adaptation du générateur du fuzzing (`tests/fuzz/test_fuzz_nodes.py`), qui ignore aujourd'hui
  `pattern` et `min_length` : il doit générer des valeurs qui respectent les règles, ou au moins
  ne pas échouer sur des configs refusées à juste titre.
- Adopter `check=` / `hint=` dans les nœuds intégrés existants : à faire là où c'est évident
  (ports, noms, adresses), sans chercher l'exhaustivité.
