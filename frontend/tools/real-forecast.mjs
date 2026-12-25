import { chromium, expect } from '@playwright/test';
const chunks=[];
for await (const c of process.stdin) chunks.push(c);
const config=JSON.parse(Buffer.concat(chunks).toString());
const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
const origin='http://127.0.0.1:3000';
const endpoint=`/api/olivesmart/parcels/${config.parcelId}/forecasts`;
const report={status:'passed',screens:[],realModel:true};
async function assignment(method) {
  const r=await fetch(`http://orchard-service:8080/api/admin/parcels/${config.parcelId}/access/${config.userId}`,{method,headers:{Authorization:`Bearer ${config.adminToken}`}});
  if(r.status!==204) throw Error(`Assignment: ${r.status}`);
}
try {
  for (const [name,viewport] of [['bureau',{width:1440,height:1000}],['mobile',{width:390,height:844}]]) {
    const context=await browser.newContext({viewport});
    const page=await context.newPage();
    await page.goto(origin);
    await page.getByLabel('Adresse email').fill(config.email);
    await page.getByLabel('Mot de passe').fill(config.password);
    await page.getByRole('button',{name:'Se connecter',exact:true}).click();
    await expect(page.getByText('Temporary forecast integration')).toBeVisible();
    await page.goto(`${origin}/parcelles/${config.parcelId}`);
    await expect(page.getByRole('heading',{name:'Prévisions NDVI'})).toBeVisible();
    await page.getByLabel('Mois cible').fill('2025-02');
    const resultPromise=page.waitForResponse(r=>r.url().endsWith(endpoint)&&r.request().method()==='POST');
    await page.getByRole('button',{name:'Calculer la prévision',exact:true}).click();
    const response=await resultPromise;
    if(response.status()!==200) throw Error(`Calculation: ${response.status()}`);
    const forecast=await response.json();
    const oracle=await fetch('http://inference-service:8000/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({observations:forecast.inputObservations})});
    const expected=await oracle.json();
    expect(forecast.predictedNdvi).toBe(expected.predicted_ndvi);
    expect(forecast.modelVersion).toBe(expected.model_version);
    expect(forecast.inputObservations).toHaveLength(6);
    expect(JSON.stringify(forecast)).not.toMatch(/accessToken|refreshToken/);
    await expect(page.getByTestId('predicted-ndvi')).toHaveText(new Intl.NumberFormat('fr-FR',{maximumFractionDigits:4}).format(forecast.predictedNdvi));
    await page.getByText('Voir les six mois d’entrée et les avertissements').click();
    await expect(page.locator('.forecast-details tbody tr')).toHaveCount(6);
    await page.screenshot({path:`/app/forecast-debug-${name}.png`,fullPage:true});
    const overflow=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,items:[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,15).map(e=>({tag:e.tagName,className:e.className,text:e.textContent?.slice(0,70),right:e.getBoundingClientRect().right}))}));
    if(overflow.scroll>overflow.width) throw Error(JSON.stringify(overflow));
    await page.screenshot({path:`/app/forecast-real-${name}.png`,fullPage:true});
    await page.reload();
    await page.getByRole('button',{name:/Consulter la prévision/}).first().click();
    await expect(page.getByTestId('predicted-ndvi')).toBeVisible();
    const replay=await context.request.post(origin+endpoint,{headers:{Origin:origin},data:{requestId:forecast.requestId,targetMonth:'2025-02'}});
    expect(replay.status()).toBe(200);
    expect((await replay.json()).id).toBe(forecast.id);
    const conflict=await context.request.post(origin+endpoint,{headers:{Origin:origin},data:{requestId:forecast.requestId,targetMonth:'2025-03'}});
    expect(conflict.status()).toBe(409);
    const missing=await context.request.post(origin+endpoint,{headers:{Origin:origin},data:{requestId:crypto.randomUUID(),targetMonth:'2001-01'}});
    expect(missing.status()).toBe(422);
    const csrf=await context.request.post(origin+endpoint,{headers:{Origin:'https://example.invalid'},data:{requestId:crypto.randomUUID(),targetMonth:'2025-02'}});
    expect(csrf.status()).toBe(403);
    await assignment('DELETE');
    const denied=await context.request.get(origin+endpoint);
    expect(denied.status()).toBe(404);
    await page.getByRole('button',{name:'Actualiser l’historique'}).click();
    await expect(page.locator('.forecast-panel').getByRole('alert')).toContainText('introuvable ou inaccessible');
    await assignment('PUT');
    await context.clearCookies();
    await page.getByRole('button',{name:'Calculer la prévision',exact:true}).click();
    await expect(page.getByText('Votre session a expiré. Connectez-vous de nouveau.',{exact:true})).toBeVisible();
    report.screens.push({name,predictedNdvi:forecast.predictedNdvi,modelVersion:forecast.modelVersion,history:true,replay:true,revocation:true,sessionExpiration:true});
    await context.close();
  }
  console.log(JSON.stringify(report));
} finally {await browser.close();}
