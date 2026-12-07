const nf = (d) => new Intl.NumberFormat('fr-FR', { minimumFractionDigits: d, maximumFractionDigits: d });

export const num = (v, d = 1) => (v == null || Number.isNaN(v) ? '–' : nf(d).format(v));
export const pct = (v, d = 1) => (v == null ? '–' : `${num(v, d)} %`);
export const signedPct = (v, d = 1) => (v == null ? '–' : `${v > 0 ? '+' : ''}${num(v, d)} %`);
export const pp = (v, d = 1) => (v == null ? '–' : `${v > 0 ? '+' : ''}${num(v, d)} pt`);
export const pval = (p) => (p == null ? '–' : p < 0.001 ? '< 0,001' : num(p, 3));
/** 'p = 0,082' or 'p < 0,001' */
export const pText = (p) => (p == null ? 'p indisponible' : p < 0.001 ? 'p < 0,001' : `p = ${num(p, 3)}`);

const monthFmt = new Intl.DateTimeFormat('fr-FR', { month: 'long', year: 'numeric', timeZone: 'UTC' });
export const monthYear = (iso) => (iso ? monthFmt.format(new Date(iso)) : '–');
