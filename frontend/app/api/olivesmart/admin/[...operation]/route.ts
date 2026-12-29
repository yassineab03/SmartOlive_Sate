import { NextRequest, NextResponse } from 'next/server';
import type { AdminUser, Identity, Role } from '../../../../../lib/contracts';
import { ApiError, demoMode, type GatewayMethod } from '../../../../../lib/server/gateway';
import { authorized, requireSession, sessionCookie } from '../../../../../lib/server/sessions';

type Context = { params: Promise<{ operation: string[] }> };
const headers = { 'Cache-Control': 'no-store', Vary: 'Cookie' };
const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;
const roles: Role[] = ['ADMIN', 'FARMER', 'AGRONOMIST'];
const messages: Record<number, string> = {
  400: 'Vérifiez les champs et les paramètres de la demande.',
  401: 'Session expirée. Connectez-vous de nouveau.',
  403: 'Cet espace est réservé aux administrateurs.',
  404: 'Utilisateur ou parcelle introuvable.',
  409: 'Un compte utilise déjà cette adresse email.',
  429: 'Trop de demandes. Réessayez dans quelques minutes.',
  503: 'Le service est momentanément indisponible. Réessayez.',
};
function query(request: NextRequest, users: boolean) {
  const input = request.nextUrl.searchParams;
  const allowed = ['page', 'size', 'q', users ? 'role' : 'assignedTo'];
  for (const key of input.keys()) {
    if (!allowed.includes(key) || input.getAll(key).length !== 1) throw new ApiError(400);
  }
  const output = new URLSearchParams();
  for (const [key, fallback, max] of [['page', 0, 1_000_000], ['size', 20, 100]] as const) {
    const raw = input.get(key) ?? String(fallback);
    if (!/^\d+$/.test(raw) || !Number.isSafeInteger(Number(raw)) || Number(raw) > max || Number(raw) < (key === 'size' ? 1 : 0)) throw new ApiError(400);
    output.set(key, raw);
  }
  const q = input.get('q') ?? '';
  if (q.length > 100) throw new ApiError(400);
  output.set('q', q.trim());
  const filter = input.get(users ? 'role' : 'assignedTo');
  if (filter) {
    if (users ? !roles.includes(filter as Role) : !uuid.test(filter)) throw new ApiError(400);
    output.set(users ? 'role' : 'assignedTo', filter);
  }
  return output.toString();
}
function validEmail(email: string) {
  const parts = email.split('@');
  const domain = parts[1] ?? '';
  return parts.length === 2 && !!parts[0] && domain.includes('.') && !domain.startsWith('.') && !domain.endsWith('.') && !/\s/u.test(email);
}
async function objectBody(request: NextRequest) {
  const value: unknown = await request.json().catch(() => null);
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new ApiError(400);
  return value as Record<string, unknown>;
}
async function handle(request: NextRequest, context: Context) {
  try {
    const method = request.method as GatewayMethod;
    if (method !== 'GET' && (request.headers.get('origin') !== process.env.OLIVESMART_ORIGIN ||
        !process.env.OLIVESMART_ORIGIN || request.headers.get('content-type')?.split(';')[0] !== 'application/json')) throw new ApiError(403);
    const session = requireSession(request.cookies.get(sessionCookie)?.value);
    if (demoMode()) throw new ApiError(403);
    const viewer = await authorized<Identity>(session, '/api/auth/me');
    if (!viewer.roles.includes('ADMIN')) throw new ApiError(403);
    const operation = (await context.params).operation.join('/');
    if (method === 'GET' && (operation === 'users' || operation === 'parcels')) {
      const path = operation === 'users' ? '/api/auth/users' : '/api/admin/parcels';
      return NextResponse.json(await authorized(session, `${path}?${query(request, operation === 'users')}`), { headers });
    }
    if (method === 'POST' && operation === 'users') {
      if (request.nextUrl.search) throw new ApiError(400);
      const body = await objectBody(request);
      if (Object.keys(body).sort((left, right) => left.localeCompare(right)).join(',') !== 'displayName,email,password,role' ||
          typeof body.displayName !== 'string' || !body.displayName.trim() || body.displayName.trim().length > 100 ||
          typeof body.email !== 'string' || body.email.trim().length > 254 || !validEmail(body.email.trim()) ||
          typeof body.password !== 'string' || !body.password.trim() || body.password.length < 12 || body.password.length > 128 ||
          !roles.includes(body.role as Role)) throw new ApiError(400);
      const created = await authorized<Identity>(session, '/api/auth/users', {
        displayName: body.displayName.trim(), email: body.email.trim(), password: body.password, role: body.role,
      });
      return NextResponse.json(created, { status: 201, headers });
    }
    const access = /^parcels\/([^/]+)\/access\/([^/]+)$/.exec(operation);
    if ((method === 'PUT' || method === 'DELETE') && access) {
      const [, parcelId, userId] = access;
      if (!uuid.test(parcelId) || !uuid.test(userId) || request.nextUrl.search) throw new ApiError(400);
      if (Object.keys(await objectBody(request)).length) throw new ApiError(400);
      if (method === 'PUT') {
        const user = await authorized<AdminUser>(session, `/api/auth/users/${userId}`);
        if (!user.enabled || !['FARMER', 'AGRONOMIST'].includes(user.role)) throw new ApiError(400);
      }
      await authorized(session, `/api/admin/parcels/${parcelId}/access/${userId}`, undefined, method);
      return new NextResponse(null, { status: 204, headers });
    }
    throw new ApiError(404);
  } catch (error) {
    const status = error instanceof ApiError && error.status in messages ? error.status : 503;
    const response = NextResponse.json({ message: messages[status] }, { status, headers });
    if (status === 401) response.cookies.set(sessionCookie, '', {
      httpOnly: true, sameSite: 'lax', path: '/', maxAge: 0,
      secure: process.env.OLIVESMART_ORIGIN?.startsWith('https://') ?? false,
    });
    return response;
  }
}
export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const DELETE = handle;
