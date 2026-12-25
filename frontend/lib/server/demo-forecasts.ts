// Server-only fixtures. Never imported or used by real inference mode.
import { randomUUID } from 'node:crypto';
import type { Forecast, ForecastPage, Identity } from '../contracts';
import { demoParcelDetail } from '../demo';
import { ApiError } from './gateway';

const forecasts = new Map<string, Forecast>();
const keys = new Map<string, string>();
function access(viewer: Identity, parcel: string) {
  if (!demoParcelDetail(viewer, parcel)) throw new ApiError(404);
}
export function demoCreate(viewer: Identity, parcel: string, body: { requestId: string; targetMonth: string }): Forecast {
  access(viewer, parcel);
  const key = `${viewer.id}:${body.requestId}`;
  const previous = keys.get(key);
  if (previous) {
    const old = forecasts.get(previous)!;
    if (old.parcelId !== parcel || old.targetMonth !== body.targetMonth) throw new ApiError(409);
    return old;
  }
  if (parcel === '33333333-3333-4333-8333-333333333333') throw new ApiError(422);
  if (forecasts.size >= 1000) throw new ApiError(503);
  const [year, month] = body.targetMonth.split('-').map(Number);
  const inputObservations = Array.from({ length: 6 }, (_, i) => {
    const d = new Date(Date.UTC(year, month - 7 + i, 1));
    return { month: d.toISOString().slice(0, 7), ndvi: 0.5, savi: 0.3, red: 0.1, nir: 0.3, accepted: true as const };
  });
  const result: Forecast = { id: randomUUID(), parcelId: parcel, requestedBy: viewer.id, ...body,
    createdAt: new Date().toISOString(), predictedNdvi: 0.54, modelVersion: 'DEMO-FICTIF',
    preprocessingVersion: 'DEMO-FICTIF', horizonMonths: 1, inputObservations,
    inputProvenance: inputObservations.map((o) => ({ month: o.month, provider: 'DEMO-NON-SCIENTIFIQUE' })),
    warnings: ['Valeurs entièrement fictives de démonstration. Aucun modèle scientifique exécuté.'] };
  forecasts.set(result.id, result); keys.set(key, result.id);
  return result;
}
export function demoList(viewer: Identity, parcel: string, page: number, size: number): ForecastPage {
  access(viewer, parcel);
  const all = [...forecasts.values()].filter((f) => f.parcelId === parcel)
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt) || b.id.localeCompare(a.id));
  return { items: all.slice(page * size, (page + 1) * size), page, size, totalElements: all.length, totalPages: Math.ceil(all.length / size) };
}
export function demoGet(viewer: Identity, parcel: string, id: string): Forecast {
  access(viewer, parcel);
  const result = forecasts.get(id);
  if (!result || result.parcelId !== parcel) throw new ApiError(404);
  return result;
}
