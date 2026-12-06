# GESTIA Bot Fleet 🛰️

**Enjambre de bots de Hermes para gestorías y asesorías, replicable por cliente en un VPS.**
Todo se orquesta desde tu Hermes local y cada cliente = una instancia independiente, clonable, documentada en GitHub.

```
┌────────────────────────────────────────────────────────────┐
│  TU HERMES LOCAL  (orquestador)                            │
│  perfil fleet-manager → crea, despliega, supervisa, resume │
└────────────────────────────────────────────────────────────┘
        │  `replicar_cliente.py <nombre> --vps <host>`
        ▼
┌────────────────────────────────────────────────────────────┐
│  INSTANCIA CLIENTE  (VPS · Docker)                         │
│   gestia-supervisor    · ChiefAgent (routing, KB, coste)   │
│   gestia-contable      · especialista + KB fiscal          │
│   gestia-mercantil     · especialista + KB mercantil       │
│   gestia-personal      · especialista + KB laboral         │
│   gestia-administrat   · especialista + KB administrativo  │
│   portal web           · asesor + cliente (FastAPI+SQLite) │
│   email / n8n          · comunicaciones reales             │
└────────────────────────────────────────────────────────────┘
```

## Qué hay aquí

| Carpeta | Contenido |
|---|---|
| `docs/` | Arquitectura, runbook de despliegue, modelo de replicación |
| `scripts/replicar_cliente.py` | Genera la instancia de un cliente a partir de una plantilla + config |
| `plantilla/` | Perfiles de bot (SOUL.md + skills) y config que se clonan por cliente |
| `example/agente-contable/` | **Bot de ejemplo funcional** (perfil de Hermes contable) |

## Cómo funciona

1. **Defines un cliente** en `clientes/<nombre>.yaml` (empresa, CIF, email, idioma, canales...).
2. **Ejecutas** `python scripts/replicar_cliente.py <nombre>` → genera la instancia completa (perfiles + `.env` + config) en `out/<nombre>/` y la sube al VPS.
3. **El VPS** construye el stack con Docker y arranca los perfiles de Hermes + el portal web.
4. **Desde tu Hermes local**, el perfil `fleet-manager` supervisa toda la flota (health, logs, actualizaciones).

## Empezar (desarrollo local)

Requiere Hermes Agent instalado. Ver `docs/runbook.md`.

```bash
pip install -r scripts/requirements.txt
python scripts/replicar_cliente.py ejemplo --solo-local
# → genera out/ejemplo/ con los perfiles listos para importar en Hermes
```

## Estado del proyecto

- [x] Repo y documentación de arquitectura
- [ ] Script de replicación (v1 local + v2 VPS)
- [ ] Perfiles de los 5 bots (supervisor + 4 especialistas)
- [ ] Bot de ejemplo contable funcionando
- [ ] Runbook de despliegue en VPS (Docker)
- [ ] Perfil orquestador `fleet-manager`
- [ ] Integración con el portal web GESTIA (por cliente)
- [ ] CI/CD de la plantilla

---

Creado por **NoTSNi** · licencia MIT · los bots y el portal corren sobre Hermes Agent.