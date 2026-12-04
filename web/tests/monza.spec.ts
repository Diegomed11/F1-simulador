import { expect, test } from "@playwright/test";

test("Monza conserva los parciales reales y recalcula las dos estrategias", async ({ page, request }) => {
  const modelo = await request.get("/models/monza_2024.glb");
  const bytes = await modelo.body();
  expect(bytes.toString("ascii", 0, 4)).toBe("glTF");
  const gltf = JSON.parse(bytes.toString("utf8", 20, 20 + bytes.readUInt32LE(12)));
  const ruta = (nombre: string): number[] => gltf.nodes.find((n: { name: string }) => n.name === nombre).extras.puntos_gltf;
  const tramos = [1, 2, 3].map(i => ruta("Ruta_S" + i));
  let longitud = 0;
  for (const [i, tramo] of tramos.entries()) {
    expect(tramo.slice(-3)).toEqual(tramos[(i + 1) % 3].slice(0, 3));
    for (let j = 3; j < tramo.length; j += 3)
      longitud += Math.hypot(tramo[j]-tramo[j-3], tramo[j+1]-tramo[j-2], tramo[j+2]-tramo[j-1]);
  }
  expect(longitud).toBeCloseTo(5793, 1);
  const contiene = (tramo: number[], p: number[]) => tramo.some((_, i) =>
    i % 3 === 0 && p.every((v, k) => tramo[i+k] === v));
  expect(contiene(tramos[2], ruta("Ruta_Pits").slice(0,3))).toBeTruthy();
  expect(contiene(tramos[0], ruta("Ruta_Pits").slice(-3))).toBeTruthy();
  expect((await request.post("/api/monza", {data:{una:15, primera:38, segunda:16}})).status()).toBe(422);
  await page.goto("/");
  await page.getByRole("link", { name: "Circuito" }).click();
  await expect(page.getByText("-7.305 s")).toBeVisible();
  await expect(page.locator(".vista-monza canvas").or(page.getByText(/requiere WebGL/))).toBeVisible();
  await expect(page.getByRole("cell", {name:"27.361", exact:true})).toBeVisible();
  await page.getByRole("slider").fill("52");
  await expect(page.getByText("Sin registro")).toBeVisible();
  await page.getByLabel("Plan B · segunda parada").fill("30");
  await page.getByRole("button", {name:"Comparar estrategias"}).click();
  await expect(page.getByText(/B \(16, 30\)/)).toBeVisible();
  await expect(page.getByText("-7.305 s")).toHaveCount(0);
});

test("la antigua vista abre la carrera y la API distingue pista y boxes", async ({page,request})=>{
  await page.goto("/monza/parrilla");
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("link",{name:"Reloj de parrilla"})).toHaveCount(0);
  const c=await (await request.get("/api/parrilla")).json();
  expect(c.observado.cambios).toContainEqual({gana:"PER",pierde:"VER",vuelta:22,sector:3,contexto:"pits"});
  expect(c.observado.cambios).toContainEqual({gana:"OCO",pierde:"TSU",vuelta:2,sector:1,contexto:"pista"});
  expect(c.simulado.resultado.TSU.vueltas).toBe(7);
});

test("la fiabilidad individual conserva la referencia por equipo y corta los sectores",async({request})=>{
  const api=await (await request.get("/api/parrilla")).json();
  type Ficha={piloto:string;p_por_vuelta:number;vueltas_en_riesgo_previas:number;puesto_tasa_comun:number};
  const fila=(c:{comparacion:Ficha[]},p:string)=>c.comparacion.find(x=>x.piloto===p)!;
  expect(api.fiabilidad).toBe("coches");
  expect(fila(api,"LEC").p_por_vuelta).toBeCloseTo(.0007000,7);
  expect(fila(api,"SAI").p_por_vuelta).toBeCloseTo(.000404,6);
  expect(fila(api,"COL").vueltas_en_riesgo_previas).toBe(0);
  expect(fila(api,"LEC").puesto_tasa_comun).toBe(3);
  expect(api.simulado.resultado.LEC.vuelta_retiro).toBe(36);
  expect(api.simulado.cruces.filter((x:{piloto:string})=>x.piloto==="LEC")).toHaveLength(105);
  const equipos=await (await request.get("/api/parrilla?fiabilidad=equipos")).json();
  expect(fila(equipos,"SAI").p_por_vuelta).toBe(fila(equipos,"LEC").p_por_vuelta);
  const sin=await (await request.get("/api/parrilla?fiabilidad=sin_fallas")).json();
  expect(sin.comparacion.some((x:{causa_retiro_sim:string})=>x.causa_retiro_sim==="averia_mecanica")).toBeFalsy();
  expect((await request.get("/api/parrilla?fiabilidad=invalida")).status()).toBe(422);
  expect((await request.get("/api/parrilla?semilla=-1")).status()).toBe(422);
});
