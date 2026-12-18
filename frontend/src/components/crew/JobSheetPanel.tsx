import { formatDateTime, formatWindow } from '../../lib/format';
import type { JobSheet } from '../../types';
import { FIT_LABEL, JobSheetStatusBadge } from './StatusBadge';
import './crew.css';

const JOB_TYPE: Record<string, string> = {
  delivery: 'Delivery, installation and haul-away',
};

interface Props {
  sheet: JobSheet;
  locale: string;
  /** Care shows the same data under a read-only heading with fewer fields. */
  variant?: 'crew' | 'care';
}

function services(s: { installation: boolean; haul_away: boolean }): string {
  const list = [s.installation ? 'Installation' : '', s.haul_away ? 'Haul-away of the old appliance' : ''].filter(Boolean);
  return list.length > 0 ? list.join('; ') : 'Delivery only';
}

function access(a: { doorway_width_mm: number | null; has_stairs: boolean | null; has_lift: boolean | null } | null): string {
  if (!a) return 'Not recorded';
  const parts: string[] = [];
  if (a.has_stairs !== null) parts.push(a.has_stairs ? 'Stairs' : 'No stairs');
  if (a.has_lift !== null) parts.push(a.has_lift ? 'Lift available' : 'No lift needed');
  if (a.doorway_width_mm !== null) parts.push(`Narrowest doorway ${a.doorway_width_mm} mm`);
  return parts.join('; ') || 'Not recorded';
}

/** Read-only view of the current job sheet version. Shows what the system returned and nothing else. */
export function JobSheetPanel({ sheet, locale, variant = 'crew' }: Props) {
  const current = sheet.versions.find((v) => v.version === sheet.current_version) ?? sheet.versions[sheet.versions.length - 1];
  const payload = current?.payload ?? null;
  const care = variant === 'care';
  const headingId = care ? 'delivery-h' : 'sheet-h';
  return (
    <div className="panel">
      <h2 className="panel-head" id={headingId}>{care ? 'Job sheet (read-only)' : 'Job sheet'}</h2>
      <div className="panel-body">
        {!current || !payload ? (
          <p className="cw-sm">The job sheet has not been issued yet.</p>
        ) : (
          <>
            <p className="cw-sm">
              <JobSheetStatusBadge status={current.status} /> Version {current.version}
              {care ? '' : ' of the job sheet. This is a read-only view of the data needed to do the job.'}
            </p>
            <dl className="cw-rec">
              {!care && <div><dt>Order reference</dt><dd>{payload.order_reference}</dd></div>}
              <div><dt>Job type</dt><dd>{JOB_TYPE[payload.job_type] ?? payload.job_type}</dd></div>
              <div><dt>Appliance</dt><dd>{payload.appliance.category} ({payload.appliance.sku})</dd></div>
              {!care && <div><dt>Window</dt><dd>{formatWindow(payload.window.starts_at, payload.window.ends_at, locale)}</dd></div>}
              {!care && <div><dt>Services</dt><dd>{services(payload.services)}</dd></div>}
              <div><dt>Fit result</dt><dd>{payload.fit ? (FIT_LABEL[payload.fit.result] ?? payload.fit.result) : 'Not checked'}</dd></div>
              {!care && (
                <div>
                  <dt>Measurements</dt>
                  <dd>
                    {payload.fit?.cutout_mm
                      ? `Cut-out ${payload.fit.cutout_mm.width} by ${payload.fit.cutout_mm.height} by ${payload.fit.cutout_mm.depth} mm`
                      : 'Not recorded'}
                  </dd>
                </div>
              )}
              <div><dt>{care ? 'Access path' : 'Access'}</dt><dd>{access(payload.access)}</dd></div>
            </dl>
            {care && <p className="cw-sm">The job sheet holds only the data needed to carry out the job.</p>}
            {!care && sheet.history.length > 0 && (
              <details className="cw-disc">
                <summary>History</summary>
                <div>
                  <ol className="cw-timeline">
                    {sheet.history.map((h) => (
                      <li key={h.version} className="done">
                        <span className="ev">Job sheet version {h.version} issued</span>
                        <br />
                        <span className="cw-cap">
                          {formatDateTime(h.created_at, locale)} · system
                          {h.changed_fields.length > 0 ? ` · changed: ${h.changed_fields.join(', ')}` : ''}
                        </span>
                      </li>
                    ))}
                  </ol>
                </div>
              </details>
            )}
          </>
        )}
      </div>
    </div>
  );
}
