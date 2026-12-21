"""Proceso por lotes: selección de proyectos, registro de escaneados e informe.

Parte 4 de P.MidiExtractor.

Uso por consola:
    python lote.py ORIGEN DESTINO --ultimos 50
    python lote.py ORIGEN DESTINO --desde 01/01/2026 --hasta 31/03/2026
    Añade --todos para no saltarte los proyectos ya escaneados.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Callable

import configuracion
import exportador_midi as E
import lector_flp as L

NOMBRE_REGISTRO = "escaneados.json"


# --- Selección de proyectos -----------------------------------------------------

@dataclass
class Filtro:
    ultimos: int | None = None          # modo "Últimos N"
    desde: date | None = None           # modo "Rango de fechas"
    hasta: date | None = None
    solo_nuevos: bool = True

    def descripcion(self) -> str:
        if self.ultimos is not None:
            texto = f"Últimos {self.ultimos}"
        else:
            texto = f"{_fecha(self.desde)} – {_fecha(self.hasta)}"
        return texto + (" · solo nuevos" if self.solo_nuevos else "")


def _fecha(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "?"


def es_copia_automatica(ruta: Path, raiz: Path) -> bool:
    """Copias que hace FL solo: carpetas Backup, (autosave) y overwritten."""
    try:
        carpetas = ruta.relative_to(raiz).parts[:-1]
    except ValueError:
        carpetas = ruta.parts[:-1]
    if any(c.lower() == "backup" for c in carpetas):
        return True
    nombre = ruta.name.lower()
    return "(autosave)" in nombre or "overwritten" in nombre


def buscar_proyectos(origen: str | Path) -> list[Path]:
    """Todos los .flp de la carpeta y subcarpetas, sin las copias automáticas."""
    raiz = Path(origen)
    encontrados = []
    for carpeta, subcarpetas, archivos in os.walk(raiz):
        # No entra en carpetas Backup (más rápido que filtrar después).
        subcarpetas[:] = [s for s in subcarpetas if s.lower() != "backup"]
        for a in archivos:
            if a.lower().endswith(".flp"):
                ruta = Path(carpeta) / a
                if not es_copia_automatica(ruta, raiz):
                    encontrados.append(ruta)
    return encontrados


def _fecha_mod(ruta: Path) -> float:
    try:
        return ruta.stat().st_mtime
    except OSError:
        return 0.0


def seleccionar(proyectos: list[Path], filtro: Filtro) -> list[Path]:
    """Aplica el filtro por fecha de modificación. Devuelve los más nuevos primero."""
    ordenados = sorted(proyectos, key=_fecha_mod, reverse=True)
    if filtro.ultimos is not None:
        return ordenados[: max(0, filtro.ultimos)]
    seleccion = []
    for ruta in ordenados:
        dia = datetime.fromtimestamp(_fecha_mod(ruta)).date()
        if (filtro.desde is None or dia >= filtro.desde) and (filtro.hasta is None or dia <= filtro.hasta):
            seleccion.append(ruta)
    return seleccion


# --- Registro de escaneados -----------------------------------------------------

class Registro:
    """``escaneados.json`` en el destino: ruta → fecha de modificación y carpeta."""

    def __init__(self, destino: Path):
        self.ruta = destino / NOMBRE_REGISTRO
        self.datos: dict[str, dict] = {}
        try:
            self.datos = json.loads(self.ruta.read_text(encoding="utf-8")).get("proyectos", {})
        except (OSError, ValueError, AttributeError):
            self.datos = {}

    @staticmethod
    def _clave(ruta: Path) -> str:
        return str(ruta.resolve())

    def es_nuevo(self, ruta: Path) -> bool:
        """Nuevo = nunca escaneado, o modificado después del último escaneo."""
        anterior = self.datos.get(self._clave(ruta))
        return anterior is None or abs(anterior.get("mtime", 0) - _fecha_mod(ruta)) > 1e-3

    def carpeta_anterior(self, ruta: Path) -> str | None:
        return (self.datos.get(self._clave(ruta)) or {}).get("carpeta")

    def apuntar(self, ruta: Path, carpeta: str | None) -> None:
        self.datos[self._clave(ruta)] = {
            "mtime": _fecha_mod(ruta),
            "carpeta": carpeta,
            "escaneado": datetime.now().isoformat(timespec="seconds"),
        }
        self.guardar()

    def guardar(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_suffix(".tmp")
        temporal.write_text(json.dumps({"proyectos": self.datos}, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temporal, self.ruta)


# --- Carpeta de cada proyecto ----------------------------------------------------

def _vaciar_carpeta_anterior(carpeta: Path) -> None:
    """Al reescanear un proyecto se borran sus MIDI viejos (solo los .mid)."""
    if not carpeta.is_dir():
        return
    for archivo in carpeta.glob("*.mid"):
        archivo.unlink(missing_ok=True)
    try:
        carpeta.rmdir()  # solo si ha quedado vacía
    except OSError:
        pass


def _carpeta_libre(destino: Path, nombre: str) -> Path:
    """Si ya existe una carpeta con ese nombre (de otro proyecto), añade (2), (3)…"""
    carpeta = destino / nombre
    n = 2
    while carpeta.exists():
        carpeta = destino / f"{nombre} ({n})"
        n += 1
    return carpeta


# --- Proceso ----------------------------------------------------------------------

@dataclass
class ResultadoProyecto:
    ruta: Path
    correcto: bool
    carpeta: str | None = None
    midis: list[str] = field(default_factory=list)
    escala_detectada: bool = False
    motivo: str = ""                     # por qué ✕
    descartados: list[E.CanalDescartado] = field(default_factory=list)
    error: bool = False                  # ✕ por error de lectura/escritura


@dataclass
class Informe:
    origen: Path
    destino: Path
    filtro: Filtro
    inicio: datetime = field(default_factory=datetime.now)
    proyectos: list[ResultadoProyecto] = field(default_factory=list)
    ya_escaneados: int = 0
    vacios: int = 0
    duplicados: int = 0
    cancelado: bool = False
    archivo: Path | None = None

    @property
    def leidos(self) -> int:
        return sum(1 for p in self.proyectos if not p.error)

    @property
    def errores(self) -> int:
        return sum(1 for p in self.proyectos if p.error)

    @property
    def total_midis(self) -> int:
        return sum(len(p.midis) for p in self.proyectos)

    @property
    def total_descartados(self) -> int:
        return sum(len(p.descartados) for p in self.proyectos)

    def resumen_corto(self) -> str:
        texto = f"{self.leidos} leídos · {self.total_midis} MIDI · {self.errores} error{'es' if self.errores != 1 else ''}"
        return texto + (" · cancelado" if self.cancelado else "")


def procesar_proyecto(ruta: Path, destino: Path, config: configuracion.Configuracion,
                      registro: Registro, informe: Informe) -> ResultadoProyecto:
    try:
        proyecto = L.leer_proyecto(ruta)
    except L.ErrorLectura as e:
        return ResultadoProyecto(ruta, False, motivo=f"No se pudo leer el archivo ({e})", error=True)

    resultado = E.preparar(proyecto, config)
    informe.vacios += resultado.vacios
    informe.duplicados += resultado.duplicados
    final = ResultadoProyecto(ruta, True, descartados=resultado.descartados)

    anterior = registro.carpeta_anterior(ruta)
    if anterior:
        _vaciar_carpeta_anterior(destino / anterior)

    if not resultado.midis:
        final.correcto = False
        final.motivo = "Sin canales melódicos válidos"
        registro.apuntar(ruta, None)
        return final

    if anterior and (destino / anterior).is_dir() and (
            anterior == resultado.nombre_carpeta or anterior.startswith(resultado.nombre_carpeta + " (")):
        carpeta = destino / anterior   # misma carpeta de antes (le quedaron otros archivos)
    else:
        carpeta = _carpeta_libre(destino, resultado.nombre_carpeta)
    E.escribir(resultado, carpeta)
    registro.apuntar(ruta, carpeta.name)
    final.carpeta = carpeta.name
    final.midis = [m.archivo for m in resultado.midis]
    final.escala_detectada = resultado.escala_detectada
    return final


def procesar_lote(origen: str | Path, destino: str | Path, filtro: Filtro,
                  config: configuracion.Configuracion | None = None,
                  progreso: Callable[[int, int, str], None] | None = None,
                  cancelado: Callable[[], bool] | None = None) -> Informe:
    """Procesa la selección. Nunca se para por un archivo: apunta el error y sigue.

    ``progreso(hechos, total, nombre)`` se llama antes de cada proyecto y al final.
    """
    origen, destino = Path(origen), Path(destino)
    config = config or configuracion.cargar()
    informe = Informe(origen, destino, filtro)
    destino.mkdir(parents=True, exist_ok=True)
    registro = Registro(destino)

    # [REVISAR] Primero se eligen los últimos N (o el rango) y después se
    # quitan los ya escaneados. Así "Últimos 50 · solo nuevos" mira tus 50
    # proyectos más recientes y procesa los que no estén escaneados.
    seleccion = seleccionar(buscar_proyectos(origen), filtro)
    if filtro.solo_nuevos:
        pendientes = [r for r in seleccion if registro.es_nuevo(r)]
        informe.ya_escaneados = len(seleccion) - len(pendientes)
    else:
        pendientes = seleccion

    total = len(pendientes)
    for i, ruta in enumerate(pendientes):
        if cancelado and cancelado():
            informe.cancelado = True
            break
        if progreso:
            progreso(i, total, ruta.name)
        try:
            informe.proyectos.append(procesar_proyecto(ruta, destino, config, registro, informe))
        except Exception as e:  # el programa nunca se para por un archivo
            informe.proyectos.append(ResultadoProyecto(
                ruta, False, motivo=f"Error inesperado: {type(e).__name__}: {e}", error=True))
    if progreso:
        progreso(len(informe.proyectos), total, "")

    informe.archivo = guardar_informe(informe)
    return informe


# --- Informe ----------------------------------------------------------------------

def texto_informe(informe: Informe) -> str:
    l = [
        f"P.MidiExtractor · Informe del {informe.inicio:%d/%m/%Y %H:%M}",
        f"Origen:  {informe.origen}",
        f"Destino: {informe.destino}",
        f"Filtro:  {informe.filtro.descripcion()}",
        "",
        f"Proyectos leídos:               {informe.leidos}",
        f"MIDI exportados:                {informe.total_midis}",
        f"Proyectos con error:            {informe.errores}",
        f"Canales de batería descartados: {informe.total_descartados}",
        f"Patrones vacíos omitidos:       {informe.vacios}",
        f"Duplicados quitados:            {informe.duplicados}",
        f"Ya escaneados (omitidos):       {informe.ya_escaneados}",
    ]
    if informe.cancelado:
        l.append("Proceso cancelado antes de terminar.")
    l += ["", "PROYECTOS"]
    if not informe.proyectos:
        l.append("(ninguno)")
    for p in informe.proyectos:
        if p.correcto:
            extra = " (escala detectada)" if p.escala_detectada else ""
            l.append(f"✓ {p.carpeta}{extra}")
            l.append(f"    {', '.join(m.removesuffix('.mid') for m in p.midis)}")
        else:
            l.append(f"✕ {p.ruta.name} — {p.motivo}")
    l += ["", "CANALES DESCARTADOS"]
    hay = False
    for p in informe.proyectos:
        if p.descartados:
            hay = True
            l.append(f"{p.ruta.name}:")
            for d in p.descartados:
                l.append(f"    {d.nombre} [{d.tipo}] — {d.motivo}")
    if not hay:
        l.append("(ninguno)")
    return "\n".join(l) + "\n"


def guardar_informe(informe: Informe) -> Path:
    base = f"informe_{informe.inicio:%Y-%m-%d_%H-%M}"
    ruta = informe.destino / f"{base}.txt"
    n = 2
    while ruta.exists():
        ruta = informe.destino / f"{base}_{n}.txt"
        n += 1
    ruta.write_text(texto_informe(informe), encoding="utf-8")
    return ruta


# --- Consola ----------------------------------------------------------------------

def _leer_fecha(texto: str) -> date:
    for formato in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    raise argparse.ArgumentTypeError(f"Fecha no válida: {texto} (usa dd/mm/aaaa)")


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Exporta por lotes los MIDI melódicos de tus .flp.")
    parser.add_argument("origen")
    parser.add_argument("destino")
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--ultimos", type=int, metavar="N")
    modo.add_argument("--desde", type=_leer_fecha)
    parser.add_argument("--hasta", type=_leer_fecha)
    parser.add_argument("--todos", action="store_true", help="no saltar los ya escaneados")
    args = parser.parse_args(argv)
    if args.desde and not args.hasta:
        parser.error("--desde necesita --hasta")

    filtro = Filtro(ultimos=args.ultimos, desde=args.desde, hasta=args.hasta, solo_nuevos=not args.todos)

    def progreso(hechos: int, total: int, nombre: str) -> None:
        if nombre:
            print(f"Escaneando {hechos + 1} de {total} · {nombre}")

    informe = procesar_lote(args.origen, args.destino, filtro, progreso=progreso)
    print()
    print(texto_informe(informe))
    print(f"Informe guardado en {informe.archivo}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
