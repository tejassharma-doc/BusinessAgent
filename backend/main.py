from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List
import sys
sys.path.append('/home/ubuntu/BusinessAgent/backend')

from app.database import get_db, engine
from app.models import (
    Base, Clinic, User, Patient, Appointment, Consultation,
    ClinicalOutput, Prescription, Invoice, Payment
)

app = FastAPI(title="Business Agent API", version="1.0.0")

# Serve frontend static files
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

# Mount frontend
frontend_path = "/home/ubuntu/BusinessAgent/consultant/frontend"
if os.path.exists(frontend_path):
    @app.get("/")
    async def serve_frontend():
        return FileResponse(os.path.join(frontend_path, "index.html"))


# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {
        "message": "Business Agent API",
        "version": "1.0.0",
        "status": "running"
    }

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Real health check — actually verifies the database connection."""
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "database": "disconnected", "error": str(e)[:200]},
        )

@app.get("/clinics")
def get_clinics(db: Session = Depends(get_db)):
    clinics = db.query(Clinic).all()
    return {"count": len(clinics), "clinics": [{"id": c.id, "name": c.name, "email": c.email} for c in clinics]}

@app.get("/patients")
@app.get("/patients")
def get_patients(db: Session = Depends(get_db)):
    patients = db.query(Patient).limit(1000).all()
    return {"count": len(patients), "patients": [{"id": p.id, "fullName": p.fullName, "gender": p.gender} for p in patients]}

@app.get("/appointments")
def get_appointments(db: Session = Depends(get_db)):
    appointments = db.query(Appointment).limit(1000).all()
    return {"count": len(appointments), "appointments": [{"id": a.id, "patientId": a.patientId, "clinicId": a.clinicId, "slotTime": str(a.slotTime), "status": a.status} for a in appointments]}

@app.get("/consultations")
def get_consultations(db: Session = Depends(get_db)):
    consultations = db.query(Consultation).limit(1000).all()
    return {"count": len(consultations), "consultations": [{"id": c.id, "appointmentId": c.appointmentId, "status": c.status} for c in consultations]}

@app.get("/prescriptions")
def get_prescriptions(db: Session = Depends(get_db)):
    prescriptions = db.query(Prescription).limit(1000).all()
    return {"count": len(prescriptions), "prescriptions": [{"id": p.id, "consultationId": p.consultationId} for p in prescriptions]}

@app.get("/invoices")
def get_invoices(db: Session = Depends(get_db)):
    invoices = db.query(Invoice).limit(1000).all()
    return {"count": len(invoices), "invoices": [{"id": i.id, "clinicId": i.clinicId, "total": float(i.total), "createdAt": str(i.createdAt)} for i in invoices]}

@app.get("/payments")
def get_payments(db: Session = Depends(get_db)):
    payments = db.query(Payment).limit(1000).all()
    return {"count": len(payments), "payments": [{"id": p.id, "invoiceId": p.invoiceId, "amount": float(p.amount), "mode": p.mode, "paidAt": str(p.paidAt)} for p in payments]}

# Database viewer endpoint
@app.get("/database/{table_name}")
def get_database_table(table_name: str, db: Session = Depends(get_db)):
    """Generic endpoint for database viewer"""
    
    table_map = {
        "clinics": Clinic,
        "patients": Patient,
        "appointments": Appointment,
        "consultations": Consultation,
        "prescriptions": Prescription,
        "invoices": Invoice,
        "payments": Payment
    }
    
    if table_name not in table_map:
        raise HTTPException(status_code=404, detail=f"Table {table_name} not found")
    
    model = table_map[table_name]
    records = db.query(model).limit(1000).all()
    
    # Convert to dict
    rows = []
    for record in records:
        row = {}
        for column in record.__table__.columns:
            value = getattr(record, column.name)
            # Convert special types to strings
            if value is not None:
                if hasattr(value, "value"):  # Enum
                    value = value.value
                elif hasattr(value, "isoformat"):  # DateTime
                    value = value.isoformat()
                elif isinstance(value, (int, float, str, bool)):
                    value = value
                else:
                    value = str(value)
            row[column.name] = value
        rows.append(row)
    
    return {"rows": rows, "count": len(rows)}

# Dashboard endpoints
@app.get("/dashboard/summary")
def get_dashboard_summary(clinic_ids: str = None, db: Session = Depends(get_db)):
    """Get dashboard summary data"""
    import sys
    sys.path.append("/home/ubuntu/BusinessAgent/backend")
    from analytics_top_functions import TopAnalytics
    
    analytics = TopAnalytics(db)
    
    # Get summary data
    total_revenue = analytics.get_total_revenue(None, None)
    total_patients = analytics.get_total_patients(None, None)
    total_appointments = analytics.get_total_appointments(None, None)
    outstanding = analytics.get_total_outstanding(None, None)
    
    return {
        "total_revenue": total_revenue,
        "total_patients": total_patients,
        "total_appointments": total_appointments,
        "outstanding_ar": outstanding
    }

@app.get("/analytics/data")
def get_analytics_data(clinic_ids: str = None, db: Session = Depends(get_db)):
    """Get analytics data for charts"""
    import sys
    sys.path.append("/home/ubuntu/BusinessAgent/backend")
    from analytics_top_functions import TopAnalytics
    
    analytics = TopAnalytics(db)
    
    return {
        "revenue_by_clinic": analytics.get_revenue_by_clinic(None, None),
        "patient_gender": analytics.get_patient_gender_distribution(None, None),
        "appointment_status": analytics.get_no_show_rate(None, None),
        "peak_days": analytics.get_peak_days(None, None)
    }

# ============================================================================
# CHAT ENDPOINT - Integrated from consultant_backend.py
# ============================================================================
from typing import Optional
from pydantic import BaseModel

class ChatMessage(BaseModel):
    message: str
    clinic_ids: Optional[list] = None

class ChatResponse(BaseModel):
    response: str
    timestamp: str
    data: dict = {}


def chat_with_analytics(message: str, db):
    """
    Process chat message using analytics functions directly
    LLM will be integrated here with MCP tools
    """
    analytics = TopAnalytics(db)
    question_lower = message.lower()
    
    # Simple keyword-based routing to analytics functions
    # This will be replaced by LLM with MCP tool calling
    
    try:
        # Revenue queries
        if any(word in question_lower for word in ["revenue", "money", "earning", "income"]):
            if "most" in question_lower or "top" in question_lower or "highest" in question_lower:
                result = analytics.get_top_revenue_clinic(None, None)
                return f"{result['clinic']} earns the most with ${result['revenue']:,.2f}"
            elif "total" in question_lower:
                result = analytics.get_total_revenue(None, None)
                return f"Total revenue is ${result:,.2f}"
            else:
                result = analytics.get_total_revenue(None, None)
                return f"Total revenue: ${result:,.2f}"
        
        # Patient queries
        elif any(word in question_lower for word in ["patient", "client"]):
            if "gender" in question_lower or "male" in question_lower or "female" in question_lower:
                result = analytics.get_patient_gender_distribution(None, None)
                response = "Patient gender distribution: "
                for gender, data in result.items():
                    response += f"{gender.title()}: {data['count']} ({data['percentage']}%), "
                return response.rstrip(", ")
            else:
                result = analytics.get_total_patients(None, None)
                return f"Total patients: {result}"
        
        # Appointment queries  
        elif any(word in question_lower for word in ["appointment", "no-show", "no show"]):
            if "no-show" in question_lower or "no show" in question_lower:
                result = analytics.get_no_show_rate(None, None)
                return f"No-show rate: {result['no_show_rate']}% ({result['no_shows']} out of {result['total_appointments']} appointments)"
            else:
                result = analytics.get_total_appointments(None, None)
                return f"Total appointments: {result}"
        
        # Collection queries
        elif "collection" in question_lower or "outstanding" in question_lower:
            result = analytics.get_collection_rate(None, None)
            return f"Collection rate: {result['collection_rate']}%. Collected: ${result['collected']:,.2f}, Outstanding: ${result['outstanding']:,.2f}"
        
        # Business summary
        elif "summary" in question_lower or "overview" in question_lower or "dashboard" in question_lower:
            result = analytics.get_business_summary(None, None)
            import json
            return json.dumps(result, indent=2, default=str)
        
        else:
            # Default to business summary
            result = analytics.get_business_summary(None, None)
            return f"Business Overview - Revenue: ${result.get('revenue', {}).get('total', 0):,.2f}, Patients: {result.get('patients', {}).get('total', 0)}, Appointments: {result.get('appointments', {}).get('total', 0)}"
    
    except Exception as e:
        return f"Error processing query: {str(e)}"


@app.post("/api/chat", response_model=ChatResponse)
async def chat(message: ChatMessage, db: Session = Depends(get_db)):
    """Chat with Gemma 4 LLM using analytics functions"""
    from llm_chat_handler import LLMChatHandler
    from datetime import datetime
    
    try:
        # Initialize LLM handler
        llm_handler = LLMChatHandler(db)
        
        # Process query with Gemma 4
        response_text = llm_handler.query(message.message)
        
        return ChatResponse(
            response=response_text,
            timestamp=datetime.now().isoformat(),
            data={}
        )
    
    except Exception as e:
        print(f"Chat error: {e}")
        import traceback
        traceback.print_exc()
        return ChatResponse(
            response=f"Error processing query: {str(e)}",
            timestamp=datetime.now().isoformat(),
            data={}
        )


