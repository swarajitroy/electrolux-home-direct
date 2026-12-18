import type { ServiceCode } from '../../types';
import { Button } from '../ui/Button';
import './shopper.css';

export type OptionalService = Exclude<ServiceCode, 'delivery'>;

const OPTIONS: { value: OptionalService; title: string; hint: string }[] = [
  { value: 'installation', title: 'Installation', hint: 'We connect and test the appliance.' },
  { value: 'haul_away', title: 'Haul-away of your old appliance', hint: 'We take your old appliance when we deliver the new one.' },
];

interface Props {
  selected: OptionalService[];
  busy: boolean;
  onChange: (next: OptionalService[]) => void;
  onUpdate: () => void;
}

export function ServiceOptions({ selected, busy, onChange, onUpdate }: Props) {
  function toggle(value: OptionalService) {
    onChange(selected.includes(value) ? selected.filter((s) => s !== value) : [...selected, value]);
  }
  return (
    <section aria-labelledby="svc-h">
      <h2 id="svc-h" className="h3">Services for this delivery</h2>
      <form onSubmit={(e) => { e.preventDefault(); onUpdate(); }}>
        <fieldset className="sh-fieldset">
          <legend>Choose what you need on the day</legend>
          <p className="help-text">The windows below change with the services you choose, because crews and time needed differ.</p>
          <label className="sh-choice selected">
            <input type="checkbox" checked disabled readOnly />
            <span className="body"><span className="t">Delivery</span><span className="d">Always included.</span></span>
          </label>
          {OPTIONS.map((o) => {
            const on = selected.includes(o.value);
            return (
              <label key={o.value} className={`sh-choice ${on ? 'selected' : ''}`}>
                <input type="checkbox" name="svc" value={o.value} checked={on} onChange={() => toggle(o.value)} />
                <span className="body">
                  <span className="t">{o.title}</span>
                  <span className="d">{o.hint}</span>
                  <span className="mark">Selected</span>
                </span>
              </label>
            );
          })}
        </fieldset>
        <div className="actions"><Button type="submit" disabled={busy}>Update windows</Button></div>
      </form>
    </section>
  );
}
