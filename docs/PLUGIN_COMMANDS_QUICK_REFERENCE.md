# Plugin Commands Quick Reference

## Home Assistant Integration

**Enable**: Set `HA_ENABLED=true` in `.env`

```bash
# Discover all lights
ha_discover domain_filter="light"

# Turn on living room light at 80% brightness
ha_call_service domain="light" service="turn_on" entity_id="light.living_room" brightness=204

# Check sensor temperature
ha_get_state entity_id="sensor.temperature"

# Get state history (last 7 days)
ha_get_history entity_id="sensor.temperature" days=7

# Get HA config info
ha_get_config
```

---

## Skyvern Automation

**Enable**: Set `SKYVERN_ENABLED=true` in `.env`

```bash
# Analyze screenshot for UI elements
skyvern_analyze image_path="/path/to/screenshot.png"

# Generate action plan from instructions
skyvern_plan \
  screenshot="/path/to/screenshot.png" \
  instructions="Click login button and enter credentials"

# Execute a single action
skyvern_execute \
  action_type="click" \
  target="login_button" \
  parameters={}

# Record a workflow
skyvern_record \
  workflow_name="login_flow" \
  steps=[
    {"action_type": "click", "target": "login_btn"},
    {"action_type": "type", "target": "user_field", "parameters": {"text": "admin"}},
    {"action_type": "type", "target": "pwd_field", "parameters": {"text": "pass"}},
    {"action_type": "click", "target": "submit_btn"}
  ]

# Replay a workflow
skyvern_replay workflow_name="login_flow"

# List all recorded workflows
skyvern_list_workflows

# Delete a workflow
skyvern_delete_workflow workflow_name="login_flow"
```

---

## Airflow Orchestration

**Enable**: Set `AIRFLOW_ENABLED=true` in `.env`

```bash
# Create a DAG with tasks
airflow_create_dag \
  dag_id="data_pipeline" \
  tasks=[
    {"task_id": "extract", "operator": "BashOperator", "bash_command": "python extract.py"},
    {"task_id": "transform", "operator": "BashOperator", "bash_command": "python transform.py"},
    {"task_id": "load", "operator": "BashOperator", "bash_command": "python load.py"}
  ] \
  schedule_interval="@daily"

# Trigger a DAG run
airflow_trigger_dag dag_id="data_pipeline" conf={"date": "2024-01-21"}

# Get DAG status
airflow_get_status dag_id="data_pipeline"

# Get specific DAG run status
airflow_get_status dag_id="data_pipeline" run_id="data_pipeline_run_001"

# List all DAGs
airflow_list_dags

# Get task logs
airflow_get_logs \
  dag_id="data_pipeline" \
  run_id="data_pipeline_run_001" \
  task_id="extract"

# Convert Guild task to DAG
airflow_convert_task task_spec={
  "id": "AAS-456",
  "title": "Process Daily Report",
  "steps": [
    {"command": "python fetch_data.py"},
    {"command": "python generate_report.py"}
  ]
}

# Pause a DAG (stop new runs)
airflow_pause_dag dag_id="data_pipeline"
```

---

## Configuration

### Minimal .env for Testing

```bash
# Home Assistant
HA_ENABLED=true
HA_URL=http://192.168.1.100:8123
HA_TOKEN=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

# Skyvern (local development)
SKYVERN_ENABLED=true
SKYVERN_URL=http://localhost:8000
SKYVERN_API_KEY=test-key

# Airflow (local development)
AIRFLOW_ENABLED=true
AIRFLOW_URL=http://localhost:8080
AIRFLOW_USER=airflow
AIRFLOW_PASSWORD=airflow
```

### Production .env

```bash
# Home Assistant (production)
HA_ENABLED=true
HA_URL=https://your-ha-instance.com
HA_TOKEN=$YOUR_LONG_LIVED_TOKEN

# Skyvern (production)
SKYVERN_ENABLED=true
SKYVERN_URL=https://skyvern.production.com
SKYVERN_API_KEY=$YOUR_API_KEY

# Airflow (production)
AIRFLOW_ENABLED=true
AIRFLOW_URL=https://airflow.production.com
AIRFLOW_USER=$AIRFLOW_USER
AIRFLOW_PASSWORD=$AIRFLOW_PASSWORD
```

---

## Testing Plugins

### 1. Check if plugins load

```bash
python scripts/plugin_cli.py list
```

Output should show all 3 plugins with ✓ Yes indicator.

### 2. Test individual plugin import

```bash
python -c "from plugins.home_assistant_integration import register; print('✓ HA plugin loads')"
python -c "from plugins.skyvern_automation import register; print('✓ Skyvern plugin loads')"
python -c "from plugins.airflow_orchestration import register; print('✓ Airflow plugin loads')"
```

### 3. Start Hub and test

```bash
python hub.py

# In another terminal, test via Hub CLI
python hub.py cli
> ha_discover
> skyvern_analyze /path/to/image.png
> airflow_list_dags
```

---

## Troubleshooting

### Plugin not discovered

```bash
# Check plugin structure
ls -la plugins/home_assistant_integration/
# Should contain: __init__.py, aas-plugin.json

# Verify manifest is valid JSON
python -c "import json; json.load(open('plugins/home_assistant_integration/aas-plugin.json'))"
```

### Connection refused

```bash
# Check if service is running
curl http://localhost:8123/api  # HA
curl http://localhost:8000/api/health  # Skyvern
curl http://localhost:8080/api/v1/health  # Airflow

# Check credentials in .env
cat .env | grep -i "enabled\|url\|token\|key"
```

### Import errors

```bash
# Verify pydantic-settings is installed
pip list | grep pydantic
# Should show: pydantic, pydantic-settings

# Reinstall if needed
pip install pydantic-settings --upgrade
```

---

## Performance Tips

1. **Home Assistant**: Use `entity_filter` to limit discovered entities
2. **Skyvern**: Increase `timeout` for complex screenshots (default 60s)
3. **Airflow**: Use `limit` parameter in `airflow_list_dags` to paginate

---

## Security Notes

- Store tokens/passwords in `.env`, never commit them
- Use environment variables for all credentials
- Enable HTTPS in production deployments
- Use service accounts with minimal permissions
- Rotate credentials regularly

---

## Status: Ready to Deploy

All 3 plugins are fully integrated and ready to:
- ✅ Connect to real services
- ✅ Execute production workloads
- ✅ Scale to enterprise usage
- ✅ Monitor and debug via logs

Enable them in `.env` and start automating! 🚀
