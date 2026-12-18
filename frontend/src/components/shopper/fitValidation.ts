import type { FieldError } from '../ui/ErrorSummary';
import type { FitFormValues } from '../../types';

export const EMPTY_FIT_FORM: FitFormValues = {
  width: '',
  height: '',
  depth: '',
  hinge: '',
  clearance: '',
  water: 'yes',
  power: 'yes',
  doorway: '',
  stairs: 'none',
  lift: 'no',
};

export interface FitErrors {
  list: FieldError[];
  byField: Record<string, string>;
}

const NUMBER_FIELDS: { key: 'width' | 'height' | 'depth' | 'clearance' | 'doorway'; id: string; label: string }[] = [
  { key: 'width', id: 'cw', label: 'Width of the cut-out, in millimetres' },
  { key: 'height', id: 'ch', label: 'Height of the cut-out, in millimetres' },
  { key: 'depth', id: 'cd', label: 'Depth of the cut-out, in millimetres' },
  { key: 'clearance', id: 'clr', label: 'Free space around the appliance for air, in millimetres' },
  { key: 'doorway', id: 'doorway', label: 'Narrowest doorway width, in millimetres' },
];

export function parseMm(value: string): number | null {
  const n = Number(value.trim());
  return value.trim() !== '' && Number.isFinite(n) && n > 0 ? n : null;
}

/** Field order follows the form; each error carries the summary text and the inline "Error: ..." text. */
export function validateFit(values: FitFormValues): FitErrors {
  const list: FieldError[] = [];
  const byField: Record<string, string> = {};
  const add = (id: string, summary: string, inline: string) => {
    list.push({ fieldId: id, message: summary });
    byField[id] = inline;
  };
  for (const f of NUMBER_FIELDS.slice(0, 3)) {
    if (parseMm(values[f.key]) === null) add(f.id, `${f.label}: enter a number`, `Error: ${f.label}: enter a number.`);
  }
  if (values.hinge === '') add('hinge-l', 'Door swing: choose the side the door hinges on', 'Error: Door swing: choose the side the door hinges on.');
  if (parseMm(values.clearance) === null) add('clr', `${NUMBER_FIELDS[3].label}: enter a number`, `Error: ${NUMBER_FIELDS[3].label}: enter a number.`);
  if (parseMm(values.doorway) === null) {
    add('doorway', 'Narrowest doorway width, in millimetres: enter a number', 'Error: Narrowest doorway width: enter the width in millimetres.');
  }
  return { list, byField };
}

export function problemCount(n: number): string {
  return n === 1 ? '1 thing needs fixing.' : `${n} things need fixing.`;
}
