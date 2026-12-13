import { createServer } from 'node:http';
import { setTimeout } from 'node:timers/promises';

const identity = {
  id: '78787878-7878-4878-8878-787878787878',
  email: 'gateway@olivesmart.test',
  displayName: 'Compte de test gateway',
  roles: ['FARMER'],
};
let refreshCalls = 0;
let revoked = false;
const tokens = (number) => ({
  accessToken: `access-${number}`, refreshToken: `refresh-${number}`, tokenType: 'Bearer',
  expiresIn: 900, refreshExpiresAt: new Date(Date.now() + 60_000).toISOString(),
});

createServer(async (request, response) => {
  function json(status, body) {
    response.writeHead(status, { 'Content-Type': 'application/json' }).end(JSON.stringify(body));
  }
  async function payload() {
    const chunks = [];
    for await (const chunk of request) chunks.push(chunk);
    return JSON.parse(Buffer.concat(chunks).toString());
  }
  const path = new URL(request.url, 'http://127.0.0.1').pathname;
  switch (path) {
    case '/': return json(200, { refreshCalls, revoked });
    case '/api/auth/login': {
      const { email, password } = await payload();
      if (email !== identity.email || password !== 'PretendPassword') return json(401, {});
      refreshCalls = 0;
      revoked = false;
      return json(200, tokens(1));
    }
    case '/api/auth/me': return json(200, identity);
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
      if (request.headers.authorization === 'Bearer access-1') return json(401, {});
      if (request.headers.authorization !== 'Bearer access-2') return json(403, {});
      return json(200, { items: [], page: 0, size: 20, totalElements: 0, totalPages: 0 });
    }
    default:
      return path.endsWith('/observations') ? json(503, {}) : json(403, {});
  }
}).listen(3102, '127.0.0.1');
