import { newIdempotencyKey } from '../../lib/api-client';

export type KeyName = 'authorize' | 'order' | 'reserve';

/** One Idempotency-Key per money step. A retry reuses it; only `rotate` (new card, new price) makes a new one. */
export class PaymentKeys {
  private keys: Record<KeyName, string> = { authorize: newIdempotencyKey(), order: newIdempotencyKey(), reserve: newIdempotencyKey() };

  get(name: KeyName): string {
    return this.keys[name];
  }

  rotate(...names: KeyName[]): void {
    for (const n of names.length > 0 ? names : (['authorize', 'order', 'reserve'] as KeyName[])) this.keys[n] = newIdempotencyKey();
  }
}
