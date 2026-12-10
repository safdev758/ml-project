import { createTheme, mergeThemeOverrides } from '@mantine/core';

// Palette: the Chréa cedar forest after rain
export const theme = createTheme({
  primaryColor: 'cedar',
  primaryShade: 8,
  colors: {
    cedar: ['#EEF5F0', '#DCE9E0', '#B9D3BF', '#94BC9F', '#6E9E7D', '#4E8262', '#3A6B4F', '#2D5C46', '#1D4433', '#163628'],
    fern: ['#F1F7EC', '#E1EED6', '#C6E3A6', '#A9CF86', '#8DB96A', '#7FA65A', '#5E8A4A', '#4C7A3A', '#3F6B2E', '#2F5422'],
    poppy: ['#FBEDEA', '#F5DAD4', '#EBB5AA', '#DE8D7E', '#D06957', '#C2503D', '#B23A2B', '#A8382A', '#8A2F22', '#6E251B'],
    resin: ['#FDF6E7', '#F6E3B8', '#F0D28E', '#EAC067', '#E3A73B', '#D39528', '#B97F1E', '#8A5A0A', '#6B4A06', '#4D3504'],
    stream: ['#EAF3F8', '#D7E6EF', '#B4D0E1', '#8DB7D0', '#6FA7C7', '#4C8BB0', '#3A779C', '#2A6283', '#1F4D68', '#163A4F'],
  },
  fontFamily: "'Atkinson Hyperlegible', 'Segoe UI', sans-serif",
  headings: { fontFamily: "'Familjen Grotesk', sans-serif", fontWeight: '700' },
  defaultRadius: 'md',
  black: '#1E2823',
  components: {
    Card: { defaultProps: { withBorder: true, radius: 'lg', padding: 'lg' } },
    Button: { defaultProps: { radius: 'md' } },
  },
});

export const workspaceTheme = mergeThemeOverrides(theme, createTheme({
  primaryColor: 'blue',
  primaryShade: 8,
  defaultRadius: 'sm',
  headings: { fontFamily: '"Segoe UI", system-ui, sans-serif', fontWeight: '650' },
  fontFamily: '"Segoe UI", system-ui, sans-serif',
  black: '#172338',
  components: {
    Card: { defaultProps: { radius: 'sm' } },
    Button: { defaultProps: { radius: 'sm' } },
    Badge: { defaultProps: { radius: 'sm' } },
  },
}));

export const SUBTYPE_COLORS = { SIRD: '#1D4433', MOD: '#7FA65A', SIDD: '#2A6283', MARD: '#D2B970' };
export const SUBTYPE_ON_DARK = { SIRD: '#C6E3A6', MOD: '#7FA65A', SIDD: '#6FA7C7', MARD: '#E5D29C' };
export const SUBTYPE_NAMES = {
  SIDD: 'Severe insulin-deficient diabetes',
  SIRD: 'Severe insulin-resistant diabetes',
  MOD: 'Mild obesity-related diabetes',
  MARD: 'Mild age-related diabetes',
};
