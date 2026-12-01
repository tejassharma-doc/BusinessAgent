from typing import Optional
# Restore the working smart_formatter version
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from datetime import datetime
import sys

sys.path.append("/home/ubuntu/BusinessAgent/backend")
from app.database import get_db
from analytics_top_functions import TopAnalytics
from smart_query_router import SmartQueryRouter
from smart_formatter import format_smart_response

app = FastAPI()

class ChatMessage(BaseModel):
    message: str
    clinic_ids: Optional[list] = None

class ChatResponse(BaseModel):
    response: str
    timestamp: str
    data: dict = {}

@app.post("/api/chat", response_model=ChatResponse)
async def chat(message: ChatMessage, db: Session = Depends(get_db)):
    try:
        analytics = TopAnalytics(db)
        router = SmartQueryRouter()
        
        routing = router.route_query(message.message)
        start_date = routing["time_period"]["start"]
        end_date = routing["time_period"]["end"]
        period_name = routing["time_period"]["name"] or "all time"
        
        context = {}
        question_lower = message.message.lower()
        
        # Detect query type
        is_revenue = any(w in question_lower for w in ["revenue", "income", "earn", "money", "sales", "collection"]) or "which clinic" in question_lower
        is_patient = any(w in question_lower for w in ["patient", "client", "gender", "male", "female"])
        is_appointment = any(w in question_lower for w in ["appointment", "booking", "no-show", "cancel", "busy"])
        is_consultation = any(w in question_lower for w in ["consultation", "consult"])
        is_dashboard = any(w in question_lower for w in ["dashboard", "overview", "summary"])
        
        if is_dashboard:
            context = analytics.get_business_summary(start_date, end_date)
        elif is_revenue:
            context["revenue"] = {
                "total": analytics.get_total_revenue(start_date, end_date),
                "top_clinic": analytics.get_top_revenue_clinic(start_date, end_date),
                "lowest_clinic": analytics.get_lowest_revenue_clinic(start_date, end_date),
                "collection": analytics.get_collection_rate(start_date, end_date),
                "by_payment_mode": analytics.get_revenue_by_payment_mode(start_date, end_date)
            }
        elif is_patient:
            context["patients"] = {
                "total": analytics.get_total_patients(start_date, end_date),
                "gender": analytics.get_patient_gender_distribution(start_date, end_date),
                "by_clinic": analytics.get_patient_count_per_clinic(start_date, end_date)
            }
        elif is_appointment:
            context["appointments"] = {
                "total": analytics.get_total_appointments(start_date, end_date),
                "no_show": analytics.get_no_show_rate(start_date, end_date),
                "peak_days": analytics.get_peak_days(start_date, end_date),
                "busiest_clinic": analytics.get_busy_clinic(start_date, end_date),
                "least_busy_clinic": analytics.get_idle_clinic(start_date, end_date)
            }
        elif is_consultation:
            context["consultations"] = {
                "total": analytics.get_total_consultations(start_date, end_date),
                "completed": analytics.get_completed_consultations(start_date, end_date)
            }
        else:
            context = analytics.get_business_summary(start_date, end_date)
        
        response_text = format_smart_response(message.message, context, period_name)
        
        return ChatResponse(
            response=response_text,
            timestamp=datetime.now().isoformat(),
            data={"period": period_name, "analytics_used": True}
        )
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
def health():
    return {"status": "ok"}
