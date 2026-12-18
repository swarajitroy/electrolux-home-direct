import type { ReactNode } from 'react';

interface LayoutProps {
  header: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
  mainClassName?: string;
}

/** Shared page frame: skip link, header, focusable main landmark, footer. */
export function Layout({ header, footer, children, mainClassName }: LayoutProps) {
  return (
    <>
      <a className="skip-link" href="#main">Skip to main content</a>
      {header}
      <main id="main" tabIndex={-1} className={`pb-[45px] pt-2.5 ${mainClassName ?? ''}`.trim()}>
        <div className="container-page">{children}</div>
      </main>
      {footer}
    </>
  );
}
