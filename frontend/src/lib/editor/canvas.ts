// Imperative hooks into the flow canvas, registered by FlowCanvas when it mounts.
// Lets the palette and the command palette act on the canvas without prop drilling.
export const canvas = {
  addAtCenter: (_type: string, _config?: Record<string, unknown>): void => {},
  fitView: (): void => {},
  autoLayout: (): void => {},
  focusNode: (_id: string): void => {},
  groupSelection: (): void => {},
};
