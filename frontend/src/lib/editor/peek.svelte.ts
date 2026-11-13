// Hovered-edge state. The "last message" popup is rendered outside the flow
// (fixed position, top layer) so it is never hidden behind nodes.
export const peek = $state({ edgeId: null as string | null, x: 0, y: 0 });
