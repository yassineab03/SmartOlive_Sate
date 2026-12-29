import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { ApiError, gateway } from '../../lib/server/gateway';
import { authorized, createSession, requireSession, closeSession, closeUserSessions } from '../../lib/server/sessions';
import type { Tokens } from '../../lib/contracts';

const mockFetch=vi.fn();
const tokens:Tokens={accessToken:'test-access-1',refreshToken:'test-refresh-1',tokenType:'Bearer',expiresIn:900,refreshExpiresAt:new Date(Date.now()+3600000).toISOString()};
const identity={id:'user-session-fixture',email:'fixture@example.test',displayName:'Fixture',roles:['ADMIN'] as ['ADMIN']};
beforeEach(()=>{
  vi.stubEnv('OLIVESMART_MODE','gateway');vi.stubEnv('OLIVESMART_GATEWAY_URL','http://gateway.test');vi.stubGlobal('fetch',mockFetch);mockFetch.mockReset();
});
afterEach(()=>{closeUserSessions(identity.id);vi.unstubAllEnvs();vi.unstubAllGlobals();});
it('uses GET by default, POST for bodies and explicit access methods without exposing tokens',async()=>{
  mockFetch.mockResolvedValue(new Response(null,{status:204}));
  for(const method of ['PUT','DELETE'] as const){await gateway('/api/admin/access',{accessToken:'test-access',method});expect(mockFetch.mock.calls.at(-1)?.[1].method).toBe(method);}
  await gateway('/api/read');expect(mockFetch.mock.calls.at(-1)?.[1].method).toBe('GET');
  await gateway('/api/write',{body:{name:'Fixture'}});expect(mockFetch.mock.calls.at(-1)?.[1].method).toBe('POST');
});
it.each(['ftp://gateway.test','http://name:secret@gateway.test','http://gateway.test/path','http://gateway.test?q=x','http://gateway.test/#hash'])('refuses unexpected gateway configuration %s',async url=>{
  vi.stubEnv('OLIVESMART_GATEWAY_URL',url);await expect(gateway('/api/read')).rejects.toMatchObject({status:503});expect(mockFetch).not.toHaveBeenCalled();
});
it('preserves PUT when a protected operation renews its access token',async()=>{
  const methods:string[]=[];
  mockFetch.mockImplementation(async(url:URL,options:{method:string;headers:Record<string,string>})=>{
    methods.push(options.method);
    if(url.pathname==='/api/auth/refresh')return Response.json({...tokens,accessToken:'test-access-2',refreshToken:'test-refresh-2'});
    if(options.headers.Authorization==='Bearer test-access-1')return new Response(null,{status:401});
    return new Response(null,{status:204});
  });
  const created=createSession(identity,tokens),session=requireSession(created.id);
  await authorized(session,'/api/admin/access',undefined,'PUT');
  expect(methods).toEqual(['PUT','POST','PUT']);
});
it('maps malformed and unavailable upstream responses to safe errors',async()=>{
  mockFetch.mockRejectedValue(new Error('private transport'));await expect(gateway('/api/read')).rejects.toEqual(new ApiError(503));
  mockFetch.mockResolvedValue(new Response('broken json',{status:200}));await expect(gateway('/api/read')).rejects.toMatchObject({status:503});
  mockFetch.mockResolvedValue(Response.json({code:'account_exists',message:'private detail'},{status:409}));await expect(gateway('/api/write')).rejects.toMatchObject({status:409,code:'account_exists'});
});
it('clears local sessions and rejects unauthenticated or expired operations',async()=>{
  expect(()=>requireSession(undefined)).toThrow(ApiError);
  const created=createSession(identity,tokens),session=requireSession(created.id);closeUserSessions(identity.id);
  await expect(authorized(session,'/api/read')).rejects.toMatchObject({status:401});
  expect(()=>createSession(identity,{...tokens,refreshExpiresAt:'invalid'})).toThrow(ApiError);
  await expect(closeSession(undefined)).resolves.toBeUndefined();
});
