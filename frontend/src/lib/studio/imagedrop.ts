// An image dropped on the widget editor becomes part of the widget file: one file per widget.

const RASTER = new Set(['image/png', 'image/jpeg', 'image/gif', 'image/webp']);

const escapeAttr = (s: string) => s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');

function base64(bytes: Uint8Array): string {
  let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

/** SVG: its markup (so each shape can be styled and clicked); PNG/JPEG/GIF/WebP: an <img> with a data URL. */
export async function imageToSnippet(file: File): Promise<string> {
  if (file.type === 'image/svg+xml' || file.name.toLowerCase().endsWith('.svg')) {
    const text = await file.text();
    const start = text.search(/<svg[\s>/]/i);
    return (start >= 0 ? text.slice(start) : text).trim();
  }
  if (RASTER.has(file.type)) {
    const bytes = new Uint8Array(await file.arrayBuffer());
    return `<img src="data:${file.type};base64,${base64(bytes)}" alt="${escapeAttr(file.name)}">`;
  }
  throw new Error(`${file.name}: only SVG, PNG, JPEG, GIF and WebP images can be dropped here`);
}
