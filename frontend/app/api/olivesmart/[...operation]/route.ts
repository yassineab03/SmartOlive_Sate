import { NextRequest, NextResponse } from 'next/server';
import { demoCreate, demoList, demoGet } from '../../../../lib/server/demo-forecasts';
import type { Credentials, Identity } from '../../../../lib/contracts';
import { demoHistory, demoLogin, demoParcelDetail, demoParcelPage } from '../../../../lib/demo';
import { ApiError, demoMode, identity, login, revoke } from '../../../../lib/server/gateway';
import { authorized, closeSession, closeUserSessions, createSession, requireSession, sessionCookie } from '../../../../lib/server/sessions';

type Context = { params: Promise<{ operation: string[] }> };
const headers = { 'Cache-Control': 'no-store' };
const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;
const messages: Record<number, string> = {
  400: 'Requête invalide.',
  401: 'Session expirée. Connectez-vous de nouveau.',
  403: 'Vous n’avez pas accès à cette ressource.',
  404: 'Cette parcelle est introuvable ou inaccessible.',
  409: 'Cette demande a déjà été utilisée pour un autre mois. Préparez un nouveau calcul.',
  422: 'Les six mois précédents ne contiennent pas toutes les observations acceptées nécessaires.',
  502: 'La réponse du service de prévision est incompatible. Réessayez ultérieurement.',
  504: 'Le calcul prend trop de temps. Réessayez pour retrouver la même demande.',
  429: 'Trop de tentatives. Réessayez dans quelques minutes.',
  503: 'Le service est momentanément indisponible. Réessayez dans un instant.',
};

const json = (body: unknown, status = 200) => NextResponse.json(body, { status, headers });
const cookieOptions = () => ({
  httpOnly: true, sameSite: 'lax' as const, path: '/',
  secure: process.env.OLIVESMART_ORIGIN?.startsWith('https://') ?? false,
});

function errorResponse(error: unknown, signingIn = false) {
  const status = error instanceof ApiError && error.status in messages ? error.status : 503;
  const profileMessages: Record<string, string> = {
    current_password_invalid: 'Le mot de passe actuel est incorrect.',
    password_unchanged: 'Choisissez un mot de passe différent du précédent.',
    profile_demo_unavailable: 'La modification du compte nécessite une connexion aux services réels.',
  };
  const message = error instanceof ApiError && error.code && profileMessages[error.code]
    ? profileMessages[error.code] : status === 401 && signingIn ? 'Email ou mot de passe incorrect.' : messages[status];
  const response = json({ message, ...(error instanceof ApiError && error.code ? { code: error.code } : {}) }, status);
  if (status === 401 && !signingIn) response.cookies.set(sessionCookie, '', { ...cookieOptions(), maxAge: 0 });
  return response;
}

function integer(raw: string | null, min: number, max: number, fallback?: number) {
  const value = raw === null ? fallback : /^\d+$/.test(raw) ? Number(raw) : undefined;
  if (value === undefined || !Number.isSafeInteger(value) || value < min || value > max) throw new ApiError(400);
  return value;
}

async function credentials(request: NextRequest): Promise<Credentials> {
  const payload: unknown = await request.json().catch(() => null);
  if (!payload || typeof payload !== 'object' || !('email' in payload) || !('password' in payload) ||
    typeof payload.email !== 'string' || typeof payload.password !== 'string') throw new ApiError(400);
  const email = payload.email.trim();
  if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ||
      !payload.password || payload.password.length > 128) throw new ApiError(400);
  return { email, password: payload.password };
}

export async function POST(request: NextRequest, context: Context) {
  const operation = (await context.params).operation.join('/');
  const signingIn = operation === 'login';
  try {
    const host = request.headers.get('host');
    const origin = process.env.OLIVESMART_ORIGIN ||
      (demoMode() && host ? `${request.nextUrl.protocol}//${host}` : undefined);
    if (request.headers.get('origin') !== origin ||
        request.headers.get('content-type')?.split(';')[0] !== 'application/json') throw new ApiError(403);
    const id = request.cookies.get(sessionCookie)?.value;
    if (operation === 'account/profile' || operation === 'account/password') {
      const session = requireSession(id);
      if (demoMode()) throw new ApiError(403, 'profile_demo_unavailable');
      const viewer = await authorized<Identity>(session, '/api/auth/me');
      if (!viewer.roles.includes('ADMIN')) throw new ApiError(403);
      const body: unknown = await request.json().catch(() => null);
      if (!body || typeof body !== 'object' || Array.isArray(body)) throw new ApiError(400);
      if (operation === 'account/profile') {
        if (Object.keys(body).join(',') !== 'displayName' || !('displayName' in body) ||
            typeof body.displayName !== 'string' || !body.displayName.trim() || body.displayName.trim().length > 100) throw new ApiError(400);
        const updated = await authorized<Identity>(session, '/api/auth/me/profile', { displayName: body.displayName.trim() });
        session.identity = updated;
        return json({ identity: updated, demo: false });
      }
      if (Object.keys(body).sort().join(',') !== 'currentPassword,newPassword' ||
          !('currentPassword' in body) || typeof body.currentPassword !== 'string' || !body.currentPassword || body.currentPassword.length > 128 ||
          !('newPassword' in body) || typeof body.newPassword !== 'string' || !body.newPassword.trim() || body.newPassword.length < 12 || body.newPassword.length > 128) throw new ApiError(400);
      await authorized<void>(session, '/api/auth/me/password', { currentPassword: body.currentPassword, newPassword: body.newPassword });
      closeUserSessions(viewer.id);
      const response = new NextResponse(null, { status: 204, headers });
      response.cookies.set(sessionCookie, '', { ...cookieOptions(), maxAge: 0 });
      return response;
    }
    if (operation === 'logout') {
      const response = new NextResponse(null, { status: 204, headers });
      response.cookies.set(sessionCookie, '', { ...cookieOptions(), maxAge: 0 });
      try { await closeSession(id); } catch {
        const failure = json({ code: 'revocation_unconfirmed', message: 'La session locale est fermée. La révocation côté serveur n’a pas pu être confirmée.' }, 503);
        failure.cookies.set(sessionCookie, '', { ...cookieOptions(), maxAge: 0 });
        return failure;
      }
      return response;
    }
    const forecastRoute = /^parcels\/([^/]+)\/forecasts$/.exec(operation);
    if (forecastRoute) {
      const parcelId = forecastRoute[1];
      if (!uuid.test(parcelId)) throw new ApiError(400);
      const session = requireSession(id);
      const body: unknown = await request.json().catch(() => null);
      if (!body || typeof body !== 'object' || Array.isArray(body) ||
          Object.keys(body).sort().join(',') !== 'requestId,targetMonth' ||
          !('requestId' in body) || typeof body.requestId !== 'string' || !uuid.test(body.requestId) ||
          !('targetMonth' in body) || typeof body.targetMonth !== 'string' ||
          !/^20[0-9]{2}-(0[1-9]|1[0-2])$/.test(body.targetMonth) ||
          body.targetMonth < '2001-01' || body.targetMonth > new Date().toISOString().slice(0, 7)) throw new ApiError(400);
      const input = { requestId: body.requestId, targetMonth: body.targetMonth };
      return json(demoMode() ? demoCreate(session.identity, parcelId, input)
        : await authorized(session, `/api/parcels/${parcelId}/forecasts`, input));
    }
    if (!signingIn) throw new ApiError(404);
    const input = await credentials(request);
    const demo = demoMode();
    const tokens = demo ? undefined : await login(input);
    try {
      const viewer = tokens ? await identity(tokens.accessToken) : demoLogin(input);
      if (!viewer) throw new ApiError(401);
      await closeSession(id);
      const session = createSession(viewer, tokens);
      const response = json({ identity: viewer, demo });
      response.cookies.set(sessionCookie, session.id, { ...cookieOptions(), expires: session.expires });
      return response;
    } catch (error) {
      if (tokens) await revoke(tokens.refreshToken).catch(() => undefined);
      throw error;
    }
  } catch (error) {
    return errorResponse(error, signingIn);
  }
}

export async function GET(request: NextRequest, context: Context) {
  try {
    const operation = (await context.params).operation;
    const [resource, parcelId, view] = operation;
    const session = requireSession(request.cookies.get(sessionCookie)?.value);
    const demo = demoMode();
    if (resource === 'session' && operation.length === 1) {
      const viewer = demo ? session.identity : await authorized<Identity>(session, '/api/auth/me');
      return json({ identity: viewer, demo });
    }
    if (resource !== 'parcels' || operation.length > 4) throw new ApiError(404);

    const query = request.nextUrl.searchParams;
    if (!parcelId) {
      const page = integer(query.get('page'), 0, 2_147_483_647, 0);
      const size = integer(query.get('size'), 1, 100, 20);
      return json(demo ? demoParcelPage(session.identity, page, size)
        : await authorized(session, `/api/parcels?page=${page}&size=${size}`));
    }
    if (view === 'forecasts' && uuid.test(parcelId)) {
      const forecastId = operation[3];
      if (forecastId && !uuid.test(forecastId)) throw new ApiError(404);
      const page = integer(query.get('page'), 0, 1_000_000, 0);
      const size = integer(query.get('size'), 1, 100, 20);
      if (!demo) return json(await authorized(session, `/api/parcels/${parcelId}/forecasts` +
        (forecastId ? `/${forecastId}` : `?page=${page}&size=${size}`)));
      return json(forecastId ? demoGet(session.identity, parcelId, forecastId) : demoList(session.identity, parcelId, page, size));
    }
    if (!uuid.test(parcelId) || operation.length > 3 || (view && view !== 'observations')) throw new ApiError(404);
    const path = `/api/parcels/${parcelId}`;
    const year = view ? integer(query.get('year'), 2000, 2100) : undefined;
    if (!demo) return json(await authorized(session, year ? `${path}/observations?year=${year}` : path));
    const parcel = demoParcelDetail(session.identity, parcelId);
    if (!parcel) throw new ApiError(404);
    return json(year ? demoHistory(parcel, year) : parcel);
  } catch (error) {
    return errorResponse(error);
  }
}
