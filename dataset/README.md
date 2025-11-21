# Dataset sintético

## Archivos
- `tickets_all.jsonl` - 240 ejemplos con texto ruidoso bilingüe y etiquetas.
- `tickets_all.csv` - Versión tabular para inspección rápida.
- `train.jsonl` - 160 ejemplos.
- `dev.jsonl` - 40 ejemplos.
- `test_public.jsonl` - 40 ejemplos.
- `test_hidden.jsonl` - 40 ejemplos (para evaluación final).
- `schema.json` - Esquema JSON de la salida esperada por el modelo (para validación).

## Campos por registro
- `id`: ID único del ticket.
- `text`: Texto del ticket (ES/EN) con ruido (typos, snippets de logs, fillers, emojis).
- `intent`: { billing, login, outage, security, cancellation, feature_request, bug_report }
- `entities`: objeto con
  - `customer_tier`: { free, standard, enterprise }
  - `impact`: { single_user, multi_users_same_team, org_wide }
  - `downtime_minutes`: entero >= 0
  - `payment_risk`: { low, medium, high }
  - `has_sensitive_data`: boolean
  - `critical_feature_blocked`: boolean (sólo relevante para `bug_report`)
  - `lang`: es|en
- `priority`: P1|P2|P3|P4 (derivada por política)
- `route_team`: equipo según intent (con casos especiales en cancelación enterprise)
- `notify`: lista (p.ej. `["cx_retention"]`)
- `canonical_action_plan`: pasos canónicos por idioma (+ paso de privacidad si hay datos sensibles)

## Política (resumen)
- P1 si `security` o (`outage` & `impact=org_wide`) o `downtime_minutes>120`.
- P2 si (`outage` & 30–120) o (`login` & `multi_users_same_team`) o `payment_risk=high`.
- P3 si `billing` (sin `high`) o `bug_report` crítico o `cancellation` enterprise.
- P4 en lo demás.
- Si `has_sensitive_data=true` elevar prioridad un nivel (P4->P3, P3->P2, P2->P1).

Ruteo por intent y notificación a `cx_retention` si `cancellation` enterprise.
