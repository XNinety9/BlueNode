import { describe, expect, it } from 'vitest';
import { aiChangeText } from './aichange';

describe('aiChangeText', () => {
  it('says what the AI created, with the tab label in curly quotes', () => {
    expect(aiChangeText({ action: 'created', label: 'Lights' })).toBe('AI created “Lights”');
  });

  it('says what the AI updated', () => {
    expect(aiChangeText({ action: 'updated', label: 'Lights' })).toBe('AI updated “Lights”');
  });

  it('says what the AI deleted', () => {
    expect(aiChangeText({ action: 'deleted', label: 'Lights' })).toBe('AI deleted “Lights”');
  });
});
