import { randomUUID } from 'node:crypto';

const manager = { id: '67676767-6767-4767-8767-676767676767', email: 'manager@olivesmart.test', displayName: 'Gestionnaire de test', role: 'ADMIN', enabled: true };
const farmer = { id: '56565656-5656-4656-8656-565656565656', email: 'farmer-admin-test@olivesmart.test', displayName: 'Exploitant de test', role: 'FARMER', enabled: true };
const agronomist = { id: '45454545-4545-4545-8545-454545454545', email: 'agro-admin-test@olivesmart.test', displayName: 'Agronome de test', role: 'AGRONOMIST', enabled: true };
const parcels = [1, 2, 3].map(n => ({ id: `${n}`.repeat(8)+'-'+`${n}`.repeat(4)+'-4'+`${n}`.repeat(3)+'-8'+`${n}`.repeat(3)+'-'+`${n}`.repeat(12), name: `Oliveraie de test ${n}`, sourceId: `DEMO_${n}`, region: 'Région de démonstration' }));
let users, assignments, events, expiredPut, refreshCount;
function reset() {
  users = [manager, farmer, agronomist, { ...farmer, id: '34343434-3434-4434-8434-343434343434', email: 'disabled@olivesmart.test', displayName: 'Compte désactivé', enabled: false }];
  assignments = new Map([[farmer.id, new Set([parcels[0].id])],['34343434-3434-4434-8434-343434343434',new Set([parcels[2].id])]]); events = []; expiredPut = false; refreshCount = 0;
}
reset();
const summary = ({ id, email, displayName, role, enabled }) => ({ id, email, displayName, role, enabled });
const identity = user => ({ id: user.id, email: user.email, displayName: user.displayName, roles: [user.role] });
const tokens = (accessToken, refreshToken) => ({ accessToken, refreshToken, tokenType: 'Bearer', expiresIn: 900, refreshExpiresAt: new Date(Date.now()+3600000).toISOString() });
const page = (items, url) => {
  const index=Number(url.searchParams.get('page')||0), size=Number(url.searchParams.get('size')||20);
  return { items: items.slice(index*size,(index+1)*size), page:index,size,totalElements:items.length,totalPages:Math.ceil(items.length/size) };
};
export async function handleAdminRequest(request,response) {
  const url = new URL(request.url,'http://127.0.0.1');
  const path = url.pathname;
  const bearer = request.headers.authorization || '';
  const actor = bearer.startsWith('Bearer manager-access') ? manager : bearer.startsWith('Bearer managed-') ? users.find(u => bearer === `Bearer managed-${u.id}`) : undefined;
  const json = (status,body) => response.writeHead(status,{'Content-Type':'application/json'}).end(JSON.stringify(body));
  const input = async () => { const chunks=[];for await (const c of request)chunks.push(c);return JSON.parse(Buffer.concat(chunks).toString()||'{}'); };
  if(path==='/__admin/reset') { reset(); json(200,{});return true; }
  if(path==='/__admin/state') { json(200,{events,refreshCount,assignments:Object.fromEntries([...assignments].map(([id,set])=>[id,[...set]]))});return true; }
  if(path==='/api/auth/login') {
    // Preserve the existing gateway fixture's login routes without consuming its body.
    const chunks=[];for await(const c of request)chunks.push(c);
    const raw=Buffer.concat(chunks);const body=JSON.parse(raw.toString());
    const user=users.find(u=>u.email===body.email);
    if(!user) { request.fixtureLoginBody=body;return false; }
    if(!user.enabled || body.password!==(user.password || 'AdminFixturePassword2026!'))json(401,{});
    else json(200,tokens(user.id===manager.id?'manager-access':`managed-${user.id}`,user.id===manager.id?'manager-refresh':`managed-refresh-${user.id}`));
    return true;
  }
  if(path==='/api/auth/me' && actor) { json(200,identity(actor));return true; }
  if(path==='/api/auth/refresh') {
    const body=await input();
    if(body.refreshToken!=='manager-refresh') { request.fixtureRefreshBody=body;return false; }
    refreshCount++;json(200,tokens('manager-access-2','manager-refresh-2'));return true;
  }
  if(path==='/api/auth/logout') {
    const body=await input();
    if(!body.refreshToken?.startsWith('manager-') && !body.refreshToken?.startsWith('managed-')) { request.fixtureLogoutBody=body;return false; }
    response.writeHead(204).end();return true;
  }
  const access=/^\/api\/admin\/parcels\/([^/]+)\/access\/([^/]+)$/.exec(path);
  if(path.startsWith('/api/auth/users') || path==='/api/admin/parcels' || access) {
    if(actor?.role!=='ADMIN') { json(403,{});return true; }
    events.push({method:request.method,path,query:url.search});
    if(path==='/api/auth/users') {
      if(request.method==='POST') {
        const body=await input();
        if(users.some(u=>u.email.toLowerCase()===body.email.toLowerCase()))json(409,{code:'account_exists'});
        else { const user={...body,email:body.email.toLowerCase(),id:randomUUID(),enabled:true};users.push(user);json(201,identity(user)); }
      } else {
        const q=(url.searchParams.get('q')||'').toLowerCase(), role=url.searchParams.get('role');
        if(q==='upstream-error')json(503,{message:'private upstream details'});
        else json(200,page(users.filter(u=>(!role||u.role===role)&&(u.email.toLowerCase().includes(q)||u.displayName.toLowerCase().includes(q))).map(summary),url));
      }
    } else if(path.startsWith('/api/auth/users/')) {
      const user=users.find(u=>u.id===path.split('/').at(-1));json(user?200:404,user?summary(user):{});
    } else if(path==='/api/admin/parcels') {
      const assigned=url.searchParams.get('assignedTo'),q=(url.searchParams.get('q')||'').toLowerCase();
      json(200,page(parcels.filter(p=>(!assigned||assignments.get(assigned)?.has(p.id))&&`${p.name} ${p.sourceId} ${p.region}`.toLowerCase().includes(q)),url));
    } else if(access) {
      const [,parcelId,userId]=access;
      if(!parcels.some(p=>p.id===parcelId)) {json(404,{});return true;}
      if(request.method==='PUT' && bearer==='Bearer manager-access' && !expiredPut) { expiredPut=true;json(401,{});return true; }
      const set=assignments.get(userId)||new Set();
      if(request.method==='PUT')set.add(parcelId);else if(request.method==='DELETE')set.delete(parcelId);
      assignments.set(userId,set);response.writeHead(204).end();
    }
    return true;
  }
  if(actor && actor.role!=='ADMIN' && path.startsWith('/api/parcels')) {
    const parcelId=path.split('/')[3];
    if(parcelId && !assignments.get(actor.id)?.has(parcelId))json(404,{});
    else if(!parcelId)json(200,page(parcels.filter(p=>assignments.get(actor.id)?.has(p.id)),url));
    else json(200,{parcelId,items:[]});
    return true;
  }
  return false;
}
