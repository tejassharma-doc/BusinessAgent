"""
AI Business Consultant Backend
FastAPI server that integrates with Hermes Agent and MCP tools
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import asyncio
import json
import subprocess
import os
from datetime import datetime
import sys
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

sys.path.append('/home/ubuntu/BusinessAgent/backend')

try:
    from app.database import SessionLocal, get_db
    from app.models import Clinic, User, Patient
    from sqlalchemy.orm import Session
except ImportError as e:
    logger.error(f"Import error: {e}")
    # Create dummy get_db for fallback
    def get_db():
        pass

app = FastAPI(
    title="AI Business Consultant",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS configuration for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# Models
# ============================================================================

class ChatMessage(BaseModel):
    message: str
    clinic_ids: Optional[List[int]] = None
    context: Optional[Dict[str, Any]] = None


class ChatResponse(BaseModel):
    response: str
    timestamp: str
    data: Optional[Dict[str, Any]] = None


class ConversationHistory(BaseModel):
    user_message: str
    ai_response: str
    timestamp: str


# ============================================================================
# In-memory conversation storage (replace with DB in production)
# ============================================================================

conversations: Dict[str, List[ConversationHistory]] = {}


# ============================================================================
# Hermes Agent Integration
# ============================================================================

@app.post("/api/analytics/{tool_name}")
async def get_analytics(tool_name: str, params: Dict[str, Any]):
    """
    Call specific analytics tool
    """
    try:
        result = await call_mcp_tool(tool_name, params)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/conversations")
def get_conversations(session_id: str = "default"):
    """Get conversation history"""
    return {
        "session_id": session_id,
        "conversations": conversations.get(session_id, [])
    }


@app.delete("/api/conversations")
def clear_conversations(session_id: str = "default"):
    """Clear conversation history"""
    if session_id in conversations:
        conversations[session_id] = []
    return {"message": "Conversations cleared"}


# ============================================================================
# WebSocket for real-time chat
# ============================================================================

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)


manager = ConnectionManager()


@app.websocket("/ws/chat")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)

            user_message = message_data.get("message", "")
            clinic_ids = message_data.get("clinic_ids", None)

            # Send typing indicator
            await manager.send_personal_message(
                json.dumps({"type": "typing", "status": True}),
                websocket
            )

            # Get AI response
            ai_response = await call_hermes_agent(user_message, clinic_ids)

            # Send response
            await manager.send_personal_message(
                json.dumps({
                    "type": "message",
                    "user_message": user_message,
                    "ai_response": ai_response,
                    "timestamp": datetime.now().isoformat()
                }),
                websocket
            )

    except WebSocketDisconnect:
        manager.disconnect(websocket)


# ============================================================================
# Quick Analytics Endpoints
# ============================================================================

@app.get("/api/dashboard/summary")
async def get_dashboard_summary(
    clinic_ids: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get quick dashboard summary"""

    # Parse clinic IDs
    clinic_id_list = None
    if clinic_ids:
        clinic_id_list = [int(x) for x in clinic_ids.split(",")]

    # Get quick stats
    from app.models import Appointment, Invoice, Payment
    from sqlalchemy import func

    # Total revenue
    revenue_query = db.query(func.sum(Invoice.total))
    if clinic_id_list:
        revenue_query = revenue_query.filter(Invoice.clinicId.in_(clinic_id_list))
    total_revenue = revenue_query.scalar() or 0

    # Total patients
    patient_query = db.query(func.count(Patient.id))
    if clinic_id_list:
        patient_query = patient_query.filter(Patient.clinicId.in_(clinic_id_list))
    total_patients = patient_query.scalar() or 0

    # Total appointments
    appt_query = db.query(func.count(Appointment.id))
    if clinic_id_list:
        appt_query = appt_query.filter(Appointment.clinicId.in_(clinic_id_list))
    total_appointments = appt_query.scalar() or 0

    # Outstanding AR
    ar_query = db.query(func.sum(Invoice.total - Invoice.amountPaid))
    if clinic_id_list:
        ar_query = ar_query.filter(Invoice.clinicId.in_(clinic_id_list))
    total_ar = ar_query.scalar() or 0

    return {
        "total_revenue": float(total_revenue),
        "total_patients": total_patients,
        "total_appointments": total_appointments,
        "outstanding_ar": float(total_ar),
        "clinics_analyzed": len(clinic_id_list) if clinic_id_list else "all"
    }


# ============================================================================
# DATABASE VIEWER ENDPOINTS
# ============================================================================

@app.get("/api/database/{table_name}")
async def get_table_data(
    table_name: str,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db)
):
    """Get data from specific table for database viewer"""
    try:
        from app.models import (
            Clinic, Patient, Appointment, Consultation, ClinicalOutput,
            Prescription, Invoice, Payment, DieticianReferral,
            PrevisitInvite, PrevisitReport, AuditLog, User
        )

        # Map table names to models
        table_map = {
            'clinics': Clinic,
            'patients': Patient,
            'appointments': Appointment,
            'consultations': Consultation,
            'clinical_outputs': ClinicalOutput,
            'prescriptions': Prescription,
            'invoices': Invoice,
            'payments': Payment,
            'dietician_referrals': DieticianReferral,
            'previsit_invites': PrevisitInvite,
            'previsit_reports': PrevisitReport,
            'audit_logs': AuditLog,
            'users': User
        }

        if table_name not in table_map:
            raise HTTPException(status_code=404, detail=f"Table {table_name} not found")

        model = table_map[table_name]

        # Query data
        query = db.query(model).limit(limit).offset(offset)
        results = query.all()

        # Convert to dictionaries
        rows = []
        for row in results:
            row_dict = {}
            for column in row.__table__.columns:
                value = getattr(row, column.name)

                # Handle different data types
                if value is None:
                    row_dict[column.name] = None
                elif hasattr(value, 'isoformat'):  # datetime
                    row_dict[column.name] = value.isoformat()
                elif hasattr(value, 'value'):  # enum
                    row_dict[column.name] = value.value
                elif isinstance(value, (int, float, str, bool)):
                    row_dict[column.name] = value
                else:
                    row_dict[column.name] = str(value)

            rows.append(row_dict)

        # Get total count
        total_count = db.query(model).count()

        return {
            "table": table_name,
            "rows": rows,
            "total": total_count,
            "limit": limit,
            "offset": offset
        }

    except Exception as e:
        logger.error(f"Error loading table {table_name}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/database/tables/list")
async def list_tables():
    """Get list of all available tables"""
    return {
        "tables": [
            {"name": "clinics", "label": "Clinics", "icon": "hospital"},
            {"name": "patients", "label": "Patients", "icon": "user"},
            {"name": "appointments", "label": "Appointments", "icon": "calendar"},
            {"name": "consultations", "label": "Consultations", "icon": "stethoscope"},
            {"name": "clinical_outputs", "label": "Clinical Outputs", "icon": "file-medical"},
            {"name": "prescriptions", "label": "Prescriptions", "icon": "pills"},
            {"name": "invoices", "label": "Invoices", "icon": "file-invoice"},
            {"name": "payments", "label": "Payments", "icon": "credit-card"},
            {"name": "dietician_referrals", "label": "Dietician Referrals", "icon": "apple-alt"},
            {"name": "previsit_invites", "label": "Previsit Invites", "icon": "envelope"},
            {"name": "previsit_reports", "label": "Previsit Reports", "icon": "clipboard"},
            {"name": "audit_logs", "label": "Audit Logs", "icon": "history"},
            {"name": "users", "label": "Users", "icon": "users"}
        ]
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002, reload=True)
@app.post("/api/chat", response_model=ChatResponse)
async def chat(message: ChatMessage, db = Depends(get_db)):
    try:
        import sys
        from datetime import datetime

        sys.path.append("/home/ubuntu/BusinessAgent/backend")
        from analytics_top_functions import TopAnalytics
        from smart_query_router import SmartQueryRouter

        analytics = TopAnalytics(db)
        router = SmartQueryRouter()

        routing = router.route_query(message.message)
        start_date = routing["time_period"]["start"]
        end_date = routing["time_period"]["end"]
        period_name = routing["time_period"]["name"] or "all time"

        context = {}
        question_lower = message.message.lower()

        # Better detection with phrase matching
        is_revenue_query = any(w in question_lower for w in ["revenue", "income", "earning", "earns", "earn", "money", "sales"]) or \
                          "which clinic" in question_lower or "top clinic" in question_lower or "best clinic" in question_lower or "highest" in question_lower

        is_patient_query = any(w in question_lower for w in ["patient", "client", "gender", "male", "female"])

        is_appointment_query = any(w in question_lower for w in ["appointment", "booking", "schedule", "no-show", "no show", "cancel", "busiest day", "busy"])

        is_consultation_query = any(w in question_lower for w in ["consultation", "consult", "visit"])

        is_dashboard_query = any(w in question_lower for w in ["dashboard", "overview", "summary", "business"])

        if is_dashboard_query:
            context = analytics.get_business_summary(start_date, end_date)
        elif is_revenue_query:
            context["revenue"] = {
                "total": analytics.get_total_revenue(start_date, end_date),
                "by_clinic": analytics.get_revenue_by_clinic(start_date, end_date),
                "by_payment_mode": analytics.get_revenue_by_payment_mode(start_date, end_date),
                "collection": analytics.get_collection_rate(start_date, end_date),
                "avg_invoice": analytics.get_average_invoice_value(start_date, end_date),
                "top_clinic": analytics.get_top_revenue_clinic(start_date, end_date),
                "lowest_clinic": analytics.get_lowest_revenue_clinic(start_date, end_date)
            }
        elif is_patient_query:
            context["patients"] = {
                "total": analytics.get_total_patients(start_date, end_date),
                "gender": analytics.get_patient_gender_distribution(start_date, end_date),
                "by_clinic": analytics.get_patient_count_per_clinic(start_date, end_date)
            }
        elif is_appointment_query:
            context["appointments"] = {
                "total": analytics.get_total_appointments(start_date, end_date),
                "no_show": analytics.get_no_show_rate(start_date, end_date),
                "cancelled": analytics.get_cancelled_appointments(start_date, end_date),
                "peak_days": analytics.get_peak_days(start_date, end_date),
                "busiest_clinic": analytics.get_busy_clinic(start_date, end_date),
                "least_busy_clinic": analytics.get_idle_clinic(start_date, end_date)
            }
        elif is_consultation_query:
            context["consultations"] = {
                "total": analytics.get_total_consultations(start_date, end_date),
                "completed": analytics.get_completed_consultations(start_date, end_date)
            }
        else:
            context = analytics.get_business_summary(start_date, end_date)

        # Call Ollama for natural LLM response
        import requests
        import json
        
        llm_response = None
        if context:
            try:
                prompt = (
                    f"{message.message}

"
                    f"Data: {json.dumps(context, default=str)}

"
                    "Answer in 2-3 natural sentences:"
                )
Answer:"""

                response = requests.post(
                    "http://localhost:11434/api/generate",
                    json={
                        "model": "hf.co/unsloth/gemma-4-E2B-it-GGUF:latest",
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": 0.5,
                            "num_predict": 250
                        }
                    },
                    timeout=60
                )

                if response.status_code == 200:
                    raw = response.json().get("response", "").strip()
                    if "<channel|>" in raw:
                        llm_response = raw.split("<channel|>")[-1].strip()
                    else:
                        llm_response = raw

            except Exception as e:
                logger.error(f"Ollama error: {e}")

        if not llm_response or len(llm_response) < 10:
            llm_response = "I have analytics data but could not generate a response."

        response_text = llm_response

        timestamp = datetime.now().isoformat()
        return ChatResponse(
            response=response_text,
            timestamp=timestamp,
            data={
                "model": "smart-formatter",
                "period": period_name,
                "analytics_used": True
            }
        )

    except Exception as e:
        logger.error(f"Chat error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))
