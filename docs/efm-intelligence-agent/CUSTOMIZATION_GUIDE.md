# Customization Guide

## Synthetic fixture

Edit `backend/app/services/intelligence_demo.py` and its tests to change synthetic EFM fixture records. Keep each record clearly synthetic and confirmed for this demo, include its date/category/method/currency/region/department, and use `Decimal` for money. Keep source references fictional. Do not insert real bank data.

## Departments and coordination

The demonstration department list and process-local request behavior are in `backend/app/services/coordination_demo.py`. The controlled list is intentionally code-based because this is not a production reference-data decision. Changes reset existing in-memory demonstration state. Do not use it as a durable ticketing service.

## AI configuration

Use the documented backend environment variables in `AI_CONFIGURATION_GUIDE.md`. AI remains disabled by default. No frontend endpoint or prompt configuration should be added. Keep numerical calculation and filtering in deterministic Python services.

## Report structure and UI

The workspace uses the existing protected route, React Query, Wegagen design tokens and shared UI components. Report types are validated in `backend/app/api/intelligence_demo.py`; report previews use `intelligence_workspace.py`. Keep sources, reporting period, generated timestamp, currency and limitations visible when adding sections. Keep the monitoring-report import separate from confirmed-incident analytics.
