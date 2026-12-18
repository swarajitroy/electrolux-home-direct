import type { FormEvent, RefObject } from 'react';
import { Button } from '../ui/Button';
import './shopper.css';

export type MeasureField = 'width' | 'height' | 'depth';

interface PostcodeFormProps {
  postcode: string;
  width: string;
  height: string;
  depth: string;
  busy: boolean;
  fieldError: string | null;
  postcodeRef: RefObject<HTMLInputElement>;
  onPostcode: (value: string) => void;
  onMeasure: (field: MeasureField, value: string) => void;
  onSubmit: () => void;
}

const MEASURES: { id: string; field: MeasureField; label: string }[] = [
  { id: 'sw', field: 'width', label: 'Width of the space, in millimetres' },
  { id: 'sh', field: 'height', label: 'Height of the space, in millimetres' },
  { id: 'sd', field: 'depth', label: 'Depth of the space, in millimetres' },
];

export function PostcodeForm(p: PostcodeFormProps) {
  function submit(e: FormEvent) {
    e.preventDefault();
    p.onSubmit();
  }
  return (
    <form role="search" aria-labelledby="lookup-h" onSubmit={submit} noValidate>
      <p className="sh-sm">All fields are required unless marked optional.</p>
      <div className={`field ${p.fieldError ? 'err' : ''}`}>
        <label htmlFor="postcode">Delivery postcode</label>
        <p className="help-text" id="postcode-help">The postcode where the appliance will be delivered.</p>
        <input
          type="text"
          id="postcode"
          name="postcode"
          ref={p.postcodeRef}
          autoComplete="postal-code"
          aria-required="true"
          aria-invalid={p.fieldError ? true : undefined}
          aria-describedby={p.fieldError ? 'postcode-help postcode-err' : 'postcode-help'}
          value={p.postcode}
          onChange={(e) => p.onPostcode(e.target.value)}
        />
        {p.fieldError && (
          <p className="errmsg" id="postcode-err">
            <span className="icon-dot" aria-hidden="true">!</span>
            <span>Error: {p.fieldError}</span>
          </p>
        )}
      </div>
      <fieldset className="sh-fieldset">
        <legend>Space for the appliance (optional)</legend>
        <p className="help-text">Use the cut-out measurements to show only appliances that fit. Units follow your market; millimetres are shown as a sample.</p>
        <div className="sh-grid3">
          {MEASURES.map((m) => (
            <div className="field" key={m.id}>
              <label htmlFor={m.id}>{m.label}</label>
              <input
                type="number"
                id={m.id}
                name={m.field}
                inputMode="numeric"
                min={0}
                value={p[m.field]}
                onChange={(e) => p.onMeasure(m.field, e.target.value)}
              />
            </div>
          ))}
        </div>
      </fieldset>
      <div className="actions">
        <Button type="submit" variant="primary" disabled={p.busy}>Check delivery</Button>
      </div>
    </form>
  );
}
