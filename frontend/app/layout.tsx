import type { Metadata, Viewport } from 'next';
import 'leaflet/dist/leaflet.css';
import './styles.css';

export const metadata: Metadata = {
  title: 'OliveSmart · Vos oliveraies au fil des saisons',
  description: 'Suivez vos parcelles, consultez les observations satellite Sentinel-2 et prévoyez le NDVI du mois suivant.',
};
export const viewport: Viewport = { themeColor: '#236b48' };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="fr"><body>{children}</body></html>;
}
