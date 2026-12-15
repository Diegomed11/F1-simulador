/** Separa el diorama original de Blender y proyecta su planta para la vista sin WebGL. */
import { chromium } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { mkdtemp, rm, rmdir, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const web = fileURLToPath(new URL("../", import.meta.url));
const modelos = join(web, "public/models");
const navegador = await chromium.launch();
const carpeta = await mkdtemp(join(tmpdir(), "pitwall-maqueta-"));
try {
  const pagina = await navegador.newPage();
  // Resolver los módulos locales de Three.js sin arrancar Next ni consultar un CDN.
  await pagina.route("http://monza.local/**", (ruta) => {
    const nombre = new URL(ruta.request().url()).pathname.slice(1);
    if (!nombre)
      return ruta.fulfill({
        contentType: "text/html",
        body: '<script type="importmap">{"imports":{"three":"/build/three.module.js","three/addons/":"/examples/jsm/"}}</script>',
      });
    if (nombre === "monza.glb")
      return ruta.fulfill({ path: join(modelos, "monza_2024.glb") });
    return ruta.fulfill({
      path: join(web, "node_modules/three", nombre),
      contentType: "text/javascript",
    });
  });
  await pagina.goto("http://monza.local/");
  const { modelo, planta } = await pagina.evaluate(async () => {
    const T = await import("three");
    const { GLTFLoader } = await import("three/addons/loaders/GLTFLoader.js");
    const { MeshoptDecoder } = await import("three/addons/libs/meshopt_decoder.module.js");
    const { GLTFExporter } = await import("three/addons/exporters/GLTFExporter.js");
    const { scene } = await new GLTFLoader()
      .setMeshoptDecoder(MeshoptDecoder)
      .loadAsync("/monza.glb");
    const maqueta = new T.Scene();
    const piezas: import("three").Object3D[] = [];
    scene.traverse((o) => {
      if (o.userData.solo_panorama) piezas.push(o);
    });
    if (!piezas.length) throw Error("El GLB no incluye la maqueta de Blender.");
    piezas.forEach((o) => maqueta.attach(o));
    // Reservar las texturas de relieve a tamaño completo para las cámaras de pista.
    maqueta.traverse((o) => {
      if (!(o instanceof T.Mesh)) return;
      for (const m of [o.material].flat()) {
        if (m.metalnessMap) m.metalness = 0;
        if (m.roughnessMap) m.roughness = 0.86;
        m.roughnessMap = m.metalnessMap = m.normalMap = m.aoMap = null;
      }
    });
    const glb = await new GLTFExporter().parseAsync(maqueta, {
      binary: true,
      maxTextureSize: 384,
    });
    const lector = new FileReader();
    const datos = new Promise<string>((ok, error) => {
      lector.onload = () => ok(String(lector.result).split(",")[1]);
      lector.onerror = () => error(lector.error);
    });
    lector.readAsDataURL(new Blob([glb as ArrayBuffer]));

    // Un píxel por metro, con el origen de las trayectorias en el centro.
    const motor = new T.WebGLRenderer({ antialias: true, alpha: true });
    motor.setSize(1600, 2500);
    const cam = new T.OrthographicCamera(-800, 800, 1250, -1250, 1, 4000);
    cam.position.y = 2000;
    cam.up.set(0, 0, -1);
    cam.lookAt(0, 0, 0);
    const sol = new T.DirectionalLight(0xffedcb, 2.45);
    sol.position.set(-500, 1100, 400);
    maqueta.add(sol, new T.HemisphereLight(0xe8f4ff, 0x6b7754, 1.55));
    motor.render(maqueta, cam);
    const planta = motor.domElement.toDataURL("image/webp", 0.82).split(",")[1];
    motor.dispose();
    return { modelo: await datos, planta };
  });
  const crudo = join(carpeta, "maqueta.glb");
  await writeFile(crudo, Buffer.from(modelo, "base64"));
  execFileSync(process.execPath, [
    join(web, "node_modules/gltfpack/cli.js"),
    "-i", crudo, "-o", join(modelos, "maqueta_monza.glb"),
    "-cc", "-ce", "ext", "-kn", "-ke", "-km", "-vp", "16",
  ]);
  await writeFile(join(modelos, "maqueta.webp"), Buffer.from(planta, "base64"));
} finally {
  await navegador.close();
  await rm(join(carpeta, "maqueta.glb"), { force: true });
  await rmdir(carpeta);
}
