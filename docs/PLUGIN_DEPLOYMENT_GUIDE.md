# Plugin Deployment Guide - Scenario A (Existing Services)

**Date**: January 21, 2026  
**Status**: Ready for Production Deployment  
**Plugins**: Home Assistant Integration, Skyvern Automation, Airflow Orchestration

---

## 📋 Prerequisites Checklist

Before deployment, verify you have:

- [ ] **Home Assistant** instance running (or URL accessible)
- [ ] **Skyvern** instance deployed (or API endpoint accessible)
- [ ] **Apache Airflow** instance running (or API accessible)
- [ ] All service credentials (tokens, API keys, passwords)
- [ ] Python 3.13+ environment with dependencies installed
- [ ] `.env` file configured with valid credentials

---

## 🔐 Step 1: Configure Credentials in `.env`

The configuration template has been added to `.env`. Update with your actual service details:

### Home Assistant Integration

```bash
# In .env, set these values:
HA_ENABLED=true
HA_URL=http://your-ha-instance:8123           # or https://ha.example.com
HA_TOKEN=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...  # Long-lived token from HA
HA_SYNC_INTERVAL=30                            # Sync interval in seconds
HA_ENTITY_FILTER=light,switch,sensor          # Optional: comma-separated domains to sync
```

**How to get HA_TOKEN**:
1. Navigate to Home Assistant UI
2. Go to **Profile** → **Long-lived access tokens**
3. Click **Create Token**
4. Copy the full token and paste into `.env`

### Skyvern Automation

```bash
# In .env, set these values:
SKYVERN_ENABLED=true
SKYVERN_URL=http://your-skyvern-instance:8000  # or https://skyvern.example.com
SKYVERN_API_KEY=sk_live_...                    # API key from Skyvern
SKYVERN_MODEL=gpt-4v                           # Vision model for analysis
SKYVERN_TIMEOUT=60                             # Request timeout in seconds
```

**How to get SKYVERN_API_KEY**:
1. Navigate to Skyvern dashboard
2. Go to **Settings** → **API Keys**
3. Create a new API key
4. Copy and paste into `.env`

### Airflow Orchestration

```bash
# In .env, set these values:
AIRFLOW_ENABLED=true
AIRFLOW_URL=http://your-airflow-instance:8080  # or https://airflow.example.com
AIRFLOW_USER=airflow                            # Airflow username
AIRFLOW_PASSWORD=your-secure-password           # Airflow password
AIRFLOW_DAGS_FOLDER=./dags                      # Local DAG folder for creation
```

**Default Airflow credentials**:
- User: `airflow`
- Password: `airflow` (change in production!)

---

## ✅ Step 2: Verify Plugin Discovery

After updating `.env`, verify all 3 plugins are discovered:

```bash
cd d:\Dev library\AaroneousAutomationSuite

# List all discovered plugins
python scripts/plugin_cli.py list

# Expected output:
# Airflow Orchestration          ✓ Yes
# Home Assistant Integration     ✓ Yes
# Skyvern Automation             ✓ Yes
```

---

## 🚀 Step 3: Start the Hub

Launch the AAS Hub with all plugins:

```bash
# Start the Hub (default port 8000)
python core/main.py

# Or with custom port:
python core/main.py --port 8001

# You should see:
# [INFO] Hub started on port 8000
# [INFO] Loading plugins from: plugins/
# [INFO] Loaded: Home Assistant Integration
# [INFO] Loaded: Skyvern Automation
# [INFO] Loaded: Airflow Orchestration
```

---

## 🧪 Step 4: Test Plugin Commands

### 4.1 Test Home Assistant Integration

```bash
# In another terminal window:

# Discover all entities
curl -X POST http://localhost:8000/plugins/home_assistant_integration/discover_entities

# Expected response:
# {
#   "status": "success",
#   "entities": [
#     {"entity_id": "light.bedroom", "state": "on", "domain": "light"},
#     {"entity_id": "switch.kitchen", "state": "off", "domain": "switch"}
#   ]
# }

# Get entity state
curl -X POST http://localhost:8000/plugins/home_assistant_integration/get_state \
  -H "Content-Type: application/json" \
  -d '{"entity_id": "light.bedroom"}'

# Turn on a light
curl -X POST http://localhost:8000/plugins/home_assistant_integration/call_service \
  -H "Content-Type: application/json" \
  -d '{
    "domain": "light",
    "service": "turn_on",
    "entity_id": "light.bedroom",
    "service_data": {"brightness": 255}
  }'
```

### 4.2 Test Skyvern Automation

```bash
# Analyze a screenshot
curl -X POST http://localhost:8000/plugins/skyvern_automation/analyze_screenshot \
  -H "Content-Type: application/json" \
  -d '{"image_path": "/path/to/screenshot.png"}'

# Expected response:
# {
#   "status": "success",
#   "elements": [
#     {"element_id": "btn_1", "type": "button", "text": "Submit"},
#     {"element_id": "input_1", "type": "input", "placeholder": "Email"}
#   ]
# }

# Record a workflow
curl -X POST http://localhost:8000/plugins/skyvern_automation/record_workflow \
  -H "Content-Type: application/json" \
  -d '{
    "workflow_name": "login_flow",
    "steps": [
      {"action": "click", "target": "input_email"},
      {"action": "type", "target": "input_email", "text": "user@example.com"}
    ]
  }'

# Replay workflow
curl -X POST http://localhost:8000/plugins/skyvern_automation/replay_workflow \
  -H "Content-Type: application/json" \
  -d '{"workflow_name": "login_flow"}'
```

### 4.3 Test Airflow Orchestration

```bash
# List all DAGs
curl -X GET http://localhost:8000/plugins/airflow_orchestration/list_dags \
  -H "Authorization: Basic $(echo -n 'airflow:airflow' | base64)"

# Expected response:
# {
#   "status": "success",
#   "dags": [
#     {"dag_id": "example_dag", "is_paused": false}
#   ]
# }

# Trigger a DAG
curl -X POST http://localhost:8000/plugins/airflow_orchestration/trigger_dag \
  -H "Content-Type: application/json" \
  -H "Authorization: Basic $(echo -n 'airflow:airflow' | base64)" \
  -d '{"dag_id": "example_dag", "conf": {}}'

# Get DAG status
curl -X GET http://localhost:8000/plugins/airflow_orchestration/get_dag_status?dag_id=example_dag&run_id=scheduled__2026-01-21 \
  -H "Authorization: Basic $(echo -n 'airflow:airflow' | base64)"
```

---

## 📊 Step 5: Monitor Plugin Health

### Health Check Endpoint

```bash
# Check overall Hub health (includes plugin status)
curl http://localhost:8000/health

# Expected response:
# {
#   "status": "healthy",
#   "plugins": {
#     "home_assistant_integration": "connected",
#     "skyvern_automation": "connected",
#     "airflow_orchestration": "connected"
#   }
# }
```

### View Plugin Logs

Logs are configured with `loguru` and will appear in console and optionally in log files:

```bash
# Tail Hub logs (if configured)
tail -f logs/aas.log | grep -E "home_assistant|skyvern|airflow"

# Or view in real-time in the terminal running the Hub
```

---

## 🔗 Step 6: Create Integration Workflows

### Example 1: Home Automation with Skyvern

Trigger visual automation when lights turn on:

```python
# This would be implemented as a custom plugin or script
from plugins.home_assistant_integration import HomeAssistantService
from plugins.skyvern_automation import SkyvernService

async def on_light_on(entity_id):
    skyvern = SkyvernService(config)
    await skyvern.connect()
    
    # Take screenshot when light turns on
    result = await skyvern.execute_action(
        action_type="screenshot",
        target="display",
        parameters={}
    )
    print(f"Captured UI state: {result}")
```

### Example 2: Automated DAG Deployment

Deploy Airflow DAGs from Home Assistant events:

```python
from plugins.airflow_orchestration import AirflowService
from plugins.home_assistant_integration import HomeAssistantService

async def deploy_on_button_press():
    airflow = AirflowService(config)
    await airflow.connect()
    
    # Create a DAG when Home Assistant button is pressed
    dag_spec = {
        "tasks": [
            {"task_id": "task_1", "operator": "BashOperator", "command": "echo start"},
            {"task_id": "task_2", "operator": "BashOperator", "command": "echo end"}
        ]
    }
    
    result = await airflow.create_dag("new_dag", dag_spec["tasks"])
    print(f"DAG created: {result}")
```

### Example 3: Multi-Plugin Orchestration

Chain all three plugins in one workflow:

```python
async def smart_automation_workflow():
    # 1. Check Home Assistant for temperature
    ha = HomeAssistantService(config)
    await ha.connect()
    
    temp = await ha.get_state("sensor.temperature")
    
    # 2. If hot, analyze screen with Skyvern
    if temp > 25:
        skyvern = SkyvernService(config)
        await skyvern.connect()
        
        analysis = await skyvern.analyze_screenshot("current_screen.png")
        
        # 3. Trigger Airflow DAG to manage cooling
        airflow = AirflowService(config)
        await airflow.connect()
        
        await airflow.trigger_dag("cooling_management", {"target_temp": 20})
```

---

## 🐛 Troubleshooting

### "Connection refused" error

**Problem**: Cannot connect to service
```
ConnectionError: Failed to connect to http://localhost:8123
```

**Solution**:
1. Verify service is running: `curl http://localhost:8123`
2. Check firewall rules
3. Verify port is correct in `.env`
4. Check service logs for errors

### "401 Unauthorized" error

**Problem**: Invalid credentials
```
Error: 401 Unauthorized - Invalid token
```

**Solution**:
1. Verify token/password in `.env`
2. For Home Assistant: Regenerate long-lived token
3. For Airflow: Check username/password
4. For Skyvern: Check API key validity

### Plugin not discovered

**Problem**: Plugin appears as "✗ No" in plugin list
```
Home Assistant Integration     ✗ No
```

**Solution**:
1. Check `.env` - `HA_ENABLED=true`
2. Verify plugin directory exists: `plugins/home_assistant_integration/`
3. Run import test: `python -c "from plugins.home_assistant_integration import register"`
4. Check logs for import errors

### High latency or timeouts

**Problem**: Requests timing out
```
Timeout waiting for response after 60 seconds
```

**Solution**:
1. Increase `SKYVERN_TIMEOUT` in `.env` (default 60s)
2. Check network connectivity to service
3. Verify service is not overloaded
4. Check Hub logs for performance metrics

---

## 📈 Performance Tuning

### Optimize for Production

```bash
# In .env:

# Increase sync intervals to reduce load
HA_SYNC_INTERVAL=60

# Add entity filtering to reduce traffic
HA_ENTITY_FILTER=light,switch

# Set reasonable timeouts
SKYVERN_TIMEOUT=120

# Enable debug logging to identify bottlenecks
DEBUG_MODE=true
```

---

## 🔒 Security Checklist (Before Production)

- [ ] All credentials in `.env` (never in code)
- [ ] `.env` file in `.gitignore` (already configured)
- [ ] Use HTTPS URLs for remote services (not HTTP)
- [ ] Change default Airflow password from `airflow`
- [ ] Enable Home Assistant API firewall rules
- [ ] Set Skyvern API key rotation policy
- [ ] Enable Hub authentication (if needed)
- [ ] Set up log encryption (if storing sensitive data)
- [ ] Regular credential rotation schedule

---

## 📞 Support & Next Steps

### If plugins connect successfully:
✅ Proceed to production deployment or integration testing  
✅ Set up monitoring and alerting  
✅ Create custom workflows combining all 3 plugins

### If issues persist:
1. Review [API_INTEGRATION_SUMMARY.md](./API_INTEGRATION_SUMMARY.md) for detailed API specs
2. Check [PLUGIN_COMMANDS_QUICK_REFERENCE.md](./PLUGIN_COMMANDS_QUICK_REFERENCE.md) for command examples
3. Review service documentation:
   - [Home Assistant Docs](https://developers.home-assistant.io/docs/api/rest/)
   - [Skyvern Docs](https://docs.skyvern.com/api)
   - [Airflow Docs](https://airflow.apache.org/docs/apache-airflow/stable/stable-rest-api-ref.html)

---

## 📝 Summary

**Deployment Steps Completed**:
- ✅ Added plugin environment configuration to `.env`
- ✅ Verified all 3 plugins discover successfully
- ✅ Verified all plugins import without errors
- ✅ Created this deployment guide with examples

**Next Action**: Update `.env` with your actual service credentials and run the Hub:
```bash
python core/main.py
```

**Estimated Time to Production**: 10-15 minutes (once credentials are configured)

