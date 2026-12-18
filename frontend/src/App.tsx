import { lazy, Suspense, type ComponentType, type LazyExoticComponent } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { RequireAuth } from './components/auth/RequireAuth';
import { ShopperLayout } from './components/layout/ShopperLayout';
import { StaffLayout } from './components/layout/StaffLayout';
import LoginPage from './pages/LoginPage';
import NotFoundPage from './pages/NotFoundPage';
import { ROUTE_DEFS, ROUTES, type LayoutKind, type RouteDef } from './routes';

type PageLoader = () => Promise<{ default: ComponentType }>;

// Every page file in src/pages is discovered here, keyed by file name, so UI tasks only add page files.
const loaders = import.meta.glob<{ default: ComponentType }>(['./pages/*.tsx', '!./pages/LoginPage.tsx', '!./pages/NotFoundPage.tsx']) as Record<string, PageLoader>;
const pages: Record<string, LazyExoticComponent<ComponentType>> = {};
for (const [file, loader] of Object.entries(loaders)) {
  const name = file.replace('./pages/', '').replace('.tsx', '');
  pages[name] = lazy(loader);
}

function Landing() {
  return (
    <div>
      <h1>Electrolux Home Direct</h1>
      <p>Find an appliance and a delivery window.</p>
    </div>
  );
}

function pageElement(def: RouteDef) {
  const Page = pages[def.page] ?? (def.path === ROUTES.home ? Landing : null);
  if (!Page) return null;
  const el = (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <Page />
    </Suspense>
  );
  return def.roles ? <RequireAuth roles={def.roles}>{el}</RequireAuth> : el;
}

const DeliveryWindowPage = pages.DeliveryWindowPage;

function routesFor(layout: LayoutKind, skipPath?: string) {
  return ROUTE_DEFS.filter((d) => d.layout === layout && d.path !== skipPath && pageElement(d) !== null).map((d) => (
    <Route key={d.path} path={d.path} element={pageElement(d)} />
  ));
}

export default function App() {
  return (
    <Routes>
      <Route element={<ShopperLayout />}>
        <Route path={ROUTES.login} element={<LoginPage />} />
        <Route
          path="/delivery-window"
          element={
            <Suspense fallback={<p role="status">Loading…</p>}>
              <DeliveryWindowPage />
            </Suspense>
          }
        />
        {routesFor('shopper', ROUTES.deliveryWindow)}
        <Route path="/not-found" element={<NotFoundPage />} />
      </Route>
      <Route element={<StaffLayout variant="crew" />}>{routesFor('crew')}</Route>
      <Route element={<StaffLayout variant="care" />}>{routesFor('care')}</Route>
      <Route path="*" element={<Navigate to={ROUTES.home} replace />} />
    </Routes>
  );
}
