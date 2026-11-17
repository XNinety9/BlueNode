import { describe, expect, it } from 'vitest';
import { editorConfigErrors } from './configerrors';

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
