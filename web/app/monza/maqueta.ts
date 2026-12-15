import * as T from "three";
import { cargadorMonza } from "./escena-monza";

export const mesa = "#425757";
export const capaMaqueta = 2;

// La proyección de Blender está centrada en el origen de las trayectorias, a un píxel por metro.
export async function cargarPlanta() {
  const img = new Image();
  img.src = "/models/maqueta.webp";
  await img.decode();
  return img;
}

export async function cargarMaqueta() {
  const { scene } = await cargadorMonza().loadAsync("/models/maqueta_monza.glb");
  scene.traverse((o) => o.layers.set(capaMaqueta));
  return scene;
}

// La planta permite arrancar y mover la cámara mientras llegan las seis piezas del diorama.
export async function maquetaInicial() {
  const img = await cargarPlanta();
  const textura = new T.Texture(img);
  textura.colorSpace = T.SRGBColorSpace;
  textura.needsUpdate = true;
  const plano = new T.Mesh(
    new T.PlaneGeometry(img.naturalWidth, img.naturalHeight),
    new T.MeshBasicMaterial({ map: textura, transparent: true }),
  );
  plano.rotation.x = -Math.PI / 2;
  plano.layers.set(capaMaqueta);
  return plano;
}
