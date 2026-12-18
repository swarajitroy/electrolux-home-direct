import type { CapacityWindow } from '../../types';
import { formatDate, formatWindow } from '../../lib/format';
import './shopper.css';

interface Props {
  windows: CapacityWindow[];
  chosenId: string | null;
  locale: string;
  includes: string;
  onChoose: (window: CapacityWindow) => void;
}

/** Windows grouped by the day the server gave them, in the order the server returned them. */
export function WindowPicker({ windows, chosenId, locale, includes, onChoose }: Props) {
  const groups: { day: string; items: CapacityWindow[] }[] = [];
  for (const w of windows) {
    const day = formatDate(w.starts_at, locale);
    const last = groups[groups.length - 1];
    if (last && last.day === day) last.items.push(w);
    else groups.push({ day, items: [w] });
  }
  return (
    <fieldset className="sh-fieldset">
      <legend>Choose a delivery window</legend>
      <p className="help-text">Earliest first. No window is chosen for you.</p>
      {groups.map((g) => (
        <div key={g.day} role="group" aria-label={g.day}>
          <h3 className="sh-day">{g.day}</h3>
          {g.items.map((w) => {
            const on = w.id === chosenId;
            return (
              <label key={w.id} className={`sh-choice ${on ? 'selected' : ''}`}>
                <input type="radio" name="window" value={w.id} checked={on} onChange={() => onChoose(w)} />
                <span className="body">
                  <span className="t">{formatWindow(w.starts_at, w.ends_at, locale)}</span>
                  <span className="d">{includes}</span>
                  <span className="mark">Selected</span>
                </span>
              </label>
            );
          })}
        </div>
      ))}
    </fieldset>
  );
}
