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
        import json
        import requests
        from datetime import datetime, timedelta
        from app.models import (
            Clinic, Patient, Appointment, Invoice, Payment,
            Consultation, Prescription, AppointmentStatus
        )
        from sqlalchemy import func, and_

        question_lower = message.message.lower()
        now = datetime.now()
        start_date = None
        end_date = now
        period_name = ""

        # Parse date ranges
        if "last month" in question_lower or "previous month" in question_lower:
            start_date = (now.replace(day=1) - timedelta(days=1)).replace(day=1)
            end_date = now.replace(day=1) - timedelta(days=1)
            period_name = "last month"
        elif "this month" in question_lower or "current month" in question_lower:
            start_date = now.replace(day=1)
            period_name = "this month"
        elif "this year" in question_lower or "year to date" in question_lower or "ytd" in question_lower:
            start_date = now.replace(month=1, day=1)
            period_name = "this year"
        elif "last week" in question_lower:
            start_date = now - timedelta(days=now.weekday() + 7)
            end_date = now - timedelta(days=now.weekday() + 1)
            period_name = "last week"
        elif "this week" in question_lower:
            start_date = now - timedelta(days=now.weekday())
            period_name = "this week"
        elif "today" in question_lower:
            start_date = now.replace(hour=0, minute=0, second=0)
            period_name = "today"

        # Build rich context
        context = {}

        # CONSULTATIONS with detailed breakdown
        if any(w in question_lower for w in ["consultation", "consult", "visit"]):
            if start_date:
                total = db.query(func.count(Consultation.id)).join(
                    Appointment, Consultation.appointmentId == Appointment.id
                ).filter(
                    and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
                ).scalar() or 0

                status_query = db.query(
                    Consultation.status, func.count(Consultation.id).label("count")
                ).join(Appointment, Consultation.appointmentId == Appointment.id).filter(
                    and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
                ).group_by(Consultation.status).all()

                status_breakdown = {str(s[0].value): s[1] for s in status_query}

                clinic_query = db.query(
                    Clinic.name, func.count(Consultation.id).label("count")
                ).join(Appointment, Clinic.id == Appointment.clinicId
                ).join(Consultation, Consultation.appointmentId == Appointment.id
                ).filter(
                    and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
                ).group_by(Clinic.name).order_by(func.count(Consultation.id).desc()).limit(3).all()

                top_clinics = {c[0]: c[1] for c in clinic_query}

                context["consultations"] = {
                    "total": total,
                    "period": period_name,
                    "status_breakdown": status_breakdown,
                    "top_clinics": top_clinics
                }
            else:
                total = db.query(func.count(Consultation.id)).scalar() or 0
                status_query = db.query(
                    Consultation.status, func.count(Consultation.id)
                ).group_by(Consultation.status).all()
                status_breakdown = {str(s[0].value): s[1] for s in status_query}

                clinic_query = db.query(
                    Clinic.name, func.count(Consultation.id)
                ).join(Appointment, Clinic.id == Appointment.clinicId
                ).join(Consultation, Consultation.appointmentId == Appointment.id
                ).group_by(Clinic.name).order_by(func.count(Consultation.id).desc()).limit(3).all()

                top_clinics = {c[0]: c[1] for c in clinic_query}

                context["consultations"] = {
                    "total": total,
                    "period": "all time",
                    "status_breakdown": status_breakdown,
                    "top_clinics": top_clinics
                }

        # REVENUE with collection analysis
        if any(w in question_lower for w in ["revenue", "income", "earning", "sales", "money"]):
            if start_date:
                total_revenue = float(db.query(func.sum(Invoice.total)).filter(
                    and_(Invoice.createdAt >= start_date, Invoice.createdAt <= end_date)
                ).scalar() or 0)

                collected = float(db.query(func.sum(Payment.amount)).filter(
                    and_(Payment.paidAt >= start_date, Payment.paidAt <= end_date)
                ).scalar() or 0)

                clinic_rev = db.query(
                    Clinic.name, func.sum(Invoice.total).label("revenue")
                ).join(Invoice, Clinic.id == Invoice.clinicId).filter(
                    and_(Invoice.createdAt >= start_date, Invoice.createdAt <= end_date)
                ).group_by(Clinic.name).order_by(func.sum(Invoice.total).desc()).limit(3).all()

                top_revenue_clinics = {c[0]: float(c[1]) for c in clinic_rev}

                context["revenue"] = {
                    "total": total_revenue,
                    "collected": collected,
                    "outstanding": total_revenue - collected,
                    "collection_rate": round((collected / total_revenue * 100), 1) if total_revenue > 0 else 0,
                    "period": period_name,
                    "top_clinics": top_revenue_clinics
                }
            else:
                total_revenue = float(db.query(func.sum(Invoice.total)).scalar() or 0)
                collected = float(db.query(func.sum(Payment.amount)).scalar() or 0)

                clinic_rev = db.query(
                    Clinic.name, func.sum(Invoice.total).label("revenue")
                ).join(Invoice, Clinic.id == Invoice.clinicId
                ).group_by(Clinic.name).order_by(func.sum(Invoice.total).desc()).limit(3).all()

                top_revenue_clinics = {c[0]: float(c[1]) for c in clinic_rev}

                context["revenue"] = {
                    "total": total_revenue,
                    "collected": collected,
                    "outstanding": total_revenue - collected,
                    "collection_rate": round((collected / total_revenue * 100), 1) if total_revenue > 0 else 0,
                    "period": "all time",
                    "top_clinics": top_revenue_clinics
                }

        # PATIENTS
        if any(w in question_lower for w in ["patient", "client"]):
            if start_date:
                new_patients = db.query(func.count(Patient.id)).filter(
                    and_(Patient.createdAt >= start_date, Patient.createdAt <= end_date)
                ).scalar() or 0
                context["patients"] = {
                    "new_patients": new_patients,
                    "period": period_name
                }
            else:
                total_patients = db.query(func.count(Patient.id)).scalar() or 0
                context["patients"] = {
                    "total": total_patients,
                    "period": "all time"
                }

        # Generate enhanced response with LLM
        llm_text = None
        if context:
            try:
                prompt = "You are an expert healthcare business consultant. Analyze this data and provide a detailed, insightful answer.\n\nDATA: " + json.dumps(context) + "\n\nQUESTION: " + message.message + "\n\nProvide a comprehensive answer (3-5 sentences) with specific numbers, breakdowns, top performers, and actionable insights:"

                response = requests.post(
                    "http://localhost:11434/api/generate",
                    json={
                        "model": "hf.co/unsloth/gemma-4-E2B-it-GGUF:latest",
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": 0.4,
                            "num_predict": 250
                        }
                    },
                    timeout=30
                )

                if response.status_code == 200:
                    raw = response.json().get("response", "").strip()
                    if "<channel|>" in raw:
                        llm_text = raw.split("<channel|>")[-1].strip()

            except Exception as e:
                logger.error("Ollama: " + str(e))

        # Enhanced fallback
        if not llm_text or len(llm_text) < 10:
            if "revenue" in context:
                r = context["revenue"]
                llm_text = f"Total revenue for {r['period']} is ${r['total']:,.2f}. You collected ${r['collected']:,.2f} ({r['collection_rate']}% collection rate) with ${r['outstanding']:,.2f} outstanding."
                if r['top_clinics']:
                    top = list(r['top_clinics'].items())[0]
                    llm_text += f" Top clinic: {top[0]} with ${top[1]:,.2f}."
            elif "consultations" in context:
                c = context["consultations"]
                llm_text = f"You completed {c['total']} consultations {c['period']}."
                if c['top_clinics']:
                    top = list(c['top_clinics'].items())[0]
                    llm_text += f" Top clinic: {top[0]} with {top[1]} consultations."
            else:
                llm_text = "Please ask about consultations, revenue, patients, or appointments."

        timestamp = datetime.now().isoformat()
        return ChatResponse(
            response=llm_text,
            timestamp=timestamp,
            data={"model": "gemma-4-E2B-it", "period": period_name or "all-time"}
        )
    except Exception as e:
        logger.error(f"Chat error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))
