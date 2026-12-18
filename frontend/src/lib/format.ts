/** Display formatting of server-returned values only. No pricing arithmetic happens here. */

function minorToDecimalString(minor: number, digits: number): string {
  const negative = minor < 0;
  const raw = String(Math.abs(Math.trunc(minor))).padStart(digits + 1, '0');
  const whole = raw.slice(0, raw.length - digits);
  const frac = digits > 0 ? `.${raw.slice(raw.length - digits)}` : '';
  return `${negative ? '-' : ''}${whole}${frac}`;
}

export function formatMoney(minor: number | null | undefined, currency: string, locale: string): string {
  if (minor === null || minor === undefined || Number.isNaN(minor)) return '';
  try {
    const nf = new Intl.NumberFormat(locale, { style: 'currency', currency });
    const digits = nf.resolvedOptions().maximumFractionDigits ?? 2;
    return nf.format(Number(minorToDecimalString(minor, digits)));
  } catch {
    return `${minor} ${currency}`;
  }
}

function toDate(value: string | null | undefined): Date | null {
  if (!value) return null;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function formatDateTime(value: string | null | undefined, locale: string): string {
  const d = toDate(value);
  return d ? new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' }).format(d) : '';
}

export function formatDate(value: string | null | undefined, locale: string): string {
  const d = toDate(value);
  return d ? new Intl.DateTimeFormat(locale, { weekday: 'long', day: 'numeric', month: 'long' }).format(d) : '';
}

/** "Thursday 14 March, 10:00 to 12:00" style window label from the server's start and end. */
export function formatWindow(start: string | null | undefined, end: string | null | undefined, locale: string): string {
  const s = toDate(start);
  const e = toDate(end);
  if (!s || !e) return '';
  const time = new Intl.DateTimeFormat(locale, { hour: '2-digit', minute: '2-digit' });
  return `${formatDate(start, locale)}, ${time.format(s)} to ${time.format(e)}`;
}
