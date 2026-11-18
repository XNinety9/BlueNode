import { describe, expect, it } from 'vitest';
import { changedConfigIds, editorConfigErrors, mergeConfigErrors, onlyConfigFailures, withoutEntries } from './configerrors';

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

describe('mergeConfigErrors', () => {
  const deployed = [{ field: 'url', message: 'deploy says no' }];
  const live = [{ field: 'url', message: 'live says no' }];

  it('no live check yet: the deploy errors stand', () => {
    expect(mergeConfigErrors(deployed, undefined, { url: '/x' })).toEqual(deployed);
  });

  it('a live check replaces the deploy errors of a plain field', () => {
    expect(mergeConfigErrors(deployed, [], { url: '/x' })).toEqual([]);
    expect(mergeConfigErrors(deployed, live, { url: '/x' })).toEqual(live);
  });

  it('keeps a deploy error on a field whose value is a placeholder: the check skips it', () => {
    expect(mergeConfigErrors(deployed, [], { url: '${WS_URL}' })).toEqual(deployed);
  });

  it('a field that is not a string with ${ in it is not a placeholder', () => {
    expect(mergeConfigErrors([{ field: 'port', message: 'bad' }], [], { port: 1 })).toEqual([]);
    expect(mergeConfigErrors([{ field: 'port', message: 'bad' }], [], { port: ['${x}'] })).toEqual([]);
  });

  it('keeps a model-level error (field "") when any top-level string holds a placeholder', () => {
    const model = [{ field: '', message: 'client URL must start with ws://' }];
    expect(mergeConfigErrors(model, [], { mode: 'client', url: '${WS_URL}' })).toEqual(model);
    expect(mergeConfigErrors(model, [], { mode: 'client', url: 'nope' })).toEqual([]);
  });

  it('keeps a subflow inner node error (it carries instances) even when the value has no placeholder', () => {
    const inner = [{ field: 'url', message: 'deploy says no', instances: ['sensorA'] }];
    expect(mergeConfigErrors(inner, [], { url: '/x' })).toEqual(inner);
  });

  it('a kept deploy error and the same live error are listed once, with the instances', () => {
    const inner = [{ field: 'url', message: 'bad', instances: ['sensorA'] }];
    const same = [{ field: 'url', message: 'bad' }];
    expect(mergeConfigErrors(inner, same, { url: '/x' })).toEqual(inner);
  });

  it('live errors and kept deploy errors are both shown', () => {
    const kept = [{ field: 'url', message: 'deploy only', instances: ['a'] }];
    const fresh = [{ field: 'name', message: 'live' }];
    expect(mergeConfigErrors(kept, fresh, { url: '/x', name: '' })).toEqual([...kept, ...fresh]);
  });

  it('a field the config does not have is not a placeholder', () => {
    expect(mergeConfigErrors([{ field: 'url', message: 'x' }], [], {})).toEqual([]);
  });
});

describe('onlyConfigFailures', () => {
  const fieldErrors = { a: [{ field: 'url', message: 'bad' }] };

  it('every node that failed failed on its config', () => {
    expect(onlyConfigFailures({ a: 'config' }, fieldErrors)).toBe(true);
  });

  it('a node that failed for another reason makes it false, even beside config failures', () => {
    expect(onlyConfigFailures({ a: 'config', b: 'MQTT broker unreachable' }, fieldErrors)).toBe(false);
  });

  it('a node that failed for another reason alone makes it false', () => {
    expect(onlyConfigFailures({ b: 'MQTT broker unreachable' }, fieldErrors)).toBe(false);
  });
});
