import { useRef, useState, type FormEvent, type PointerEvent as ReactPointerEvent } from 'react';
import { uploadEvidence } from '../../lib/api/evidence';
import type { EvidenceUpload, HaulAwayStatus } from '../../types';
import { StatusBadge } from './StatusBadge';
import './crew.css';

export interface EvidenceValues {
  photoReferences: string[];
  signatureReference: string | null;
  haulAwayStatus: HaulAwayStatus;
  haulAwayReason: string;
}

interface Props {
  initial?: EvidenceValues;
  onReview: (values: EvidenceValues) => void;
  /** Test seam; defaults to POST /evidence/uploads. */
  upload?: (file: File) => Promise<EvidenceUpload>;
}

interface PhotoItem {
  id: number;
  file: File;
  state: 'uploading' | 'uploaded' | 'failed';
  reference?: string;
}

const REQUIRED_PHOTOS = 3;

const HAUL_OPTIONS: { value: HaulAwayStatus; title: string; text: string }[] = [
  { value: 'collected', title: 'Collected', text: 'The old appliance was taken.' },
  { value: 'declined', title: 'Declined', text: 'The customer declined collection at the door.' },
  { value: 'exceptioned', title: 'Could not collect', text: 'Something stopped the collection.' },
  { value: 'not_requested', title: 'Not requested', text: 'The customer did not ask for collection.' },
];

function SignaturePad({ saved, onSave, busy, failed }: { saved: boolean; onSave: (blob: Blob) => void; busy: boolean; failed: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);
  const [inked, setInked] = useState(false);

  function point(e: ReactPointerEvent<HTMLCanvasElement>) {
    const el = canvas.current;
    if (!el) return { x: 0, y: 0 };
    const rect = el.getBoundingClientRect();
    const scaleX = rect.width > 0 ? el.width / rect.width : 1;
    const scaleY = rect.height > 0 ? el.height / rect.height : 1;
    return { x: ((e.clientX || 0) - rect.left) * scaleX, y: ((e.clientY || 0) - rect.top) * scaleY };
  }

  function context(): CanvasRenderingContext2D | null {
    try {
      return canvas.current?.getContext('2d') ?? null;
    } catch {
      return null;
    }
  }

  function start(e: ReactPointerEvent<HTMLCanvasElement>) {
    drawing.current = true;
    const ctx = context();
    if (ctx) {
      const p = point(e);
      ctx.lineWidth = 3;
      ctx.lineCap = 'round';
      ctx.strokeStyle = '#011E41';
      ctx.beginPath();
      ctx.moveTo(p.x, p.y);
    }
    setInked(true);
  }

  function move(e: ReactPointerEvent<HTMLCanvasElement>) {
    if (!drawing.current) return;
    const ctx = context();
    if (ctx) {
      const p = point(e);
      ctx.lineTo(p.x, p.y);
      ctx.stroke();
    }
  }

  function clear() {
    const el = canvas.current;
    const ctx = context();
    if (el && ctx) ctx.clearRect(0, 0, el.width, el.height);
    setInked(false);
  }

  function save() {
    canvas.current?.toBlob((blob) => {
      if (blob) onSave(blob);
    }, 'image/png');
  }

  return (
    <div>
      <div className="cw-sig" role="group" aria-label="Customer signature area">
        <canvas
          ref={canvas}
          width={480}
          height={200}
          aria-label="Signature drawing surface"
          onPointerDown={start}
          onPointerMove={move}
          onPointerUp={() => { drawing.current = false; }}
          onPointerLeave={() => { drawing.current = false; }}
        />
        <p className="cw-sig-hint">Customer signs here with a finger or pen.</p>
      </div>
      <div className="actions">
        <button type="button" className="btn btn-primary" disabled={!inked || busy} onClick={save}>
          {busy ? 'Saving…' : 'Save signature'}
        </button>
        <button type="button" className="btn" onClick={clear}>Clear</button>
      </div>
      {saved && <p role="status" className="cw-sm"><StatusBadge tone="ok">Captured</StatusBadge> Signature saved.</p>}
      {failed && <p role="alert" className="cw-sm"><StatusBadge tone="prob">Failed</StatusBadge> The signature did not save. Save it again.</p>}
    </div>
  );
}

export function EvidenceForm({ initial, onReview, upload = uploadEvidence }: Props) {
  const [photos, setPhotos] = useState<PhotoItem[]>(() =>
    (initial?.photoReferences ?? []).map((reference, i) => ({ id: -i - 1, file: new File([], `photo-${i + 1}`), state: 'uploaded', reference })),
  );
  const [signature, setSignature] = useState<string | null>(initial?.signatureReference ?? null);
  const [sigBusy, setSigBusy] = useState(false);
  const [sigFailed, setSigFailed] = useState(false);
  const [haul, setHaul] = useState<HaulAwayStatus>(initial?.haulAwayStatus ?? 'collected');
  const [reason, setReason] = useState(initial?.haulAwayReason ?? '');
  const [reasonError, setReasonError] = useState(false);
  const nextId = useRef(1);
  const fileInput = useRef<HTMLInputElement>(null);

  const uploaded = photos.filter((p) => p.state === 'uploaded');
  const uploading = photos.filter((p) => p.state === 'uploading');
  const failed = photos.filter((p) => p.state === 'failed');

  async function run(item: PhotoItem) {
    setPhotos((list) => list.map((p) => (p.id === item.id ? { ...p, state: 'uploading' } : p)));
    try {
      const result = await upload(item.file);
      setPhotos((list) => list.map((p) => (p.id === item.id ? { ...p, state: 'uploaded', reference: result.reference } : p)));
    } catch {
      setPhotos((list) => list.map((p) => (p.id === item.id ? { ...p, state: 'failed' } : p)));
    }
  }

  function addFiles(files: FileList | null) {
    if (!files) return;
    for (const file of Array.from(files)) {
      const item: PhotoItem = { id: nextId.current++, file, state: 'uploading' };
      setPhotos((list) => [...list, item]);
      void run(item);
    }
    if (fileInput.current) fileInput.current.value = '';
  }

  async function saveSignature(blob: Blob) {
    setSigBusy(true);
    setSigFailed(false);
    try {
      const result = await upload(new File([blob], 'signature.png', { type: 'image/png' }));
      setSignature(result.reference);
    } catch {
      setSigFailed(true);
    } finally {
      setSigBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    if (haul === 'exceptioned' && !reason.trim()) {
      setReasonError(true);
      return;
    }
    setReasonError(false);
    onReview({
      photoReferences: uploaded.map((p) => p.reference as string),
      signatureReference: signature,
      haulAwayStatus: haul,
      haulAwayReason: haul === 'exceptioned' ? reason.trim() : '',
    });
  }

  return (
    <div>
      <div className="panel">
        <h3 className="panel-head">Evidence checklist</h3>
        <div className="panel-body">
          <ul className="cw-checklist">
            <li>
              <span>Photos: {uploaded.length} of {REQUIRED_PHOTOS} required photos taken</span>
              {uploaded.length >= REQUIRED_PHOTOS ? <StatusBadge tone="ok">Done</StatusBadge> : uploading.length > 0 ? <StatusBadge tone="prog">In progress</StatusBadge> : <StatusBadge tone="attn">Missing</StatusBadge>}
            </li>
            <li>
              <span>Customer signature</span>
              {signature ? <StatusBadge tone="ok">Captured</StatusBadge> : <StatusBadge tone="attn">Missing</StatusBadge>}
            </li>
            <li>
              <span>Haul-away status</span>
              <StatusBadge tone="ok">Chosen</StatusBadge>
            </li>
          </ul>
        </div>
      </div>

      <h3 className="h3">Photos</h3>
      <p>Take at least three photos: the delivered appliance, the installation and the collected old unit.</p>
      <input
        ref={fileInput}
        id="photo-file"
        className="vh"
        type="file"
        accept="image/*"
        multiple
        aria-label="Photo file"
        tabIndex={-1}
        onChange={(e) => addFiles(e.target.files)}
      />
      <button type="button" className="btn btn-primary" onClick={() => fileInput.current?.click()}>Take photo</button>
      <ul className="cw-thumbs" aria-label="Photos">
        {photos.map((p, i) => (
          <li key={p.id}>
            <div className="cw-thumb" role="img" aria-label={`Photo ${i + 1}`}>Photo {i + 1}</div>
            {p.state === 'uploaded' && <StatusBadge tone="ok">Uploaded</StatusBadge>}
            {p.state === 'uploading' && <StatusBadge tone="prog">Uploading</StatusBadge>}
            {p.state === 'failed' && <StatusBadge tone="prob">Failed</StatusBadge>}
          </li>
        ))}
      </ul>
      {uploading.length > 0 && <p role="status" className="cw-sm">Uploading {uploading.length === 1 ? 'a photo' : `${uploading.length} photos`}.</p>}
      {failed.map((p) => (
        <div key={p.id} className="notice notice-error" role="alert">
          <span className="icon-dot" aria-hidden="true">!</span>
          <div className="flex-1">
            <p className="notice-title"><StatusBadge tone="prob">Failed</StatusBadge> A photo did not upload</p>
            <p>Photo {photos.indexOf(p) + 1} did not upload. Your other photos are safe.</p>
            <button type="button" className="btn" onClick={() => void run(p)}>Try again with photo {photos.indexOf(p) + 1}</button>
          </div>
        </div>
      ))}

      <h3 className="h3">Customer signature</h3>
      <SignaturePad saved={signature !== null} onSave={(b) => void saveSignature(b)} busy={sigBusy} failed={sigFailed} />
      <p className="cw-sm">If the customer cannot or will not sign, record the reason under haul-away or in your problem report. Missing evidence stops automatic completion.</p>

      <form onSubmit={submit} noValidate>
        <fieldset className="cw-fieldset">
          <legend className="cw-legend">Haul-away status of the old appliance</legend>
          {HAUL_OPTIONS.map((o) => (
            <label key={o.value} className="cw-choice">
              <input type="radio" name="haul" value={o.value} checked={haul === o.value} onChange={() => setHaul(o.value)} />
              <span className="body">
                <span className="t">{o.title}</span>
                <span className="d">{o.text}</span>
                <span className="sel">Selected</span>
              </span>
            </label>
          ))}
        </fieldset>
        <div className={`cw-field field${reasonError ? ' err' : ''}`}>
          <label htmlFor="reason">Say why the old appliance could not be collected (required for &quot;Could not collect&quot;)</label>
          <textarea
            id="reason"
            name="reason"
            className="cw-textarea"
            value={reason}
            aria-invalid={reasonError ? true : undefined}
            aria-describedby={reasonError ? 'reason-err' : undefined}
            onChange={(e) => setReason(e.target.value)}
          />
          {reasonError && <p id="reason-err" className="errmsg" role="alert">Error: say why the old appliance could not be collected.</p>}
        </div>
        <div className="actions">
          <button type="submit" className="btn btn-primary" disabled={uploading.length > 0 || sigBusy}>Review evidence</button>
        </div>
      </form>
    </div>
  );
}
