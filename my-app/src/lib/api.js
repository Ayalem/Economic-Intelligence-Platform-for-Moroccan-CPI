'use client';
import { useCallback, useEffect, useState } from 'react';

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

export async function fetchJson(path) {
  let res;
  try {
    res = await fetch(`${API_URL}${path}`);
  } catch {
    throw new Error(`L'API ne répond pas à ${API_URL}. Lancez le backend : python backend/app.py`);
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new Error(body?.error || `Erreur ${res.status} sur ${path}`);
  if (body == null) throw new Error(`Réponse illisible (JSON invalide) pour ${path}`);
  return body;
}

/** Fetch `path` (re-runs when it changes). Pass null to skip. */
export function useApi(path) {
  const [state, setState] = useState({ data: null, error: null, loading: Boolean(path) });

  const load = useCallback(() => {
    if (!path) return () => {};
    let active = true;
    setState((s) => ({ ...s, loading: true, error: null }));
    fetchJson(path)
      .then((data) => active && setState({ data, error: null, loading: false }))
      .catch((error) => active && setState({ data: null, error, loading: false }));
    return () => { active = false; };
  }, [path]);

  useEffect(() => load(), [load]);
  return { ...state, reload: load };
}
