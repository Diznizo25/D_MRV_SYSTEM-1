"""
Pydantic schemas for DMRV FastAPI app with 3-role workflow support.
"""

from pydantic import BaseModel
from typing import Optional
from datetime import datetime

# Submission status enum values
class SubmissionStatus:
    PENDING_VALIDATION = "pending_validation"
    VALIDATED = "validated"
    SENT_FOR_ANALYSIS = "sent_for_analysis"
    COMPLETED = "completed"

class SubmissionBase(BaseModel):
    """Base submission schema with all fields"""
    job_id: Optional[str] = None
    farmer_id: str
    timestamp: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    ndvi: Optional[float] = None
    soil_regen_score: Optional[float] = None
    authenticity: Optional[float] = None
    stage: Optional[str] = None
    proof_hash: Optional[str] = None
    file_path: Optional[str] = None
    soil_variable: Optional[str] = None
    # New workflow fields
    status: Optional[str] = SubmissionStatus.PENDING_VALIDATION
    validator_id: Optional[str] = None
    validated_at: Optional[str] = None
    analysis_run_at: Optional[str] = None

class SubmissionResponse(BaseModel):
    """Response schema for submission queries"""
    id: Optional[int] = None
    job_id: Optional[str] = None
    farmer_id: str
    timestamp: Optional[str] = None
    ndvi: Optional[float] = None
    soil_regen_score: Optional[float] = None
    stage: Optional[str] = None
    status: str = SubmissionStatus.PENDING_VALIDATION
    proof_hash: Optional[str] = None
    file_url: Optional[str] = None
    validator_id: Optional[str] = None
    validated_at: Optional[str] = None
    analysis_run_at: Optional[str] = None

class ValidationRequest(BaseModel):
    """Request schema for validator approval/rejection"""
    action: str  # "approve" or "reject"
    notes: Optional[str] = None

class TokenResponse(BaseModel):
    """JWT token response"""
    access_token: str
    token_type: str = "bearer"

class LoginRequest(BaseModel):
    """Login request schema"""
    username: str
    password: str

class UserRegistration(BaseModel):
    """User registration schema"""
    username: str
    email: str
    password: str
    role: str  # ngo, validator, admin
    organization: Optional[str] = None

class UserResponse(BaseModel):
    """User response schema (without password hash)"""
    id: int
    username: str
    email: str
    role: str
    organization: Optional[str] = None
    created_at: str
    is_active: bool
