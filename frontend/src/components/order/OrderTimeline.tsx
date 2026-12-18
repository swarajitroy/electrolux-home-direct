import { formatDateTime } from '../../lib/format';
import type { TimelineEntry } from '../../types';
import { Chip, type ChipTone } from './Chip';

interface Milestone {
  key: string;
  label: string;
  /** Order statuses at which this milestone has happened. */
  statuses: string[];
  events: string[];
  chip: { tone: ChipTone; text: string };
  waiting?: { tone: ChipTone; text: string };
}

const MILESTONES: Milestone[] = [
  { key: 'placed', label: 'Order placed', statuses: ['created', 'capacity_reserved', 'job_sheet_issued', 'dispatched', 'delivered'], events: ['order.created'], chip: { tone: 'ok', text: 'Order placed' } },
  { key: 'booked', label: 'Delivery window booked', statuses: ['capacity_reserved', 'job_sheet_issued', 'dispatched', 'delivered'], events: ['capacity.reserved'], chip: { tone: 'ok', text: 'Booked' } },
  { key: 'sheet', label: 'Crew has your job details', statuses: ['job_sheet_issued', 'dispatched', 'delivered'], events: ['job_sheet.sent'], chip: { tone: 'prog', text: 'Ready for the crew' } },
  { key: 'dispatched', label: 'Dispatched', statuses: ['dispatched', 'delivered'], events: ['order.dispatched'], chip: { tone: 'prog', text: 'On its way' } },
  { key: 'delivered', label: 'Delivered', statuses: ['delivered'], events: ['order.delivered', 'delivery.evidence_recorded'], chip: { tone: 'ok', text: 'Delivered' } },
];

interface Props {
  orderStatus: string;
  timeline: TimelineEntry[];
  deliveredAt: string | null;
  locale: string;
}

/** Events in the order they happen. A step with no server event yet shows a Waiting placeholder. */
export function OrderTimeline({ orderStatus, timeline, deliveredAt, locale }: Props) {
  return (
    <section aria-labelledby="timeline-h">
      <h2 id="timeline-h">Order timeline</h2>
      <ol className="od-timeline">
        {MILESTONES.map((m) => {
          const done = m.statuses.includes(orderStatus);
          const entry = timeline.find((t) => m.events.includes(t.name));
          const when = m.key === 'delivered' && deliveredAt ? deliveredAt : entry?.occurred_at;
          return (
            <li key={m.key} className={done ? 'done' : undefined}>
              <span className="ev">{m.label}</span>
              <br />
              <span className="sh-cap">{done ? (when ? formatDateTime(when, locale) : 'Done') : 'Waiting'}</span>{' '}
              {done && <Chip tone={m.chip.tone}>{m.chip.text}</Chip>}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
