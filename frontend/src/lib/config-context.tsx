import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { api } from './api-client';
import type { PublicConfig } from '../types';

interface ConfigContextValue {
  config: PublicConfig | null;
  loading: boolean;
  failed: boolean;
}

const ConfigContext = createContext<ConfigContextValue>({ config: null, loading: true, failed: false });

export function ConfigProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<ConfigContextValue>({ config: null, loading: true, failed: false });

  useEffect(() => {
    let active = true;
    api
      .get<PublicConfig>('/config/public')
      .then((config) => {
        if (active) setState({ config, loading: false, failed: false });
      })
      .catch(() => {
        if (active) setState({ config: null, loading: false, failed: true });
      });
    return () => {
      active = false;
    };
  }, []);

  return <ConfigContext.Provider value={state}>{children}</ConfigContext.Provider>;
}

export function useConfig(): ConfigContextValue {
  return useContext(ConfigContext);
}
