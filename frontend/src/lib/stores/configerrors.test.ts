import { describe, expect, it } from 'vitest';
import { changedConfigIds, editorConfigErrors, withoutEntries } from './configerrors';

describe('editorConfigErrors', () => {
  it('a top-level node keeps its id and has no instances', () => {
    expect(editorConfigErrors({ http1: [{ field: 'url', message: 'must start with /' }] })).toEqual({
      http1: [{ field: 'url', message: 'must start with /' }],
    });
  });

  it('a subflow inner node is keyed by its last segment, with the instance', () => {
    expect(editorConfigErrors({ 'a~b~n': [{ field: 'port', message: 'bad' }] })).toEqual({
      n: [{ field: 'port', message: 'bad', instances: ['a'] }],
    });
  });

  it('the same error from several instances is listed once, with every instance', () => {
    const result = editorConfigErrors({
      'sensorA~n': [{ field: 'url', message: 'bad' }],
      'sensorB~n': [{ field: 'url', message: 'bad' }, { field: 'url', message: 'other' }],
    });
    expect(result).toEqual({
      n: [
        { field: 'url', message: 'bad', instances: ['sensorA', 'sensorB'] },
        { field: 'url', message: 'other', instances: ['sensorB'] },
      ],
    });
  });

  it('an instance id is not repeated when its own errors repeat', () => {
    const result = editorConfigErrors({ 'a~n': [{ field: '', message: 'x' }, { field: '', message: 'x' }] });
    expect(result.n).toEqual([{ field: '', message: 'x', instances: ['a'] }]);
  });

  it('no deploy errors, no entries', () => {
    expect(editorConfigErrors({})).toEqual({});
  });
});

describe('changedConfigIds', () => {
  const node = (id: string, config: Record<string, unknown>, x = 0) => ({
    id,
    position: { x, y: 0 },
    data: { config },
  });

  it('a node whose config differs, and only that one', () => {
    const before = [node('a', { url: '/x' }), node('b', { url: '/y' })];
    const after = [node('a', { url: '/x' }), node('b', { url: '/z' })];
    expect(changedConfigIds(before, after)).toEqual(['b']);
  });

  it('a node added or removed counts as changed; a moved node does not', () => {
    const before = [node('a', { k: 1 }, 0), node('gone', { k: 2 })];
    const after = [node('a', { k: 1 }, 99), node('new', { k: 3 })];
    expect(changedConfigIds(before, after).sort()).toEqual(['gone', 'new']);
  });

  it('compares the JSON text, as the check does: a reordered config counts as changed (harmless, just conservative)', () => {
    expect(changedConfigIds([node('a', { x: 1, y: 2 })], [node('a', { y: 2, x: 1 })])).toEqual(['a']);
    expect(changedConfigIds([node('a', { x: 1 })], [node('a', { x: 1 })])).toEqual([]);
  });
});

describe('withoutEntries', () => {
  it('drops the given ids and leaves the input alone', () => {
    const errors = { a: [{ field: 'x', message: 'bad' }], b: [{ field: '', message: 'worse' }] };
    expect(withoutEntries(errors, ['a', 'missing'])).toEqual({ b: [{ field: '', message: 'worse' }] });
    expect(Object.keys(errors)).toEqual(['a', 'b']);
  });
});
