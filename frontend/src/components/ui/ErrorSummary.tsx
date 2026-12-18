import { useEffect, useRef } from 'react';

export interface FieldError {
  /** id of the field the message belongs to. */
  fieldId: string;
  message: string;
}

/** "There is a problem" summary with anchor links to each field; takes focus when shown. */
export function ErrorSummary({ errors, detail }: { errors: FieldError[]; detail?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (errors.length > 0) ref.current?.focus();
  }, [errors]);
  if (errors.length === 0) return null;
  return (
    <div ref={ref} tabIndex={-1} role="alert" aria-labelledby="error-summary-title" className="notice notice-error">
      <span className="icon-dot" aria-hidden="true">!</span>
      <div>
        <h2 id="error-summary-title" className="h3">There is a problem</h2>
        {detail && <p>{detail}</p>}
        <ul className="m-0 pl-5">
          {errors.map((e) => (
            <li key={e.fieldId}>
              <a href={`#${e.fieldId}`}>{e.message}</a>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
