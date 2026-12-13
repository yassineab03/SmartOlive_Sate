import { Workspace } from '../../../components/workspace';
import { demoMode } from '../../../lib/server/gateway';

export const dynamic = 'force-dynamic';

export default async function ParcelPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Workspace demo={demoMode()} parcelId={id} />;
}
