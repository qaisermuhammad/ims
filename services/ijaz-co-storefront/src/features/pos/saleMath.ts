const wholeUnits = new Set(['each', 'ea', 'piece', 'pieces', 'unit', 'units', 'pack', 'bottle', 'tin', 'can']);

export const isWholeUnit = (unit: string) => wholeUnits.has(unit.toLowerCase());
export const formatMoney = (value: number) => `PKR ${value.toLocaleString('en-PK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export function quantityError(value: string, unit: string, available: number): string {
  if (!/^\d{1,8}(\.\d{1,4})?$/.test(value) || Number(value) <= 0) return 'Enter a quantity greater than zero, with up to four decimal places.';
  if (isWholeUnit(unit) && !Number.isInteger(Number(value))) return `Enter a whole number of ${unit}.`;
  if (Math.round(Number(value) * 10000) > Math.round(available * 10000)) return `Only ${Math.max(0, available)} ${unit} available.`;
  return '';
}

// Match the service's Decimal ROUND_HALF_UP at line level, without binary float rounding.
export function lineCents(quantity: number, price: number): number {
  if (!Number.isFinite(quantity) || !Number.isFinite(price) || quantity < 0 || price < 0 || quantity >= 100000000 || price >= 10000000000000) return 0;
  const units = BigInt(quantity.toFixed(4).replace('.', ''));
  const cents = BigInt(price.toFixed(2).replace('.', ''));
  return Number((units * cents + 5000n) / 10000n);
}

export function cashError(value: string, totalCents: number): string {
  if (!/^\d{1,13}(\.\d{1,2})?$/.test(value)) return 'Enter the cash received, with up to two decimal places.';
  if (Math.round(Number(value) * 100) < totalCents) return 'Cash received must cover the sale total.';
  return '';
}
