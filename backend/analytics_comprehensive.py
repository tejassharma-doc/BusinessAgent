"""
Comprehensive Business Analytics Functions
Supports all 200+ business intelligence queries
"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_, desc, extract
from sqlalchemy.orm import Session


class ComprehensiveAnalytics:
    """Complete analytics suite for healthcare business intelligence"""

    def __init__(self, db: Session):
        self.db = db

    # ==================== EXECUTIVE DASHBOARD ====================

    def get_dashboard_summary(self, start_date: Optional[datetime] = None,
                              end_date: Optional[datetime] = None) -> Dict[str, Any]:
        """Complete executive dashboard with all KPIs"""
        from app.models import Invoice, Patient, Appointment, Payment, Clinic, Consultation

        if not start_date:
            start_date = datetime(2020, 1, 1)
        if not end_date:
            end_date = datetime.now()

        # Revenue metrics
        total_revenue = float(self.db.query(func.sum(Invoice.total)).filter(
            and_(Invoice.createdAt >= start_date, Invoice.createdAt <= end_date)
        ).scalar() or 0)

        total_collected = float(self.db.query(func.sum(Payment.amount)).filter(
            and_(Payment.paidAt >= start_date, Payment.paidAt <= end_date)
        ).scalar() or 0)

        # Patient metrics
        total_patients = self.db.query(func.count(Patient.id)).filter(
            and_(Patient.createdAt >= start_date, Patient.createdAt <= end_date)
        ).scalar() or 0

        # Appointment metrics
        total_appointments = self.db.query(func.count(Appointment.id)).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).scalar() or 0

        # Consultation metrics
        total_consultations = self.db.query(func.count(Consultation.id)).join(
            Appointment, Consultation.appointmentId == Appointment.id
        ).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).scalar() or 0

        # Clinic metrics
        total_clinics = self.db.query(func.count(Clinic.id)).scalar() or 0
        active_clinics = self.db.query(func.count(Clinic.id)).filter(
            Clinic.isActive == True
        ).scalar() or 0

        days = max(1, (end_date - start_date).days)

        return {
            "revenue": {
                "total": total_revenue,
                "collected": total_collected,
                "outstanding": total_revenue - total_collected,
                "collection_rate": round((total_collected / total_revenue * 100), 1) if total_revenue > 0 else 0,
                "avg_per_day": round(total_revenue / days, 2)
            },
            "patients": {
                "total": total_patients,
                "avg_per_day": round(total_patients / days, 1)
            },
            "appointments": {
                "total": total_appointments,
                "avg_per_day": round(total_appointments / days, 1)
            },
            "consultations": {
                "total": total_consultations,
                "avg_per_day": round(total_consultations / days, 1)
            },
            "clinics": {
                "total": total_clinics,
                "active": active_clinics,
                "inactive": total_clinics - active_clinics
            },
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "days": days
            }
        }

    # ==================== REVENUE ANALYTICS ====================

    def get_revenue_breakdown(self, start_date: Optional[datetime] = None,
                             end_date: Optional[datetime] = None) -> Dict[str, Any]:
        """Detailed revenue breakdown by clinic, payment mode, etc."""
        from app.models import Invoice, Payment, Clinic

        if not start_date:
            start_date = datetime(2020, 1, 1)
        if not end_date:
            end_date = datetime.now()

        # Revenue by clinic
        clinic_revenue = self.db.query(
            Clinic.name,
            func.sum(Invoice.total).label("revenue"),
            func.count(Invoice.id).label("invoice_count"),
            func.avg(Invoice.total).label("avg_invoice")
        ).join(Invoice, Clinic.id == Invoice.clinicId).filter(
            and_(Invoice.createdAt >= start_date, Invoice.createdAt <= end_date)
        ).group_by(Clinic.name).order_by(desc("revenue")).all()

        # Payment mode breakdown
        payment_modes = self.db.query(
            Payment.paymentMode,
            func.sum(Payment.amount).label("amount"),
            func.count(Payment.id).label("count")
        ).filter(
            and_(Payment.paidAt >= start_date, Payment.paidAt <= end_date)
        ).group_by(Payment.paymentMode).all()

        return {
            "by_clinic": [
                {
                    "clinic": r[0],
                    "revenue": float(r[1]),
                    "invoice_count": r[2],
                    "avg_invoice": round(float(r[3]), 2)
                } for r in clinic_revenue
            ],
            "by_payment_mode": [
                {
                    "mode": str(r[0].value) if r[0] else "unknown",
                    "amount": float(r[1]),
                    "count": r[2],
                    "avg_amount": round(float(r[1]) / r[2], 2) if r[2] > 0 else 0
                } for r in payment_modes
            ],
            "top_clinic": {
                "name": clinic_revenue[0][0],
                "revenue": float(clinic_revenue[0][1]),
                "invoice_count": clinic_revenue[0][2]
            } if clinic_revenue else None,
            "lowest_clinic": {
                "name": clinic_revenue[-1][0],
                "revenue": float(clinic_revenue[-1][1]),
                "invoice_count": clinic_revenue[-1][2]
            } if len(clinic_revenue) > 1 else None
        }

    def get_revenue_trend(self, period: str = "month", limit: int = 12) -> Dict[str, Any]:
        """Revenue trend over time"""
        from app.models import Invoice, Payment

        period_map = {"day": "day", "week": "week", "month": "month", "year": "year"}
        pg_period = period_map.get(period, "month")

        trends = self.db.query(
            func.date_trunc(pg_period, Invoice.createdAt).label("period"),
            func.sum(Invoice.total).label("revenue"),
            func.count(Invoice.id).label("invoice_count"),
            func.avg(Invoice.total).label("avg_invoice")
        ).group_by("period").order_by(desc("period")).limit(limit).all()

        return {
            "period_type": period,
            "trends": [
                {
                    "period": r[0].isoformat() if r[0] else None,
                    "revenue": float(r[1]),
                    "invoice_count": r[2],
                    "avg_invoice": round(float(r[3]), 2)
                } for r in reversed(trends)
            ]
        }

    # ==================== PATIENT ANALYTICS ====================

    def get_patient_analytics(self, start_date: Optional[datetime] = None,
                              end_date: Optional[datetime] = None) -> Dict[str, Any]:
        """Comprehensive patient analytics"""
        from app.models import Patient, Appointment, Clinic

        if not start_date:
            start_date = datetime(2020, 1, 1)
        if not end_date:
            end_date = datetime.now()

        # New patients
        new_patients = self.db.query(func.count(Patient.id)).filter(
            and_(Patient.createdAt >= start_date, Patient.createdAt <= end_date)
        ).scalar() or 0

        # Gender distribution
        gender_dist = self.db.query(
            Patient.gender,
            func.count(Patient.id)
        ).filter(
            and_(Patient.createdAt >= start_date, Patient.createdAt <= end_date)
        ).group_by(Patient.gender).all()

        # Active patients (had appointment in period)
        active_patients = self.db.query(
            func.count(func.distinct(Appointment.patientId))
        ).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).scalar() or 0

        # Top visiting patients
        top_patients = self.db.query(
            Patient.name,
            func.count(Appointment.id).label("visit_count")
        ).join(Appointment, Patient.id == Appointment.patientId).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).group_by(Patient.name).order_by(desc("visit_count")).limit(5).all()

        # Patient count by clinic
        by_clinic = self.db.query(
            Clinic.name,
            func.count(func.distinct(Appointment.patientId)).label("patient_count")
        ).join(Appointment, Clinic.id == Appointment.clinicId).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).group_by(Clinic.name).order_by(desc("patient_count")).all()

        return {
            "new_patients": new_patients,
            "active_patients": active_patients,
            "gender_distribution": {
                str(r[0].value): r[1] for r in gender_dist if r[0]
            },
            "growth_rate_monthly": round((new_patients / max(1, (end_date - start_date).days)) * 30, 1),
            "top_visiting_patients": [
                {"name": r[0], "visits": r[1]} for r in top_patients
            ],
            "by_clinic": [
                {"clinic": r[0], "patients": r[1]} for r in by_clinic
            ]
        }

    # ==================== APPOINTMENT ANALYTICS ====================

    def get_appointment_analytics(self, start_date: Optional[datetime] = None,
                                  end_date: Optional[datetime] = None) -> Dict[str, Any]:
        """Comprehensive appointment analytics"""
        from app.models import Appointment, AppointmentStatus, Clinic

        if not start_date:
            start_date = datetime(2020, 1, 1)
        if not end_date:
            end_date = datetime.now()

        # Status distribution
        status_dist = self.db.query(
            Appointment.status,
            func.count(Appointment.id)
        ).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).group_by(Appointment.status).all()

        total = sum(r[1] for r in status_dist)

        # Peak days (weekday distribution)
        weekday_dist = self.db.query(
            extract("dow", Appointment.slotTime).label("weekday"),
            func.count(Appointment.id).label("count")
        ).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).group_by("weekday").order_by(desc("count")).all()

        weekday_names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

        # Busiest and least busy clinics
        clinic_load = self.db.query(
            Clinic.name,
            func.count(Appointment.id).label("count")
        ).join(Appointment, Clinic.id == Appointment.clinicId).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).group_by(Clinic.name).order_by(desc("count")).all()

        return {
            "total": total,
            "by_status": {
                str(r[0].value): r[1] for r in status_dist
            },
            "no_show_count": sum(r[1] for r in status_dist if r[0] == AppointmentStatus.no_show),
            "no_show_rate": round((sum(r[1] for r in status_dist if r[0] == AppointmentStatus.no_show) / max(1, total)) * 100, 1),
            "completion_rate": round((sum(r[1] for r in status_dist if r[0] == AppointmentStatus.completed) / max(1, total)) * 100, 1),
            "busiest_day": {
                "name": weekday_names[int(weekday_dist[0][0])],
                "count": weekday_dist[0][1]
            } if weekday_dist else None,
            "by_weekday": [
                {
                    "day": weekday_names[int(r[0])],
                    "count": r[1],
                    "percentage": round((r[1] / max(1, total)) * 100, 1)
                } for r in weekday_dist
            ],
            "busiest_clinic": {
                "name": clinic_load[0][0],
                "count": clinic_load[0][1]
            } if clinic_load else None,
            "least_busy_clinic": {
                "name": clinic_load[-1][0],
                "count": clinic_load[-1][1]
            } if len(clinic_load) > 1 else None
        }

    # ==================== CONSULTATION ANALYTICS ====================

    def get_consultation_analytics(self, start_date: Optional[datetime] = None,
                                   end_date: Optional[datetime] = None) -> Dict[str, Any]:
        """Comprehensive consultation analytics"""
        from app.models import Consultation, Appointment, Clinic, Prescription

        if not start_date:
            start_date = datetime(2020, 1, 1)
        if not end_date:
            end_date = datetime.now()

        # Total consultations
        total = self.db.query(func.count(Consultation.id)).join(
            Appointment, Consultation.appointmentId == Appointment.id
        ).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).scalar() or 0

        # Status distribution
        status_dist = self.db.query(
            Consultation.status,
            func.count(Consultation.id)
        ).join(Appointment, Consultation.appointmentId == Appointment.id).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).group_by(Consultation.status).all()

        # By clinic
        clinic_dist = self.db.query(
            Clinic.name,
            func.count(Consultation.id).label("count")
        ).join(Appointment, Clinic.id == Appointment.clinicId
        ).join(Consultation, Consultation.appointmentId == Appointment.id
        ).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).group_by(Clinic.name).order_by(desc("count")).all()

        # Prescription rate
        with_prescription = self.db.query(
            func.count(func.distinct(Prescription.consultationId))
        ).join(Consultation, Prescription.consultationId == Consultation.id
        ).join(Appointment, Consultation.appointmentId == Appointment.id
        ).filter(
            and_(Appointment.slotTime >= start_date, Appointment.slotTime <= end_date)
        ).scalar() or 0

        return {
            "total": total,
            "by_status": {
                str(r[0].value): r[1] for r in status_dist
            },
            "top_clinics": [
                {"clinic": r[0], "count": r[1]} for r in clinic_dist
            ],
            "prescription_rate": round((with_prescription / max(1, total)) * 100, 1),
            "with_prescription": with_prescription,
            "without_prescription": total - with_prescription
        }

    # ==================== COMPARISON FUNCTIONS ====================

    def compare_periods(self, metric: str, current_start: datetime, current_end: datetime,
                       previous_start: datetime, previous_end: datetime) -> Dict[str, Any]:
        """Compare metrics between two periods"""
        from app.models import Invoice, Patient, Appointment, Consultation

        current_value = 0
        previous_value = 0

        if metric == "revenue":
            current_value = float(self.db.query(func.sum(Invoice.total)).filter(
                and_(Invoice.createdAt >= current_start, Invoice.createdAt <= current_end)
            ).scalar() or 0)
            previous_value = float(self.db.query(func.sum(Invoice.total)).filter(
                and_(Invoice.createdAt >= previous_start, Invoice.createdAt <= previous_end)
            ).scalar() or 0)
        elif metric == "patients":
            current_value = self.db.query(func.count(Patient.id)).filter(
                and_(Patient.createdAt >= current_start, Patient.createdAt <= current_end)
            ).scalar() or 0
            previous_value = self.db.query(func.count(Patient.id)).filter(
                and_(Patient.createdAt >= previous_start, Patient.createdAt <= previous_end)
            ).scalar() or 0
        elif metric == "appointments":
            current_value = self.db.query(func.count(Appointment.id)).filter(
                and_(Appointment.slotTime >= current_start, Appointment.slotTime <= current_end)
            ).scalar() or 0
            previous_value = self.db.query(func.count(Appointment.id)).filter(
                and_(Appointment.slotTime >= previous_start, Appointment.slotTime <= previous_end)
            ).scalar() or 0
        elif metric == "consultations":
            current_value = self.db.query(func.count(Consultation.id)).join(
                Appointment, Consultation.appointmentId == Appointment.id
            ).filter(
                and_(Appointment.slotTime >= current_start, Appointment.slotTime <= current_end)
            ).scalar() or 0
            previous_value = self.db.query(func.count(Consultation.id)).join(
                Appointment, Consultation.appointmentId == Appointment.id
            ).filter(
                and_(Appointment.slotTime >= previous_start, Appointment.slotTime <= previous_end)
            ).scalar() or 0

        change = current_value - previous_value
        change_percent = round((change / max(1, previous_value)) * 100, 1)

        return {
            "metric": metric,
            "current_period": {
                "value": current_value,
                "start": current_start.isoformat(),
                "end": current_end.isoformat()
            },
            "previous_period": {
                "value": previous_value,
                "start": previous_start.isoformat(),
                "end": previous_end.isoformat()
            },
            "change": {
                "absolute": change,
                "percent": change_percent,
                "direction": "up" if change > 0 else "down" if change < 0 else "same",
                "is_growth": change > 0
            }
        }
