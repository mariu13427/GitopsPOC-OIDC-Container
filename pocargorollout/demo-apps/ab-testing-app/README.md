# Demo App - A/B Testing

Esta aplicación demuestra A/B Testing usando Argo Rollouts Experiments. Simula una tienda online donde se prueban diferentes versiones de la página de producto para optimizar conversiones.

## Características

- **Variante A (Control)**: Página de producto clásica
- **Variante B (Treatment)**: Página con nuevo diseño y call-to-action
- **Métricas de Negocio**: Tasa de conversión, tiempo en página, clicks
- **Análisis Automático**: Comparación estadística entre variantes
- **Enrutamiento Inteligente**: División de tráfico 50/50 con Istio

## Estructura

```
ab-testing-app/
├── app/
│   ├── app.py              # Aplicación Flask principal
│   ├── variants.py         # Lógica de variantes A/B
│   ├── metrics.py          # Métricas de negocio
│   └── templates/          # Templates HTML para variantes
├── k8s/
│   ├── experiment.yaml     # Experiment de Argo Rollouts
│   ├── services.yaml       # Services para variantes
│   └── analysis.yaml       # Analysis Templates
├── istio/
│   ├── virtualservice.yaml # Enrutamiento A/B
│   └── destinationrule.yaml# Subsets para variantes
└── Dockerfile
```

## Métricas Medidas

1. **Conversion Rate**: % de usuarios que completan compra
2. **Click-through Rate**: % de clicks en call-to-action
3. **Time on Page**: Tiempo promedio en la página
4. **Bounce Rate**: % de usuarios que abandonan inmediatamente
5. **Revenue per Visitor**: Ingresos promedio por visitante

## Casos de Uso

- Probar nuevos diseños de UI
- Optimizar call-to-action buttons
- Comparar algoritmos de recomendación
- Validar cambios de pricing
- Medir impacto de nuevas features