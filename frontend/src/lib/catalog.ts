// Node catalog, loaded once from the runtime (GET /api/node-types) before the
// app mounts. Each entry is a Python Node class: metadata + the JSON Schema of
// its Pydantic Config model, from which the Inspector builds its form.
import type { Component } from 'svelte';
import {
  Box,
  Zap,
  Bug,
  Code,
  MessageSquareText,
  ShieldAlert,
  Activity,
  GitFork,
  Replace,
  Ruler,
  FileText,
  Timer,
  Hourglass,
  Filter,
  Radio,
  Send,
  Globe,
  Reply,
  ArrowDownUp,
  Cable,
  MousePointerClick,
  ToggleRight,
  SlidersHorizontal,
  Type,
  Gauge,
  ChartLine,
  Bell,
  FileInput,
  FileOutput,
} from '@lucide/svelte';
import { api } from './api';

export type Category = 'common' | 'function' | 'logic' | 'network' | 'dashboard' | 'storage';

/** The subset of JSON Schema that Pydantic emits for our configs. */
export interface JsonSchemaProp {
  type?: 'string' | 'number' | 'integer' | 'boolean' | 'array' | 'object';
  title?: string;
  description?: string;
  default?: unknown;
  enum?: (string | number)[];
  examples?: unknown[];
  minimum?: number;
  maximum?: number;
  exclusiveMinimum?: number;
  format?: 'code' | 'password' | 'textarea' | 'color' | 'dashboard-page' | 'node-list';
  /** Show the field only when other fields have these values (a list = any of them). */
  'x-show-if'?: Record<string, unknown>;
  items?: { type?: string };
}

export interface JsonSchema {
  title?: string;
  properties: Record<string, JsonSchemaProp>;
  required?: string[];
}

export interface NodeType {
  type: string;
  label: string;
  category: Category;
  icon: Component;
  inputs: number;
  outputs: number;
  outputLabels?: string[] | null;
  widget?: string | null;
  description: string;
  config: JsonSchema;
}

interface NodeTypeDto extends Omit<NodeType, 'icon'> {
  icon: string;
}

// Icons of the built-in nodes. Unknown names (plugins) fall back to a box.
const icons: Record<string, Component> = {
  zap: Zap,
  bug: Bug,
  code: Code,
  'message-square-text': MessageSquareText,
  'shield-alert': ShieldAlert,
  activity: Activity,
  'git-fork': GitFork,
  replace: Replace,
  ruler: Ruler,
  'file-text': FileText,
  timer: Timer,
  hourglass: Hourglass,
  filter: Filter,
  radio: Radio,
  send: Send,
  globe: Globe,
  reply: Reply,
  'arrow-down-up': ArrowDownUp,
  cable: Cable,
  'mouse-pointer-click': MousePointerClick,
  'toggle-right': ToggleRight,
  'sliders-horizontal': SlidersHorizontal,
  type: Type,
  gauge: Gauge,
  'chart-line': ChartLine,
  bell: Bell,
  'file-input': FileInput,
  'file-output': FileOutput,
};

export const categories: { id: Category; label: string }[] = [
  { id: 'common', label: 'Common' },
  { id: 'function', label: 'Function' },
  { id: 'logic', label: 'Logic' },
  { id: 'network', label: 'Network' },
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'storage', label: 'Storage' },
];

export const nodeTypes: NodeType[] = [];
export const nodeTypeMap: Record<string, NodeType> = {};

export async function loadCatalog(): Promise<void> {
  const list = await api.get<NodeTypeDto[]>('/api/node-types');
  nodeTypes.length = 0;
  for (const dto of list) {
    const t: NodeType = {
      ...dto,
      icon: icons[dto.icon] ?? Box,
      config: { ...dto.config, properties: dto.config?.properties ?? {} },
    };
    nodeTypes.push(t);
    nodeTypeMap[t.type] = t;
  }
}

/** Number of outputs of a node: fixed by its type, or set by an `outputs` config field. */
export function outputCount(t: NodeType, config: Record<string, unknown>): number {
  if (t.config.properties.outputs?.type === 'integer' && typeof config.outputs === 'number') {
    return Math.max(t.outputs, config.outputs);
  }
  return t.outputs;
}

/** Fallback for types the runtime doesn't know (e.g. a plugin was uninstalled). */
export function typeOf(type: string): NodeType {
  return (
    nodeTypeMap[type] ?? {
      type,
      label: type,
      category: 'common',
      icon: Box,
      inputs: 1,
      outputs: 1,
      description: `Unknown node type "${type}"`,
      config: { properties: {} },
    }
  );
}

export function defaultConfig(t: NodeType): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(t.config.properties).map(([k, p]) => [k, p.default ?? (p.type === 'boolean' ? false : '')]),
  );
}
