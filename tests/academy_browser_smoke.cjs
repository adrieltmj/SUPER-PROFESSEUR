/* End-to-end checks against a real browser and running local API. */
const {chromium}=require("playwright-core");
const assert=require("node:assert/strict");
const fs=require("node:fs");
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_BIN,args:["--no-sandbox"],headless:true});
  const errors=[];
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  page.on("pageerror",err=>errors.push(err.message));
  const base="http://127.0.0.1:8765";
  const visible=async selector=>{await page.locator(selector).waitFor({state:"visible",timeout:8000});};
  const nav=async name=>{if(await page.locator("#nav-toggle").isVisible())await page.locator("#nav-toggle").click();await page.locator('[data-page="'+name+'"]').click();};
  const overflow=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+2),"page overflow");
  try{
    fs.mkdirSync("academy-preview",{recursive:true});
    for(const [width,height,label] of [[1440,900,"desktop"],[768,1024,"tablet"],[390,844,"mobile"]]){
      await page.setViewportSize({width,height});await page.goto(base+"/academy#home");await visible('[data-view="home"]');await overflow();
      await page.screenshot({path:"academy-preview/"+label+".png",fullPage:true});
    }
    await nav("lessons");await page.locator("#lesson-list button").first().waitFor();
    await page.locator("#account").click();await page.locator("#username").fill("browser-test");await page.locator("#password").fill("a-long-browser-test-password");await page.locator('#auth-form button[value="register"]').click();
    await visible("#auth-message:text-is(\"Compte créé. Connectez-vous maintenant.\")");
    await page.locator("#password").fill("a-long-browser-test-password");await page.locator('#auth-form button[value="login"]').click();await page.locator("#auth-dialog").waitFor({state:"hidden",timeout:8000});
    await nav("dialogue");await page.locator("#dialogue-question").fill("équations");await page.locator('#dialogue-form button[type="submit"]').click();
    await visible("#dialogue-status:text-is(\"Échange terminé.\")");
    assert.match(await page.locator("#dialogue-thread").innerText(),/Référence éditoriale/);
    await nav("library");await page.locator("[data-concept]").first().waitFor();await page.locator("#map-next").click();await page.locator("#map-summary").getByText(/41–80 sur 250/).waitFor({state:"visible",timeout:8000});await page.locator("#map-prev").click();await page.locator("#map-summary").getByText(/1–40 sur 250/).waitFor({state:"visible",timeout:8000});await page.locator("[data-concept]").first().click();await visible("#map-detail .reference");await overflow();
    await nav("research");await page.locator("#research-start").click();await visible("#research-field-a");
    const observed=await page.locator("#research-observations tbody tr td").allTextContents();
    const b=Number(observed[1]),a=Number(observed[3])-b;
    await page.locator("#research-field-a").fill(String(a));await page.locator("#research-field-b").fill(String(b));await page.locator("#research-field-prediction").fill(String(5*a+b));
    await page.locator('#research-attempt button[type="submit"]').click();await visible("#research-feedback h3:text-is('Démarche réussie')");
    await page.locator("#research-next").click();await visible("#research-field-x");
    const k=Number((await page.locator("#research-observations").innerText()).match(/k = (\d+)/)[1]);
    await page.locator("#research-field-x").fill("0");await page.locator("#research-field-value").fill(String(-k));
    await page.locator('#research-attempt button[type="submit"]').click();await visible("#research-next");
    await page.locator("#research-resume").click();await visible("#research-field-compatible");
    const values=await page.locator("#research-observations tbody tr td").allTextContents();
    const c=(Number(values[3])-Number(values[1]))/(Number(values[2])-Number(values[0])),d=Number(values[1])-c*Number(values[0]),prediction=7*c+d;
    const measurement=Number((await page.locator("#research-observations").innerText()).match(/Mesure proposée : (\d+)/)[1]);
    await page.locator("#research-field-a").fill(String(c));await page.locator("#research-field-b").fill(String(d));await page.locator("#research-field-prediction").fill(String(prediction));await page.locator("#research-field-compatible").selectOption(String(Math.abs(prediction-measurement)<=1));
    await page.locator('#research-attempt button[type="submit"]').click();await visible("#research-practice-status:text-is('Parcours terminé. Résultats enregistrés.')");
    assert.match(await page.locator("#research-evidence").innerText(),/3 \/ 3 étapes réussies/);
    await overflow();await page.screenshot({path:"academy-preview/research-mobile.png",fullPage:true});
    await nav("lab");await page.locator("#protocol option").first().waitFor({state:"attached"});await page.locator("#protocol").selectOption("kinetic-energy-v1");await visible("#lab-chart svg");
    await page.locator("#lab-mass").fill("2");await page.locator("#lab-velocity").fill("3");await page.locator('#lab-form button[type="submit"]').click();await visible("#lab-result .metric");
    assert.equal(await page.locator("#lab-result .metric strong").first().innerText(),"9");
    assert.match(await page.locator("#lab-result").innerText(),/vitesse non relativiste/);
    assert.deepEqual(await page.locator("#lab-result .saved-inputs dd").allTextContents(),["2","3"]);
    await page.locator("#lab-velocity").fill("4");
    assert.match(await page.locator("#chart-summary").innerText(),/16/);
    assert.equal(await page.locator("#lab-result .metric strong").first().innerText(),"9");
    assert.deepEqual(await page.locator("#lab-result .saved-inputs dd").allTextContents(),["2","3"]);
    await page.locator("#lab-velocity").fill("3");
    await page.locator("#lab-reproduce").click();await page.locator("#lab-reproduction").getByText("Résultat reproduit à l’identique".replace("’","\u0027"),{exact:true}).waitFor({state:"visible",timeout:8000});
    await overflow();await page.screenshot({path:"academy-preview/lab-mobile.png",fullPage:true});
    await page.locator("#account").click();await visible("#account:text-is(\"Se connecter\")");
    assert.equal(await page.locator("#dialogue-thread .learner").count(),0);
    assert.equal(await page.locator("#lab-result .metric").count(),0);
    assert.equal(await page.locator("#research-feedback").innerText(),"");
    assert.equal(await page.locator("#research-evidence").innerText(),"");
    assert.deepEqual(errors,[]);
    console.log("Academy browser smoke passed at desktop, tablet and mobile widths");
  }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
