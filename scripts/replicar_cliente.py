#!/usr/bin/env python3
"""GESTIA Bot Fleet - Replica una instancia de cliente a partir de plantilla + config.

Uso:
    python scripts/replicar_cliente.py <cliente>                  # lee clientes/<cliente>.yaml
    python scripts/replicar_cliente.py <cliente> --solo-local     # genera out/ sin desplegar
    python scripts/replicar_cliente.py ejemplo                    # ejemplo incluido

Qué hace:
    1. Lee clientes/<cliente>.yaml (empresa, CIF, email, idioma, canales, roles).
    2. Clona la plantilla (plantilla/perfiles/* + plantilla/portal + plantilla/docker)
       a out/<cliente>/.
    3. Rellena los marcadores {{...}} en los perfiles con la config del cliente.
    4. Genera el .env de la instancia (nunca en git).
    5. Si NO --solo-local: sube a <vps> con rsync y levanta docker compose en el VPS.

Solo dependencias de stdlib (yaml si lo tienes; si no, usa JSON).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLIENTES_DIR = REPO / "clientes"
PLANTILLA_DIR = REPO / "plantilla"
OUT_DIR = REPO / "out"

# Roles de la flota (perfil → carpeta en la plantilla)
ROLES = ["supervisor", "contable", "mercantil", "personal", "administrativo"]

# Perfil/clave de config que mapea a variables del cliente
PARAMETROS = {
    "{{CLIENTE_NOMBRE}}": "empresa",
    "{{CLIENTE_CIF}}": "cif",
    "{{CLIENTE_EMAIL}}": "email_contacto",
    "{{CLIENTE_IDIOMA}}": "idioma",
}


def leer_cliente(nombre: str) -> dict:
    """Carga clientes/<nombre>.yaml (o .json) con defaults sensatos."""
    yaml_p = CLIENTES_DIR / f"{nombre}.yaml"
    json_p = CLIENTES_DIR / f"{nombre}.json"
    if yaml_p.exists():
        try:
            import yaml  # PyYAML opcional
        except ImportError:
            sys.exit("Falta PyYAML. Instálalo: pip install pyyaml  (o usa clientes/<n>.json)")
        with yaml_p.open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    elif json_p.exists():
        with json_p.open(encoding="utf-8") as f:
            data = json.load(f)
    else:
        sys.exit(f"No existe clientes/{nombre}.yaml ni clientes/{nombre}.json")

    defaults = {
        "empresa": nombre,
        "cif": "",
        "email_contacto": "",
        "idioma": "es",
        "roles": ROLES,
        "vps": os.getenv("GESTIA_VPS", ""),
        "vps_user": os.getenv("GESTIA_VPS_USER", "gestor"),
    }
    # rellenar {{parametros}} en los campos de texto
    def remplazar(o):
        if isinstance(o, str):
            for k, v in PARAMETROS.items():
                o = o.replace(k, str(data.get(v, "")))
            return o
        if isinstance(o, dict):
            return {kk: remplazar(vv) for kk, vv in o.items()}
        if isinstance(o, list):
            return [remplazar(x) for x in o]
        return o

    data = _merge(defaults, data)
    # los marcadores dentro de la config también deben sustituirse
    data = remplazar(data)
    return data


def _merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def rellenar_plantilla(origen: Path, destino: Path, cliente: dict, nombre: str) -> None:
    """Copia recursiva de plantilla -> destino sustituyendo {{...}}."""
    if origen.is_dir():
        destino.mkdir(parents=True, exist_ok=True)
        for entry in origen.iterdir():
            rellenar_plantilla(entry, destino / entry.name, cliente, nombre)
    else:
        destino.parent.mkdir(parents=True, exist_ok=True)
        if origen.suffix.lower() in (".py", ".md", ".txt", ".yaml", ".yml", ".json",
                                     ".env.example", ".so", ".js", ".css", ".html"):
            texto = origen.read_text(encoding="utf-8")
            negativo = []
            for marcador, valor in PARAMETROS.items():
                texto = texto.replace(marcador, str(cliente.get(valor, "")))
            texto = texto.replace("{{CLIENTE_SLUG}}", nombre)
            texto = texto.replace("{{CLIENTE_NOMBRE}}", cliente.get("empresa", nombre))
            texto = texto.replace("{{CLIENTE_IDIOMA}}", cliente.get("idioma", "es"))
            destino.write_text(texto, encoding="utf-8")
        else:
            shutil.copy2(origen, destino)


def generar_env(cliente: dict, nombre: str) -> str:
    """Genera el .env de la instancia (no va a git)."""
    return "\n".join([
        f"CLIENTE_SLUG={nombre}",
        f"CLIENTE_NOMBRE={cliente.get('empresa', nombre)}",
        f"CLIENTE_CIF={cliente.get('cif', '')}",
        f"CLIENTE_EMAIL={cliente.get('email_contacto', '')}",
        f"IDIOMA={cliente.get('idioma', 'es')}",
        # Comunicaciones (rellena las del cliente; las globales quedan en blanco)
        f"SMTP_HOST={cliente.get('smtp_host', '')}",
        f"SMTP_USER={cliente.get('smtp_user', '')}",
        f"SMTP_FROM={cliente.get('email_contacto', '')}",
        f"TWILIO_SID={cliente.get('twilio_sid', '')}",
        f"TWILIO_TOKEN={cliente.get('twilio_token', '')}",
        "",
    ])


def replicar(nombre: str, solo_local: bool, fuerza: bool = False) -> Path:
    cliente = leer_cliente(nombre)
    destino = OUT_DIR / nombre

    if destino.exists() and not fuerza:
        sys.exit(f"out/{nombre}/ ya existe. Pasa --fuerza para regenerar.")
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)

    # 1) copiar plantilla completa
    rellenar_plantilla(PLANTILLA_DIR, destino, cliente, nombre)

    # 2) .env de la instancia (sensible, no va a git)
    (destino / ".env").write_text(generar_env(cliente, nombre), encoding="utf-8")

    print(f"✅ Instancia generada: {destino}")
    print(f"   Roles: {', '.join(cliente.get('roles', ROLES))}")
    print(f"   Email: {cliente.get('email_contacto') or '(vacío)'}")

    # 3) despliegue (si no es --solo-local y hay vps)
    if not solo_local:
        vps = cliente.get("vps") or os.getenv("GESTIA_VPS", "")
        vps_user = cliente.get("vps_user", "gestor")
        if not vps:
            print("⚠ No se desplegó: falta 'vps' en la config (o env GESTIA_VPS).")
        else:
            _desplegar(destino, nombre, vps, vps_user)

    return destino


def _desplegar(destino: Path, nombre: str, vps: str, vps_user: str) -> None:
    remoto = f"{vps_user}@{vps}:/opt/{nombre}"
    print(f"🚀 Desplegando a {remoto} ...")
    subprocess.run(["rsync", "-az", "--delete", str(destino) + "/", remoto], check=True)
    subprocess.run(["ssh", f"{vps_user}@{vps}",
                    f"cd /opt/{nombre} && docker compose up -d --build"], check=True)
    print(f"✅ Instancia {nombre} desplegada en {vps}.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Replica una instancia de cliente GESTIA Bot Fleet")
    ap.add_argument("cliente", help="Nombre del cliente (clientes/<nombre>.yaml)")
    ap.add_argument("--solo-local", action="store_true", help="Solo genera out/, no despliega")
    ap.add_argument("--fuerza", action="store_true", help="Sobrescribe out/<cliente> si existe")
    args = ap.parse_args()

    # ejemplo: si no existe clientes/ejemplo, crearlo
    if args.cliente == "ejemplo" and not (CLIENTES_DIR / "ejemplo.yaml").exists():
        CLIENTES_DIR.mkdir(exist_ok=True)
        (CLIENTES_DIR / "ejemplo.yaml").write_text(
            "empresa: Ejemplo SL\ncif: B00000000\nemail_contacto: hola@ejemplo.com"
            "\nidioma: es\nroles: [supervisor, contable]\n",
            encoding="utf-8")
        print("📄 Creado clientes/ejemplo.yaml de ejemplo.")

    replicar(args.cliente, solo_local=args.solo_local, fuerza=args.fuerza)


if __name__ == "__main__":
    main()