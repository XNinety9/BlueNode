# Voice pack, and pack dependencies in the desktop app — design

Date: 2026-11-24. Status: approved by the user (2026-11-24).

## Intent

The four voice nodes (Microphone, Speech to text, Text to speech, Voice activity) were written into
BlueNode's core (`backend/src/bluenode/desktop/voice.py`, branch `feature/voice-nodes`, uncommitted). They
pull faster-whisper (≈ 375 MB with onnxruntime, ctranslate2, av, numpy) that most users never need. The
user wants them in **their own repository**, installed like any pack (Manage palette › Install from git),
with **their dependencies installed by BlueNode itself** — and wants that to work in the **packaged desktop
app** (PyInstaller) too, which today refuses to install a pack's dependencies.

## Goals

- `bluenode-voice`: a separate git repository, same layout as `bluenode-apple-home`, holding the four nodes
  as they are on `feature/voice-nodes` after the review fixes (cached Whisper model, numpy VAD with minimum
  silence, system-voice TTS, `Local device` setting, numpy samples handed to Whisper).
- Its `requirements.txt` lists `faster-whisper`, `numpy`, `sounddevice`; BlueNode installs them.
- BlueNode's core loses the voice code and the `voice` extra.
- The packaged desktop app installs a pack's dependencies (any pack, not only voice), with a uv binary it
  ships and a Python that uv downloads the first time it is needed, resolved against the packages the app
  bundles.

## Non-goals

- Installing system libraries (PortAudio, espeak-ng, CUDA). pip cannot; the nodes say what is missing.
- Downloading Whisper models ahead of time (faster-whisper does it on first use, from Hugging Face).
- Building packages from source (`--only-binary :all:` stays).
- Linux and Windows desktop builds in CI (CI builds macOS Intel only today; the code must work on all three,
  the build of the others is not part of this work).

## Anti-goals

- A pack's dependency replacing a package the app bundles (two pydantic, two numpy in one process).
- The desktop app reaching the network outside a pack install (the Python download happens during the
  first install that needs it, never at start-up or for a pack without dependencies).
- A pack without `requirements.txt` behaving any differently than today.

## Approaches (for the desktop app)

- **A. Ship uv inside the app — chosen.** The uv binary (≈ 35 MB, from the `uv` PyPI package at build time)
  goes into the bundle, with the list of bundled packages frozen at build time. Cost: +35 MB per build.
  uv needs a Python interpreter even to resolve (checked: `--python-version`/`--python-platform` alone fail
  with "No interpreter found"), and the frozen app is not one. Sub-choices:
  - **A1. uv downloads a Python the first time it is needed — chosen by the user.** ≈ 30 MB download,
    105 MB on disk, in BlueNode's data folder; standard uv feature; the app does not grow.
  - A2. Ship that Python in the app: offline from the start, +≈ 40 MB per build for a feature most users
    never use. Rejected by the user.
  - Make the frozen binary answer uv's interpreter probe: breaks with uv versions. Rejected.
  - Our own resolver and wheel installer: too large. Rejected.
- **B. Download uv on first need** (GitHub release, pinned checksum). Lighter app, but a network dependency,
  verification code, and a second way to fail. Rejected.
- **C. Ship a full Python next to the app and use pip.** Much heavier, brings nothing since only wheels are
  installed. Rejected.

## Spike result (2026-11-24)

A throwaway PyInstaller build with the real spec's Analysis (clean environment: `desktop` extra only, so
nothing of faster-whisper bundled) and a folder installed by
`uv pip install --target D --python-version 3.13 --python-platform x86_64-manylinux_2_28 --only-binary :all:
faster-whisper sounddevice numpy`, appended to `sys.path`: numpy, onnxruntime (silero VAD), ctranslate2,
av and sounddevice (system PortAudio) all load from `D`, and Whisper `tiny` transcribes. The frozen app's
`importlib.metadata` sees only 10 of ≈ 60 bundled distributions (PyInstaller keeps few `.dist-info`), so
constraints computed at run time would miss most of them. A second check with uv deprived of any Python
(empty PATH, no managed Python, downloads off): `uv pip install` and `uv pip compile` both fail with "No
interpreter found"; `uv python install 3.13` gets one (105 MB on disk).

## Part 1 — the `bluenode-voice` repository

- Location `~/Projects/bluenode-voice`, layout copied from `bluenode-apple-home`:
  - `voice_nodes.py` at the root: the four node classes (the node file BlueNode loads).
  - `bluenode_voice/` package: the helpers (`_wav_bytes`, `_pcm_from_wav`, `_whisper_audio`, `_play_wav`,
    `_speech_segments`, `_local_tts_command`, `_voice_import`).
  - `requirements.txt`: `faster-whisper>=1.1`, `numpy>=2`, `sounddevice>=0.5`.
  - `pyproject.toml` for development only (`package = false`, dev group with `bluenode` editable from
    `../BlueNode/backend`, pytest), `uv.lock`, `.gitignore`, `README.md`, `tests/`, `examples/voice.yaml`.
- **Types and category (my call)**: types become `voice-microphone`, `voice-speech-to-text`,
  `voice-text-to-speech`, `voice-activity`; category `voice`. They are no longer desktop-only nodes: on a
  server (Docker) speech to text, text to speech (remote or espeak-ng) and voice activity are useful;
  the microphone records from the server's sound device. Nothing used the `desktop-*` types yet.
- Imports from BlueNode: `bluenode.node` (Msg, Node, SendFn) and `bluenode.desktop.system` (`run`,
  `DesktopError`) — both import with BlueNode's base dependencies only.
- The error for a missing dependency says the pack's dependencies are not installed (Manage palette ›
  Retry), not "sync the voice extra".
- Tests: the 36 tests of `tests/desktop/test_voice_nodes.py`, moved; plus `tests/test_as_pack.py` like
  apple-home's (installs the repository as a pack through the server, network-marked).
- Example flow `examples/voice.yaml`: inject → microphone → voice activity → speech to text → debug, and
  inject "Bonjour" → text to speech.
- README: install from git, the system libraries (PortAudio, espeak-ng on Linux), the first Whisper
  download, CPU vs CUDA.
- Git: local repository with its first commits. Creating the GitHub repository and pushing is left to the
  user's go-ahead (outward-facing).

## Part 2 — BlueNode core cleanup (branch `feature/voice-nodes`, renamed `feature/voice-pack`)

- Remove `desktop/voice.py`, the import and the four entries of `desktop/nodes.py` `NODES`, the `voice`
  extra in `pyproject.toml` (`uv lock`), `tests/desktop/test_voice_nodes.py`, the four rows and the voice
  paragraph of the README desktop table. The README gets one line pointing to `bluenode-voice` in the
  packs section.
- The uncommitted example-project files (`examples/home/...`) are not part of this work and stay untouched.

## Part 3 — pack dependencies in the desktop app (BlueNode, branch `feature/frozen-pack-deps`)

- **Build** (`desktop/bluenode.spec`, CI `--with uv`):
  - the uv binary (`uv.find_uv_bin()`) goes into the bundle at `_internal/uv/uv[.exe]`;
  - `bundled-packages.txt` (`name==version` of every distribution of the build environment, from
    `importlib.metadata` at build time, names canonicalised) goes into the bundle.
  - `bundled-packages.txt` lists only the distributions the app really bundles: those owning a top-level
    module PyInstaller collected (`importlib.metadata.packages_distributions()` over the collected module
    names), not the build tools (pyinstaller, pillow, uv…), so a pack may still install those.
- **Run time** (`palette/deps.py`), frozen only:
  - installer = the bundled uv, with `UV_PYTHON_INSTALL_DIR=<data dir>/uv/python`,
    `UV_CACHE_DIR=<data dir>/uv/cache`, `UV_PYTHON_DOWNLOADS=automatic`, no uv config file read
    (`UV_NO_CONFIG=1`); `<data dir>` is the desktop app's per-user folder (`bluenode.desktop.data_dir()`, e.g. `~/.local/share/bluenode` on Linux);
  - command `uv pip install --target <dir> --python <request> --only-binary :all: -c <constraints>
    -r <requirements>`, where `<request>` pins the frozen app's version **and architecture**, e.g.
    `cpython-3.13-macos-x86_64-none`, `cpython-3.13-linux-x86_64-gnu`, `cpython-3.13-windows-x86_64-none`
    (from `sys.version_info` and `platform.machine()`: an Intel app under Rosetta must get x86_64 wheels);
    uv downloads that Python on the first install that needs it and reuses it afterwards;
  - `UV_PYTHON_PREFERENCE=system`: a Python of the machine matching the request (same 3.13, same
    architecture) is used as is and nothing is downloaded; otherwise uv downloads its own (most often on
    Windows and macOS, sometimes on Linux). A system Python of another version is never used: compiled
    wheels are built per Python version;
  - musl Linux or an unknown architecture → refused with a plain message;
  - no network on the first install → the pack's usual failure (problem in the preview, or "failed —
    <reason>" with Retry at start-up); the message says the first install also downloads Python;
  - constraints = `bundled-packages.txt` plus the other packs' deps folders (as today), instead of
    `importlib.metadata` on `sys.path`.
  - Not frozen: unchanged (uv on the PATH with `--python sys.executable`, else pip).
- **Known limit (accepted, documented)**: PyInstaller bundles only the parts of a package the app imports.
  A pack's dependency pinned to a bundled package gets the bundled copy (it comes first on the path); a pack
  using a part of that package the app never imports fails with an ImportError. The packs documentation
  says so.
- The deps folder tag stays `platform_tag()`; a project copied between the Python app and the desktop app
  on the same machine shares it (same interpreter version and platform).
- **Timeout (my call)**: `INSTALL_TIMEOUT` goes from 300 s to 900 s (faster-whisper ≈ 375 MB).
- **CI smoke test**: the frozen app, with no Python on its PATH, installs a tiny pure-Python pack
  dependency from a local wheel (`--find-links` test hook) and loads a node using it (the Python download is
  part of the test, so the job needs network; uv's download cache is kept between runs).
- **First step of the Part 3 plan**: repeat the spike end to end from the frozen app itself on this machine
  with an empty PATH (bundled uv, managed Python download, faster-whisper installed and transcribing).

## Testing

- Part 1: the moved unit tests; the as-a-pack test.
- Part 3: unit tests of the command (frozen flag and platforms monkeypatched), the Python request mapping,
  the environment given to uv, the constraints read from `bundled-packages.txt`; the CI smoke test; by hand: the user builds the app, installs
  `bluenode-voice` from Manage palette, runs the example flow.

## Order

Part 1 and Part 2 together (the move), then Part 3. Each gets its own plan.

## Left to the builder

- Wording of messages and README text.
- How the spec finds the uv binary when `uv` is not importable at build time (fail the build with a clear
  message).
