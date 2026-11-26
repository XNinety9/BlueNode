import { describe, expect, it } from 'vitest';
import { addRow, envVarProblems, removeRow, setRow, type EnvRow } from './envvars';

const row = (name: string, value = '', secret = false): EnvRow => ({ name, value, secret });

describe('envVarProblems', () => {
  it('flags names ${…} cannot use', () => {
    expect(envVarProblems([row('1X'), row('A-B'), row('')])).toEqual(['invalid name', 'invalid name', 'invalid name']);
  });

  it('flags a duplicate name on both rows', () => {
    expect(envVarProblems([row('KEY'), row('OK'), row('KEY')])).toEqual(['duplicate name', null, 'duplicate name']);
  });

  it('accepts valid rows', () => {
    expect(envVarProblems([row('API_KEY'), row('_x1')])).toEqual([null, null]);
  });
});

describe('row edits', () => {
  it('return new arrays and leave the input untouched', () => {
    const rows = [row('A', '1')];
    const added = addRow(rows);
    expect(added).toEqual([row('A', '1'), row('')]);
    expect(setRow(added, 1, { name: 'B', secret: true })).toEqual([row('A', '1'), row('B', '', true)]);
    expect(removeRow(added, 0)).toEqual([row('')]);
    expect(rows).toEqual([row('A', '1')]);
  });
});
