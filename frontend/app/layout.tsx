import type { Metadata } from 'next';
import 'leaflet/dist/leaflet.css';
import './styles.css';

export const metadata: Metadata = {
  title: 'OliveSmart',
  description: 'Carte des parcelles et historique des observations NDVI.',
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="fr"><body>{children}</body></html>;
}
