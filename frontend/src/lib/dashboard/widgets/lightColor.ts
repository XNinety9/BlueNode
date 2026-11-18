// The color sent by a ui-light node is used as a CSS value, so only a hex color or a bare
// color name gets through. Anything else (url(), var(), "", non-strings...) is the off state.
const COLOR = /^#[0-9a-f]{3}([0-9a-f]{3})?$|^[a-z]+$/i;

export function lightColor(color: unknown): string | null {
  return typeof color === 'string' && COLOR.test(color) ? color : null;
}
