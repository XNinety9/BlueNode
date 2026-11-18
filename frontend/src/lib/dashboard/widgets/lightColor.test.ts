import { describe, expect, it } from 'vitest';
import { bodyText, lightColor } from './lightColor';

describe('lightColor', () => {
  it.each([
    ['#22c55e', '#22c55e'],
    ['#FFF', '#FFF'],
    ['#abc', '#abc'],
    ['orange', 'orange'],
    ['Orange', 'Orange'],
  ])('accepts %j', (input, expected) => {
    expect(lightColor(input)).toBe(expected);
  });

  it.each([
    ['url(https://example.com/x.png)'],
    ['var(--x)'],
    ['#ggg'],
    ['#22c55e80'],
    ['red;background:url(x)'],
    ['rgb(1, 2, 3)'],
    [''],
    [null],
    [undefined],
    [42],
  ])('rejects %j as off (null)', (input) => {
    expect(lightColor(input)).toBeNull();
  });
});

describe('bodyText', () => {
  // (valueLabel, configLabel) -> text under the dot, null when nothing is shown there.
  // The card header shows configLabel, so the same text is never shown twice.
  it.each([
    // no value yet: the Label setting, "Status" when it is missing
    ['no value, label "Door"', undefined, 'Door', null],
    ['no value, label "Status"', undefined, 'Status', null],
    ['no value, no label setting', undefined, undefined, 'Status'],
    ['no value, empty label setting', undefined, '', null],
    // a value: its label, as sent (an empty one is not replaced by the setting)
    ['value label equals the header', 'Status', 'Status', null],
    ['msg.label overrides the header', 'Door', 'Status', 'Door'],
    ['msg.label with no label setting', 'Door', undefined, 'Door'],
    ['msg.label with an empty label setting', 'Door', '', 'Door'],
    ['empty value label is shown as nothing', '', 'Status', null],
    ['empty value label, empty label setting', '', '', null],
    ['empty value label, no label setting', '', undefined, null],
  ])('%s', (_name, valueLabel, configLabel, expected) => {
    expect(bodyText(valueLabel, configLabel)).toBe(expected);
  });
});
