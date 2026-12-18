import { api } from '../api-client';
import type { EvidenceUpload } from '../../types';

/** POST /evidence/uploads (multipart field `file`). */
export function uploadEvidence(file: File): Promise<EvidenceUpload> {
  const form = new FormData();
  form.append('file', file);
  return api.postForm<EvidenceUpload>('/evidence/uploads', form);
}
