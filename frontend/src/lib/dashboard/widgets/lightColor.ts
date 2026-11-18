// The color sent by a ui-light node is used as a CSS value, so only a hex color or a bare
// color name gets through. Anything else (url(), var(), "", non-strings...) is the off state.
const COLOR = /^#[0-9a-f]{3}([0-9a-f]{3})?$|^[a-z]+$/i;

export function lightColor(color: unknown): string | null {
  return typeof color === 'string' && COLOR.test(color) ? color : null;
}

// The text shown under the dot, or null when there is none to show. `valueLabel` is the label
// sent with the value (undefined before any value arrived); `configLabel` is the node's Label
// setting, which the card header already shows, so the same text is not repeated under the dot.
export function bodyText(valueLabel: string | undefined, configLabel: string | undefined): string | null {
  const text = valueLabel ?? configLabel ?? 'Status';
  return text !== '' && text !== (configLabel || '') ? text : null;
}
