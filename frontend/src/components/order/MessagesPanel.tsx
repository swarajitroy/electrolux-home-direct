import type { StatusMessage } from '../../types';

const HEADINGS: Record<string, string> = {
  reminder: 'Appointment reminder',
  eta: 'Day of delivery: arrival time',
  delayed: 'Day of delivery: delayed',
};

/** Bodies are returned by the server; the delivered notice is shown by the After delivery panel. */
export function MessagesPanel({ messages }: { messages: StatusMessage[] }) {
  const shown = messages.filter((m) => m.kind in HEADINGS);
  return (
    <section aria-labelledby="msg-h">
      <h2 id="msg-h">Messages we send you</h2>
      <p className="sh-sm">We send messages only by the channels you agreed to. Messages never contain crew names or phone numbers.</p>
      {shown.length === 0 ? (
        <p className="sh-sm">No messages yet. Your reminder and arrival time will appear here.</p>
      ) : (
        <div className="od-grid3">
          {shown.map((m, i) => (
            <div className="od-msg" key={`${m.kind}-${i}`}>
              <p className="mh">{HEADINGS[m.kind]}</p>
              <p className="sh-sm">{m.body}</p>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
