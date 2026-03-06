from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text
from datetime import datetime
from .base import Base

class BusinessSystem(Base):
    __tablename__ = "business_systems"
    
    id = Column(Integer, primary_key=True, index=True)
    system_name = Column(String(100), nullable=False)
    system_code = Column(String(100), unique=True, nullable=False)
    api_base_url = Column(String(500), nullable=False)
    auth_type = Column(String(50), default="api_key")
    api_key = Column(String(255))
    username = Column(String(100))
    password = Column(String(255))
    create_order_endpoint = Column(String(200))
    query_order_endpoint = Column(String(200))
    update_order_endpoint = Column(String(200))
    request_timeout = Column(Integer, default=30)
    enabled = Column(Boolean, default=True)
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
