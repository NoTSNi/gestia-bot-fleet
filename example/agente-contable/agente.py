#!/usr/bin/env python3
"""Agente Contable GESTIA — ejemplo funcional de un bot de la flota.

Este es el ejemplo del perfil `gestia-contable`: un agente que clasifica la
consulta (can_handle), consulta su KB curada y responde con una estructura
accionable (modelo, plazos, fuentes). Es autónomo (solo stdlib) para que
funcione en local sin infraestructura.

Patrón idéntico al de GESTIA (agents/specialists/contable.py + knowledge_base):
así, el salto de "ejemplo" a "perfil de Hermes productivo" es solo envolverlo.

Uso:
    python example/agente-contable/agente.py "¿cuándo se presenta el modelo 303?"
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# Base de conocimiento curada (resumen de gestia-bot-fleet)
# En producción esto vive en el skill/entrada KB del perfil contable.
# ---------------------------------------------------------------------------
KB_CONTABLE = [
    {
        "titulo": "Modelo 303 - IVA trimestral",
        "keywords": ["303", "iva", "autoliquidación", "trimestre"],
        "texto": (
            "Autoliquidación trimestral del IVA (mensual para grandes empresas). "
            "Plazos: Q1 hasta 20/04 · Q2 hasta 20/07 · Q3 hasta 20/10 · Q4 hasta 30/01. "
            "Resultado a ingresar si IVA devengado > deducible; a compensar en caso "
            "contrario."
        ),
        "fuentes": ["AEAT - Modelo 303", "RD 1624/1992"],
    },
    {
        "titulo": "Modelo 111 - Retenciones IRPF",
        "keywords": ["111", "retención", "irpf", "trabajadores"],
        "texto": (
            "Retenciones a cuenta del IRPF sobre trabajadores, arrendamientos y "
            "profesionales. Plazos: hasta 20/04, 20/07, 20/10 y 30/01. Resumen anual "
            "en el modelo 190."
        ),
        "fuentes": ["AEAT - Modelo 111"],
    },
    {
        "titulo": "Modelo 200 - Impuesto de Sociedades",
        "keywords": ["200", "sociedades", "is", "impuesto sociedades"],
        "texto": (
            "Autoliquidación anual del IS: 25 primeros días naturales de los 6 meses "
            "posteriores al cierre del ejercicio (para ejercicio natural: 1-25 de "
            "julio). El resultado del 303/IVA NO es el contable; el IS usa el "
            "resultado contable ajustado."
        ),
        "fuentes": ["AEAT - Modelo 200", "LIS 27/2014"],
    },
    {
        "titulo": "Beneficios fiscales",
        "keywords": ["beneficio", "deducción", "i+d", "capitalización", "bonificación"],
        "texto": (
            "Deducción I+D+i (art. 35 LIS): 25% gastos + 42% exceso. Reserva de "
            "capitalización (art. 25): exención del 10% del incremento de fondos "
            "propios. Requieren acreditar la base (proyectos de I+D documentados)."
        ),
        "fuentes": ["Ley 27/2014 (LIS)", "art. 25/35"],
    },
    {
        "titulo": "TC1/TC2 - Cotizaciones SS",
        "keywords": ["tc1", "tc2", "cotización", "seguridad social", "cuota"],
        "texto": (
            "TC1 = boletín de cotización mensual; TC2 = relación de trabajadores. Se "
            "liquidan entre el 1 y el último día hábil del mes siguiente (Sistema de "
            "Liquidación Directa). El coste = base x tipos (31-35% empresarial)."
        ),
        "fuentes": ["TGSS - Sistema de Liquidación Directa"],
    },
]


# ---------------------------------------------------------------------------
# Núcleo del agente
# ---------------------------------------------------------------------------
@dataclass
class RespuestaAgente:
    agente: str = "contable"
    accion: str = ""
    resumen: str = ""
    proximos_pasos: list[str] = field(default_factory=list)
    fuentes: list[str] = field(default_factory=list)
    confianza: float = 0.0


class AgenteContable:
    nombre = "gestia-contable"
    descripcion = "Fiscalidad y contabilidad: IVA, IRPF, IS, cotizaciones, beneficios."

    def can_handle(self, consulta: str) -> float:
        """Puntuación 0-1 de si la consulta es del dominio contable."""
        c = consulta.lower()
        palabras = re.findall(r"[a-záéíóúñ]{2,}", c)
        hits = sum(1 for p in palabras if p in ("iva", "irpf", "impuesto", "sociedades",
                   "303", "111", "200", "390", "cierre", "contab", "beneficio", "deduc",
                   "tc1", "tc2", "cotiz", "amortiz"))
        return min(0.95, 0.3 + hits * 0.18)

    def _buscar_kb(self, consulta: str) -> list:
        c = consulta.lower()
        mejor = []
        for e in KB_CONTABLE:
            if any(k in c for k in e["keywords"]):
                mejor.append(e)
        return mejor

    def responder(self, consulta: str) -> RespuestaAgente:
        entradas = self._buscar_kb(consulta)
        if not entradas:
            return RespuestaAgente(
                accion="aclarar",
                resumen="No identifiqué un modelo o tema contable concreto. "
                        "Especifica (303, 111, 200, beneficios, cotizaciones...).",
                proximos_pasos=["Indica el modelo AEAT o el tema contable"],
                fuentes=[],
                confianza=0.3,
            )
        e = entradas[0]
        pasos = [f"Revisa en AEAT la fecha exacta de presentación del modelo.", 
                 "Verifica la base imponible del trimestre/ejercicio en la contabilidad.",
                 "Confirma el resultado con la asesoría antes de presentar."]
        return RespuestaAgente(
            agente=self.nombre,
            accion="respuesta",
            resumen=e["texto"],
            proximos_pasos=pasos,
            fuentes=e["fuentes"],
            confianza=0.9,
        )


def main() -> None:
    consulta = " ".join(sys.argv[1:]) or "¿cuándo se presenta el modelo 303?"
    agente = AgenteContable()
    print(f"Agente: {agente.nombre}  (confianza can_handle: {agente.can_handle(consulta):.2f})")
    print("-" * 60)
    r = agente.responder(consulta)
    print(f"Resumen: {r.resumen}")
    print(f"Próximos pasos:")
    for p in r.proximos_pasos:
        print(f"  - {p}")
    print(f"Fuentes: {', '.join(r.fuentes)}")
    print(f"Confianza: {r.confianza:.2f}")


if __name__ == "__main__":
    main()