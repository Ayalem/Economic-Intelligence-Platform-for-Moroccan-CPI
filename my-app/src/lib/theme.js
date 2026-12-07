export const colors = {
  paper: '#F5F6FA',
  surface: '#FFFFFF',
  ink: '#1B2140',
  muted: '#5D6380',
  line: '#DADDE8',
  majorelle: '#4F46C8',
  saffron: '#D08A12',
  mint: '#2F8A6E',
  rose: '#C23B55',
};

export const modelColors = {
  naive: '#8A8FA6',
  snaive: '#B3B7C7',
  sarima: colors.majorelle,
  hw: colors.mint,
  prophet: colors.saffron,
  lstm: '#A3367A',
};

// 12-step categorical palette for COICOP divisions / cities
export const palette = [
  '#4F46C8', '#D08A12', '#2F8A6E', '#C23B55', '#3F8FC4', '#8D5BC1',
  '#7A8B2E', '#C2662D', '#2B5B8A', '#B04C8F', '#5E9E9E', '#6B6F88',
];

const font = { family: 'var(--font-plex), "IBM Plex Sans", system-ui, sans-serif', size: 12, color: colors.ink };

export function layout(overrides = {}) {
  const { xaxis, yaxis, legend, margin, ...rest } = overrides;
  return {
    autosize: true,
    font,
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    margin: { t: 16, r: 16, b: 40, l: 52, ...margin },
    hovermode: 'x unified',
    hoverlabel: { font: { ...font, size: 12 }, bgcolor: '#fff', bordercolor: colors.line },
    separators: ', ',
    xaxis: { gridcolor: 'rgba(0,0,0,0)', hoverformat: '%m/%Y', linecolor: colors.line, tickcolor: colors.line, ticks: 'outside', ...xaxis },
    yaxis: { gridcolor: '#ECEEF4', zerolinecolor: colors.line, automargin: true, ...yaxis },
    legend: { orientation: 'h', x: 0, y: -0.18, font: { size: 11 }, ...legend },
    ...rest,
  };
}
