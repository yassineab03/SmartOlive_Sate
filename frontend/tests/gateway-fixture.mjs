import { createServer } from 'node:http';
import { setTimeout } from 'node:timers/promises';
import { handleAdminRequest } from './admin-fixture.mjs';

const identity = {
  id: '78787878-7878-4878-8878-787878787878',
  email: 'gateway@olivesmart.test',
  displayName: 'Compte de test gateway',
  roles: ['FARMER'],
};
let refreshCalls = 0;
let revoked = false;
let pendingForecastId;
const admin = { ...identity, id: '68686868-6868-4868-8868-686868686868', email: 'admin@olivesmart.test', displayName: 'Admin de test', roles: ['ADMIN'] };
let adminPassword = 'PretendAdminPassword';
const tokens = (number) => ({
  accessToken: `access-${number}`, refreshToken: `refresh-${number}`, tokenType: 'Bearer',
  expiresIn: 900, refreshExpiresAt: new Date(Date.now() + 60_000).toISOString(),
});

createServer(async (request, response) => {
  function json(status, body) {
    response.writeHead(status, { 'Content-Type': 'application/json' }).end(JSON.stringify(body));
  }
  async function payload() {
    if(request.fixtureLoginBody)return request.fixtureLoginBody;
    if(request.fixtureRefreshBody)return request.fixtureRefreshBody;
    if(request.fixtureLogoutBody)return request.fixtureLogoutBody;
    const chunks = [];
    for await (const chunk of request) chunks.push(chunk);
    return JSON.parse(Buffer.concat(chunks).toString());
  }
  const path = new URL(request.url, 'http://127.0.0.1').pathname;
  if(await handleAdminRequest(request,response))return;
  switch (path) {
    case '/': return json(200, { refreshCalls, revoked });
    case '/api/auth/login': {
      const { email, password } = await payload();
      if (email === admin.email) return password === adminPassword ? json(200, { ...tokens(1), accessToken: 'admin-access', refreshToken: 'admin-refresh' }) : json(401, {});
      if (email !== identity.email || password !== 'PretendPassword') return json(401, {});
      refreshCalls = 0;
      revoked = false;
      pendingForecastId = undefined;
      return json(200, tokens(1));
    }
    case '/api/auth/me': return json(200, request.headers.authorization === 'Bearer admin-access' ? admin : identity);
    case '/api/auth/me/profile': {
      if (request.headers.authorization !== 'Bearer admin-access') return json(403, {});
      admin.displayName = (await payload()).displayName;
      return json(200, admin);
    }
    case '/api/auth/me/password': {
      if (request.headers.authorization !== 'Bearer admin-access') return json(403, {});
      const body = await payload();
      if (body.currentPassword !== adminPassword) return json(403, {code:'current_password_invalid'});
      adminPassword = body.newPassword;
      return response.writeHead(204).end();
    }
    case '/api/auth/refresh': {
      const { refreshToken } = await payload();
      refreshCalls += 1;
      await setTimeout(120);
      return refreshCalls === 1 && refreshToken === 'refresh-1' ? json(200, tokens(2)) : json(401, {});
    }
    case '/api/auth/logout': {
      const { refreshToken } = await payload();
      revoked = refreshToken === 'refresh-2';
      return response.writeHead(204).end();
    }
    case '/api/parcels': {
      if (request.headers.authorization === 'Bearer admin-access') return json(200, { items: [], page: 0, size: 20, totalElements: 0, totalPages: 0 });
      if (request.headers.authorization === 'Bearer access-1') return json(401, {});
      if (request.headers.authorization !== 'Bearer access-2') return json(403, {});
      return json(200, { items: [], page: 0, size: 20, totalElements: 0, totalPages: 0 });
    }
    default:
      if (/^\/api\/parcels\/[^/]+\/forecasts(?:\/[^/]+)?$/.test(path)) {
        const body = request.method === 'POST' ? await payload() : null;
        if (request.headers.authorization === 'Bearer access-1') {
          pendingForecastId = body?.requestId;
          return json(401, {});
        }
        if (request.headers.authorization !== 'Bearer access-2') return json(403, {});
        if (body?.targetMonth === '2001-01') return json(422, {code:'insufficient_observations',message:'secret upstream details'});
        if (body?.targetMonth === '2001-02') return json(502, {code:'invalid_inference_response'});
        if (body?.targetMonth === '2001-03') return json(504, {code:'gateway_timeout'});
        if (pendingForecastId && body?.requestId !== pendingForecastId) return json(409, {});
        return json(200, {id:'99999999-9999-4999-8999-999999999999', ...body});
      }
      return path.endsWith('/observations') ? json(503, {}) : json(403, {});
  }
}).listen(3102, '127.0.0.1');
