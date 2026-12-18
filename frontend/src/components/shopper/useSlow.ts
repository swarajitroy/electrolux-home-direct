import { useEffect, useState } from 'react';

/** True once `active` has stayed true for `ms` milliseconds (the "taking longer than usual" message). */
export function useSlow(active: boolean, ms = 5000): boolean {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!active) {
      setSlow(false);
      return;
    }
    const t = window.setTimeout(() => setSlow(true), ms);
    return () => window.clearTimeout(t);
  }, [active, ms]);
  return slow;
}
