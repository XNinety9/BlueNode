# Manage palette — design

## Why

The "Manage palette" button under the palette does nothing yet. The user wants it to let them get more
nodes and shape the palette: install a node from a `.py` file, install several from a git repository,
duplicate an existing node to customise it, and show or hide categories.

## Goals

- **Install from a file**: pick a `.py`, see what it contains (the node types, the code, problems), install
  it into the project.
- **Install from git**: give a repository URL (and optionally a branch or tag), see the nodes it holds and
  the commit, install them as a *pack*; later **update** (pull) or **remove** the pack.
- **Duplicate a node**: any node of the palette (built-in or project) becomes a new project node, under a
  new type and label, opened in the Node Studio to be changed.
- **Show / hide categories** of the palette.

## Non-goals

- A shared online catalogue of nodes; pip packages (BlueNode's existing "plugin" nodes stay as they are).
- Editing a pack's files in place (duplicate a pack node to change it).
- Sandboxing installed nodes at runtime (they run in the server, like Studio nodes).

## Anti-goals

- Code installed without the user seeing it: the code and the list of nodes are always shown before an
  install or an update, with a plain warning that it will run on the server with its rights.
- A broken or clashing node breaking the others: each file is validated (in the Studio's worker) and a
  failing one is reported and not loaded, as the Studio does today.

## Approaches

Chosen by the user: **A — nodes live in the project.** Files go to `<project>/nodes/` (as Studio nodes),
git packs to `<project>/nodes/packs/<pack>/`. The project stays self-contained (copied to a server or into
Docker, its nodes follow) and installed nodes can be opened in the Studio. Rejected: **B — nodes installed
for the whole BlueNode** (a global folder or pip): a project copied elsewhere would break without them,
and versions would have to be managed separately.

Git through the `git` command (my call): no new Python dependency; the Docker image gets `git`
installed; when `git` is missing, the install says so plainly. Rejected: a pure-Python git library (one
more dependency for clone / pull only), downloading archives from GitHub (not every host has them, no
update by pull).

## Design

### Packs
- A pack is a git working copy in `nodes/packs/<pack>/` (`<pack>` from the repository name, made unique,
  letters / digits / `-` / `_`). Its node files are the `*.py` at the root of the repository that define
  nodes (same rules as a Studio file); other files are ignored.
- The Studio loads pack files after the project's own files, under the module name
  `bluenode_project.packs.<pack>.<file>`. Type clashes are reported as today (a pack may not shadow a
  built-in, plugin or project node).
- Pack files are read-only in the Studio (shown with the pack's name; "Duplicate to edit").
- Update: `git fetch` + the new commit's files are validated and shown (what changed, problems); on
  confirm, `git reset --hard` to it and reload. Remove: unload and delete the folder.
- `nodes/packs/packs.yaml` records each pack: URL, ref (branch / tag, optional), commit, installed time.

### Install from a file
- Upload → validate in the worker (`describe`) → preview: node types and labels, problems, the code
  (read-only Monaco), the file name it will get (from the upload, made unique) → Install = `Studio.save`.
- A file whose types clash with existing nodes is refused with the clash named.

### Install from git
- URL (https or ssh as the server's `git` can reach) + optional ref → clone (depth 1) into a temporary
  folder → validate each node file → preview: commit, files, node types, problems → Install moves it into
  `nodes/packs/` and loads it. Timeout 60 s; the URL is never run as a shell command (argument list only;
  `--` before it; refuse URLs starting with `-`).

### Duplicate a node
- From the dialog's node list, or the palette (right-click a node → **Duplicate to customise…**), or the
  node's help panel. The user gives the new label; the type is derived (`my-csv`), checked unique.
- Built-in node: the new file holds the class's source (`inspect.getsource`), with `type` / `label`
  replaced, preceded by imports of what the class uses from its module (names found in the class source
  that are defined in that module, imported from `bluenode.nodes.<module>`) and the module's own
  absolute imports. It must validate before it is saved; it opens in the Studio.
- Project or pack node: its file copied, with the type and label of the duplicated class replaced (a file
  holding several nodes keeps only the duplicated class plus everything else that is not a node class).

### Categories
- A list of hidden category ids, remembered in the browser (like the panels). Hidden categories are left
  out of the palette and of Ctrl+K → Add node; their nodes keep working in flows. "Show all" restores.

### The dialog
- **Nodes**: every node type by category, with its source (built-in / plugin / project / pack <name>),
  actions Duplicate, Open in Studio (project), Remove (project file / pack).
- **Install**: two cards, *From a file* and *From git*, each leading to the preview and the warning.
- **Packs**: URL, ref, commit, installed date; Update, Remove.
- **Categories**: a checkbox per category, Show all.

### API (under `/api/palette/`)
`POST install/file/preview` (multipart) · `POST install/file` · `POST install/git/preview` ·
`POST install/git` · `GET packs` · `POST packs/{pack}/update/preview` · `POST packs/{pack}/update` ·
`DELETE packs/{pack}` · `POST duplicate` (`{type, label}` → the new file name and type). Previews return a
token valid for 10 minutes; the install / update call takes it, so what is installed is what was shown.

## Tests

- Studio: pack loading (names, read-only, clashes), unload on remove.
- Installs: file preview / install / clash; git with a local bare repository made in the test (no
  network): preview, install, update with a new commit, remove, bad URL, missing `git` (PATH emptied).
- Duplicate: every built-in node type duplicates into a file that validates and registers under the new
  type (parametrized over the registry); project node duplicate.
- Frontend: hidden categories filter (pure function), the dialog's flows in the browser.

## Left to the builder

- Exact texts, the dialog's look (reuse the existing dialog styles: DeleteFlowDialog, ImportDialog).
- The derived type when `my-<type>` is taken (`my-csv-2`).
