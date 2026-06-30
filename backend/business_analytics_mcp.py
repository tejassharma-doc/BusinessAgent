#!/usr/bin/env python3
"""
Business Analytics MCP Server
Provides analytics tools for clinic business owners managing 2-5 clinics
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
from sqlalchemy import create_engine, func, and_, or_, case, distinct
from sqlalchemy.orm import sessionmaker
from pydantic import BaseModel
import os
import sys

# Add the app directory to Python path
sys.path.append('/home/ubuntu/BusinessAgent/backend')
from app.models import (
    Clinic, User, Patient, Appointment, Consultation, Invoice, Payment,
    AppointmentStatus, InvoiceStatus, PaymentMode
)

# Database connection
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://business_user:business_pass_2024@localhost/business_agent")
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Initialize MCP Server
app = Server("business-analytics-mcp")

# ============================================================================
# REVENUE TOOLS
# ============================================================================

@app.call_tool()


# Normalize period for PostgreSQL date_trunc
def normalize_period(period: str) -> str:
    """Convert period format to PostgreSQL date_trunc format"""
    period_map = {
        "daily": "day",
        "weekly": "week",  
        "monthly": "month",
        "yearly": "year",
        "day": "day",
        "week": "week",
        "month": "month",
        "year": "year"
    }
    return period_map.get(period, period)

async def get_revenue_trend(
    clinic_ids: Optional[List[int]] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    period: str = "monthly"
) -> List[TextContent]:
    """
    Get revenue trends over time for selected clinics.

    Args:
        clinic_ids: List of clinic IDs (optional, defaults to all clinics)
        start_date: Start date in YYYY-MM-DD format (defaults to 6 months ago)
        end_date: End date in YYYY-MM-DD format (defaults to today)
        period: Grouping period - 'daily', 'weekly', 'monthly', 'yearly'
    """
    db = SessionLocal()
    try:
        # Default date range
        if not end_date:
            end_date = datetime.now()
        else:
            end_date = datetime.fromisoformat(end_date.split("T")[0])

        if not start_date:
            start_date = end_date - timedelta(days=180)
        else:
            start_date = datetime.fromisoformat(start_date.split("T")[0])

        # Build query
        query = db.query(
            func.date_trunc(normalize_period(period), Invoice.createdAt).label('period'),
            func.sum(Invoice.total).label('total_revenue'),
            func.sum(Invoice.amountPaid).label('collected_revenue'),
            func.count(Invoice.id).label('invoice_count')
        ).filter(
            and_(
                Invoice.createdAt >= start_date,
                Invoice.createdAt <= end_date
            )
        )

        if clinic_ids:
            query = query.filter(Invoice.clinicId.in_(clinic_ids))

        query = query.group_by('period').order_by('period')
        results = query.all()

        # Format results
        trend_data = []
        for row in results:
            trend_data.append({
                'period': row.period.strftime('%Y-%m-%d'),
                'total_revenue': float(row.total_revenue or 0),
                'collected_revenue': float(row.collected_revenue or 0),
                'outstanding': float((row.total_revenue or 0) - (row.collected_revenue or 0)),
                'invoice_count': row.invoice_count
            })

        return [TextContent(
            type="text",
            text=json.dumps({
                'period_type': period,
                'start_date': start_date.strftime('%Y-%m-%d'),
                'end_date': end_date.strftime('%Y-%m-%d'),
                'trends': trend_data
            }, indent=2)
        )]
    finally:
        db.close()


@app.call_tool()
async def get_collections(
    clinic_ids: Optional[List[int]] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> List[TextContent]:
    """
    Get collection statistics by payment mode and clinic.

    Args:
        clinic_ids: List of clinic IDs (optional)
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
    """
    db = SessionLocal()
    try:
        # Default date range (last 30 days)
        if not end_date:
            end_date = datetime.now()
        else:
            end_date = datetime.fromisoformat(end_date.split("T")[0])

        if not start_date:
            start_date = end_date - timedelta(days=30)
        else:
            start_date = datetime.fromisoformat(start_date.split("T")[0])

        # Query payments by mode
        query = db.query(
            Payment.mode,
            func.sum(Payment.amount).label('total_collected'),
            func.count(Payment.id).label('transaction_count')
        ).join(Invoice).filter(
            and_(
                Payment.paidAt >= start_date,
                Payment.paidAt <= end_date
            )
        )

        if clinic_ids:
            query = query.filter(Invoice.clinicId.in_(clinic_ids))

        query = query.group_by(Payment.mode)
        results = query.all()

        # Format by payment mode
        collections = []
        total_collected = 0
        for row in results:
            amount = float(row.total_collected or 0)
            total_collected += amount
            collections.append({
                'payment_mode': row.mode.value if row.mode else 'unknown',
                'total_collected': amount,
                'transaction_count': row.transaction_count
            })

        # Get collection efficiency by clinic
        clinic_query = db.query(
            Clinic.id,
            Clinic.name,
            func.sum(Invoice.total).label('billed'),
            func.sum(Invoice.amountPaid).label('collected')
        ).join(Invoice).filter(
            and_(
                Invoice.createdAt >= start_date,
                Invoice.createdAt <= end_date
            )
        )

        if clinic_ids:
            clinic_query = clinic_query.filter(Clinic.id.in_(clinic_ids))

        clinic_query = clinic_query.group_by(Clinic.id, Clinic.name)
        clinic_results = clinic_query.all()

        clinic_collections = []
        for row in clinic_results:
            billed = float(row.billed or 0)
            collected = float(row.collected or 0)
            clinic_collections.append({
                'clinic_id': row.id,
                'clinic_name': row.name,
                'total_billed': billed,
                'total_collected': collected,
                'collection_rate': (collected / billed * 100) if billed > 0 else 0
            })

        return [TextContent(
            type="text",
            text=json.dumps({
                'period': {
                    'start': start_date.strftime('%Y-%m-%d'),
                    'end': end_date.strftime('%Y-%m-%d')
                },
                'total_collected': total_collected,
                'by_payment_mode': collections,
                'by_clinic': clinic_collections
            }, indent=2)
        )]
    finally:
        db.close()


@app.call_tool()
async def get_ar_summary(
    clinic_ids: Optional[List[int]] = None
) -> List[TextContent]:
    """
    Get Accounts Receivable (AR) summary - outstanding amounts.

    Args:
        clinic_ids: List of clinic IDs (optional)
    """
    db = SessionLocal()
    try:
        # Query outstanding invoices
        query = db.query(
            Clinic.id,
            Clinic.name,
            func.count(Invoice.id).label('outstanding_invoices'),
            func.sum(Invoice.total - Invoice.amountPaid).label('total_outstanding')
        ).join(Invoice).filter(
            Invoice.status.in_([InvoiceStatus.sent, InvoiceStatus.partial])
        )

        if clinic_ids:
            query = query.filter(Clinic.id.in_(clinic_ids))

        query = query.group_by(Clinic.id, Clinic.name)
        results = query.all()

        # AR Aging analysis
        now = datetime.now()
        aging_query = db.query(
            case(
                (func.extract('day', now - Invoice.createdAt) <= 30, '0-30 days'),
                (func.extract('day', now - Invoice.createdAt) <= 60, '31-60 days'),
                (func.extract('day', now - Invoice.createdAt) <= 90, '61-90 days'),
                else_='90+ days'
            ).label('aging_bucket'),
            func.sum(Invoice.total - Invoice.amountPaid).label('outstanding_amount'),
            func.count(Invoice.id).label('invoice_count')
        ).filter(
            Invoice.status.in_([InvoiceStatus.sent, InvoiceStatus.partial])
        )

        if clinic_ids:
            aging_query = aging_query.filter(Invoice.clinicId.in_(clinic_ids))

        aging_query = aging_query.group_by('aging_bucket')
        aging_results = aging_query.all()

        ar_by_clinic = []
        total_ar = 0
        for row in results:
            outstanding = float(row.total_outstanding or 0)
            total_ar += outstanding
            ar_by_clinic.append({
                'clinic_id': row.id,
                'clinic_name': row.name,
                'outstanding_invoices': row.outstanding_invoices,
                'total_outstanding': outstanding
            })

        aging_breakdown = []
        for row in aging_results:
            aging_breakdown.append({
                'aging_period': row.aging_bucket,
                'outstanding_amount': float(row.outstanding_amount or 0),
                'invoice_count': row.invoice_count
            })

        return [TextContent(
            type="text",
            text=json.dumps({
                'total_ar': total_ar,
                'by_clinic': ar_by_clinic,
                'aging_analysis': aging_breakdown
            }, indent=2)
        )]
    finally:
        db.close()


# ============================================================================
# PATIENT TOOLS
# ============================================================================

@app.call_tool()
async def get_patient_growth(
    clinic_ids: Optional[List[int]] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    period: str = "monthly"
) -> List[TextContent]:
    """
    Get patient growth trends over time.

    Args:
        clinic_ids: List of clinic IDs (optional)
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        period: Grouping period - 'daily', 'weekly', 'monthly'
    """
    db = SessionLocal()
    try:
        if not end_date:
            end_date = datetime.now()
        else:
            end_date = datetime.fromisoformat(end_date.split("T")[0])

        if not start_date:
            start_date = end_date - timedelta(days=180)
        else:
            start_date = datetime.fromisoformat(start_date.split("T")[0])

        # New patients by period
        query = db.query(
            func.date_trunc(normalize_period(period), Patient.createdAt).label('period'),
            func.count(Patient.id).label('new_patients'),
            Clinic.name
        ).join(Clinic).filter(
            and_(
                Patient.createdAt >= start_date,
                Patient.createdAt <= end_date
            )
        )

        if clinic_ids:
            query = query.filter(Patient.clinicId.in_(clinic_ids))

        query = query.group_by('period', Clinic.name).order_by('period')
        results = query.all()

        growth_data = []
        for row in results:
            growth_data.append({
                'period': row.period.strftime('%Y-%m-%d'),
                'clinic_name': row.name,
                'new_patients': row.new_patients
            })

        # Total patient count
        total_query = db.query(func.count(Patient.id))
        if clinic_ids:
            total_query = total_query.filter(Patient.clinicId.in_(clinic_ids))
        total_patients = total_query.scalar()

        return [TextContent(
            type="text",
            text=json.dumps({
                'total_patients': total_patients,
                'growth_trends': growth_data
            }, indent=2)
        )]
    finally:
        db.close()


@app.call_tool()
async def get_retention_rate(
    clinic_ids: Optional[List[int]] = None,
    months_back: int = 6
) -> List[TextContent]:
    """
    Calculate patient retention rate - patients who returned for follow-up.

    Args:
        clinic_ids: List of clinic IDs (optional)
        months_back: Number of months to analyze
    """
    db = SessionLocal()
    try:
        cutoff_date = datetime.now() - timedelta(days=30 * months_back)

        # Patients with multiple appointments
        query = db.query(
            Patient.id,
            func.count(Appointment.id).label('appointment_count')
        ).join(Appointment).filter(
            Appointment.createdAt >= cutoff_date
        )

        if clinic_ids:
            query = query.filter(Patient.clinicId.in_(clinic_ids))

        query = query.group_by(Patient.id)
        results = query.all()

        total_patients = len(results)
        returning_patients = len([r for r in results if r.appointment_count > 1])
        retention_rate = (returning_patients / total_patients * 100) if total_patients > 0 else 0

        # By clinic breakdown
        clinic_query = db.query(
            Clinic.id,
            Clinic.name,
            func.count(distinct(Patient.id)).label('total_patients'),
            func.sum(
                case((func.count(Appointment.id) > 1, 1), else_=0)
            ).label('returning_patients')
        ).join(Patient).join(Appointment).filter(
            Appointment.createdAt >= cutoff_date
        )

        if clinic_ids:
            clinic_query = clinic_query.filter(Clinic.id.in_(clinic_ids))

        clinic_query = clinic_query.group_by(Clinic.id, Clinic.name, Patient.id)
        clinic_results = clinic_query.all()

        clinic_retention = []
        for row in clinic_results:
            if row.total_patients > 0:
                clinic_retention.append({
                    'clinic_id': row.id,
                    'clinic_name': row.name,
                    'total_patients': row.total_patients,
                    'returning_patients': row.returning_patients,
                    'retention_rate': (row.returning_patients / row.total_patients * 100)
                })

        return [TextContent(
            type="text",
            text=json.dumps({
                'overall_retention_rate': retention_rate,
                'total_patients_analyzed': total_patients,
                'returning_patients': returning_patients,
                'by_clinic': clinic_retention
            }, indent=2)
        )]
    finally:
        db.close()


@app.call_tool()
async def get_churn_analysis(
    clinic_ids: Optional[List[int]] = None,
    inactive_days: int = 90
) -> List[TextContent]:
    """
    Analyze patient churn - patients who haven't visited recently.

    Args:
        clinic_ids: List of clinic IDs (optional)
        inactive_days: Number of days without appointment to consider churned
    """
    db = SessionLocal()
    try:
        cutoff_date = datetime.now() - timedelta(days=inactive_days)

        # Find patients with last appointment before cutoff
        subquery = db.query(
            Appointment.patientId,
            func.max(Appointment.slotTime).label('last_visit')
        ).group_by(Appointment.patientId).subquery()

        query = db.query(
            Patient.id,
            Patient.fullName,
            Clinic.name,
            subquery.c.last_visit
        ).join(subquery, Patient.id == subquery.c.patientId).join(Clinic).filter(
            subquery.c.last_visit < cutoff_date
        )

        if clinic_ids:
            query = query.filter(Patient.clinicId.in_(clinic_ids))

        results = query.all()

        churned_patients = []
        for row in results:
            days_since_visit = (datetime.now() - row.last_visit).days
            churned_patients.append({
                'patient_id': row.id,
                'patient_name': row.fullName,
                'clinic_name': row.name,
                'last_visit_date': row.last_visit.strftime('%Y-%m-%d'),
                'days_since_visit': days_since_visit
            })

        # Churn rate by clinic
        clinic_query = db.query(
            Clinic.id,
            Clinic.name,
            func.count(Patient.id).label('churned_count')
        ).join(Patient).join(subquery, Patient.id == subquery.c.patientId).filter(
            subquery.c.last_visit < cutoff_date
        )

        if clinic_ids:
            clinic_query = clinic_query.filter(Clinic.id.in_(clinic_ids))

        clinic_query = clinic_query.group_by(Clinic.id, Clinic.name)
        clinic_results = clinic_query.all()

        clinic_churn = []
        for row in clinic_results:
            clinic_churn.append({
                'clinic_id': row.id,
                'clinic_name': row.name,
                'churned_patients': row.churned_count
            })

        return [TextContent(
            type="text",
            text=json.dumps({
                'total_churned_patients': len(churned_patients),
                'inactive_threshold_days': inactive_days,
                'churned_patients': churned_patients[:50],  # Limit to 50
                'by_clinic': clinic_churn
            }, indent=2)
        )]
    finally:
        db.close()


# ============================================================================
# APPOINTMENT TOOLS
# ============================================================================

@app.call_tool()
async def get_no_show_rate(
    clinic_ids: Optional[List[int]] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> List[TextContent]:
    """
    Calculate appointment no-show rate.

    Args:
        clinic_ids: List of clinic IDs (optional)
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
    """
    db = SessionLocal()
    try:
        if not end_date:
            end_date = datetime.now()
        else:
            end_date = datetime.fromisoformat(end_date.split("T")[0])

        if not start_date:
            start_date = end_date - timedelta(days=30)
        else:
            start_date = datetime.fromisoformat(start_date.split("T")[0])

        # Query appointments
        query = db.query(
            Clinic.id,
            Clinic.name,
            func.count(Appointment.id).label('total_appointments'),
            func.sum(case((Appointment.status == AppointmentStatus.no_show, 1), else_=0)).label('no_shows'),
            func.sum(case((Appointment.status == AppointmentStatus.completed, 1), else_=0)).label('completed'),
            func.sum(case((Appointment.status == AppointmentStatus.cancelled, 1), else_=0)).label('cancelled')
        ).join(Clinic).filter(
            and_(
                Appointment.slotTime >= start_date,
                Appointment.slotTime <= end_date
            )
        )

        if clinic_ids:
            query = query.filter(Clinic.id.in_(clinic_ids))

        query = query.group_by(Clinic.id, Clinic.name)
        results = query.all()

        clinic_stats = []
        total_appointments = 0
        total_no_shows = 0

        for row in results:
            total = row.total_appointments
            no_shows = row.no_shows
            total_appointments += total
            total_no_shows += no_shows

            clinic_stats.append({
                'clinic_id': row.id,
                'clinic_name': row.name,
                'total_appointments': total,
                'no_shows': no_shows,
                'completed': row.completed,
                'cancelled': row.cancelled,
                'no_show_rate': (no_shows / total * 100) if total > 0 else 0,
                'completion_rate': (row.completed / total * 100) if total > 0 else 0
            })

        overall_no_show_rate = (total_no_shows / total_appointments * 100) if total_appointments > 0 else 0

        return [TextContent(
            type="text",
            text=json.dumps({
                'period': {
                    'start': start_date.strftime('%Y-%m-%d'),
                    'end': end_date.strftime('%Y-%m-%d')
                },
                'overall_no_show_rate': overall_no_show_rate,
                'total_appointments': total_appointments,
                'total_no_shows': total_no_shows,
                'by_clinic': clinic_stats
            }, indent=2)
        )]
    finally:
        db.close()


@app.call_tool()
async def get_appointment_summary(
    clinic_ids: Optional[List[int]] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> List[TextContent]:
    """
    Get comprehensive appointment summary and statistics.

    Args:
        clinic_ids: List of clinic IDs (optional)
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
    """
    db = SessionLocal()
    try:
        if not end_date:
            end_date = datetime.now()
        else:
            end_date = datetime.fromisoformat(end_date.split("T")[0])

        if not start_date:
            start_date = end_date - timedelta(days=30)
        else:
            start_date = datetime.fromisoformat(start_date.split("T")[0])

        # Overall statistics
        query = db.query(
            func.count(Appointment.id).label('total'),
            func.avg(Appointment.durationMinutes).label('avg_duration'),
            func.count(distinct(Appointment.patientId)).label('unique_patients')
        ).filter(
            and_(
                Appointment.slotTime >= start_date,
                Appointment.slotTime <= end_date
            )
        )

        if clinic_ids:
            query = query.filter(Appointment.clinicId.in_(clinic_ids))

        stats = query.first()

        # By appointment type
        type_query = db.query(
            Appointment.type,
            func.count(Appointment.id).label('count')
        ).filter(
            and_(
                Appointment.slotTime >= start_date,
                Appointment.slotTime <= end_date
            )
        )

        if clinic_ids:
            type_query = type_query.filter(Appointment.clinicId.in_(clinic_ids))

        type_query = type_query.group_by(Appointment.type)
        type_results = type_query.all()

        by_type = []
        for row in type_results:
            by_type.append({
                'type': row.type.value if row.type else 'unknown',
                'count': row.count
            })

        return [TextContent(
            type="text",
            text=json.dumps({
                'period': {
                    'start': start_date.strftime('%Y-%m-%d'),
                    'end': end_date.strftime('%Y-%m-%d')
                },
                'total_appointments': stats.total,
                'unique_patients': stats.unique_patients,
                'average_duration_minutes': float(stats.avg_duration or 0),
                'by_appointment_type': by_type
            }, indent=2)
        )]
    finally:
        db.close()


# ============================================================================
# FEEDBACK TOOLS
# ============================================================================

@app.call_tool()
async def get_feedback_summary(
    clinic_ids: Optional[List[int]] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    min_rating: Optional[int] = None
) -> List[TextContent]:
    """
    Get patient feedback summary and ratings.

    Args:
        clinic_ids: List of clinic IDs (optional)
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        min_rating: Filter feedback with rating >= this value (1-5)
    """
    return [TextContent(
        type="text",
        text=json.dumps({
            'message': 'Feedback feature - placeholder for future implementation',
            'note': 'Add patient_feedback table with: rating, comment, consultationId, createdAt',
            'placeholder_data': {
                'average_rating': 4.5,
                'total_feedback': 0
            }
        }, indent=2)
    )]


@app.call_tool()
async def search_patient_feedback(
    search_query: str,
    clinic_ids: Optional[List[int]] = None,
    limit: int = 20
) -> List[TextContent]:
    """
    Search patient feedback by keywords.

    Args:
        search_query: Text to search in feedback comments
        clinic_ids: List of clinic IDs (optional)
        limit: Maximum number of results to return
    """
    return [TextContent(
        type="text",
        text=json.dumps({
            'message': 'Feedback search - placeholder',
            'query': search_query,
            'results': []
        }, indent=2)
    )]


# ============================================================================
# MEMORY TOOLS - Hindsight Integration
# ============================================================================

@app.call_tool()
async def search_hindsight(
    query: str,
    user_id: Optional[str] = None,
    limit: int = 10
) -> List[TextContent]:
    """
    Search business insights stored in Hindsight memory system.

    Args:
        query: Search query for finding relevant memories
        user_id: Optional user ID to scope the search
        limit: Maximum number of memories to return
    """
    try:
        from hindsight_client import HindsightClient

        hindsight = HindsightClient(base_url="http://localhost:8888")
        memories = hindsight.search_memories(query=query, user_id=user_id, limit=limit)

        results = []
        for memory in memories:
            results.append({
                'id': memory.id,
                'content': memory.content,
                'metadata': memory.metadata,
                'created_at': memory.created_at
            })

        return [TextContent(
            type="text",
            text=json.dumps({
                'query': query,
                'memories_found': len(results),
                'memories': results
            }, indent=2)
        )]
    except Exception as e:
        return [TextContent(
            type="text",
            text=json.dumps({
                'error': str(e),
                'message': 'Hindsight not available. Ensure server is running on localhost:8888'
            }, indent=2)
        )]


@app.call_tool()
async def store_business_insight(
    insight: str,
    category: str,
    metadata: Optional[Dict[str, Any]] = None,
    user_id: str = "business_owner"
) -> List[TextContent]:
    """
    Store a business insight in Hindsight for future reference.

    Args:
        insight: The business insight to store
        category: Category (e.g., 'revenue', 'patient_care', 'operations')
        metadata: Additional metadata
        user_id: User ID storing the insight
    """
    try:
        from hindsight_client import HindsightClient

        hindsight = HindsightClient(base_url="http://localhost:8888")
        session = hindsight.create_session(user_id=user_id, metadata={'type': 'business_insights'})

        full_metadata = {
            'category': category,
            'stored_at': datetime.now().isoformat(),
            **(metadata or {})
        }

        memory = hindsight.add_memory(session_id=session.id, content=insight, metadata=full_metadata)

        return [TextContent(
            type="text",
            text=json.dumps({
                'success': True,
                'memory_id': memory.id,
                'insight': insight,
                'category': category
            }, indent=2)
        )]
    except Exception as e:
        return [TextContent(
            type="text",
            text=json.dumps({
                'error': str(e),
                'message': 'Could not store insight in Hindsight'
            }, indent=2)
        )]


@app.call_tool()
async def get_historical_events(
    event_type: str,
    clinic_ids: Optional[List[int]] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 50
) -> List[TextContent]:
    """
    Get historical business events from audit logs.

    Args:
        event_type: Type of event ('appointment', 'consultation', 'prescription', 'invoice')
        clinic_ids: List of clinic IDs (optional)
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        limit: Maximum number of events to return
    """
    from app.models import AuditLog

    db = SessionLocal()
    try:
        if not end_date:
            end_date = datetime.now()
        else:
            end_date = datetime.fromisoformat(end_date.split("T")[0])

        if not start_date:
            start_date = end_date - timedelta(days=30)
        else:
            start_date = datetime.fromisoformat(start_date.split("T")[0])

        query = db.query(AuditLog).filter(
            and_(
                AuditLog.entityType == event_type,
                AuditLog.createdAt >= start_date,
                AuditLog.createdAt <= end_date
            )
        )

        if clinic_ids:
            query = query.filter(AuditLog.clinicId.in_(clinic_ids))

        query = query.order_by(AuditLog.createdAt.desc()).limit(limit)
        results = query.all()

        events = []
        for log in results:
            events.append({
                'event_id': log.id,
                'clinic_id': log.clinicId,
                'entity_type': log.entityType,
                'action': log.action,
                'timestamp': log.createdAt.isoformat()
            })

        return [TextContent(
            type="text",
            text=json.dumps({
                'event_type': event_type,
                'events_found': len(events),
                'events': events
            }, indent=2)
        )]
    finally:
        db.close()


# ============================================================================
# MAIN
# ============================================================================

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )

if __name__ == "__main__":
    asyncio.run(main())
