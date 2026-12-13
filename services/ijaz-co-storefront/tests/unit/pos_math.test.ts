import { describe, expect, it } from 'vitest';
import { cashError, lineCents, quantityError } from '../../src/features/pos/saleMath';

describe('counter sale validation and arithmetic', () => {
  it('matches decimal half-up rounding on fractional quantities', () => {
    expect(lineCents(0.125, 1)).toBe(13);
    expect(lineCents(1.255, 1)).toBe(126);
    expect(lineCents(1.25, 390)).toBe(48750);
    expect(lineCents(0.0001, 50)).toBe(1);
    expect(lineCents(0.0001, 49)).toBe(0);
  });
  it('rejects malformed, excessive and fractional packaged quantities', () => {
    for (const value of ['', '0', '-1', 'Infinity', '1e2', '0.12345', '100000000']) expect(quantityError(value, 'kg', 200)).not.toBe('');
    expect(quantityError('1.25', 'kg', 1.25)).toBe('');
    expect(quantityError('1.2501', 'kg', 1.25)).not.toBe('');
    expect(quantityError('1.5', 'bottle', 10)).toContain('whole number');
    expect(quantityError('2', 'pack', 2)).toBe('');
    expect(lineCents(1e100, 50)).toBe(0);
  });
  it('requires sufficient cash and limits currency precision', () => {
    expect(cashError('500', 48750)).toBe('');
    expect(cashError('487.50', 48750)).toBe('');
    expect(cashError('487.49', 48750)).toContain('cover');
    expect(cashError('500.001', 48750)).not.toBe('');
    expect(cashError('', 48750)).not.toBe('');
  });
});
