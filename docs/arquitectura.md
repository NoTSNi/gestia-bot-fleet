# Arquitectura — GESTIA Bot Fleet

> Cómo extrapolamos el proyecto GESTIA (multi-agente multi-tenant para gestorías)
> a un **enjambre de bots de Hermes** donde cada cliente es una instancia replicable,
> orquestada desde un Hermes local y desplegada en un VPS.

---

## 1. Principio

**Un cliente = una flota de bots de Hermes, aislada y replicable.**

En vez de un único SaaS con muchas empresas dentro (multi-tenant centralizado),
la flota de GESTIA es **multi-instancia**: por cada cliente se despliega un stack
independiente. Esto da:

- **Aislamiento total** — nadie comparte BD, memoria ni tokens entre clientes.
- **Replicabilidad** — `cliente_nuevo = clonar plantilla + config + desplegar`.
- **Escala lineal** — añadir clientes no añade complejidad al core.
- **Venta por cliente** — cada gestoría/empresa es un despliegue facturable.

El coste por instancia es bajo (un VPS pequeño basta para 1-3 clientes) y la
orquestación central (tu Hermes local) es la única pieza compartida, y no guarda
datos de negocio.

---

## 2. Componentes

### 2.1 El orquestador (tu Hermes local)

Perfil `fleet-manager` que:
- **Crea** instancias de cliente (`replicar_cliente.py <nombre>`).
- **Despliega** al VPS (scp + docker compose up).
- **Supervisa** la flota (health check por instancia, logs, alertas).
- **Actualiza** cliente a cliente cuando cambia la plantilla.

No guarda datos de negocio → puede vivir en tu máquina de trabajo.

### 2.2 La instancia de cliente (VPS)

Cada instancia despliega **5 perfiles de bot de Hermes** + un portal web + BD:

| Perfil | Rol | KB / skills |
|---|---|---|
| `gestia-supervisor` | ChiefAgent: router, descomposición, control de coste (AgentBudget) | skills `gestia-*`, model routing |
| `gestia-contable` | IVA (303/390/200/111), IRPF, cierres, beneficios | KB fiscal |
| `gestia-mercantil` | Constitución SL, juntas, libros, disolución, capital | KB mercantil |
| `gestia-personal` | Nóminas, contratos, TC1/TC2, SS, PRL | KB laboral |
| `gestia-administrat` | Licencias, subvenciones, recursos, contratación | KB administrativo |

Cada perfil tiene `SOUL.md` (personalidad + misión), `config.yaml` (modelo,
proveedor), `.env` (credenciales), `skills/` (KB del dominio) y `memories/`
(aisladas por cliente).

### 2.3 Portal web (por cliente)

El GESTIA web actual (FastAPI + SQLite, panel asesor + portal cliente) se empaqueta
en Docker dentro de cada instancia. Se conecta a los perfiles de bot por la misma
vía que hoy (`web/services/advisory.py` → ChiefAgent).

### 2.4 Comunicaciones (por cliente)

- Email real vía SMTP (ya operativo en GESTIA web).
- WhatsApp / n8n opcionales por cliente, con credenciales en el `.env` de cada instancia.

---

## 3. Modelo de replicación

```
plantilla/                     # código fuente de la flota (versionada en git)
├── perfiles/                  # SOUL.md, skills, config por rol
├── portal/                    # el GESTIA web (se referencia como submódulo o copia)
└── docker/                    # Dockerfile + docker-compose.yml de la instancia

clientes/<cliente>.yaml        # config del cliente (empresa, CIF, email, canales)
scripts/replicar_cliente.py    # plantilla + config → out/<cliente>/ INSTANCIA
out/<cliente>/                 # instancia generada (perfiles + .env, nunca en git del repo)
```

**Pipeline de un cliente nuevo:**
1. `replicar_cliente.py <cliente>` → genera `out/<cliente>/` con la config parametrizada.
2. Sube a `gestor@<vps>:/opt/<cliente>/` (scp/rsync).
3. En el VPS: `docker compose up -d` → arranca 5 perfiles Hermes + portal + BD.
4. El orquestador local registra `cliente://<cliente>` en su inventario.

---

## 4. Seguridad

- **`.env` nunca en git** — cada instancia genera el suyo con secretos por cliente.
- **Memoria y BD aisladas** por instancia (no se mezclan tenants entre clientes).
- **Principio "el agente propone, la asesoría decide"** — nada ejecuta acciones
  legales/fiscales sin revisión.
- **Control de coste** — AgentBudget limita tokens/iteraciones por consulta.
- **Auditoría** — toda acción sensible en log append-only del portal.

---

## 5. Roadmap (cómo lo construimos)

1. ✅ Repo + docs de arquitectura (este documento).
2. ⏳ Script de replicación (v1 local → v2 VPS).
3. ⏳ Perfiles de los 5 bots (SOUL + skills + config).
4. ⏳ Bot de ejemplo contable funcionando localmente.
5. ⏳ Runbook de despliegue Docker en VPS.
6. ⏳ Perfil orquestador `fleet-manager`.
7. ⏳ Integración portal web GESTIA por cliente.
8. ⏳ CI/CD de la plantilla de flota.

---

## 6. Decisiones tomadas

- **Multi-instancia** por cliente (no multi-tenant centralizado) — por aislamiento y venta por cliente.
- **Repo dedicado** `gestia-bot-fleet` — el GESTIA web queda como el portal dentro de cada instancia.
- **Orquestación desde el Hermes local** con perfil `fleet-manager`.
- **Despliegue en VPS con Docker** (patrón del skill `all-deploy` → `targets/docker-vps`).