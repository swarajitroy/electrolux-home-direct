import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../../lib/auth-context';
import { useConfig } from '../../lib/config-context';
import { ROUTES } from '../../routes';
import { HelpBand } from '../ui/HelpBand';
import { Layout } from './Layout';

const NAV = [
  { label: 'Products', to: ROUTES.home },
  { label: 'Delivery', to: ROUTES.deliveryWindow },
  { label: 'Help', to: '#help' },
] as const;

function sharesFor(pathname: string): string {
  if (pathname.startsWith('/delivery-window')) return 'step: Delivery window, postcode if entered, and any message shown on this page';
  if (pathname.startsWith('/fit-check')) return 'step: Fit and add-ons, your measurements if entered, and any message shown on this page';
  if (pathname.startsWith('/checkout')) return 'step: Pay, your order summary, and any message shown on this page';
  if (pathname.startsWith('/orders')) return 'your order reference, status shown, and any message shown on this page';
  return 'step: Postcode and products, postcode if entered, and any message shown on this page';
}

function NavItems() {
  return (
    <>
      {NAV.map((n) => (
        <li key={n.label}>
          {n.to.startsWith('#') ? (
            <a className="nav-link" href={n.to}>{n.label}</a>
          ) : (
            <NavLink className="nav-link" to={n.to} end>{n.label}</NavLink>
          )}
        </li>
      ))}
    </>
  );
}

function ShopperHeader() {
  const { user, logout } = useAuth();
  return (
    <>
      <div className="dark-surface">
        <div className="container-page bar py-2 text-sm">
          <span>Electrolux Home Direct</span>
          <nav aria-label="Utility" className="flex gap-5">
            <a href="#help">Help</a>
            <a href="#help">Contact support</a>
          </nav>
        </div>
      </div>
      <header className="border-b border-hair">
        <div className="container-page bar site-bar">
          <Link className="logo" to={ROUTES.home} aria-label="Electrolux Home Direct, home">Home Direct</Link>
          <nav className="hidden lg:block" aria-label="Main">
            <ul className="m-0 flex list-none p-0"><NavItems /></ul>
          </nav>
          <details className="mobile-menu lg:hidden">
            <summary>Menu</summary>
            <ul className="m-0 list-none p-0"><NavItems /></ul>
          </details>
          {user ? (
            <div className="flex items-center gap-2.5">
              <span>Signed in</span>
              <button type="button" className="btn" onClick={() => void logout()}>Sign out</button>
            </div>
          ) : (
            <Link className="btn" to={ROUTES.login}>Sign in</Link>
          )}
        </div>
      </header>
    </>
  );
}

function FooterColumn({ title, links }: { title: string; links: { label: string; to: string }[] }) {
  return (
    <div>
      <h2 className="mb-2 uppercase" style={{ fontSize: 'max(14px, 0.875rem)', lineHeight: 1.5 }}>{title}</h2>
      <ul className="m-0 list-none p-0">
        {links.map((l) => (
          <li key={l.label}>
            {l.to.startsWith('#') ? <a className="inline-block py-[5px]" href={l.to}>{l.label}</a> : <Link className="inline-block py-[5px]" to={l.to}>{l.label}</Link>}
          </li>
        ))}
      </ul>
    </div>
  );
}

function ShopperFooter() {
  const { config } = useConfig();
  const { pathname } = useLocation();
  return (
    <>
      <HelpBand shares={sharesFor(pathname)} />
      <footer className="dark-surface py-[25px]">
        <div className="container-page grid gap-[30px] lg:grid-cols-3">
          <FooterColumn title="Shop" links={[{ label: 'Find an appliance', to: ROUTES.home }, { label: 'Delivery windows', to: ROUTES.deliveryWindow }]} />
          <FooterColumn title="Help" links={[{ label: 'Contact support', to: '#help' }]} />
          <FooterColumn title="Your order" links={[{ label: 'Order status', to: ROUTES.orders }]} />
        </div>
      </footer>
      <div className="infobar">
        <div className="container-page">{config?.legal_text ?? 'Legal text is supplied by configuration for the launch market.'}</div>
      </div>
    </>
  );
}

/** Shopper shell bound to the wireframes (the "Wireframe for review" banner is intentionally not rendered). */
export function ShopperLayout() {
  return (
    <Layout header={<ShopperHeader />} footer={<ShopperFooter />}>
      <Outlet />
    </Layout>
  );
}
