# Business Agent - Complete Setup

## Overview
This project sets up a complete healthcare management system with:
- **FastAPI Backend** with SQLAlchemy ORM
- **PostgreSQL Database** with 13 tables and dummy data
- **Hindsight Integration** for agent memory
- **Hermes Agent** with local Gemma4-e4b LLM

## Server Details
- **IP**: 35.200.246.214
- **Base Directory**: `/home/ubuntu/BusinessAgent`

## Components Installed

### 1. PostgreSQL Database
- **Database Name**: `business_agent`
- **User**: `business_user`
- **Password**: `business_pass_2024`
- **Port**: 5432

### 2. Database Schema (13 Tables)

All tables are created with proper relationships and constraints:

1. **clinics** - Clinic information
2. **users** - Staff and doctor accounts
3. **patients** - Patient records with ABHA integration
4. **appointments** - Appointment scheduling
5. **consultations** - Consultation notes and transcripts
6. **clinical_outputs** - SOAP notes, ICD/SNOMED codes
7. **prescriptions** - Medication prescriptions
8. **invoices** - Billing information
9. **payments** - Payment records
10. **dietician_referrals** - Nutrition referrals
11. **previsit_invites** - Pre-visit tokens
12. **previsit_reports** - Pre-visit assessments
13. **audit_logs** - Audit trail

### 3. Dummy Data
- 10 Clinics
- 20 Users
- 100 Patients
- 200 Appointments
- 46 Consultations
- 40 Clinical Outputs
- 46 Prescriptions
- 80 Invoices
- 38 Payments
- 30 Dietician Referrals
- 40 Previsit Invites
- 30 Previsit Reports
- 100 Audit Logs

### 4. FastAPI Backend
**Location**: `/home/ubuntu/BusinessAgent/backend`

#### API Endpoints:
- `GET /` - API info
- `GET /health` - Health check
- `GET /clinics` - List all clinics
- `GET /patients?skip=0&limit=10` - List patients (paginated)
- `GET /appointments?skip=0&limit=10` - List appointments (paginated)
- `GET /consultations?skip=0&limit=10` - List consultations (paginated)
- `GET /invoices?skip=0&limit=10` - List invoices (paginated)
- `GET /stats` - Database statistics

#### Running the API:
```bash
cd /home/ubuntu/BusinessAgent/backend
source venv/bin/activate
python main.py
```

The API will be available at: `http://35.200.246.214:8000`

### 5. Hindsight Integration

Hindsight provides agent memory capabilities for the system.

#### Using Hindsight with Docker:
```bash
cd /home/ubuntu/BusinessAgent

# Run Hindsight with the existing PostgreSQL database
docker run -d --name hindsight \
  --restart unless-stopped \
  -p 8888:8888 \
  -p 9999:9999 \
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

#### Hindsight Endpoints:
- **API**: `http://35.200.246.214:8888`
- **UI**: `http://35.200.246.214:9999`

#### Using Hindsight Python Client:
```python
from hindsight_client import HindsightClient

# Initialize client
client = HindsightClient(base_url="http://localhost:8888")

# Create a session
session = client.create_session(
    user_id="doctor_123",
    metadata={"department": "cardiology"}
)

# Add a memory
client.add_memory(
    session_id=session.id,
    content="Patient has history of hypertension",
    metadata={"patient_id": "PAT001", "type": "medical_history"}
)

# Retrieve memories
memories = client.get_memories(
    session_id=session.id,
    query="patient medical history"
)
```

### 6. Hermes Agent with Gemma4-e4b

#### Model Information:
- **Model**: gemma4-e4b:latest
- **Size**: 5.2 GB
- **Provider**: Local Ollama
- **API**: http://localhost:11434/v1

#### Starting Hermes:
```bash
cd ~/.hermes/hermes-agent
~/.hermes/bin/uv run hermes
```

#### Configuration:
Located at `~/.hermes/config.yaml`:
```yaml
model:
  default: gemma4-e4b
  provider: custom
  base_url: http://localhost:11434/v1
```

## Usage Examples

### 1. Query the API
```bash
# Get all clinics
curl http://35.200.246.214:8000/clinics

# Get patients
curl http://35.200.246.214:8000/patients?skip=0&limit=5

# Get database stats
curl http://35.200.246.214:8000/stats
```

### 2. Query the Database Directly
```bash
# Connect to PostgreSQL
sudo -u postgres psql -d business_agent

# Sample queries
SELECT COUNT(*) FROM patients;
SELECT * FROM appointments WHERE status = 'scheduled' LIMIT 10;
SELECT c.name, COUNT(p.id) as patient_count 
FROM clinics c 
LEFT JOIN patients p ON c.id = p.clinicId 
GROUP BY c.name;
```

### 3. Integrate Hindsight with FastAPI

Add to `requirements.txt`:
```
hindsight-client==0.1.0
```

Example integration in `main.py`:
```python
from hindsight_client import HindsightClient

hindsight = HindsightClient(base_url="http://localhost:8888")

@app.post("/consultations/{consultation_id}/analyze")
def analyze_consultation(consultation_id: int, db: Session = Depends(get_db)):
    consultation = db.query(Consultation).filter(Consultation.id == consultation_id).first()
    if not consultation:
        raise HTTPException(status_code=404, detail="Consultation not found")
    
    # Create Hindsight session
    session = hindsight.create_session(
        user_id=f"doctor_{consultation.doctorId}",
        metadata={"consultation_id": consultation_id}
    )
    
    # Store consultation as memory
    hindsight.add_memory(
        session_id=session.id,
        content=consultation.noteText,
        metadata={
            "type": "consultation_note",
            "patient_id": consultation.appointmentId
        }
    )
    
    # Retrieve related memories
    related_memories = hindsight.get_memories(
        session_id=session.id,
        query="previous patient consultations"
    )
    
    return {
        "consultation_id": consultation_id,
        "related_memories": related_memories
    }
```

## File Structure
```
/home/ubuntu/BusinessAgent/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── models.py        # SQLAlchemy models
│   │   └── database.py      # Database configuration
│   ├── venv/                # Python virtual environment
│   ├── main.py              # FastAPI application
│   ├── init_db.py           # Database initialization
│   ├── seed_data.py         # Dummy data generator
│   ├── requirements.txt     # Python dependencies
│   └── .env                 # Environment variables
├── hermes-agent/            # Hermes Agent repository
├── hindsight/               # Hindsight repository
├── docker-compose.yml       # Docker services configuration
└── SETUP_INFO.md           # Setup information

```

## Maintenance

### Backup Database
```bash
pg_dump -U business_user -h localhost business_agent > backup_$(date +%Y%m%d).sql
```

### Restore Database
```bash
psql -U business_user -h localhost business_agent < backup_20260629.sql
```

### Reset Database
```bash
cd /home/ubuntu/BusinessAgent/backend
source venv/bin/activate
python init_db.py  # Recreate tables
python seed_data.py  # Regenerate dummy data
```

## Troubleshooting

### Check Services Status
```bash
# PostgreSQL
sudo systemctl status postgresql

# Ollama
systemctl status ollama

# Docker containers
docker ps -a
```

### Check Logs
```bash
# FastAPI logs
cd /home/ubuntu/BusinessAgent/backend
tail -f /var/log/syslog | grep uvicorn

# Docker logs
docker logs hindsight
```

## Next Steps

1. **Set up authentication** - Add JWT authentication to the FastAPI app
2. **Create more endpoints** - Add CRUD operations for all models
3. **Integrate Hindsight fully** - Use Hindsight for consultation analysis
4. **Deploy with systemd** - Create systemd service for FastAPI
5. **Add monitoring** - Set up Prometheus/Grafana for monitoring
6. **Configure firewall** - Set up UFW to restrict access to necessary ports

## Security Notes

- Change default database password in production
- Set up SSL/TLS for API endpoints
- Configure firewall rules
- Enable PostgreSQL SSL connections
- Rotate Hindsight API keys regularly
