import { useState, type FormEvent } from 'react';
import { useConfig } from '../../lib/config-context';
import './crew.css';

interface Props {
  /** crew: job report; care: record report. */
  kind: 'crew' | 'care';
  reference: string;
  status: string;
}

/**
 * Design-bound report form. No backend endpoint exists for it, so it persists nothing:
 * sending shows the configured support contact with the reference and status prefilled.
 */
export function ReportProblemForm({ kind, reference, status }: Props) {
  const { config } = useConfig();
  const [text, setText] = useState('');
  const [sent, setSent] = useState(false);
  const crew = kind === 'crew';
  const subject = `Problem with ${reference}`;
  const body = `Reference: ${reference}\nStatus: ${status}\n\n${text}`;
  const support = config?.support;

  function submit(e: FormEvent) {
    e.preventDefault();
    setSent(true);
  }

  return (
    <section id="report" aria-labelledby="rep-h" className="cw-section">
      <h2 id="rep-h">{crew ? 'Report a problem' : 'Report a problem with this record'}</h2>
      <form onSubmit={submit}>
        <p className="cw-sm">
          {crew
            ? <>This report carries the job reference {reference} and the status shown on this page.</>
            : <>This report carries the order reference {reference} and the status shown on this page.</>}
        </p>
        <div className="cw-field field">
          <label htmlFor="prob">{crew ? 'What went wrong?' : 'What is wrong with the record?'}</label>
          <textarea id="prob" name="prob" className="cw-textarea" value={text} onChange={(e) => { setText(e.target.value); setSent(false); }} />
        </div>
        <div className="actions">
          <button type="submit" className="btn btn-primary">Send report</button>
        </div>
      </form>
      {sent && (
        <div className="notice" role="status">
          <span className="icon-dot" aria-hidden="true">i</span>
          <div className="flex-1">
            <p className="notice-title">Contact support to finish this report</p>
            <p>
              Reports are handled by the support team. Quote {reference} (status: {status}).
              {support?.hours ? ` Hours: ${support.hours}.` : ''}
            </p>
            {support?.phone && <p>Phone: {support.phone}</p>}
            {support?.email && (
              <p>
                <a href={`mailto:${support.email}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`}>Email {support.email}</a>
              </p>
            )}
            <p className="cw-cap">Nothing was saved from this page.</p>
          </div>
        </div>
      )}
    </section>
  );
}
