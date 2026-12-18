import type { ReactNode } from 'react';
import { Button } from '../ui/Button';
import type { OptionalService } from './ServiceOptions';
import './shopper.css';

const OPTIONS: { value: OptionalService; title: string; hint: string }[] = [
  { value: 'installation', title: 'Installation', hint: 'We connect and test the appliance. Charge shown in your order summary.' },
  { value: 'haul_away', title: 'Haul-away of your old appliance', hint: 'We take your old appliance when we deliver the new one. Charge shown in your order summary.' },
];

interface Props {
  selected: OptionalService[];
  busy: boolean;
  onChange: (next: OptionalService[]) => void;
  onSubmit: () => void;
  children?: ReactNode;
}

export function AddOnServices({ selected, busy, onChange, onSubmit, children }: Props) {
  function toggle(v: OptionalService) {
    onChange(selected.includes(v) ? selected.filter((s) => s !== v) : [...selected, v]);
  }
  return (
    <section id="addons" aria-labelledby="add-h">
      <h2 id="add-h">Add services to this order</h2>
      <form onSubmit={(e) => { e.preventDefault(); onSubmit(); }}>
        <fieldset className="sh-fieldset">
          <legend>Choose services for this delivery</legend>
          {OPTIONS.map((o) => {
            const on = selected.includes(o.value);
            return (
              <label key={o.value} className={`sh-choice ${on ? 'selected' : ''}`}>
                <input type="checkbox" name="svc" value={o.value} checked={on} onChange={() => toggle(o.value)} />
                <span className="body"><span className="t">{o.title}</span><span className="d">{o.hint}</span><span className="mark">Selected</span></span>
                <span className="sh-pr">Price supplied by system</span>
              </label>
            );
          })}
        </fieldset>
        <p className="sh-sm">Your window and measurements are carried forward. You will not be asked for them again.</p>
        {children}
        <div className="actions">
          <Button type="submit" variant="primary" disabled={busy}>{busy ? 'Working' : 'Review your order'}</Button>
          <Button to="/delivery-window">Back to delivery window</Button>
        </div>
      </form>
    </section>
  );
}
