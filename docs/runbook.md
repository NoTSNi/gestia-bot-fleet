# Runbook — Despliegue y replicación

Guía práctica para desplegar la flota de GESTIA en un VPS y replicarla por cliente.
Parte del patrón `all-deploy` → `targets/docker-vps`: auditar → previsualizar → producción.

## Prerrequisitos (máquina local)

- Hermes Agent instalado (los perfiles viven en `$LOCALAPPDATA/hermes/profiles/` en Windows).
- `git` y `gh` CLI autenticado (para multiplicar el repo).
- `rsync` y `ssh` (para subir al VPS).
- Python 3.9+ con `pyyaml` (solo si usas config `.yaml`).

## Generar una instancia (local)

```bash
# 1. Define el cliente
cat > clientes/tech-sl.yaml <<'EOF'
empresa: Tech Solutions SL
cif: B12345678
email_contacto: hola@techsl.es
idioma: es
roles: [supervisor, contable, mercantil, personal, administrativo]
EOF

# 2. Genera la instancia (sin desplegar)
python scripts/replicar_cliente.py tech-sl --solo-local
# → out/tech-sl/  (perfiles + .env, listos para importar en Hermes o subir)
```

## Importar los perfiles a Hermes local (desarrollo/prueba)

```bash
# Copia los perfiles generados a tu espacio de perfiles de Hermes
cp -r out/tech-sl/perfiles/* "$LOCALAPPDATA/hermes/profiles/"
# (en Windows usa la ruta real de tus perfiles)

# Verifica
hermes profile list | grep gestia
```

Cada perfil carga su `SOUL.md` (personalidad), `skills/` (KB del dominio) y `.env`
(credenciales de la instancia). Pruébalo:

```bash
hermes -p gestia-contable chat -q "¿cuándo se presenta el modelo 303?"
```

## Desplegar al VPS (producción)

Prepara el VPS una vez:
```bash
# en el VPS: instala docker + compose
curl -fsSL https://get.docker.com | sh
```

Despliega la instancia:
```bash
export GESTIA_VPS=185.xxx.xxx.xxx  # o pon 'vps:' en la config del cliente
python scripts/replicar_cliente.py tech-sl
# → rsync out/tech-sl → gestor@VPS:/opt/tech-sl
# → ssh → docker compose up -d --build
```

Verifica salud:
```bash
ssh gestor@VPS 'docker compose -f /opt/tech-sl/docker-compose.yml ps'
ssh gestor@VPS 'docker compose -f /opt/tech-sl/docker-compose.yml logs -f'
```

## Replicar un nuevo cliente

```bash
cp clientes/tech-sl.yaml clientes/mega-corp.yaml
# edita empresa/cif/email de mega-corp
python scripts/replicar_cliente.py mega-corp
```

Mismo pipeline → nueva instancia aislada. Escala lineal.

## Seguridad al desplegar

- **`.env` NUNCA va a git** (está en `.gitignore`). Las credenciales se generan
  por instancia y viven en el VPS.
- **Memoria y BD aisladas** por cliente.
- **El agente propone, la asesoría decide** — la flota nunca ejecuta acciones
  legales/fiscales sin revisión.
- **Control de coste** (AgentBudget) activo en el supervisor.

## Rollback

- Si una instancia falla tras desplegar: `docker compose down -f /opt/<c>/docker-compose.yml`
  y vuelve a desplegar una instancia previa (`git checkout <sha> && replicar_cliente.py <c>`).
- El código de la flota es versionado; la data del cliente queda en el VPS (no en git).

## Próximos pendientes

- [ ] `docker-compose.yml` real de la instancia (5 perfiles + portal + BD).
- [ ] Perfil orquestador `fleet-manager` (inventario + health de la flota).
- [ ] Conectar el portal web GESTIA como submódulo por instancia.
- [ ] CI/CD: al hacer push a `plantilla/`, rebuild de todas las instancias.