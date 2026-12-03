# SGQL — SendGrid Segmentation Toolkit

A small Python CLI for dynamic SendGrid segments, local metadata repositories and deterministic SQL generation (This still needs to be expanded). No hosted service, database, pandas or AI API required. Uses Python 3.10+ and `requests`. Python was chosen primarily for it's simplicity, and suitability for the anticipated workload. Segment creating and modification occur only a few times per quarter, with relatively low transaction volume. If this where ever to change, a lower level language could be considered as part of a refactor. By leveraging SendGrid SQL directly, complex audience criteria can be defined, standardized, and reused across multiple subusers.
## Quick start

Depending on your preferred environment, you can run the commands via PowerShell or Conda. If you need to request a key or confirm a keys permissions, please contact Josh or Dan.

### PowerShell
Extract the ZIP from the repo and run from the `sgql-python` directory. Activate a virtual environment if desired; alternatively call its Python executable directly.

```
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\Activate.ps1
python -m sgql --help
```

PowerShell 7: load only the accounts you need. Each value should be a key for the corresponding SendGrid subuser with the necessary Marketing permissions.

```
$env:SENDGRID_PLX_M_API_KEY = Read-Host -MaskInput "PLX SendGrid API key"
```

These variables are set for the current shell. No key is stored in this project. The project assumes the global SendGrid API host and direct subuser keys, not a parent key. 
### Conda
From the root of the project directory, run:
```
conda create -n sgql python=3.12 -y
```

Activate the environment:
```
conda activate sgql
```

Install dependencies:
```
pip install -r requirements.txt
```

This application intentionally amintains minimal external dependencies, primarily relying on the Python standard lib and *requests* for HTTP communincation.

Even if using Conda, I would recommend scoping keys to the terminal session through powershell.

## Commands

### Create a dynamic segment

```
python -m sgql create --subuser plx_m --name "Winback - Automation Monitoring" --file segments/winback_automation_monitoring.sql
```
### Export all existing segments

```
python -m sgql repo segments --subuser all
```

### Export automation and step IDs

```
python -m sgql repo automations --subuser plx_m --start 2026-01-01 --end 2026-12-03
```

### Cache field definitions

```
python -m sgql repo fields --subuser all
```
### Generate SQL from text or JSON

(*This is still a WIP - Ultimatly we'll expand this to some MCP use case for users.*)

## References

- SQL dialect: [https://www.twilio.com/docs/sendgrid/for-developers/sending-email/marketing-campaigns-v2-segmentation-query-reference](https://www.twilio.com/docs/sendgrid/for-developers/sending-email/marketing-campaigns-v2-segmentation-query-reference)
- Segments V2: [https://www.twilio.com/docs/sendgrid/api-reference/segmenting-contacts-v2](https://www.twilio.com/docs/sendgrid/api-reference/segmenting-contacts-v2)
- Automation stats: [https://www.twilio.com/docs/sendgrid/api-reference/marketing-campaign-stats/get-all-automation-stats](https://www.twilio.com/docs/sendgrid/api-reference/marketing-campaign-stats/get-all-automation-stats)
- Automation detail: [https://www.twilio.com/docs/sendgrid/api-reference/marketing-campaign-stats/get-automation-stats-by-id](https://www.twilio.com/docs/sendgrid/api-reference/marketing-campaign-stats/get-automation-stats-by-id)
- Fields: [https://www.twilio.com/docs/sendgrid/api-reference/custom-fields/get-all-field-definitions](https://www.twilio.com/docs/sendgrid/api-reference/custom-fields/get-all-field-definitions)