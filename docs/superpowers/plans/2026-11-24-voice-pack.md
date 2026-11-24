# Voice pack (Parts 1 and 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the four voice nodes leave BlueNode's core for a new `bluenode-voice` repository that installs as a pack, with BlueNode installing faster-whisper, numpy and sounddevice from its `requirements.txt`.

**Architecture:** the repository copies `bluenode-apple-home`'s layout: one node file at the root (`voice_nodes.py`), one helper package (`bluenode_voice/`), a `requirements.txt`, a development-only `pyproject.toml`. BlueNode gains a `voice` palette category and loses `desktop/voice.py`, its tests, the `voice` extra and the README rows; nothing else in the core changes (pack dependencies already exist).

**Tech Stack:** Python 3.13, uv, pytest + pytest-asyncio, numpy, sounddevice, faster-whisper; Svelte (one category entry).

**Spec:** `docs/superpowers/specs/2026-11-24-voice-pack-design.md` (Parts 1 and 2).

## Global Constraints

- Source of the nodes: `backend/src/bluenode/desktop/voice.py` and `backend/tests/desktop/test_voice_nodes.py` as they are in the BlueNode working tree now (uncommitted, review fixes included). Copy them before Task 4 deletes them.
- Repository: `/home/x99/Projects/bluenode-voice`, branch `main`, no remote (creating the GitHub repository and pushing waits for the user).
- Types: `voice-microphone`, `voice-speech-to-text`, `voice-text-to-speech`, `voice-activity`; category `voice` for all four.
- Labels, icons, config fields and defaults unchanged from `voice.py` (`mic`, `audio-lines`, `volume-2`, `mic-vocal`).
- `requirements.txt`, exactly: `faster-whisper>=1.1`, `numpy>=2`, `sounddevice>=0.5` (one per line, this order).
- Pack imports from BlueNode only `bluenode.node` (`Msg`, `Node`, `SendFn`) and `bluenode.desktop.system` (`run`, `DesktopError`).
- Missing-dependency error: `"<module> is not installed: the voice pack's dependencies are missing (Manage palette › Packs › Retry)"`; PortAudio missing: `"<module> cannot load: <error> (install PortAudio)"`.
- BlueNode work happens on branch `feature/voice-pack` (renamed from `feature/voice-nodes`); the uncommitted `examples/home/…` changes are never staged.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- Pack installed on a server where `bluenode.desktop.system` is importable but not the `desktop` extra (no pywebview, no dbus-fast): the node file must still load → Task 3 test `test_node_file_imports_without_desktop_extra`.
- Pack installed but its dependencies failed (no numpy): the palette still lists the four types and a message triggers the Retry wording, not a crash at import → Task 2 test `test_missing_dependency_message`.
- A flow saved with an API key: the key goes to `secrets.yaml`, not the flow file (format `password` kept through the move) → Task 2 test `test_api_keys_are_secrets` (moved).
- The pack's helper package name must not clash with an importable module → Task 3 as-a-pack test asserts `p["package"] == "bluenode_voice"` and `p["ok"]`.
- Old core tests referring to `desktop-*` voice types must not linger → Task 4 step greps for them.

---

### Task 1: `voice` palette category in BlueNode

**Files:**
- Modify: `backend/src/bluenode/node.py:43` (`Category` Literal: add `"voice"` after `"desktop"`)
- Modify: `frontend/src/lib/catalog.svelte.ts` (`Category` type and `categories` list: `{ id: 'voice', label: 'Voice' }` after `desktop`)
- Test: `backend/tests/test_node_contract.py`

**Interfaces:**
- Produces: category id `"voice"` accepted by `Node.category` and shown as **Voice** in the palette.

- [ ] **Step 1: Rename the branch** — `git branch -m feature/voice-nodes feature/voice-pack`; `git branch --show-current` prints `feature/voice-pack`.
- [ ] **Step 2: Write the failing test** in `test_node_contract.py`, next to the `home` assertion:

```python
def test_voice_category_exists():
    from bluenode.node import Category
    assert "voice" in typing.get_args(Category)
```

- [ ] **Step 3: Run it** — `cd backend && uv run pytest tests/test_node_contract.py -q -k voice` → FAIL.
- [ ] **Step 4: Add `"voice"`** to the Literal and to both lists in `catalog.svelte.ts`.
- [ ] **Step 5: Run** `uv run pytest tests/test_node_contract.py -q` → PASS; `cd ../frontend && npm run check && npx vitest run` → no new error.
- [ ] **Step 6: Commit** `backend/src/bluenode/node.py backend/tests/test_node_contract.py frontend/src/lib/catalog.svelte.ts` — `Palette: a Voice category, for the voice pack`.

### Task 2: the `bluenode-voice` repository with the nodes and their unit tests

**Files:**
- Create: `/home/x99/Projects/bluenode-voice/` with `pyproject.toml`, `requirements.txt`, `.gitignore`, `voice_nodes.py`, `bluenode_voice/__init__.py`, `bluenode_voice/audio.py`, `tests/test_voice_nodes.py`
- Source: BlueNode `backend/src/bluenode/desktop/voice.py`, `backend/tests/desktop/test_voice_nodes.py`

**Interfaces:**
- Consumes: category `"voice"` (Task 1).
- Produces:
  - `bluenode_voice/audio.py`: `voice_import(name: str) -> Any`, `bytes_payload(msg: Msg) -> tuple[bytes, str]`, `wav_bytes(pcm, sample_rate: int) -> bytes`, `pcm_from_wav(data: bytes) -> tuple[ndarray, int]`, `whisper_audio(data: bytes) -> ndarray`, `play_wav(data: bytes) -> None`, `speech_segments(pcm, rate, frame_ms, threshold_db, min_speech_ms, min_silence_ms) -> list[tuple[int, int]]`, `local_tts_command(voice, language, rate, out) -> tuple[list[str], dict[str, str]]`, `WHISPER_RATE = 16000` — the `_`-prefixed helpers of `voice.py`, renamed without the underscore (public within the pack), same bodies.
  - `voice_nodes.py`: classes `Microphone`, `SpeechToText`, `TextToSpeech`, `VoiceActivity`; `NODES = [Microphone, SpeechToText, TextToSpeech, VoiceActivity]`.

- [ ] **Step 1: Scaffold** — `git init -b main`; `pyproject.toml` copied from `bluenode-apple-home/pyproject.toml` with `name = "bluenode-voice"`, description `"Voice nodes for BlueNode: microphone, speech to text, text to speech, voice activity"`, dev group `bluenode` (editable `../BlueNode/backend`), `faster-whisper>=1.1`, `numpy>=2`, `sounddevice>=0.5`, `pytest>=9`, `pytest-asyncio>=1.5`, same pytest options and `network` marker; `.gitignore` copied from apple-home; `requirements.txt` per Global Constraints. `uv sync` succeeds.
- [ ] **Step 2: Move the tests** — copy `test_voice_nodes.py` to `tests/`, then edit: import from `voice_nodes` and `bluenode_voice import audio`; `voice.<helper>` → `audio.<helper>`; monkeypatch targets (`sys`, `shutil`, `run`, `httpx`) on the module that uses them (`audio` for `sys`/`shutil` in `local_tts_command`, `voice_nodes` for `run` and `httpx`); `NODES` from `voice_nodes`; metadata test asserts `cls.category == "voice"` and `cls.type.startswith("voice-")`. Add:

```python
def test_missing_dependency_message(monkeypatch):
    monkeypatch.setitem(sys.modules, "faster_whisper", None)  # import fails
    with pytest.raises(RuntimeError, match=r"faster_whisper is not installed: the voice pack's dependencies are missing \(Manage palette › Packs › Retry\)"):
        audio.voice_import("faster_whisper")
```

- [ ] **Step 3: Run** `uv run pytest -q` → FAIL (modules missing).
- [ ] **Step 4: Write `bluenode_voice/audio.py` and `voice_nodes.py`** from `voice.py`: helpers to `audio.py`, nodes to `voice_nodes.py`, types and category per Global Constraints, error messages per Global Constraints, module docstrings saying it is the BlueNode voice pack. `bluenode_voice/__init__.py` holds a one-line docstring only.
- [ ] **Step 5: Run** `uv run pytest -q` → all pass (37 tests: the 36 moved plus the new one).
- [ ] **Step 6: Commit** everything — `Voice nodes for BlueNode, as a pack`.

### Task 3: installs as a pack; example flow and README

**Files:**
- Create: `tests/test_as_pack.py`, `examples/voice.yaml`, `README.md`

**Interfaces:**
- Consumes: Task 2's files; BlueNode's `/api/palette/install/git/preview`, `/api/palette/install/git`, `/api/node-types`.

- [ ] **Step 1: Write `tests/test_as_pack.py`** from apple-home's (same `as_on_a_server` fixture with this repo's module names `voice_nodes`, `bluenode_voice`; same network marks) asserting: `p["ok"]`, `p["requirements"] == ["faster-whisper>=1.1", "numpy>=2", "sounddevice>=0.5"]`, `p["package"] == "bluenode_voice"`, files `["voice_nodes.py"]`, after install the four types present with category `voice` and source `pack`. Add:

```python
def test_node_file_imports_without_desktop_extra(as_on_a_server, monkeypatch):
    for name in ("webview", "dbus_fast", "numpy", "sounddevice", "faster_whisper"):
        monkeypatch.setitem(sys.modules, name, None)
    sys.path.append(str(REPO))
    import voice_nodes
    assert {c.type for c in voice_nodes.NODES} == {"voice-microphone", "voice-speech-to-text", "voice-text-to-speech", "voice-activity"}
```

- [ ] **Step 2: Run** `uv run pytest -q` (network) → the as-a-pack test fails on the uncommitted files (preview reads the commit): commit first, then PASS. Second test PASS.
- [ ] **Step 3: Write `examples/voice.yaml`** (format of apple-home's example, id `voice`, label `Voice`): inject `record 5 s` → `voice-microphone` → `voice-activity` (speech → `voice-speech-to-text` → debug; silence → debug); inject `Bonjour, je suis BlueNode` → `voice-text-to-speech` (mode `play`). Check it loads: `uv run python -c "import yaml; yaml.safe_load(open('examples/voice.yaml'))"`.
- [ ] **Step 4: Write `README.md`** in apple-home's style: install from git (local path works; GitHub URL to come); what it installs (≈ 375 MB the first time); system libraries (PortAudio: `portaudio` on Arch, `libportaudio2` on Debian/Ubuntu, included on macOS and Windows wheels; `espeak-ng` on Linux for local text to speech); the four nodes in one line each; first Whisper use downloads the model; `Local device` cpu / cuda (CUDA 12 cuBLAS and cuDNN); remote providers (OpenAI-compatible, key in `secrets.yaml`); the example flow; development (`uv sync`, `uv run pytest`, `BLUENODE_OFFLINE=1`).
- [ ] **Step 5: Run** `uv run pytest -q` → all pass.
- [ ] **Step 6: Commit** — `Install as a pack (tested), example flow, README`.

### Task 4: remove the voice code from BlueNode's core

**Files:**
- Delete: `backend/src/bluenode/desktop/voice.py`, `backend/tests/desktop/test_voice_nodes.py`
- Restore to `develop`'s version: `backend/src/bluenode/desktop/nodes.py`, `backend/pyproject.toml`, `backend/uv.lock`
- Modify: `README.md` (remove the four voice rows and the voice paragraph of the desktop table; add the pointer)

**Interfaces:**
- Consumes: Task 2 has copied the code (check `/home/x99/Projects/bluenode-voice/voice_nodes.py` exists before deleting).

- [ ] **Step 1: Check the restores lose nothing else** — `git diff develop -- backend/src/bluenode/desktop/nodes.py backend/pyproject.toml` shows only the voice import, the four `NODES` entries and the `voice` extra; then `git checkout develop -- backend/src/bluenode/desktop/nodes.py backend/pyproject.toml backend/uv.lock` and `rm` the two files.
- [ ] **Step 2: README** — remove the voice rows and paragraph; at the end of the **Manage palette** section's pack list add: `Packs to try: [Apple Home](https://github.com/XNinety9/bluenode-apple-home) (HomeKit); **Voice**, `bluenode-voice` (microphone, speech to text, text to speech, voice activity; its address comes once it is published).`
- [ ] **Step 3: Verify** — `grep -rn "desktop-microphone\|desktop-speech\|desktop-text-to-speech\|desktop-voice\|bluenode.desktop.voice" backend frontend/src README.md` → no output; `cd backend && uv sync --extra desktop && uv run pytest -q` → all pass (count = before minus the 36 voice tests plus Task 1's test).
- [ ] **Step 4: Commit** `README.md docs/superpowers/specs/2026-11-24-voice-pack-design.md docs/superpowers/plans/2026-11-24-voice-pack.md` (the deletions and restores leave nothing else to stage, since the voice code was never committed) — `Voice nodes move to the bluenode-voice pack; design and plan`. `git status` still shows the `examples/home/…` changes unstaged.
