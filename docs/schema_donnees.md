# Schéma des Données — Uptime Service

```mermaid
erDiagram
    RES_PARTNER ||--o{ MAINTENANCE_EQUIPMENT : "client_id / site_id"
    MAINTENANCE_EQUIPMENT_CATEGORY ||--o{ MAINTENANCE_EQUIPMENT : "category_id"
    MAINTENANCE_EQUIPMENT ||--o{ UPT_TICKET : "equipment_id"
    UPT_TICKET_STAGE ||--o{ UPT_TICKET : "stage_id"
    UPT_TICKET_TYPE ||--o{ UPT_TICKET : "ticket_type_id"
    UPT_SLA_POLICY ||--o{ UPT_SLA_LINE : "policy_id"
    UPT_SLA_POLICY ||--o{ UPT_TICKET : "sla_policy_id"
    RESOURCE_CALENDAR ||--o{ UPT_SLA_POLICY : "calendar_id"
    UPT_TICKET ||--o{ UPT_INTERVENTION : "ticket_id"
    UPT_INTERVENTION_TYPE ||--o{ UPT_INTERVENTION : "intervention_type_id"
    UPT_INTERVENTION ||--o{ UPT_INTERVENTION_LINE : "intervention_id"
    PRODUCT_PRODUCT ||--o{ UPT_INTERVENTION_LINE : "product_id"
    STOCK_PICKING ||--o| UPT_INTERVENTION : "picking_id / return_picking_id"
    SALE_ORDER ||--o| UPT_INTERVENTION : "sale_order_id"
    RES_PARTNER ||--o{ UPT_CONTRACT : "client_id"
    UPT_CONTRACT ||--o{ UPT_CONTRACT_LINE : "contract_id"
    MAINTENANCE_EQUIPMENT ||--o{ UPT_CONTRACT_LINE : "equipment_id"
    UPT_CONTRACT ||--o{ UPT_TICKET : "contract_id"
    UPT_CONTRACT ||--o{ UPT_MAINTENANCE_PLAN : "contract_id"
    UPT_MAINTENANCE_PLAN ||--o{ UPT_MAINTENANCE_SCHEDULE : "plan_id"
    MAINTENANCE_EQUIPMENT ||--o{ UPT_MAINTENANCE_SCHEDULE : "equipment_id"
    UPT_INTERVENTION ||--o| UPT_MAINTENANCE_SCHEDULE : "intervention_id"
```
