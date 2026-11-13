import type { Edge, Node } from '@xyflow/svelte';

export interface BNData extends Record<string, unknown> {
  type: string;
  config: Record<string, unknown>;
}
export type BNNode = Node<BNData, 'bn'>;
export type BNEdge = Edge<Record<string, unknown>, 'pulse'>;

/** Wire format of the runtime API (see backend server.py). */
export interface ApiNode {
  id: string;
  type: string;
  x: number;
  y: number;
  config: Record<string, unknown>;
}
export interface ApiEdge {
  source: string;
  output: number;
  target: string;
}
export interface ApiTab {
  id: string;
  label: string;
  nodes: ApiNode[];
  edges: ApiEdge[];
}

export interface ApiParam {
  name: string;
  label: string;
  type: 'str' | 'num' | 'bool';
  default: string | number | boolean;
}
export interface ApiSubflow extends ApiTab {
  description: string;
  icon: string;
  params: ApiParam[];
}

export const edgeId = (source: string, output: number, target: string) => `${source}:${output}->${target}`;
