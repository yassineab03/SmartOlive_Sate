import { randomBytes } from 'node:crypto';
import type { Identity, Tokens } from '../contracts';
import { ApiError, gateway, refresh, revoke, type GatewayMethod } from './gateway';

type Session = {
  identity: Identity;
  expiresAt: number;
  tokens?: Tokens;
  renewal?: Promise<Tokens>;
  closed?: boolean;
};

const sessions = new Map<string, Session>();
const maxSessions = 1000;
export const sessionCookie = 'olivesmart_session';

export function requireSession(id: string | undefined): Session {
  const session = id && sessions.get(id);
  if (!session || session.closed || session.expiresAt <= Date.now()) {
    if (id) sessions.delete(id);
    throw new ApiError(401);
  }
  return session;
}

export async function closeSession(id: string | undefined) {
  const session = id && sessions.get(id);
  if (!session || !id) return;
  session.closed = true;
  sessions.delete(id);
  if (session.renewal) await session.renewal.catch(() => undefined);
  if (session.tokens) await revoke(session.tokens.refreshToken);
}

// The authentication service already revoked every refresh family after a password change.
export function closeUserSessions(userId: string) {
  for (const [key, session] of sessions) {
    if (session.identity.id === userId) { session.closed = true; sessions.delete(key); }
  }
}

export function createSession(identity: Identity, tokens?: Tokens) {
  const now = Date.now();
  for (const [key, session] of sessions) {
    if (session.expiresAt <= now) sessions.delete(key);
  }
  const expiresAt = tokens ? Date.parse(tokens.refreshExpiresAt) : now + 60 * 60 * 1000;
  if (sessions.size >= maxSessions || !Number.isFinite(expiresAt) || expiresAt <= now) throw new ApiError(503);
  const id = randomBytes(32).toString('base64url');
  sessions.set(id, { identity, tokens, expiresAt });
  return { id, expires: new Date(expiresAt) };
}

async function renew(session: Session, expired: Tokens) {
  if (session.closed) throw new ApiError(401);
  if (session.tokens && session.tokens !== expired) return session.tokens;
  session.renewal ??= (async () => {
    try {
      const tokens = await refresh(expired.refreshToken);
      session.tokens = tokens;
      return tokens;
    } catch (error) {
      // A lost response might have consumed the old token. Never retry it.
      session.closed = true;
      throw error;
    } finally {
      session.renewal = undefined;
    }
  })();
  return session.renewal;
}

export async function authorized<T>(session: Session, path: string, body?: object, method?: GatewayMethod): Promise<T> {
  const tokens = session.tokens;
  if (!tokens || session.closed) throw new ApiError(401);
  try {
    return await gateway<T>(path, { accessToken: tokens.accessToken, body, method });
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 401)) throw error;
  }
  const rotated = await renew(session, tokens);
  if (session.closed) throw new ApiError(401);
  try {
    return await gateway<T>(path, { accessToken: rotated.accessToken, body, method });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) session.closed = true;
    throw error;
  }
}
