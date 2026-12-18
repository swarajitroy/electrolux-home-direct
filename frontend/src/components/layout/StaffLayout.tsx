import { createContext, useContext, useEffect, useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import { useAuth } from '../../lib/auth-context';
import { ROUTES } from '../../routes';
import { Layout } from './Layout';

interface JobRefContextValue {
  setJobReference: (ref: string | null) => void;
}
const JobRefContext = createContext<JobRefContextValue>({ setJobReference: () => undefined });

/** Crew job pages call this so the header shows the job reference. */
export function useJobReference(reference: string | null | undefined): void {
  const { setJobReference } = useContext(JobRefContext);
  useEffect(() => {
    setJobReference(reference ?? null);
    return () => setJobReference(null);
  }, [reference, setJobReference]);
}

export type StaffVariant = 'crew' | 'care';

function StaffHeader({ variant, jobReference }: { variant: StaffVariant; jobReference: string | null }) {
  const { logout } = useAuth();
  const care = variant === 'care';
  return (
    <>
      <div className="dark-surface">
        <div className="container-page bar py-2 text-sm">
          <span>{care ? 'Signed in as care agent' : 'Signed in as crew partner'}</span>
          <nav aria-label="Utility" className="flex items-center gap-5">
            <a href="#main">{care ? 'Report a problem with this record' : 'Report a problem'}</a>
            <button type="button" className="btn" onClick={() => void logout()}>Sign out</button>
          </nav>
        </div>
      </div>
      <header className="border-b border-hair">
        <div className="container-page bar site-bar">
          <Link className="logo" to={care ? ROUTES.care : ROUTES.crewJobs} aria-label={care ? 'Electrolux Home Direct care, record start' : 'Electrolux Home Direct crew, job start'}>
            {care ? 'Home Direct care' : 'Home Direct crew'}
          </Link>
          {care ? (
            <nav aria-label="Main">
              <ul className="m-0 flex list-none flex-wrap p-0">
                <li><NavLink className="nav-link" to={ROUTES.care} end>Order record</NavLink></li>
                <li><a className="nav-link" href="#damage-case">Damage case</a></li>
              </ul>
            </nav>
          ) : (
            jobReference && <p className="m-0">Job reference: {jobReference}</p>
          )}
        </div>
      </header>
    </>
  );
}

/** Staff shell: crew ("Home Direct crew", 55px controls) and care ("Home Direct care") variants. */
export function StaffLayout({ variant }: { variant: StaffVariant }) {
  const [jobReference, setJobReference] = useState<string | null>(null);
  return (
    <JobRefContext.Provider value={{ setJobReference }}>
      <Layout header={<StaffHeader variant={variant} jobReference={jobReference} />} mainClassName={variant === 'crew' ? 'crew' : ''}>
        <Outlet />
      </Layout>
    </JobRefContext.Provider>
  );
}
