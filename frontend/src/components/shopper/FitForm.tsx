import { useRef, useState, type ChangeEvent } from 'react';
import { uploadEvidence } from '../../lib/api/evidence';
import type { FitFormValues } from '../../types';
import { Button } from '../ui/Button';
import { ErrorSummary } from '../ui/ErrorSummary';
import { problemCount, type FitErrors } from './fitValidation';
import './shopper.css';

interface Props {
  values: FitFormValues;
  errors: FitErrors;
  busy: boolean;
  onChange: (patch: Partial<FitFormValues>) => void;
  onSubmit: () => void;
  /** Called with the evidence references of photos uploaded so far. */
  onPhotos: (references: string[]) => void;
}

interface NumberFieldProps {
  id: string;
  label: string;
  help?: string;
  value: string;
  error?: string;
  onChange: (v: string) => void;
}

function NumberField({ id, label, help, value, error, onChange }: NumberFieldProps) {
  const describedBy = [help ? `${id}-help` : '', error ? `${id}-err` : ''].filter(Boolean).join(' ') || undefined;
  return (
    <div className={`field ${error ? 'err' : ''}`}>
      <label htmlFor={id}>{label}</label>
      {help && <p className="help-text" id={`${id}-help`}>{help}</p>}
      <input
        type="number"
        id={id}
        name={id}
        inputMode="numeric"
        aria-required="true"
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      {error && (
        <p className="errmsg" id={`${id}-err`}>
          <span className="icon-dot" aria-hidden="true">!</span>
          <span>{error}</span>
        </p>
      )}
    </div>
  );
}

function YesNo({ name, legend, value, options, onChange }: { name: string; legend: string; value: string; options: [string, string][]; onChange: (v: string) => void }) {
  return (
    <fieldset className="sh-fieldset">
      <legend>{legend}</legend>
      {options.map(([v, label]) => (
        <div className="sh-opt" key={v}>
          <input type="radio" id={`${name}-${v}`} name={name} value={v} checked={value === v} onChange={() => onChange(v)} />
          <label htmlFor={`${name}-${v}`}>{label}</label>
        </div>
      ))}
    </fieldset>
  );
}

function summaryLine(v: FitFormValues): { cutout: string; swing: string; space: string; access: string } {
  const has3 = v.width && v.height && v.depth;
  return {
    cutout: has3 ? `${v.width} by ${v.height} by ${v.depth} mm` : 'Not entered',
    swing: v.hinge === '' ? 'Not chosen' : `Hinges on the ${v.hinge}`,
    space: v.clearance ? `${v.clearance} mm` : 'Not entered',
    access: v.doorway ? `${v.doorway} mm narrowest doorway` : 'Not entered',
  };
}

export function FitForm({ values, errors, busy, onChange, onSubmit, onPhotos }: Props) {
  const [photoNames, setPhotoNames] = useState<string[]>([]);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const refs = useRef<string[]>([]);
  const e = errors.byField;
  const review = summaryLine(values);

  async function onFiles(ev: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(ev.target.files ?? []);
    if (files.length === 0) return;
    setUploading(true);
    setPhotoError(null);
    for (const f of files) {
      try {
        const res = await uploadEvidence(f);
        refs.current = [...refs.current, res.reference];
        setPhotoNames((n) => [...n, f.name]);
      } catch {
        setPhotoError(`${f.name} could not be uploaded. You can continue without it.`);
      }
    }
    onPhotos(refs.current);
    setUploading(false);
    ev.target.value = '';
  }

  const hingeOptions: { v: 'left' | 'right'; id?: string; t: string; d: string }[] = [
    { v: 'left', id: 'hinge-l', t: 'Hinges on the left', d: 'Door opens to the right.' },
    { v: 'right', t: 'Hinges on the right', d: 'Door opens to the left.' },
  ];

  return (
    <form noValidate onSubmit={(ev) => { ev.preventDefault(); onSubmit(); }}>
      <ErrorSummary errors={errors.list} detail={errors.list.length > 0 ? problemCount(errors.list.length) : undefined} />
      <p className="sh-sm">All fields are required unless marked optional.</p>

      <fieldset className="sh-fieldset">
        <legend>Space</legend>
        <div className="sh-grid3">
          <NumberField id="cw" label="Width of the cut-out, in millimetres" value={values.width} error={e.cw} onChange={(v) => onChange({ width: v })} />
          <NumberField id="ch" label="Height of the cut-out, in millimetres" value={values.height} error={e.ch} onChange={(v) => onChange({ height: v })} />
          <NumberField id="cd" label="Depth of the cut-out, in millimetres" value={values.depth} error={e.cd} onChange={(v) => onChange({ depth: v })} />
        </div>
      </fieldset>

      <fieldset className="sh-fieldset" aria-describedby={['swing-help', e['hinge-l'] ? 'swing-err' : ''].filter(Boolean).join(' ')}>
        <legend>Door swing</legend>
        <p className="help-text" id="swing-help">Stand in front of the appliance. Which side are the hinges on?</p>
        {hingeOptions.map((o) => (
          <label key={o.v} className={`sh-choice ${values.hinge === o.v ? 'selected' : ''}`}>
            <input
              type="radio"
              name="hinge"
              id={o.id}
              value={o.v}
              checked={values.hinge === o.v}
              aria-invalid={e['hinge-l'] ? true : undefined}
              onChange={() => onChange({ hinge: o.v })}
            />
            <span className="body"><span className="t">{o.t}</span><span className="d">{o.d}</span><span className="mark">Selected</span></span>
          </label>
        ))}
        {e['hinge-l'] && (
          <p className="errmsg" id="swing-err"><span className="icon-dot" aria-hidden="true">!</span><span>{e['hinge-l']}</span></p>
        )}
      </fieldset>

      <fieldset className="sh-fieldset">
        <legend>Ventilation and hookups</legend>
        <NumberField
          id="clr"
          label="Free space around the appliance for air, in millimetres"
          help="Measure the gap at the sides and back."
          value={values.clearance}
          error={e.clr}
          onChange={(v) => onChange({ clearance: v })}
        />
        <YesNo name="water" legend="Is there a water supply within reach?" value={values.water} options={[['yes', 'Yes'], ['no', 'No']]} onChange={(v) => onChange({ water: v === 'no' ? 'no' : 'yes' })} />
        <YesNo name="power" legend="Is there a power socket within reach?" value={values.power} options={[['yes', 'Yes'], ['no', 'No']]} onChange={(v) => onChange({ power: v === 'no' ? 'no' : 'yes' })} />
      </fieldset>

      <fieldset className="sh-fieldset">
        <legend>Access path</legend>
        <NumberField
          id="doorway"
          label="Narrowest doorway width, in millimetres"
          help="Measure the narrowest door or gap between the street and the room."
          value={values.doorway}
          error={e.doorway}
          onChange={(v) => onChange({ doorway: v })}
        />
        <YesNo name="stairs" legend="Stairs on the way to the room" value={values.stairs} options={[['none', 'No stairs'], ['stairs', 'One or more flights of stairs']]} onChange={(v) => onChange({ stairs: v === 'stairs' ? 'stairs' : 'none' })} />
        <YesNo name="lift" legend="Lift" value={values.lift} options={[['no', 'No lift needed'], ['yes', 'A lift is available']]} onChange={(v) => onChange({ lift: v === 'yes' ? 'yes' : 'no' })} />
      </fieldset>

      <fieldset className="sh-fieldset">
        <legend>Photo of the space (optional)</legend>
        <p className="help-text">A photo helps our team, but you can continue without one. It never decides the result.</p>
        <label className="btn" htmlFor="photos">Choose photos</label>
        <input id="photos" className="vh" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={(ev) => void onFiles(ev)} />
        {uploading && <p role="status" className="sh-sm">Uploading photos</p>}
        {photoNames.length > 0 && <ul aria-label="Uploaded photos">{photoNames.map((n, i) => <li key={`${n}-${i}`}>{n}</li>)}</ul>}
        {photoError && <p role="alert" className="sh-sm">{photoError}</p>}
        <p className="help-text">Photos are stored securely and used only for this check.</p>
      </fieldset>

      <div className="panel">
        <h2 className="panel-head">Review your measurements</h2>
        <div className="panel-body">
          <dl className="sh-rec">
            <div><dt>Cut-out</dt><dd>{review.cutout}</dd></div>
            <div><dt>Door swing</dt><dd>{review.swing}</dd></div>
            <div><dt>Free space around</dt><dd>{review.space}</dd></div>
            <div><dt>Access path</dt><dd>{review.access}</dd></div>
          </dl>
          <p className="sh-sm"><a href="#cw">Edit space</a> · <a href="#hinge-l">Edit door swing</a> · <a href="#doorway">Edit access path</a></p>
        </div>
      </div>
      <div className="actions"><Button type="submit" variant="primary" disabled={busy}>{busy ? 'Checking' : 'Check fit'}</Button></div>
    </form>
  );
}
