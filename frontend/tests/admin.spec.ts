import { expect, test } from '@playwright/test';

const origin='http://127.0.0.1:3101';
const api='/api/olivesmart';
const admin=`${api}/admin`;
const stub='http://127.0.0.1:3102';
const farmer='56565656-5656-4656-8656-565656565656';
const parcel='11111111-1111-4111-8111-111111111111';
const unknown='90909090-9090-4090-8090-909090909090';
const credentials={email:'manager@olivesmart.test',password:'AdminFixturePassword2026!'};
test.describe.configure({ mode:'serial' });
test.beforeEach(async({request})=>{ await request.post(`${stub}/__admin/reset`); });

test('ADMIN : listes filtrées, limites, origine, doublons et méthode conservée au renouvellement',async({request})=>{
  expect((await request.get(`${admin}/users`)).status()).toBe(401);
  await request.post(`${api}/login`,{headers:{Origin:origin},data:credentials});
  const result=await request.get(`${admin}/users?q=Exploitant&role=FARMER&size=1`);
  expect(result.status()).toBe(200);expect(result.headers()['cache-control']).toBe('no-store');
  expect(await result.json()).toMatchObject({totalElements:1,items:[{id:farmer,role:'FARMER'}]});
  expect(await result.text()).not.toMatch(/password|accessToken|refreshToken/);
  for(const query of ['size=0','size=101','page=-1','q='+'a'.repeat(101),'role=OWNER','page=0&page=1','unexpected=yes'])
    expect((await request.get(`${admin}/users?${query}`)).status()).toBe(400);
  const body={email:'new@olivesmart.test',displayName:'Nouveau compte',password:'TestNewAccount2026!',role:'AGRONOMIST'};
  expect((await request.post(`${admin}/users`,{headers:{Origin:'https://outside.test'},data:body})).status()).toBe(403);
  expect((await request.post(`${admin}/users`,{headers:{Origin:origin},data:{...body,enabled:true}})).status()).toBe(400);
  expect((await request.post(`${admin}/users`,{headers:{Origin:origin},data:{...body,password:'short'}})).status()).toBe(400);
  const created=await request.post(`${admin}/users`,{headers:{Origin:origin},data:body});
  expect(created.status()).toBe(201);expect(await created.text()).not.toContain(body.password);
  expect((await request.post(`${admin}/users`,{headers:{Origin:origin},data:body})).status()).toBe(409);
  const path=`${admin}/parcels/${parcel}/access/${farmer}`;
  expect((await request.put(path,{headers:{Origin:origin},data:{role:'ADMIN'}})).status()).toBe(400);
  expect((await request.put(path,{headers:{Origin:'https://outside.test'},data:{}})).status()).toBe(403);
  expect((await request.put(`${admin}/parcels/${parcel}/access/${unknown}`,{headers:{Origin:origin},data:{}})).status()).toBe(404);
  expect((await request.put(`${admin}/parcels/${parcel}/access/34343434-3434-4434-8434-343434343434`,{headers:{Origin:origin},data:{}})).status()).toBe(400);
  expect((await request.put(path,{headers:{Origin:origin},data:{}})).status()).toBe(204);
  let state=await(await request.get(`${stub}/__admin/state`)).json();
  expect(state.refreshCount).toBe(1);expect(state.events.filter((e:{method:string;path:string})=>e.path.includes('/access/')).map((e:{method:string})=>e.method)).toEqual(['PUT','PUT']);
  expect((await request.delete(path,{headers:{Origin:'https://outside.test'},data:{}})).status()).toBe(403);
  expect((await request.delete(path,{headers:{Origin:origin},data:{}})).status()).toBe(204);
  state=await(await request.get(`${stub}/__admin/state`)).json();expect(state.assignments[farmer]).toEqual([]);
  const failure=await request.get(`${admin}/users?q=upstream-error`);expect(failure.status()).toBe(503);expect(await failure.text()).not.toContain('private upstream');
});

test('FARMER et AGRONOMIST ne peuvent pas lister, créer, affecter ou retirer',async({request})=>{
  for(const email of ['farmer-admin-test@olivesmart.test','agro-admin-test@olivesmart.test']) {
    await request.post(`${api}/login`,{headers:{Origin:origin},data:{email,password:credentials.password}});
    for(const resource of ['users','parcels'])expect((await request.get(`${admin}/${resource}`)).status()).toBe(403);
    expect((await request.post(`${admin}/users`,{headers:{Origin:origin},data:{}})).status()).toBe(403);
    for(const method of ['PUT','DELETE'])expect((await request.fetch(`${admin}/parcels/${parcel}/access/${farmer}`,{method,headers:{Origin:origin},data:{}})).status()).toBe(403);
    await request.post(`${api}/logout`,{headers:{Origin:origin},data:{}});
  }
  const state=await(await request.get(`${stub}/__admin/state`)).json();expect(state.events).toEqual([]);
});

for(const width of [1280,390])test(`gestion ADMIN complète et retrait confirmé — écran ${width}px`,async({page,request})=>{
  await page.setViewportSize({width,height:900});
  await page.goto('/?view=admin');
  await page.getByLabel('Adresse email').fill(credentials.email);
  await page.getByLabel('Mot de passe',{exact:true}).fill(credentials.password);
  await page.getByRole('button',{name:'Se connecter',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Comptes utilisateurs',exact:true})).toBeVisible();
  const email=`ui-${width}@olivesmart.test`;
  await page.getByLabel('Nom du nouvel utilisateur').fill(`Exploitant ${width}`);
  await page.getByLabel('Email du nouvel utilisateur').fill(email);
  await page.getByLabel('Mot de passe initial').fill('CreatedUiPassword2026!');
  await page.getByLabel('Rôle du nouvel utilisateur').selectOption('FARMER');
  await page.getByRole('button',{name:'Créer le compte',exact:true}).click();
  await expect(page.getByText(`Le compte ${email} a été créé.`,{exact:true})).toBeVisible();
  await expect(page.getByText('Aucune parcelle affectée à ce compte.',{exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Affecter Oliveraie de test 1',exact:true}).click();
  await expect(page.getByText('Accès accordé à Oliveraie de test 1.',{exact:true})).toBeVisible();
  await page.reload();
  await page.getByLabel('Nom ou email').fill(email);await page.getByRole('button',{name:'Rechercher un compte',exact:true}).click();
  await page.getByRole('button',{name:`Gérer les parcelles de Exploitant ${width}`,exact:true}).click();
  await expect(page.getByRole('button',{name:'Retirer l’accès à Oliveraie de test 1',exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Retirer l’accès à Oliveraie de test 1',exact:true}).click();
  await page.getByRole('button',{name:'Annuler',exact:true}).click();
  await expect(page.getByRole('button',{name:'Retirer l’accès à Oliveraie de test 1',exact:true})).toBeVisible();
  if(width===390)expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true);
  await page.screenshot({path:`test-results/admin-${width}.png`,fullPage:true});
  await page.getByRole('button',{name:'Retirer l’accès à Oliveraie de test 1',exact:true}).click();
  await page.getByRole('button',{name:'Confirmer le retrait',exact:true}).click();
  await expect(page.getByText('Accès retiré pour Oliveraie de test 1.',{exact:true})).toBeVisible();
  await expect(page.getByText('Aucune parcelle affectée à ce compte.',{exact:true})).toBeVisible();
  // An independent user session immediately loses parcel and history access.
  await request.post(`${api}/login`,{headers:{Origin:origin},data:{email,password:'CreatedUiPassword2026!'}});
  for(const suffix of ['', '/observations?year=2025', '/forecasts'])expect((await request.get(`${api}/parcels/${parcel}${suffix}`)).status()).toBe(404);
});

test('un compte inactif permet le retrait des accès mais aucune nouvelle affectation',async({page})=>{
  await page.goto('/?view=admin');
  await page.getByLabel('Adresse email').fill(credentials.email);
  await page.getByLabel('Mot de passe',{exact:true}).fill(credentials.password);
  await page.getByRole('button',{name:'Se connecter',exact:true}).click();
  await page.getByRole('button',{name:'Gérer les parcelles de Compte désactivé',exact:true}).click();
  await expect(page.getByText('Ce compte est inactif.',{exact:false})).toBeVisible();
  await expect(page.getByRole('button',{name:'Affecter Oliveraie de test 1',exact:true})).toBeDisabled();
  await page.getByRole('button',{name:'Retirer l’accès à Oliveraie de test 3',exact:true}).click();
  await page.getByRole('button',{name:'Confirmer le retrait',exact:true}).click();
  await expect(page.getByText('Aucune parcelle affectée à ce compte.',{exact:true})).toBeVisible();
});
