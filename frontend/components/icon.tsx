import type { CSSProperties } from 'react';

const paths: Record<string, string> = {
  profile: 'M20 21v-2a7 7 0 0 0-14 0v2M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
  lock: 'M6 10h12v11H6ZM8 10V6a4 4 0 0 1 8 0v4M12 14v3',
  leaf: 'M20 4C10 2 3 7 5 14c2 7 13 7 15-10ZM4 21 15 10M9 16l-1-5',
  parcels: 'M8 20v-5H4l4-7H6l4-6 4 6h-2l4 7h-4v5M17 5l4 6h-2l3 5h-5',
  chart: 'M3 17l6-6 4 3 8-9M15 5h6v6',
  calendar: 'M5 4h14a2 2 0 0 1 2 2v14H3V6a2 2 0 0 1 2-2ZM7 2v4M17 2v4M3 10h18M7 14h2M13 14h2M7 17h2M13 17h2',
  pin: 'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  search: 'M21 21l-5-5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0',
  download: 'M12 3v12M7 10l5 5 5-5M4 16v5h16v-5',
  help: 'M9 9a3 3 0 1 1 5 2c-2 1-2 2-2 3M12 17h.01M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0',
  menu: 'M4 6h16M4 12h16M4 18h16',
  arrow: 'M5 12h14M14 7l5 5-5 5',
};
export function Icon({ name, style }: { name: string; style?: CSSProperties }) {
  return <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={style}><path d={paths[name] ?? paths.leaf} /></svg>;
}
