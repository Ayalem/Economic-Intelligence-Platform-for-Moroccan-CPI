'use client';
import { useEffect, useRef } from 'react';

/** Thin wrapper over the cartesian Plotly bundle (scatter, bar, heatmap). */
export default function Plot({ data, layout, config, height = 360, className = '', onClick }) {
  const ref = useRef(null);
  const plotly = useRef(null);

  useEffect(() => {
    let cancelled = false;
    import('plotly.js-cartesian-dist-min').then((mod) => {
      if (cancelled || !ref.current) return;
      plotly.current = mod.default || mod;
      plotly.current.react(ref.current, data, layout, {
        displayModeBar: false, responsive: true, ...config,
      });
      if (onClick) {
        ref.current.removeAllListeners?.('plotly_click');
        ref.current.on?.('plotly_click', onClick);
      }
    });
    return () => { cancelled = true; };
  }, [data, layout, config, onClick]);

  useEffect(() => {
    const el = ref.current;
    const ro = new ResizeObserver(() => el && plotly.current?.Plots.resize(el));
    ro.observe(el);
    return () => {
      ro.disconnect();
      plotly.current?.purge(el);
    };
  }, []);

  return <div ref={ref} className={className} style={{ width: '100%', height }} />;
}
