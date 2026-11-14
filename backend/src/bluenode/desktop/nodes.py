"""Nodes of the desktop app: they talk to the computer BlueNode runs on.

They are registered only by `bluenode-desktop` (a server has no screen); a flow using them
still loads on a server, where they show "desktop app only".
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, field_validator

from ..jsonutil import dumps
from ..node import Msg, Node, SendFn
from .system import MAX_PENDING_NOTIFICATIONS, DesktopSystem, Shortcut, system_of

MAX_BUTTONS = 3
MAX_BUTTON_LABEL = 40


def as_text(value: Any) -> str:
    """A payload as text: strings as is, bytes decoded, None empty, anything else as JSON."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bytes | bytearray):
        return bytes(value).decode("utf-8", errors="replace")
    return dumps(value)


class _DesktopNode(Node):
    @property
    def system(self) -> DesktopSystem:
        return system_of(self._rt)


# =========================================================================== Hotkey


class Hotkey(_DesktopNode):
    """Starts a flow when a global keyboard shortcut is pressed.

    The shortcut works in any application, even when the BlueNode window is closed (the app keeps
    running in the system tray).

    ### Outputs
    - **Output** — one message per key press: `payload` is the shortcut (e.g. `Ctrl+Alt+B`) and
      `topic` is the node's name.

    ### Configuration
    - **Shortcut** — modifiers and one key joined by `+`, e.g. `Ctrl+Alt+B`, `Super+Shift+F5`,
      `Ctrl+Space`. Modifiers: `Ctrl`, `Alt`, `Shift`, `Super` (also `Cmd` / `Win`). Keys: a letter,
      a digit, `F1`–`F24`, `Space`, `Enter`, `Tab`, `Esc`, `Backspace`, `Delete`, `Insert`, `Home`,
      `End`, `PageUp`, `PageDown`, arrows (`Up`…), `Print`, `Pause`. At least one modifier is
      required, except for function keys. Default `Ctrl+Alt+B`.
    - **Description** — what the shortcut does, shown by the system's shortcut settings.
      Default: `BlueNode: ` followed by the shortcut.

    ### Details
    - **Linux** uses the desktop's *GlobalShortcuts* portal (KDE, GNOME 48 and later, Hyprland…).
      KDE and GNOME ask once to confirm the shortcut. **Hyprland** does not assign keys itself:
      the status under the node gives the name to bind, e.g. for `Ctrl+Alt+B`, in `hyprland.conf`:
      `bind = CTRL ALT, B, global, dev.bluenode.BlueNode:ctrl-alt-b`, or with a Lua config:
      `hl.bind("CTRL + ALT + B", hl.dsp.global("dev.bluenode.BlueNode:ctrl-alt-b"))`.
      The status turns green at the first key press.
    - **macOS** asks to allow BlueNode in *System Settings › Privacy & Security › Accessibility*
      the first time; the status says so until it is allowed.
    - Several Hotkey nodes may use the same shortcut: each one fires.
    - Status: yellow `registering…`, green with the key when active, yellow with an
      instruction when something is left to do, red when shortcuts are not available.
    """

    type = "desktop-hotkey"
    label = "Hotkey"
    category = "desktop"
    icon = "keyboard"
    inputs = 0
    outputs = 1

    class Config(Node.Config):
        shortcut: str = Field(default="Ctrl+Alt+B", title="Shortcut")
        description: str = Field(default="", title="Description", max_length=200)

        @field_validator("shortcut")
        @classmethod
        def _check(cls, value: str) -> str:
            return Shortcut.parse(value).label

    _reg: Any = None

    async def on_start(self) -> None:
        shortcut = Shortcut.parse(self.config.shortcut)
        self._reg = self.system.hotkeys.register(shortcut, self.config.description, self._pressed, self.status)

    def _pressed(self) -> None:
        if self._reg is None:  # stopped meanwhile
            return
        self.create_task(self.send(self.new_message(self.config.shortcut, self.config.name, shortcut=self.config.shortcut)))

    async def on_stop(self) -> None:
        if self._reg is not None:
            self.system.hotkeys.unregister(self._reg)
            self._reg = None


# ====================================================================== Notification


class Notify(_DesktopNode):
    """Shows a desktop notification.

    ### Inputs
    - **Input** — `payload` is the text of the notification. Text is shown as is; numbers, lists
      and objects as JSON. `msg.title` (or the **Title** setting) is its title.

    ### Outputs
    - **Output** — when the notification is clicked or one of its buttons is pressed: the
      incoming message, with `payload` and `action` set to the button's label (`click` for a
      click on the notification itself) and `button` to the button's index (`0`, `1`… or `null`).

    ### Configuration
    - **Title** — title of the notification. Empty (default): `msg.title`, else `msg.topic`,
      else `BlueNode`.
    - **Buttons** — up to 3 button labels separated by commas, e.g. `Snooze, Done`. Empty by default.
    - **Urgency** — `low`, `normal` (default) or `critical`. Critical notifications usually stay
      until dismissed.
    - **Timeout** — seconds before the notification disappears; `0` (default) lets the system decide.

    ### Details
    - **Linux** uses the notification service of the desktop (mako, dunst, swaync, GNOME, KDE…);
      buttons and clicks need a service that supports actions.
    - **macOS** shows the notification without buttons, and clicks are not reported.
    - A failure (no notification service…) is an error that a Catch node can handle.
    - Clicks are reported while the node runs: after a redeploy, older notifications no longer answer.
    """

    type = "desktop-notify"
    label = "Notification"
    category = "desktop"
    icon = "bell"
    inputs = 1
    outputs = 1

    class Config(Node.Config):
        title: str = Field(default="", title="Title", max_length=200)
        buttons: str = Field(default="", title="Buttons")
        urgency: Literal["low", "normal", "critical"] = Field(default="normal", title="Urgency")
        timeout: float = Field(default=0, ge=0, le=3600, title="Timeout")

        @field_validator("buttons")
        @classmethod
        def _check_buttons(cls, value: str) -> str:
            labels = button_labels(value)
            if len(labels) > MAX_BUTTONS:
                raise ValueError(f"at most {MAX_BUTTONS} buttons")
            if any(len(label) > MAX_BUTTON_LABEL for label in labels):
                raise ValueError(f"a button label has at most {MAX_BUTTON_LABEL} characters")
            return value

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._callbacks: list[Any] = []  # click handlers of the notifications shown
        self._running = True

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        title = self.config.title or msg.get("title") or msg.get("topic") or "BlueNode"
        buttons = button_labels(self.config.buttons)

        def clicked(key: str) -> None:
            if not self._running:  # an old notification clicked after a redeploy
                return
            index = int(key) if key.isascii() and key.isdigit() and int(key) < len(buttons) else None
            action = buttons[index] if index is not None else "click"
            self.create_task(send({**msg, "payload": action, "action": action, "button": index}))

        await self.system.notify(
            as_text(title), as_text(msg.get("payload")), buttons, self.config.urgency, self.config.timeout, clicked
        )
        self._callbacks.append(clicked)
        del self._callbacks[:-MAX_PENDING_NOTIFICATIONS]

    async def on_start(self) -> None:
        self._running = True

    async def on_stop(self) -> None:
        self._running = False
        for cb in self._callbacks:
            self.system.forget(cb)
        self._callbacks.clear()


def button_labels(text: str) -> list[str]:
    return [b.strip() for b in text.split(",") if b.strip()]


# ========================================================================= Clipboard


class Clipboard(_DesktopNode):
    """Writes the incoming payload to the clipboard, or reads the clipboard into the message.

    ### Inputs
    - **Input** — in `write` mode, `payload` is the text to copy: text as is, numbers, lists and
      objects as JSON, `null` empties the clipboard. In `read` mode, any message.

    ### Outputs
    - **Output** — the message, passed on after the clipboard is written; in `read` mode with
      `payload` set to the text of the clipboard (empty when it holds no text).

    ### Configuration
    - **Mode** — `write` (default) copies the payload; `read` reads the clipboard.

    ### Details
    - Text only: images and files on the clipboard read as empty text.
    - **Linux** needs `wl-clipboard` on Wayland, `xclip` on X11. **macOS** uses `pbcopy` / `pbpaste`.
    - A failure (tool missing…) is an error that a Catch node can handle.
    """

    type = "desktop-clipboard"
    label = "Clipboard"
    category = "desktop"
    icon = "clipboard"
    inputs = 1
    outputs = 1

    class Config(Node.Config):
        mode: Literal["write", "read"] = Field(default="write", title="Mode")

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        clipboard = self.system.clipboard()
        if self.config.mode == "write":
            await clipboard.write(as_text(msg.get("payload")))
            await send(msg)
        else:
            await send({**msg, "payload": await clipboard.read()})


class ClipboardWatch(_DesktopNode):
    """Sends a message each time text is copied to the clipboard.

    ### Outputs
    - **Output** — `payload` is the new text of the clipboard; `topic` is the node's name.

    ### Configuration
    - **Ignore empty** — do not send when the clipboard is emptied or holds no text (images…).
      On by default.

    ### Details
    - What the clipboard holds when the flow starts is not sent: only changes.
    - Copying the same text again is not a change.
    - A Clipboard node writing what this node sends would loop: changing the text breaks the loop.
    - **Linux** needs `wl-clipboard` on Wayland (changes are reported at once) or `xclip` on X11
      (checked twice a second). **macOS** checks twice a second.
    - Status: green `watching`, red when the clipboard is not available.
    """

    type = "desktop-clipboard-watch"
    label = "Clipboard watch"
    category = "desktop"
    icon = "clipboard-list"
    inputs = 0
    outputs = 1

    class Config(Node.Config):
        ignore_empty: bool = Field(default=True, title="Ignore empty")

    _clipboard: Any = None

    async def on_start(self) -> None:
        try:
            self._clipboard = self.system.clipboard()
        except RuntimeError as e:
            self.status("red", str(e))
            return
        self._clipboard.watch(self._changed)
        self.status("green", "watching")

    def _changed(self, text: str) -> None:
        if self._clipboard is None:  # stopped meanwhile
            return
        if text or not self.config.ignore_empty:
            self.create_task(self.send(self.new_message(text, self.config.name)))

    async def on_stop(self) -> None:
        if self._clipboard is not None:
            await self._clipboard.unwatch(self._changed)
            self._clipboard = None


NODES: list[type[Node]] = [Hotkey, Notify, Clipboard, ClipboardWatch]
