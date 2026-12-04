import * as T from "three";

// El visor se adapta al renderizador activo, también cuando Chromium se ejecuta por software.
export function calidadMonza(renderer: T.WebGLRenderer) {
  const gl = renderer.getContext(),
    info = gl.getExtension("WEBGL_debug_renderer_info");
  const gpu = info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : "";
  const software = /SwiftShader|llvmpipe|software|Microsoft Basic/i.test(gpu);
  let ratio = 1,
    modo = "",
    total = 0,
    muestras = 0,
    ultimo = 0;
  function resolucion(n: number) {
    if (Math.abs(ratio - n) < 0.01 && renderer.getPixelRatio() === n) return;
    ratio = n;
    renderer.setPixelRatio(n);
  }
  return {
    software,
    paso(mapa: boolean, enMarcha: boolean) {
      const t = performance.now(),
        vista = mapa ? "mapa" : "pista";
      const dt = ultimo ? t - ultimo : 0;
      ultimo = t;
      if (modo !== vista) {
        modo = vista;
        total = 0;
        muestras = 0;
        resolucion(
          mapa
            ? Math.min(devicePixelRatio, 1.6)
            : Math.min(devicePixelRatio, software ? 0.78 : 1.5),
        );
        return true;
      }
      if (mapa || !enMarcha || dt <= 5 || dt > 2000) return false;
      total += dt;
      muestras++;
      if (muestras < 25) return false;
      const media = total / muestras;
      total = 0;
      muestras = 0;
      const min = software ? 0.52 : 0.7,
        max = Math.min(devicePixelRatio, software ? 0.9 : 1.5);
      const nuevo =
        media > 44
          ? Math.max(min, ratio - 0.12)
          : media < 18
            ? Math.min(max, ratio + 0.06)
            : ratio;
      if (Math.abs(nuevo - ratio) < 0.01) return false;
      resolucion(nuevo);
      return true;
    },
  };
}
