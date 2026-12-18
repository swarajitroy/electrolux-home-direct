import { useRef, useState, type FormEvent } from 'react';
import { ApiError, newIdempotencyKey } from '../../lib/api-client';
import { createDamageCase } from '../../lib/api/damage';
import { uploadEvidence } from '../../lib/api/evidence';
import type { DamageCase } from '../../types';
import { Chip } from '../order/Chip';
import '../order/order.css';

interface Photo {
  id: number;
  name: string;
  state: 'uploading' | 'uploaded' | 'failed';
  reference?: string;
  file: File;
}

interface Props {
  orderLineId: string;
  itemName: string;
  orderReference: string;
  /** A care agent may take the report on the customer's behalf with no photos (channel `care`). */
  isCare: boolean;
  onSubmitted: (created: DamageCase) => void;
}

/** The report form. Photos upload through /evidence/uploads; the case is created with an Idempotency-Key. */
export function DamageReportForm({ orderLineId, itemName, orderReference, isCare, onSubmitted }: Props) {
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [description, setDescription] = useState('');
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const key = useRef(newIdempotencyKey());
  const counter = useRef(0);
  const fileInput = useRef<HTMLInputElement>(null);

  const patch = (id: number, change: Partial<Photo>) => setPhotos((list) => list.map((p) => (p.id === id ? { ...p, ...change } : p)));

  const upload = async (photo: Photo) => {
    patch(photo.id, { state: 'uploading' });
    try {
      const res = await uploadEvidence(photo.file);
      patch(photo.id, { state: 'uploaded', reference: res.reference });
    } catch {
      patch(photo.id, { state: 'failed' });
    }
  };

  const onFiles = (files: FileList | null) => {
    if (!files) return;
    const added: Photo[] = Array.from(files).map((file) => ({ id: ++counter.current, name: file.name, state: 'uploading', file }));
    setPhotos((list) => [...list, ...added]);
    added.forEach((p) => void upload(p));
    if (fileInput.current) fileInput.current.value = '';
  };

  const uploaded = photos.filter((p) => p.state === 'uploaded');
  const failed = photos.filter((p) => p.state === 'failed');
  const uploading = photos.filter((p) => p.state === 'uploading');

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setProblem(null);
    if (!isCare && uploaded.length === 0) {
      setProblem('Photos: add at least one photo of the damage');
      return;
    }
    setBusy(true);
    try {
      const created = await createDamageCase(
        {
          order_line_id: orderLineId,
          reason: 'damaged',
          description: description.trim() || undefined,
          photo_references: uploaded.map((p) => p.reference ?? ''),
        },
        key.current,
      );
      onSubmitted(created);
    } catch (err) {
      setProblem(err instanceof ApiError && err.status === 0 ? 'We could not send your report. Check your connection and try again. Your entries are kept.' : 'We could not save your report. Your entries are kept. You can try again, or ask our team to take the report with you.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-labelledby="form-h">
      <h2 id="form-h" className="h3">Your report</h2>
      <form onSubmit={(e) => void submit(e)} noValidate>
        {problem && (
          <div className="notice notice-error" role="alert">
            <span className="icon-dot" aria-hidden="true">!</span>
            <div className="flex-1"><p className="notice-title">There is a problem</p><p>{problem}</p></div>
          </div>
        )}
        <p className="sh-sm">All fields are required unless marked optional.</p>
        <div className="od-field">
          <span id="item-label" className="sh-sm" style={{ fontWeight: 600, display: 'block' }}>Delivered item</span>
          <p className="od-help">The item from your delivered order.</p>
          <p aria-labelledby="item-label">{itemName}, order {orderReference}</p>
        </div>
        <fieldset className="sh-fieldset">
          <legend>What is wrong?</legend>
          <div className="sh-opt">
            <input type="radio" id="rsn" name="reason" value="damaged" checked readOnly />
            <label htmlFor="rsn">The item arrived damaged</label>
          </div>
          <p className="od-help">This report is for damage found after delivery.</p>
        </fieldset>
        <div className="od-field">
          <label htmlFor="desc">Describe the damage (optional)</label>
          <p className="od-help">For example, which part is damaged.</p>
          <textarea id="desc" name="desc" value={description} maxLength={1000} onChange={(e) => setDescription(e.target.value)} />
        </div>

        <fieldset className="sh-fieldset">
          <legend>Photos of the damage{isCare ? ' (optional for a care agent)' : ''}</legend>
          <p className="od-help">Add at least one photo of the damage. Image files up to the size set by configuration.</p>
          <button type="button" className="btn" id="photo-btn" onClick={() => fileInput.current?.click()}>Choose photos</button>
          <input ref={fileInput} type="file" accept="image/*" multiple className="vh" tabIndex={-1} aria-label="Photo files" onChange={(e) => onFiles(e.target.files)} />
          {photos.length > 0 && (
            <ul className="od-thumbs">
              {photos.map((p, i) => (
                <li key={p.id}>
                  <div className="od-thumb" role="img" aria-label={`Photo ${i + 1}: ${p.name}`}>Photo {i + 1}</div>
                  {p.state === 'uploaded' && <Chip tone="ok">Uploaded</Chip>}
                  {p.state === 'uploading' && <Chip tone="prog">Uploading</Chip>}
                  {p.state === 'failed' && <Chip tone="prob">Failed</Chip>}
                  <br />
                  <button type="button" className="od-linkbtn" onClick={() => setPhotos((l) => l.filter((x) => x.id !== p.id))}>Remove photo {i + 1}</button>
                </li>
              ))}
            </ul>
          )}
          {uploading.length > 0 && <p role="status" className="sh-sm">Uploading {uploading.length} photo{uploading.length === 1 ? '' : 's'}.</p>}
          <p className="sh-cap">Photos are stored securely and used only for this report.</p>
          {failed.length > 0 && (
            <div className="notice notice-error" role="alert">
              <span className="icon-dot" aria-hidden="true">!</span>
              <div className="flex-1">
                <p className="notice-title">Your photos did not upload</p>
                <p>Your photos did not upload. You can try again, or ask our team to take the report with you. A care agent can take the report with you. Your other entries and any photos already uploaded are kept.</p>
                <div className="od-actions">
                  <a className="btn btn-primary" href="#help">Ask our team to help</a>
                  <button type="button" className="btn" onClick={() => failed.forEach((p) => void upload(p))}>Try again</button>
                </div>
              </div>
            </div>
          )}
          <p className="sh-sm"><a href="#help">Cannot upload photos? Contact support and we will take the report with you.</a></p>
        </fieldset>

        <div className="od-actions">
          <button type="submit" className="btn btn-primary btn-money" disabled={busy || uploading.length > 0}>{busy ? 'Sending…' : 'Submit damage report'}</button>
        </div>
      </form>
    </section>
  );
}
