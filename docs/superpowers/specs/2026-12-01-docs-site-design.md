# Documentation and showcase site — design

Date: 2026-12-01 · Branch: `feature/docs-site`

## Intent

BlueNode is public on GitHub but has no website, no licence file, and all its user documentation
lives in a 443-line README. We want one site that **convinces three audiences** and then **serves
them**:

- Node-RED users, who must be convinced to switch;
- newcomers to home automation / IoT, who must get a first flow running;
- contributors and node authors, who must understand how to extend BlueNode.

The site must put forward five selling points, in this order of prominence:

1. a **more modern UI** (editor and dashboard);
2. **100 % Python** (runtime and user nodes);
3. the **built-in node editor** (Node Studio: write, preview and test a node inside the app);
4. the **built-in dashboard** (widgets, charts, no plugin);
5. the **built-in MCP server** (an AI client builds, deploys and tests flows).

## Goals

- A custom landing page whose own look proves the "modern UI" claim.
- A structured documentation site (guides + reference) replacing the README as the place to learn.
- A node reference **generated from the code**, so it never drifts from what the nodes do.
- A licence that keeps the project open while requiring forks to credit it.
- A short README that points to the site.
- Automatic deployment to GitHub Pages.

## Non-goals

- No blog, changelog page or news section (GitHub releases cover it).
- English only; no translations.
- No versioned docs (one version: the latest release).
- No live online demo of the editor (it needs a backend).
- No change to the app itself, except metadata (licence fields). The only CI changes are the site
  workflow and the release job of `desktop.yml` (below).
- No new desktop platforms: the release attaches what `desktop.yml` builds today (macOS Intel).

## Anti-goals (failure even if it works)

- Marketing claims the code does not back. Every claim on the landing page must be true of the
  release the site goes live with (0.4.0, see *Version*); comparisons with Node-RED stay factual and respectful, no use of Node-RED's logo
  or branding.
- Documentation that drifts from the code: the node reference is generated, never hand-written.
- A landing page that looks like a generic docs template — it would contradict claim 1.
- Content copied verbatim from the README without being reorganised for a reader.

## Approaches considered

| Option | Trade-off |
|---|---|
| **A. Astro + Starlight** in `site/` *(chosen)* | Fully custom landing page (can use Svelte components) plus a polished docs theme with search. Adds a second JS build, but Node is already a project requirement. |
| B. MkDocs Material | Consistent with "all Python", excellent docs, but a truly custom landing page is awkward — and the landing page is where the UI claim is proven. |
| C. Hand-made Svelte landing + MkDocs | Full freedom on the landing, but two sites and two themes to keep consistent. |

The user chose **A**.

## Decisions

### Version documented

The site describes what is on `develop` today, and goes live with the **0.4.0** release (the first
deploy happens when 0.4.0 is merged to `main` and tagged). `develop` is far ahead of v0.3.0 (the
universal Chart work among others); documenting 0.3.0 would mean rewriting right after.

### Tooling and location

- Astro with the Starlight integration, in a new top-level `site/` folder, with its own
  `package.json`. Svelte components allowed in the landing page via `@astrojs/svelte`.
- Visual identity reuses the app's design tokens (`frontend/src/app.css`): Inter / JetBrains Mono,
  accent `#3b7bff`, radii, light and dark themes. Starlight's theme variables are mapped onto them so
  the docs and the landing page look like the same product as the app. The banner
  `docs/assets/bluenode-banner.svg` is the starting point for the logo.
- Light and dark mode on the whole site, following the system by default.

### Landing page (`/`)

Custom Astro page (not Starlight's splash template), in this order:

1. **Hero**: one-line pitch, short subtitle, a large animated capture of the editor (looping video
   or GIF, with a still fallback), the command
   `docker run -p 1890:1890 ghcr.io/xninety9/bluenode` with a copy button (the image is already
   published by `ci.yml` on `main` and `v*` tags; the GHCR package must be made **public** before the site goes live — it was private on 2026-12-01), buttons
   *Get started* and *GitHub*.
2. **Five feature blocks**, one per selling point, each with a visual:
   - Modern UI: editor and dashboard side by side, light/dark.
   - 100 % Python: a complete node in ~15 lines (class, Pydantic `Config`, `on_message`) next to
     the form BlueNode generates from it. The snippet must be a real node that runs.
   - Node Studio: capture of the Studio (Monaco, live form, test bench).
   - Dashboard: capture of a dashboard with widgets and charts.
   - MCP: a prompt on the left, the resulting flow on the right.
3. **"Coming from Node-RED?"**: flow import, same message conventions (`msg.payload`, `topic`),
   what is different. Links to the migration guide.
4. **Three calls to action**, one per audience: *Get started* (install), *Write a node*,
   *Contribute*.
5. Footer: licence, GitHub, docs links.

### Documentation (Starlight)

Docs pages are served at the site root by Starlight (`/BlueNode/getting-started/…`,
`/BlueNode/reference/…`), with the custom landing page at `/BlueNode/`. No `/docs/` prefix.

- **Getting started**: Install (Docker image, Docker Compose with Mosquitto, without Docker,
  desktop app — "experimental", download from the latest GitHub release), *Your first flow* — a
  step-by-step tutorial from an empty project to a working flow with a dashboard widget.
- **Guides**: Dashboard, Charts, Subflows, Variables (Env node), Server nodes, Apple Home,
  AI and MCP, Migrating from Node-RED, Security and access.
- **Writing nodes**: Node Studio, Writing a node by hand, The `Node` API, Widgets, Packs and
  Manage palette, Testing nodes.
- **Node reference**: generated (below).
- **Contributing**: Architecture overview, Running tests, Git flow and releases.

The README content is the source material; it is reorganised and rewritten per page, not pasted.

### Generated node reference

- A Python script in `backend/scripts/` loads `default_registry()` and writes one Markdown page per
  built-in node (title, category, help text from `Node.help_text()`, config fields with type,
  default and hint, ports) plus an index per category, into `site/src/content/docs/reference/`.
- Generated pages are **not committed** (git-ignored); the site build runs the script first
  (`uv run` from `backend/`).
- Built-in nodes only, **including** the subflow In/Out port nodes (`subflows.PORT_NODES`);
  entries whose registry source is `"plugin"` (packs installed in the developer's environment) are
  skipped so they never leak into the build.

### Screenshots and captures

- Taken from the `examples/home` project running locally, in light and dark.
- Stored in `site/src/assets/` (optimised by Astro).
- The builder decides whether to automate captures with a script; if automated, the script lives in
  `site/scripts/` and is documented.

### Licence

- **Apache License 2.0**, with a `NOTICE` file crediting the original work
  ("BlueNode — Copyright 2026 X99 and contributors", project URL). Apache-2.0 §4 requires
  redistributions and forks to keep the `NOTICE` and to mark modified files.
- Files: `LICENSE` (full text), `NOTICE` at the repo root; `license = "Apache-2.0"` in
  `backend/pyproject.toml`; `"license": "Apache-2.0"` in `frontend/package.json` and
  `site/package.json`. The cahier des charges' "Licence: à décider" row is updated.
- Licence shown in the README and the site footer.

### README

Rewritten short: banner, pitch, the five selling points in one line each, quickstart
(Docker + without Docker), links to the site's docs, licence. Everything else moves to the site.

### Deployment

- A new GitHub Actions workflow builds the site (generating the node reference first) and deploys to
  **GitHub Pages** (`https://xninety9.github.io/BlueNode/`, so Astro's `base` is `/BlueNode`).
- Deploys on push to `main` and on `v*` tags (the site documents the released version). On pull
  requests and `develop`, the site is built but not deployed, so a broken build is caught early.
- The repository's homepage URL is set to the site once it is live (manual step for the user).

### Releases with assets

Today `desktop.yml` builds on `v*` tags but only uploads Actions artifacts (expiring, login needed);
the 0.3.0 macOS zip was attached by hand. Change:

- On `v*` tags, after the build matrix succeeds, a release job creates the GitHub release for the tag
  if it does not exist (title `BlueNode X.Y.Z`, notes generated by GitHub from the merged PRs/commits
  since the previous tag) and attaches every desktop zip plus a `SHA256SUMS` file. Re-running on an
  existing release replaces the assets (`--clobber`), so a failed run can be retried.
- `workflow_dispatch` runs keep producing Actions artifacts only (no release).
- The release notes mention the Docker image tag (`ghcr.io/xninety9/bluenode:X.Y.Z`).
- The Install page links to `releases/latest`.

## Left to the builder

- Exact wording of pitch and copy (respecting the anti-goals).
- Page-level layout details, animations, component breakdown.
- Whether to automate screenshots.
- Which real node to show in the "100 % Python" snippet.
- Search configuration (Starlight's built-in Pagefind is fine).
