import type { ReactNode } from 'react';

export type NoticeVariant = 'info' | 'error' | 'success' | 'pending';

const ICONS: Record<NoticeVariant, string> = { info: 'i', error: '!', success: '\u2713', pending: '\u25D7' };
const CLASS: Record<NoticeVariant, string> = {
  info: '',
  error: 'notice-error',
  success: 'notice-success',
  pending: 'notice-pending',
};

interface NoticeProps {
  variant?: NoticeVariant;
  title: string;
  children?: ReactNode;
}

/** Icon plus text on every variant; colour is never the only signal. Errors use role=alert, others role=status. */
export function Notice({ variant = 'info', title, children }: NoticeProps) {
  return (
    <div className={`notice ${CLASS[variant]}`.trim()} role={variant === 'error' ? 'alert' : 'status'}>
      <span className="icon-dot" aria-hidden="true">
        {ICONS[variant]}
      </span>
      <div className="flex-1">
        <p className="notice-title">{title}</p>
        {children}
      </div>
    </div>
  );
}
