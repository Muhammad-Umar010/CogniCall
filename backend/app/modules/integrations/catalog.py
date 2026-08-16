"""Available integration providers catalog."""

INTEGRATION_CATALOG = [
    {
        "id": "twilio",
        "name": "Twilio",
        "category": "telephony",
        "description": "Voice and SMS telephony provider",
    },
    {
        "id": "vonage",
        "name": "Vonage",
        "category": "telephony",
        "description": "Voice API telephony provider",
    },
    {
        "id": "hubspot",
        "name": "HubSpot",
        "category": "crm",
        "description": "CRM and contact management",
    },
    {
        "id": "salesforce",
        "name": "Salesforce",
        "category": "crm",
        "description": "Enterprise CRM platform",
    },
    {
        "id": "zendesk",
        "name": "Zendesk",
        "category": "crm",
        "description": "Customer support platform",
    },
]

OAUTH_PROVIDERS = {"hubspot", "salesforce"}
