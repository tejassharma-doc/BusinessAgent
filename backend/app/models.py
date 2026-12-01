from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Numeric, Boolean, JSON, Enum, TIMESTAMP
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from datetime import datetime
import enum

Base = declarative_base()

class AppointmentType(enum.Enum):
    consultation = "consultation"
    followup = "followup"
    emergency = "emergency"

class AppointmentStatus(enum.Enum):
    scheduled = "scheduled"
    confirmed = "confirmed"
    completed = "completed"
    cancelled = "cancelled"
    no_show = "no_show"

class Gender(enum.Enum):
    male = "male"
    female = "female"
    other = "other"

class PaymentMode(enum.Enum):
    cash = "cash"
    card = "card"
    upi = "upi"
    online = "online"

class InvoiceStatus(enum.Enum):
    draft = "draft"
    sent = "sent"
    paid = "paid"
    partial = "partial"
    cancelled = "cancelled"

class ConsultationStatus(enum.Enum):
    draft = "draft"
    in_progress = "in_progress"
    completed = "completed"
    finalised = "finalised"

class ReferralStatus(enum.Enum):
    pending = "pending"
    sent = "sent"
    completed = "completed"
    cancelled = "cancelled"

class SubscriptionTier(enum.Enum):
    free = "free"
    basic = "basic"
    premium = "premium"
    enterprise = "enterprise"


class Clinic(Base):
    __tablename__ = "clinics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    subscriptionTier = Column(Enum(SubscriptionTier), default=SubscriptionTier.free)
    address = Column(Text)
    phone = Column(String(20))
    email = Column(String(255))
    gstin = Column(String(50))
    settings = Column(JSON)
    isActive = Column(Boolean, default=True)
    createdAt = Column(DateTime(timezone=True), server_default=func.now())
    updatedAt = Column(DateTime(timezone=True), onupdate=func.now())


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True)
    phone = Column(String(20))
    passwordHash = Column(String(255))
    fullName = Column(String(255))
    isActive = Column(Boolean, default=True)
    lastLoginAt = Column(DateTime(timezone=True))
    createdAt = Column(DateTime(timezone=True), server_default=func.now())
    updatedAt = Column(DateTime(timezone=True), onupdate=func.now())


class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, autoincrement=True)
    clinicId = Column(Integer, ForeignKey("clinics.id"))
    mrn = Column(String(100))
    abhaId = Column(String(100))
    abhaAddress = Column(String(255))
    fullName = Column(String(255), nullable=False)
    dateOfBirth = Column(DateTime(timezone=True))
    gender = Column(Enum(Gender))
    phone = Column(String(20))
    email = Column(String(255))
    bloodGroup = Column(String(10))
    address = Column(Text)
    allergies = Column(JSON)
    chronicConditions = Column(JSON)
    currentMedications = Column(JSON)
    emergencyContact = Column(JSON)
    photoUrl = Column(String(500))
    createdAt = Column(DateTime(timezone=True), server_default=func.now())
    updatedAt = Column(DateTime(timezone=True), onupdate=func.now())


class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    clinicId = Column(Integer, ForeignKey("clinics.id"))
    patientId = Column(Integer, ForeignKey("patients.id"))
    doctorId = Column(Integer, ForeignKey("users.id"))
    slotTime = Column(DateTime(timezone=True), nullable=False)
    durationMinutes = Column(Integer, default=30)
    type = Column(Enum(AppointmentType), default=AppointmentType.consultation)
    status = Column(Enum(AppointmentStatus), default=AppointmentStatus.scheduled)
    reasonForVisit = Column(Text)
    notes = Column(Text)
    createdAt = Column(DateTime(timezone=True), server_default=func.now())
    updatedAt = Column(DateTime(timezone=True), onupdate=func.now())


class Consultation(Base):
    __tablename__ = "consultations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    appointmentId = Column(Integer, ForeignKey("appointments.id"))
    doctorId = Column(Integer, ForeignKey("users.id"))
    noteText = Column(Text)
    voiceTranscript = Column(Text)
    status = Column(Enum(ConsultationStatus), default=ConsultationStatus.draft)
    finalisedAt = Column(DateTime(timezone=True))
    createdAt = Column(DateTime(timezone=True), server_default=func.now())
    updatedAt = Column(DateTime(timezone=True), onupdate=func.now())


class ClinicalOutput(Base):
    __tablename__ = "clinical_outputs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    consultationId = Column(Integer, ForeignKey("consultations.id"))
    soapNote = Column(JSON)
    icdCodes = Column(JSON)
    snomedCodes = Column(JSON)
    managementPlan = Column(Text)
    patientSummary = Column(Text)
    interactions = Column(JSON)
    rawApiResponse = Column(JSON)
    processedAt = Column(DateTime(timezone=True), server_default=func.now())


class Prescription(Base):
    __tablename__ = "prescriptions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    consultationId = Column(Integer, ForeignKey("consultations.id"))
    doctorId = Column(Integer, ForeignKey("users.id"))
    items = Column(JSON)
    interactionAcknowledged = Column(Boolean, default=False)
    refillable = Column(Boolean, default=False)
    refillsRemaining = Column(Integer, default=0)
    pdfUrl = Column(String(500))
    sharedAt = Column(DateTime(timezone=True))
    createdAt = Column(DateTime(timezone=True), server_default=func.now())
    updatedAt = Column(DateTime(timezone=True), onupdate=func.now())


class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    clinicId = Column(Integer, ForeignKey("clinics.id"))
    patientId = Column(Integer, ForeignKey("patients.id"))
    invoiceNumber = Column(String(100), unique=True)
    lineItems = Column(JSON)
    subtotal = Column(Numeric(10, 2))
    gstAmount = Column(Numeric(10, 2))
    discount = Column(Numeric(10, 2))
    total = Column(Numeric(10, 2))
    amountPaid = Column(Numeric(10, 2), default=0)
    status = Column(Enum(InvoiceStatus), default=InvoiceStatus.draft)
    notes = Column(Text)
    createdById = Column(Integer, ForeignKey("users.id"))
    createdAt = Column(DateTime(timezone=True), server_default=func.now())
    updatedAt = Column(DateTime(timezone=True), onupdate=func.now())


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoiceId = Column(Integer, ForeignKey("invoices.id"))
    amount = Column(Numeric(10, 2))
    mode = Column(Enum(PaymentMode))
    referenceNumber = Column(String(255))
    recordedById = Column(Integer, ForeignKey("users.id"))
    paidAt = Column(DateTime(timezone=True), server_default=func.now())


class DieticianReferral(Base):
    __tablename__ = "dietician_referrals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    clinicId = Column(Integer, ForeignKey("clinics.id"))
    patientId = Column(Integer, ForeignKey("patients.id"))
    consultationId = Column(Integer, ForeignKey("consultations.id"))
    appointmentId = Column(Integer, ForeignKey("appointments.id"))
    prescriptionId = Column(Integer, ForeignKey("prescriptions.id"))
    doctorId = Column(Integer, ForeignKey("users.id"))
    status = Column(Enum(ReferralStatus), default=ReferralStatus.pending)
    reason = Column(Text)
    payload = Column(JSON)
    nutritionPlan = Column(JSON)
    sentAt = Column(DateTime(timezone=True))
    completedAt = Column(DateTime(timezone=True))
    createdAt = Column(DateTime(timezone=True), server_default=func.now())
    updatedAt = Column(DateTime(timezone=True), onupdate=func.now())


class PrevisitInvite(Base):
    __tablename__ = "previsit_invites"

    id = Column(Integer, primary_key=True, autoincrement=True)
    appointmentId = Column(Integer, ForeignKey("appointments.id"))
    clinicId = Column(Integer, ForeignKey("clinics.id"))
    tokenHash = Column(String(255))
    slugPrefix = Column(String(100))
    expiresAt = Column(DateTime(timezone=True))
    consumedAt = Column(DateTime(timezone=True))
    revokedAt = Column(DateTime(timezone=True))
    createdAt = Column(DateTime(timezone=True), server_default=func.now())
    createdByStaffID = Column(Integer, ForeignKey("users.id"))


class PrevisitReport(Base):
    __tablename__ = "previsit_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    appointmentId = Column(Integer, ForeignKey("appointments.id"))
    source = Column(String(100))
    bystaffid = Column(Integer, ForeignKey("users.id"))
    payload = Column(JSON)
    viewedAt = Column(DateTime(timezone=True))
    createdAt = Column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    clinicId = Column(Integer, ForeignKey("clinics.id"))
    patientId = Column(Integer, ForeignKey("patients.id"))
    entityType = Column(String(100))
    entityId = Column(Integer)
    action = Column(String(100))
    metadata_json = Column("metadata", JSON)
    ipAddress = Column(String(45))
    userAgent = Column(Text)
    createdAt = Column(DateTime(timezone=True), server_default=func.now())
