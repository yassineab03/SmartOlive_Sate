import { Workspace } from '../components/workspace';
import { demoMode } from '../lib/server/gateway';

export const dynamic = 'force-dynamic';

export default function Home() {
  return <Workspace demo={demoMode()} />;
}
