from sqlalchemy import Column, Integer, String, DateTime, BigInteger
from datetime import datetime
from database import Base

class Whitelist(Base):
    __tablename__ = "whitelisted_domains"

    id = Column(Integer, primary_key=True, index=True)
    domain = Column(String, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Organization(Base):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)
    owner_telegram_id = Column(BigInteger, unique=True, index=True)
    invite_code = Column(String, unique=True, index=True)
    name = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

class OrganizationUser(Base):
    __tablename__ = "organization_users"

    id = Column(Integer, primary_key=True, index=True)
    org_id = Column(Integer, index=True) # ForeignKey would be better but keeping it simple as per existing style if any
    extension_id = Column(String, unique=True, index=True)
    joined_at = Column(DateTime, default=datetime.utcnow)
