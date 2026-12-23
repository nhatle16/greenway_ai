import { useEffect, useState } from 'react';
import type { ThreadState } from '../lib/trip';

/** The thread's trip context and the user's facts; refetched on thread switch and after each reply. */
export function useThreadState(threadId: string | null, userId: string, isStreaming: boolean) {
  // Kept with its thread id, so another thread's trip is never shown while loading or after a failed request
  const [loaded, setLoaded] = useState<{ threadId: string; state: ThreadState | null } | null>(null);

  useEffect(() => {
    if (!threadId || isStreaming) return;
    const ctrl = new AbortController();
    fetch(`/api/threads/${encodeURIComponent(threadId)}/state?user_id=${encodeURIComponent(userId)}`, { signal: ctrl.signal })
      .then(r => (r.ok ? r.json() : null))
      .then(state => setLoaded({ threadId, state }))
      .catch(() => {});
    return () => ctrl.abort();
  }, [threadId, userId, isStreaming]);

  return loaded?.threadId === threadId ? loaded.state : null;
}
