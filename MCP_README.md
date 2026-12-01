# Business Analytics MCP Server

## Overview
This MCP (Model Context Protocol) server provides business analytics tools for clinic owners managing 2-5 clinics. It exposes analytics functions that can be called by AI agents (Hermes Agent, Claude Code, etc.) to analyze clinic business data.

## Features

### Revenue Tools
- **get_revenue_trend** - Track revenue trends over time (daily/weekly/monthly/yearly)
- **get_collections** - Analyze payment collections by mode and clinic
- **get_ar_summary** - View Accounts Receivable with aging analysis

### Patient Tools
- **get_patient_growth** - Monitor patient acquisition trends
- **get_retention_rate** - Calculate patient retention metrics
- **get_churn_analysis** - Identify patients at risk of churning

### Appointment Tools  
- **get_no_show_rate** - Track appointment no-show rates
- **get_appointment_summary** - Comprehensive appointment statistics

### Feedback Tools
- **get_feedback_summary** - Patient feedback and ratings (placeholder)
- **search_patient_feedback** - Search feedback by keywords (placeholder)

### Memory Tools (Hindsight Integration)
- **search_hindsight** - Search business insights from memory
- **store_business_insight** - Store insights for future reference
- **get_historical_events** - Query audit logs for historical events

## Installation

### 1. Install Dependencies

```bash
cd /home/ubuntu/BusinessAgent/backend
source venv/bin/activate
pip install mcp hindsight-client
```

### 2. Upload MCP Server

```bash
# Upload the business_analytics_mcp.py file to the server
scp business_analytics_mcp.py ubuntu@35.200.246.214:/home/ubuntu/BusinessAgent/backend/
```

### 3. Make it Executable

```bash
ssh ubuntu@35.200.246.214
cd /home/ubuntu/BusinessAgent/backend
chmod +x business_analytics_mcp.py
```

## Configuration

### Hermes Agent Integration

Add the MCP server to Hermes Agent configuration at `~/.hermes/config.yaml`:

```yaml
mcp_servers:
  business_analytics:
    command: python3
    args:
      - /home/ubuntu/BusinessAgent/backend/business_analytics_mcp.py
    env:
      DATABASE_URL: postgresql://business_user:business_pass_2024@localhost/business_agent
      PYTHONUNBUFFERED: '1'
```

### Claude Code Integration

Add to your MCP settings in Claude Code:

```json
{
  "mcpServers": {
    "business-analytics": {
      "command": "python3",
      "args": ["/home/ubuntu/BusinessAgent/backend/business_analytics_mcp.py"],
      "env": {
        "DATABASE_URL": "postgresql://business_user:business_pass_2024@localhost/business_agent"
      }
    }
  }
}
```

## Usage Examples

### Using with Hermes Agent

```bash
hermes

# Ask questions about your business
> What's my revenue trend for the last 3 months?
> Show me patient growth by clinic
> What's the no-show rate for clinic ID 1?
> Store this insight: "Clinic 2 has highest patient satisfaction"
```

The agent will automatically call the appropriate MCP tools:
- `get_revenue_trend(period="monthly", start_date="2026-04-01")`
- `get_patient_growth(clinic_ids=[1,2,3], period="monthly")`
- `get_no_show_rate(clinic_ids=[1])`
- `store_business_insight(insight="...", category="operations")`

### Direct MCP Tool Calls

Each tool can also be called directly via MCP protocol. Example tool signatures:

```python
# Revenue Tools
get_revenue_trend(
    clinic_ids=[1, 2, 3],
    start_date="2026-01-01",
    end_date="2026-06-30",
    period="monthly"  # or 'daily', 'weekly', 'yearly'
)

get_collections(
    clinic_ids=[1, 2],
    start_date="2026-05-01",
    end_date="2026-05-31"
)

get_ar_summary(clinic_ids=[1, 2, 3])

# Patient Tools
get_patient_growth(
    clinic_ids=[1, 2],
    start_date="2026-01-01",
    end_date="2026-06-30",
    period="monthly"
)

get_retention_rate(
    clinic_ids=[1, 2],
    months_back=6
)

get_churn_analysis(
    clinic_ids=[1],
    inactive_days=90
)

# Appointment Tools
get_no_show_rate(
    clinic_ids=[1, 2],
    start_date="2026-05-01",
    end_date="2026-05-31"
)

get_appointment_summary(
    clinic_ids=[1],
    start_date="2026-05-01",
    end_date="2026-05-31"
)

# Memory Tools
search_hindsight(
    query="revenue insights",
    user_id="business_owner",
    limit=10
)

store_business_insight(
    insight="Clinic 2 shows 25% revenue growth after implementing new scheduling system",
    category="revenue",
    metadata={"clinic_id": 2, "metric": "revenue_growth"}
)

get_historical_events(
    event_type="appointment",
    clinic_ids=[1, 2],
    start_date="2026-05-01",
    limit=50
)
```

## Example Conversation with AI Agent

**User**: "Show me the revenue performance for all my clinics this quarter"

**AI Agent**:
1. Calls `get_revenue_trend(period="monthly", start_date="2026-04-01")`
2. Analyzes the data
3. Responds: "Here's your Q2 2026 revenue performance:
   - Total Revenue: $125,450
   - Collections: $118,230 (94.2% collection rate)
   - Outstanding AR: $7,220
   
   Breakdown by clinic:
   - Clinic 1: $52,300 (42%)
   - Clinic 2: $38,150 (30%)
   - Clinic 3: $35,000 (28%)"

**User**: "Remember that Clinic 2's growth is due to the new marketing campaign we started in May"

**AI Agent**:
1. Calls `store_business_insight(insight="Clinic 2 revenue growth attributed to May marketing campaign", category="revenue", metadata={"clinic_id": 2})`
2. Responds: "Noted! I've stored that insight for future reference."

## Testing the MCP Server

### Manual Testing

```bash
cd /home/ubuntu/BusinessAgent/backend
source venv/bin/activate

# Run the MCP server in test mode
python3 business_analytics_mcp.py
```

### Testing Individual Functions

Create a test script `test_mcp.py`:

```python
import asyncio
from business_analytics_mcp import get_revenue_trend, get_patient_growth

async def test():
    # Test revenue trend
    result = await get_revenue_trend(
        clinic_ids=[1, 2],
        start_date="2026-01-01",
        end_date="2026-06-30",
        period="monthly"
    )
    print("Revenue Trend:", result[0].text)

    # Test patient growth
    result = await get_patient_growth(
        clinic_ids=[1, 2],
        period="monthly"
    )
    print("Patient Growth:", result[0].text)

asyncio.run(test())
```

## Architecture

```
┌──────────────────┐
│  AI Agent        │
│ (Hermes/Claude)  │
└────────┬─────────┘
         │ MCP Protocol
         │
┌────────▼─────────┐
│ MCP Server       │
│ business_        │
│ analytics_mcp.py │
└────────┬─────────┘
         │
    ┌────┴────┬─────────┬──────────┐
    │         │         │          │
┌───▼───┐ ┌──▼───┐ ┌───▼────┐ ┌───▼─────┐
│Revenue│ │Patient│ │Appoint.│ │ Memory  │
│ Tools │ │ Tools │ │ Tools  │ │ Tools   │
└───┬───┘ └──┬───┘ └───┬────┘ └───┬─────┘
    │        │         │          │
    └────────┴─────────┴──────────┘
                 │
          ┌──────▼───────┐
          │ PostgreSQL   │
          │   Database   │
          └──────────────┘
```

## Hindsight Integration

The Memory Tools integrate with Hindsight for persistent business insights.

### Setup Hindsight

```bash
# Run Hindsight with Docker
docker run -d --name hindsight \
  -p 8888:8888 -p 9999:9999 \
  --add-host=host.docker.internal:host-gateway \
  -e HINDSIGHT_API_LLM_PROVIDER=ollama \
  -e HINDSIGHT_API_LLM_BASE_URL=http://host.docker.internal:11434/v1 \
  -e HINDSIGHT_API_LLM_MODEL=gemma4-e4b \
  -e HINDSIGHT_DB_HOST=host.docker.internal \
  -e HINDSIGHT_DB_PORT=5432 \
  -e HINDSIGHT_DB_DATABASE=business_agent \
  -e HINDSIGHT_DB_USER=business_user \
  -e HINDSIGHT_DB_PASSWORD=business_pass_2024 \
  ghcr.io/vectorize-io/hindsight:latest
```

### Using Memory Tools

```python
# Store insights
store_business_insight(
    insight="Clinic 1 patient retention improved by 15% after implementing automated reminders",
    category="patient_care",
    metadata={"clinic_id": 1, "metric": "retention_rate", "improvement": 15}
)

# Search past insights
search_hindsight(
    query="patient retention strategies",
    user_id="business_owner"
)
```

## Troubleshooting

### Database Connection Issues

```bash
# Test database connection
psql -U business_user -h localhost -d business_agent

# Check DATABASE_URL environment variable
echo $DATABASE_URL
```

### MCP Server Not Starting

```bash
# Check Python version (requires 3.11+)
python3 --version

# Check dependencies
pip list | grep mcp

# Run with verbose output
python3 -u business_analytics_mcp.py
```

### Hindsight Not Available

```bash
# Check if Hindsight is running
curl http://localhost:8888/health

# View Hindsight logs
docker logs hindsight

# Restart Hindsight
docker restart hindsight
```

## Next Steps

1. **Add More Analytics**
   - Patient satisfaction scores
   - Doctor performance metrics
   - Inventory/supplies tracking
   - Financial forecasting

2. **Enhance Hindsight Integration**
   - Automated insight generation
   - Pattern detection
   - Anomaly alerts

3. **Add Feedback Table**
   - Implement actual feedback storage
   - Enable sentiment analysis
   - Track NPS scores

4. **Create Dashboard**
   - Build web dashboard consuming MCP data
   - Real-time updates
   - Visual charts and graphs

## Security Notes

- The MCP server runs with database credentials - ensure proper access controls
- Limit MCP server access to trusted AI agents only
- Consider adding authentication layer for production use
- Regularly rotate database passwords
- Audit MCP tool usage via logging

## Support

For issues or questions:
- Check logs in `/var/log/syslog`
- Review database logs
- Test individual SQL queries directly
- Verify MCP server configuration in Hermes/Claude settings
