import sys
sys.path.append('/home/ubuntu/BusinessAgent/backend')

from faker import Faker
from datetime import datetime, timedelta
import random
from app.database import SessionLocal
from app.models import (
    Clinic, User, Patient, Appointment, Consultation, ClinicalOutput,
    Prescription, Invoice, Payment, DieticianReferral, PrevisitInvite,
    PrevisitReport, AuditLog, SubscriptionTier, Gender, AppointmentType,
    AppointmentStatus, ConsultationStatus, PaymentMode, InvoiceStatus,
    ReferralStatus
)

fake = Faker()

def seed_data():
    db = SessionLocal()

    try:
        print("Seeding database with dummy data...")

        # Create Clinics
        print("Creating clinics...")
        clinics = []
        for i in range(5):
            clinic = Clinic(
                name=fake.company() + " Clinic",
                subscriptionTier=random.choice(list(SubscriptionTier)),
                address=fake.address(),
                phone=fake.phone_number()[:20],
                email=fake.company_email(),
                gstin=f"GSTIN{fake.random_number(digits=10)}",
                settings={"theme": "light", "language": "en"},
                isActive=True
            )
            clinics.append(clinic)
        db.add_all(clinics)
        db.commit()
        print(f"Created {len(clinics)} clinics")

        # Create Users (Doctors/Staff)
        print("Creating users...")
        users = []
        for i in range(10):
            user = User(
                email=fake.email(),
                phone=fake.phone_number()[:20],
                passwordHash=fake.sha256(),
                fullName=fake.name(),
                isActive=True,
                lastLoginAt=fake.date_time_this_month()
            )
            users.append(user)
        db.add_all(users)
        db.commit()
        print(f"Created {len(users)} users")

        # Create Patients
        print("Creating patients...")
        patients = []
        for i in range(50):
            patient = Patient(
                clinicId=random.choice(clinics).id,
                mrn=f"MRN{fake.random_number(digits=8)}",
                abhaId=f"ABHA{fake.random_number(digits=14)}",
                abhaAddress=fake.email(),
                fullName=fake.name(),
                dateOfBirth=fake.date_of_birth(minimum_age=1, maximum_age=90),
                gender=random.choice(list(Gender)),
                phone=fake.phone_number()[:20],
                email=fake.email(),
                bloodGroup=random.choice(['A+', 'A-', 'B+', 'B-', 'O+', 'O-', 'AB+', 'AB-']),
                address=fake.address(),
                allergies=["Peanuts", "Penicillin"] if random.random() > 0.5 else [],
                chronicConditions=["Diabetes", "Hypertension"] if random.random() > 0.7 else [],
                currentMedications=["Metformin", "Amlodipine"] if random.random() > 0.6 else [],
                emergencyContact={"name": fake.name(), "phone": fake.phone_number()[:20]},
                photoUrl=fake.image_url()
            )
            patients.append(patient)
        db.add_all(patients)
        db.commit()
        print(f"Created {len(patients)} patients")

        # Create Appointments
        print("Creating appointments...")
        appointments = []
        for i in range(100):
            appointment = Appointment(
                clinicId=random.choice(clinics).id,
                patientId=random.choice(patients).id,
                doctorId=random.choice(users).id,
                slotTime=fake.date_time_between(start_date='-30d', end_date='+30d'),
                durationMinutes=random.choice([15, 30, 45, 60]),
                type=random.choice(list(AppointmentType)),
                status=random.choice(list(AppointmentStatus)),
                reasonForVisit=fake.text(max_nb_chars=200),
                notes=fake.text(max_nb_chars=300) if random.random() > 0.5 else None
            )
            appointments.append(appointment)
        db.add_all(appointments)
        db.commit()
        print(f"Created {len(appointments)} appointments")

        # Create Consultations
        print("Creating consultations...")
        consultations = []
        completed_appointments = [a for a in appointments if a.status == AppointmentStatus.completed]
        for appointment in completed_appointments[:30]:
            consultation = Consultation(
                appointmentId=appointment.id,
                doctorId=appointment.doctorId,
                noteText=fake.text(max_nb_chars=500),
                voiceTranscript=fake.text(max_nb_chars=1000) if random.random() > 0.5 else None,
                status=random.choice(list(ConsultationStatus)),
                finalisedAt=fake.date_time_this_month() if random.random() > 0.5 else None
            )
            consultations.append(consultation)
        db.add_all(consultations)
        db.commit()
        print(f"Created {len(consultations)} consultations")

        # Create Clinical Outputs
        print("Creating clinical outputs...")
        clinical_outputs = []
        for consultation in consultations[:20]:
            output = ClinicalOutput(
                consultationId=consultation.id,
                soapNote={
                    "subjective": fake.text(max_nb_chars=200),
                    "objective": fake.text(max_nb_chars=200),
                    "assessment": fake.text(max_nb_chars=200),
                    "plan": fake.text(max_nb_chars=200)
                },
                icdCodes=["E11.9", "I10"],
                snomedCodes=["73211009", "38341003"],
                managementPlan=fake.text(max_nb_chars=300),
                patientSummary=fake.text(max_nb_chars=200),
                interactions=[{"drug1": "Aspirin", "drug2": "Warfarin", "severity": "high"}],
                rawApiResponse={"status": "success", "data": {}}
            )
            clinical_outputs.append(output)
        db.add_all(clinical_outputs)
        db.commit()
        print(f"Created {len(clinical_outputs)} clinical outputs")

        # Create Prescriptions
        print("Creating prescriptions...")
        prescriptions = []
        for consultation in consultations[:25]:
            prescription = Prescription(
                consultationId=consultation.id,
                doctorId=consultation.doctorId,
                items=[
                    {
                        "name": "Paracetamol 500mg",
                        "dosage": "1 tablet",
                        "frequency": "3 times daily",
                        "duration": "5 days"
                    },
                    {
                        "name": "Amoxicillin 250mg",
                        "dosage": "1 capsule",
                        "frequency": "2 times daily",
                        "duration": "7 days"
                    }
                ],
                interactionAcknowledged=random.choice([True, False]),
                refillable=random.choice([True, False]),
                refillsRemaining=random.randint(0, 3),
                pdfUrl=fake.url() if random.random() > 0.5 else None,
                sharedAt=fake.date_time_this_month() if random.random() > 0.5 else None
            )
            prescriptions.append(prescription)
        db.add_all(prescriptions)
        db.commit()
        print(f"Created {len(prescriptions)} prescriptions")

        # Create Invoices
        print("Creating invoices...")
        invoices = []
        for i in range(40):
            subtotal = round(random.uniform(500, 5000), 2)
            gst_amount = round(subtotal * 0.18, 2)
            discount = round(random.uniform(0, 500), 2)
            total = round(subtotal + gst_amount - discount, 2)

            invoice = Invoice(
                clinicId=random.choice(clinics).id,
                patientId=random.choice(patients).id,
                invoiceNumber=f"INV{fake.random_number(digits=8)}",
                lineItems=[
                    {"item": "Consultation Fee", "amount": 1000.00},
                    {"item": "Lab Tests", "amount": 1500.00},
                    {"item": "Medications", "amount": 500.00}
                ],
                subtotal=subtotal,
                gstAmount=gst_amount,
                discount=discount,
                total=total,
                amountPaid=round(total if random.random() > 0.3 else total * random.uniform(0, 1), 2),
                status=random.choice(list(InvoiceStatus)),
                notes=fake.text(max_nb_chars=200) if random.random() > 0.5 else None,
                createdById=random.choice(users).id
            )
            invoices.append(invoice)
        db.add_all(invoices)
        db.commit()
        print(f"Created {len(invoices)} invoices")

        # Create Payments
        print("Creating payments...")
        payments = []
        paid_invoices = [inv for inv in invoices if inv.status in [InvoiceStatus.paid, InvoiceStatus.partial]]
        for invoice in paid_invoices[:30]:
            payment = Payment(
                invoiceId=invoice.id,
                amount=round(random.uniform(100, float(invoice.total)), 2),
                mode=random.choice(list(PaymentMode)),
                referenceNumber=f"REF{fake.random_number(digits=10)}",
                recordedById=random.choice(users).id,
                paidAt=fake.date_time_this_month()
            )
            payments.append(payment)
        db.add_all(payments)
        db.commit()
        print(f"Created {len(payments)} payments")

        # Create Dietician Referrals
        print("Creating dietician referrals...")
        referrals = []
        for i in range(15):
            referral = DieticianReferral(
                clinicId=random.choice(clinics).id,
                patientId=random.choice(patients).id,
                consultationId=random.choice(consultations).id if consultations else None,
                appointmentId=random.choice(appointments).id,
                prescriptionId=random.choice(prescriptions).id if prescriptions else None,
                doctorId=random.choice(users).id,
                status=random.choice(list(ReferralStatus)),
                reason=fake.text(max_nb_chars=200),
                payload={"bmi": round(random.uniform(18, 35), 1), "weight": round(random.uniform(50, 120), 1)},
                nutritionPlan={"calories": 2000, "protein": "80g", "carbs": "250g"} if random.random() > 0.5 else None,
                sentAt=fake.date_time_this_month() if random.random() > 0.5 else None,
                completedAt=fake.date_time_this_month() if random.random() > 0.7 else None
            )
            referrals.append(referral)
        db.add_all(referrals)
        db.commit()
        print(f"Created {len(referrals)} dietician referrals")

        # Create Previsit Invites
        print("Creating previsit invites...")
        previsit_invites = []
        for appointment in appointments[:20]:
            invite = PrevisitInvite(
                appointmentId=appointment.id,
                clinicId=appointment.clinicId,
                tokenHash=fake.sha256(),
                slugPrefix=fake.word(),
                expiresAt=appointment.slotTime + timedelta(hours=1),
                consumedAt=fake.date_time_this_month() if random.random() > 0.5 else None,
                revokedAt=None,
                createdByStaffID=random.choice(users).id
            )
            previsit_invites.append(invite)
        db.add_all(previsit_invites)
        db.commit()
        print(f"Created {len(previsit_invites)} previsit invites")

        # Create Previsit Reports
        print("Creating previsit reports...")
        previsit_reports = []
        for invite in previsit_invites[:15]:
            report = PrevisitReport(
                appointmentId=invite.appointmentId,
                source=random.choice(['web', 'mobile', 'email']),
                bystaffid=random.choice(users).id,
                payload={
                    "symptoms": ["fever", "cough"],
                    "temperature": 98.6,
                    "blood_pressure": "120/80"
                },
                viewedAt=fake.date_time_this_month() if random.random() > 0.5 else None
            )
            previsit_reports.append(report)
        db.add_all(previsit_reports)
        db.commit()
        print(f"Created {len(previsit_reports)} previsit reports")

        # Create Audit Logs
        print("Creating audit logs...")
        audit_logs = []
        for i in range(50):
            log = AuditLog(
                clinicId=random.choice(clinics).id,
                patientId=random.choice(patients).id if random.random() > 0.5 else None,
                entityType=random.choice(['appointment', 'consultation', 'prescription', 'invoice']),
                entityId=random.randint(1, 100),
                action=random.choice(['create', 'update', 'delete', 'view']),
                metadata_json={"user_id": random.randint(1, 10), "changes": {"field": "status"}},
                ipAddress=fake.ipv4(),
                userAgent=fake.user_agent()
            )
            audit_logs.append(log)
        db.add_all(audit_logs)
        db.commit()
        print(f"Created {len(audit_logs)} audit logs")

        print("\n=== Database seeding completed successfully! ===")
        print(f"Total records created:")
        print(f"  - Clinics: {len(clinics)}")
        print(f"  - Users: {len(users)}")
        print(f"  - Patients: {len(patients)}")
        print(f"  - Appointments: {len(appointments)}")
        print(f"  - Consultations: {len(consultations)}")
        print(f"  - Clinical Outputs: {len(clinical_outputs)}")
        print(f"  - Prescriptions: {len(prescriptions)}")
        print(f"  - Invoices: {len(invoices)}")
        print(f"  - Payments: {len(payments)}")
        print(f"  - Dietician Referrals: {len(referrals)}")
        print(f"  - Previsit Invites: {len(previsit_invites)}")
        print(f"  - Previsit Reports: {len(previsit_reports)}")
        print(f"  - Audit Logs: {len(audit_logs)}")

    except Exception as e:
        print(f"Error seeding database: {str(e)}")
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    seed_data()
