"""
Top 30-50 Most Useful Analytics Functions
Covers 90% of common business queries
"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_, desc, extract
from sqlalchemy.orm import Session


class TopAnalytics:
    """Most commonly used analytics functions"""

    def __init__(self, db: Session):
        self.db = db

    # ==================== REVENUE ANALYTICS ====================

    def get_total_revenue(self, start_date: Optional[datetime] = None,
                         end_date: Optional[datetime] = None) -> float:
        """Total revenue for period"""
        from app.models import Invoice

        query = self.db.query(func.sum(Invoice.total))
        if start_date:
            query = query.filter(Invoice.createdAt >= start_date)
        if end_date:
            query = query.filter(Invoice.createdAt <= end_date)

        return float(query.scalar() or 0)

    def get_revenue_by_clinic(self, start_date: Optional[datetime] = None,
                             end_date: Optional[datetime] = None) -> List[Dict]:
        """Revenue breakdown by each clinic"""
        from app.models import Invoice, Clinic

        query = self.db.query(
            Clinic.name,
            func.sum(Invoice.total).label("revenue"),
            func.count(Invoice.id).label("invoice_count"),
            func.avg(Invoice.total).label("avg_invoice")
        ).join(Invoice, Clinic.id == Invoice.clinicId)

        if start_date:
            query = query.filter(Invoice.createdAt >= start_date)
        if end_date:
            query = query.filter(Invoice.createdAt <= end_date)

        results = query.group_by(Clinic.name).order_by(desc("revenue")).all()

        return [
            {
                "clinic": r[0],
                "revenue": float(r[1]),
                "invoices": r[2],
                "avg_invoice": round(float(r[3]), 2)
            } for r in results
        ]

    def get_top_revenue_clinic(self, start_date: Optional[datetime] = None,
                               end_date: Optional[datetime] = None) -> Dict:
        """Clinic with highest revenue"""
        clinics = self.get_revenue_by_clinic(start_date, end_date)
        return clinics[0] if clinics else None

    def get_lowest_revenue_clinic(self, start_date: Optional[datetime] = None,
                                  end_date: Optional[datetime] = None) -> Dict:
        """Clinic with lowest revenue"""
        clinics = self.get_revenue_by_clinic(start_date, end_date)
        return clinics[-1] if clinics else None

    def get_revenue_by_payment_mode(self, start_date: Optional[datetime] = None,
                                   end_date: Optional[datetime] = None) -> List[Dict]:
        """Revenue breakdown by payment method"""
        from app.models import Payment

        query = self.db.query(
            Payment.paymentMode,
            func.sum(Payment.amount).label("amount"),
            func.count(Payment.id).label("count")
        )

        if start_date:
            query = query.filter(Payment.paidAt >= start_date)
        if end_date:
            query = query.filter(Payment.paidAt <= end_date)

        results = query.group_by(Payment.paymentMode).order_by(desc("amount")).all()

        return [
            {
                "mode": str(r[0].value) if r[0] else "unknown",
                "amount": float(r[1]),
                "count": r[2],
                "avg_amount": round(float(r[1]) / r[2], 2) if r[2] > 0 else 0
            } for r in results
        ]

    def get_collection_rate(self, start_date: Optional[datetime] = None,
                           end_date: Optional[datetime] = None) -> Dict:
        """Collection rate: paid vs invoiced"""
        from app.models import Invoice, Payment

        query_invoice = self.db.query(func.sum(Invoice.total))
        query_payment = self.db.query(func.sum(Payment.amount))

        if start_date:
            query_invoice = query_invoice.filter(Invoice.createdAt >= start_date)
            query_payment = query_payment.filter(Payment.paidAt >= start_date)
        if end_date:
            query_invoice = query_invoice.filter(Invoice.createdAt <= end_date)
            query_payment = query_payment.filter(Payment.paidAt <= end_date)

        total_invoiced = float(query_invoice.scalar() or 0)
        total_collected = float(query_payment.scalar() or 0)
        outstanding = total_invoiced - total_collected
        rate = round((total_collected / total_invoiced * 100), 1) if total_invoiced > 0 else 0

        return {
            "invoiced": total_invoiced,
            "collected": total_collected,
            "outstanding": outstanding,
            "collection_rate": rate
        }

    def get_average_invoice_value(self, start_date: Optional[datetime] = None,
                                  end_date: Optional[datetime] = None) -> float:
        """Average value per invoice"""
        from app.models import Invoice

        query = self.db.query(func.avg(Invoice.total))
        if start_date:
            query = query.filter(Invoice.createdAt >= start_date)
        if end_date:
            query = query.filter(Invoice.createdAt <= end_date)

        return round(float(query.scalar() or 0), 2)

    def get_revenue_growth(self, current_start: datetime, current_end: datetime,
                          previous_start: datetime, previous_end: datetime) -> Dict:
        """Revenue growth comparison"""
        current = self.get_total_revenue(current_start, current_end)
        previous = self.get_total_revenue(previous_start, previous_end)
        change = current - previous
        percent = round((change / previous * 100), 1) if previous > 0 else 0

        return {
            "current": current,
            "previous": previous,
            "change": change,
            "percent": percent,
            "direction": "up" if change > 0 else "down" if change < 0 else "flat"
        }

    # ==================== PATIENT ANALYTICS ====================

    def get_total_patients(self, start_date: Optional[datetime] = None,
                          end_date: Optional[datetime] = None) -> int:
        """Total patients registered"""
        from app.models import Patient

        query = self.db.query(func.count(Patient.id))
        if start_date:
            query = query.filter(Patient.createdAt >= start_date)
        if end_date:
            query = query.filter(Patient.createdAt <= end_date)

        return query.scalar() or 0

    def get_new_patients(self, start_date: Optional[datetime] = None,
                        end_date: Optional[datetime] = None) -> int:
        """New patient registrations"""
        return self.get_total_patients(start_date, end_date)

    def get_patient_growth_rate(self, current_start: datetime, current_end: datetime,
                                previous_start: datetime, previous_end: datetime) -> Dict:
        """Patient growth comparison"""
        current = self.get_total_patients(current_start, current_end)
        previous = self.get_total_patients(previous_start, previous_end)
        change = current - previous
        percent = round((change / previous * 100), 1) if previous > 0 else 0

        return {
            "current": current,
            "previous": previous,
            "change": change,
            "percent": percent,
            "direction": "up" if change > 0 else "down" if change < 0 else "flat"
        }

    def get_patient_gender_distribution(self, start_date: Optional[datetime] = None,
                                       end_date: Optional[datetime] = None) -> Dict:
        """Male vs Female patient distribution"""
        from app.models import Patient

        query = self.db.query(
            Patient.gender,
            func.count(Patient.id)
        )

        if start_date:
            query = query.filter(Patient.createdAt >= start_date)
        if end_date:
            query = query.filter(Patient.createdAt <= end_date)

        results = query.group_by(Patient.gender).all()

        total = sum(r[1] for r in results)
        distribution = {}

        for r in results:
            if r[0]:
                gender = str(r[0].value)
                count = r[1]
                percentage = round((count / total * 100), 1) if total > 0 else 0
                distribution[gender] = {
                    "count": count,
                    "percentage": percentage
                }

        return distribution

    def get_patient_count_per_clinic(self, start_date: Optional[datetime] = None,
                                    end_date: Optional[datetime] = None) -> List[Dict]:
        """Patients seen at each clinic"""
        from app.models import Clinic, Appointment

        query = self.db.query(
            Clinic.name,
            func.count(func.distinct(Appointment.patientId)).label("patient_count")
        ).join(Appointment, Clinic.id == Appointment.clinicId)

        if start_date:
            query = query.filter(Appointment.slotTime >= start_date)
        if end_date:
            query = query.filter(Appointment.slotTime <= end_date)

        results = query.group_by(Clinic.name).order_by(desc("patient_count")).all()

        return [
            {"clinic": r[0], "patients": r[1]} for r in results
        ]

    # ==================== APPOINTMENT ANALYTICS ====================

    def get_total_appointments(self, start_date: Optional[datetime] = None,
                              end_date: Optional[datetime] = None) -> int:
        """Total appointments"""
        from app.models import Appointment

        query = self.db.query(func.count(Appointment.id))
        if start_date:
            query = query.filter(Appointment.slotTime >= start_date)
        if end_date:
            query = query.filter(Appointment.slotTime <= end_date)

        return query.scalar() or 0

    def get_no_show_rate(self, start_date: Optional[datetime] = None,
                        end_date: Optional[datetime] = None) -> Dict:
        """No-show percentage and count"""
        from app.models import Appointment, AppointmentStatus

        query = self.db.query(
            Appointment.status,
            func.count(Appointment.id)
        )

        if start_date:
            query = query.filter(Appointment.slotTime >= start_date)
        if end_date:
            query = query.filter(Appointment.slotTime <= end_date)

        results = query.group_by(Appointment.status).all()

        total = sum(r[1] for r in results)
        no_shows = sum(r[1] for r in results if r[0] == AppointmentStatus.no_show)
        rate = round((no_shows / total * 100), 1) if total > 0 else 0

        return {
            "total_appointments": total,
            "no_shows": no_shows,
            "no_show_rate": rate,
            "showed_up": total - no_shows
        }

    def get_cancelled_appointments(self, start_date: Optional[datetime] = None,
                                   end_date: Optional[datetime] = None) -> Dict:
        """Cancelled appointments"""
        from app.models import Appointment, AppointmentStatus

        query_total = self.db.query(func.count(Appointment.id))
        query_cancelled = self.db.query(func.count(Appointment.id)).filter(
            Appointment.status == AppointmentStatus.cancelled
        )

        if start_date:
            query_total = query_total.filter(Appointment.slotTime >= start_date)
            query_cancelled = query_cancelled.filter(Appointment.slotTime >= start_date)
        if end_date:
            query_total = query_total.filter(Appointment.slotTime <= end_date)
            query_cancelled = query_cancelled.filter(Appointment.slotTime <= end_date)

        total = query_total.scalar() or 0
        cancelled = query_cancelled.scalar() or 0
        rate = round((cancelled / total * 100), 1) if total > 0 else 0

        return {
            "cancelled": cancelled,
            "total": total,
            "cancellation_rate": rate
        }

    def get_peak_days(self, start_date: Optional[datetime] = None,
                     end_date: Optional[datetime] = None) -> List[Dict]:
        """Busiest days of the week"""
        from app.models import Appointment

        query = self.db.query(
            extract("dow", Appointment.slotTime).label("weekday"),
            func.count(Appointment.id).label("count")
        )

        if start_date:
            query = query.filter(Appointment.slotTime >= start_date)
        if end_date:
            query = query.filter(Appointment.slotTime <= end_date)

        results = query.group_by("weekday").order_by(desc("count")).all()

        weekday_names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

        return [
            {
                "day": weekday_names[int(r[0])],
                "count": r[1],
                "rank": idx + 1
            } for idx, r in enumerate(results)
        ]

    def get_busy_clinic(self, start_date: Optional[datetime] = None,
                       end_date: Optional[datetime] = None) -> Dict:
        """Busiest clinic by appointments"""
        from app.models import Clinic, Appointment

        query = self.db.query(
            Clinic.name,
            func.count(Appointment.id).label("count")
        ).join(Appointment, Clinic.id == Appointment.clinicId)

        if start_date:
            query = query.filter(Appointment.slotTime >= start_date)
        if end_date:
            query = query.filter(Appointment.slotTime <= end_date)

        result = query.group_by(Clinic.name).order_by(desc("count")).first()

        return {"clinic": result[0], "appointments": result[1]} if result else None

    def get_idle_clinic(self, start_date: Optional[datetime] = None,
                       end_date: Optional[datetime] = None) -> Dict:
        """Least busy clinic"""
        from app.models import Clinic, Appointment

        query = self.db.query(
            Clinic.name,
            func.count(Appointment.id).label("count")
        ).join(Appointment, Clinic.id == Appointment.clinicId)

        if start_date:
            query = query.filter(Appointment.slotTime >= start_date)
        if end_date:
            query = query.filter(Appointment.slotTime <= end_date)

        result = query.group_by(Clinic.name).order_by("count").first()

        return {"clinic": result[0], "appointments": result[1]} if result else None

    # ==================== CONSULTATION ANALYTICS ====================

    def get_total_consultations(self, start_date: Optional[datetime] = None,
                               end_date: Optional[datetime] = None) -> int:
        """Total consultations"""
        from app.models import Consultation, Appointment

        query = self.db.query(func.count(Consultation.id)).join(
            Appointment, Consultation.appointmentId == Appointment.id
        )

        if start_date:
            query = query.filter(Appointment.slotTime >= start_date)
        if end_date:
            query = query.filter(Appointment.slotTime <= end_date)

        return query.scalar() or 0

    def get_completed_consultations(self, start_date: Optional[datetime] = None,
                                   end_date: Optional[datetime] = None) -> Dict:
        """Completed vs pending consultations"""
        from app.models import Consultation, Appointment, ConsultationStatus

        query_total = self.db.query(func.count(Consultation.id)).join(
            Appointment, Consultation.appointmentId == Appointment.id
        )
        query_completed = self.db.query(func.count(Consultation.id)).join(
            Appointment, Consultation.appointmentId == Appointment.id
        ).filter(Consultation.status == ConsultationStatus.completed)

        if start_date:
            query_total = query_total.filter(Appointment.slotTime >= start_date)
            query_completed = query_completed.filter(Appointment.slotTime >= start_date)
        if end_date:
            query_total = query_total.filter(Appointment.slotTime <= end_date)
            query_completed = query_completed.filter(Appointment.slotTime <= end_date)

        total = query_total.scalar() or 0
        completed = query_completed.scalar() or 0
        rate = round((completed / total * 100), 1) if total > 0 else 0

        return {
            "total": total,
            "completed": completed,
            "pending": total - completed,
            "completion_rate": rate
        }

    # ==================== CLINIC ANALYTICS ====================

    def get_total_clinics(self) -> int:
        """Total number of clinics"""
        from app.models import Clinic
        return self.db.query(func.count(Clinic.id)).scalar() or 0

    def get_active_clinics(self) -> int:
        """Number of active clinics"""
        from app.models import Clinic
        return self.db.query(func.count(Clinic.id)).filter(Clinic.isActive == True).scalar() or 0

    def get_inactive_clinics(self) -> int:
        """Number of inactive clinics"""
        from app.models import Clinic
        return self.db.query(func.count(Clinic.id)).filter(Clinic.isActive == False).scalar() or 0

    def compare_clinics(self, clinic_names: List[str], start_date: Optional[datetime] = None,
                       end_date: Optional[datetime] = None) -> Dict:
        """Compare multiple clinics"""
        from app.models import Clinic, Invoice, Appointment

        comparison = {}

        for clinic_name in clinic_names:
            clinic = self.db.query(Clinic).filter(Clinic.name == clinic_name).first()
            if not clinic:
                continue

            # Revenue
            query_revenue = self.db.query(func.sum(Invoice.total)).filter(
                Invoice.clinicId == clinic.id
            )
            if start_date:
                query_revenue = query_revenue.filter(Invoice.createdAt >= start_date)
            if end_date:
                query_revenue = query_revenue.filter(Invoice.createdAt <= end_date)

            # Appointments
            query_appts = self.db.query(func.count(Appointment.id)).filter(
                Appointment.clinicId == clinic.id
            )
            if start_date:
                query_appts = query_appts.filter(Appointment.slotTime >= start_date)
            if end_date:
                query_appts = query_appts.filter(Appointment.slotTime <= end_date)

            comparison[clinic_name] = {
                "revenue": float(query_revenue.scalar() or 0),
                "appointments": query_appts.scalar() or 0
            }

        return comparison

    # ==================== FINANCIAL ANALYTICS ====================

    def get_total_outstanding(self, start_date: Optional[datetime] = None,
                             end_date: Optional[datetime] = None) -> float:
        """Total outstanding payments"""
        collection = self.get_collection_rate(start_date, end_date)
        return collection["outstanding"]

    def get_cash_collected(self, start_date: Optional[datetime] = None,
                          end_date: Optional[datetime] = None) -> float:
        """Total cash payments"""
        from app.models import Payment, PaymentMode

        query = self.db.query(func.sum(Payment.amount)).filter(
            Payment.paymentMode == PaymentMode.cash
        )

        if start_date:
            query = query.filter(Payment.paidAt >= start_date)
        if end_date:
            query = query.filter(Payment.paidAt <= end_date)

        return float(query.scalar() or 0)

    # ==================== SUMMARY FUNCTIONS ====================

    def get_business_summary(self, start_date: Optional[datetime] = None,
                            end_date: Optional[datetime] = None) -> Dict:
        """Complete business overview"""
        return {
            "revenue": {
                "total": self.get_total_revenue(start_date, end_date),
                "collection": self.get_collection_rate(start_date, end_date),
                "avg_invoice": self.get_average_invoice_value(start_date, end_date),
                "top_clinic": self.get_top_revenue_clinic(start_date, end_date)
            },
            "patients": {
                "total": self.get_total_patients(start_date, end_date),
                "gender": self.get_patient_gender_distribution(start_date, end_date)
            },
            "appointments": {
                "total": self.get_total_appointments(start_date, end_date),
                "no_show": self.get_no_show_rate(start_date, end_date),
                "cancelled": self.get_cancelled_appointments(start_date, end_date),
                "busiest_day": self.get_peak_days(start_date, end_date)[0] if self.get_peak_days(start_date, end_date) else None,
                "busiest_clinic": self.get_busy_clinic(start_date, end_date)
            },
            "consultations": {
                "total": self.get_total_consultations(start_date, end_date),
                "completed": self.get_completed_consultations(start_date, end_date)
            },
            "clinics": {
                "total": self.get_total_clinics(),
                "active": self.get_active_clinics(),
                "inactive": self.get_inactive_clinics()
            }
        }
