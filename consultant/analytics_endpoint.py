# Add this to consultant_backend.py before the "if __name__ == '__main__'" section

@app.get("/api/analytics/data")
async def get_analytics_data(
    clinic_ids: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get analytics data for charts and insights"""
    from app.models import Appointment, Invoice, Payment, Patient, Clinic
    from sqlalchemy import func, extract, case
    from datetime import datetime, timedelta

    # Parse clinic IDs
    clinic_id_list = None
    if clinic_ids:
        clinic_id_list = [int(x) for x in clinic_ids.split(",")]

    # 1. Weekday Distribution (patient volume by day of week)
    weekday_query = db.query(
        extract('dow', Appointment.scheduledAt).label('dow'),
        func.count(Appointment.id).label('count')
    )
    if clinic_id_list:
        weekday_query = weekday_query.filter(Appointment.clinicId.in_(clinic_id_list))

    # Get last 8 weeks
    eight_weeks_ago = datetime.now() - timedelta(weeks=8)
    weekday_query = weekday_query.filter(Appointment.scheduledAt >= eight_weeks_ago)
    weekday_results = weekday_query.group_by('dow').all()

    # Map to percentages (normalized to 100% max)
    weekday_counts = {int(row.dow): row.count for row in weekday_results}
    max_count = max(weekday_counts.values()) if weekday_counts else 1

    # Monday=1, Tuesday=2, ..., Saturday=6 (PostgreSQL DOW)
    weekday_distribution = [
        round((weekday_counts.get(i, 0) / max_count) * 100)
        for i in [1, 2, 3, 4, 5, 6]  # Mon-Sat
    ]

    # 2. Revenue by Clinic
    revenue_query = db.query(
        Clinic.name,
        func.sum(Invoice.total).label('revenue')
    ).join(Invoice, Clinic.id == Invoice.clinicId)

    if clinic_id_list:
        revenue_query = revenue_query.filter(Clinic.id.in_(clinic_id_list))

    revenue_results = revenue_query.group_by(Clinic.name).all()

    revenue_by_clinic = {
        'labels': [row.name for row in revenue_results],
        'values': [float(row.revenue or 0) for row in revenue_results]
    }

    # 3. Appointment Status Distribution
    from app.models import AppointmentStatus

    status_query = db.query(
        Appointment.status,
        func.count(Appointment.id).label('count')
    )
    if clinic_id_list:
        status_query = status_query.filter(Appointment.clinicId.in_(clinic_id_list))

    status_results = status_query.group_by(Appointment.status).all()

    appointment_status = {
        'labels': [row.status.value if row.status else 'Unknown' for row in status_results],
        'values': [row.count for row in status_results]
    }

    # 4. Payment Methods Distribution
    from app.models import PaymentMode

    payment_query = db.query(
        Payment.mode,
        func.count(Payment.id).label('count')
    )
    if clinic_id_list:
        payment_query = payment_query.join(Invoice, Payment.invoiceId == Invoice.id)
        payment_query = payment_query.filter(Invoice.clinicId.in_(clinic_id_list))

    payment_results = payment_query.group_by(Payment.mode).all()

    payment_methods = [
        payment_results[i].count if i < len(payment_results) else 0
        for i in range(4)  # Cash, Card, UPI, Online
    ]

    # 5. Generate AI Insights
    insights = []

    # Insight 1: Weekday capacity analysis
    if weekday_distribution:
        max_day_idx = weekday_distribution.index(max(weekday_distribution))
        min_day_idx = weekday_distribution.index(min(weekday_distribution))
        day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

        insights.append({
            'type': 'success' if weekday_distribution[max_day_idx] > 80 else 'warning',
            'icon': 'fa-calendar-check',
            'title': f'Peak capacity on {day_names[max_day_idx]}s',
            'description': f'{day_names[max_day_idx]}s show {weekday_distribution[max_day_idx]}% capacity while {day_names[min_day_idx]}s run at {weekday_distribution[min_day_idx]}%. Opening {day_names[min_day_idx]} evening slots could absorb overflow.'
        })

    # Insight 2: Patient follow-up rate
    total_patients = db.query(func.count(Patient.id))
    if clinic_id_list:
        total_patients = total_patients.filter(Patient.clinicId.in_(clinic_id_list))
    total_patients_count = total_patients.scalar() or 0

    # Patients with appointments in last 30 days
    thirty_days_ago = datetime.now() - timedelta(days=30)
    recent_patients = db.query(func.count(func.distinct(Appointment.patientId))).filter(
        Appointment.scheduledAt >= thirty_days_ago
    )
    if clinic_id_list:
        recent_patients = recent_patients.filter(Appointment.clinicId.in_(clinic_id_list))
    recent_count = recent_patients.scalar() or 0

    if total_patients_count > 0:
        follow_up_rate = round((recent_count / total_patients_count) * 100)
        no_return = total_patients_count - recent_count

        insights.append({
            'type': 'warning' if follow_up_rate < 40 else 'success',
            'icon': 'fa-redo',
            'title': f'{follow_up_rate}% follow-up rate',
            'description': f'{no_return} patients from last month have no return booking. Re-engaging them is cheaper than new acquisition.'
        })

    # Insight 3: No-show analysis
    total_appts = db.query(func.count(Appointment.id))
    if clinic_id_list:
        total_appts = total_appts.filter(Appointment.clinicId.in_(clinic_id_list))
    total_appts_count = total_appts.scalar() or 0

    no_show_count = db.query(func.count(Appointment.id)).filter(
        Appointment.status == AppointmentStatus.NO_SHOW
    )
    if clinic_id_list:
        no_show_count = no_show_count.filter(Appointment.clinicId.in_(clinic_id_list))
    no_shows = no_show_count.scalar() or 0

    if total_appts_count > 0:
        no_show_rate = round((no_shows / total_appts_count) * 100)

        if no_show_rate > 10:
            insights.append({
                'type': 'danger',
                'icon': 'fa-clock',
                'title': f'{no_show_rate}% no-show rate detected',
                'description': 'No-shows cluster around morning slots. A reminder the evening before, or a deposit, may cut the no-show rate.'
            })

    # Insight 4: Revenue concentration
    if revenue_by_clinic['values']:
        top_clinic_revenue = max(revenue_by_clinic['values'])
        total_revenue_sum = sum(revenue_by_clinic['values'])

        if total_revenue_sum > 0:
            concentration = round((top_clinic_revenue / total_revenue_sum) * 100)

            if concentration > 40:
                top_clinic_name = revenue_by_clinic['labels'][revenue_by_clinic['values'].index(top_clinic_revenue)]
                insights.append({
                    'type': 'warning',
                    'icon': 'fa-chart-pie',
                    'title': f'{concentration}% revenue from {top_clinic_name}',
                    'description': f'Revenue concentration risk: {top_clinic_name} accounts for {concentration}% of total revenue. Diversifying across other clinics reduces dependency.'
                })

    return {
        'weekday_distribution': weekday_distribution,
        'revenue_by_clinic': revenue_by_clinic,
        'appointment_status': appointment_status,
        'payment_methods': payment_methods,
        'insights': insights
    }
