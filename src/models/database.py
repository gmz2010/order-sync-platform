from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, Text, Float, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import hashlib

# SQLite数据库
SQLALCHEMY_DATABASE_URL = "sqlite:///./order_sync.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def hash_password(password: str) -> str:
    return hashlib.md5(password.encode()).hexdigest()

# ==================== 数据库表定义 ====================

class User(Base):
    """用户表（简化版）"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    name = Column(String(100), nullable=False)
    role = Column(String(20), default="user")  # admin, user
    status = Column(String(20), default="active")  # active, disabled
    created_at = Column(DateTime, default=datetime.now)

class Platform(Base):
    """平台配置表"""
    __tablename__ = "platforms"
    
    id = Column(Integer, primary_key=True, index=True)
    platform_id = Column(String(100), unique=True, nullable=False)
    platform_name = Column(String(100), nullable=False)
    platform_type = Column(String(20), default="api")  # api, rpa
    login_url = Column(String(500))
    query_url = Column(String(500))
    update_url = Column(String(500))
    username = Column(String(100))
    password = Column(String(255))
    enabled = Column(Boolean, default=True)
    rpa_enabled = Column(Boolean, default=False)
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class Order(Base):
    """订单表"""
    __tablename__ = "orders"
    
    id = Column(Integer, primary_key=True, index=True)
    platform_id = Column(String(100), nullable=False)
    platform_order_id = Column(String(100), nullable=False)
    company_order_id = Column(String(100))
    order_amount = Column(Float)
    payment_amount = Column(Float)
    buyer_name = Column(String(100))
    buyer_phone = Column(String(50))
    receiver_name = Column(String(100))
    receiver_phone = Column(String(50))
    receiver_address = Column(Text)
    platform_order_status = Column(String(50))
    company_order_status = Column(String(50))
    sync_status = Column(String(20), default="pending")
    status = Column(String(20), default="preparing", nullable=False)  # preparing, shipped, in_transit, delivered
    logistics_company = Column(String(100))
    tracking_number = Column(String(100))
    platform_order_time = Column(DateTime)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class RpaOperationLog(Base):
    """RPA操作日志表"""
    __tablename__ = "rpa_operation_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    platform_id = Column(String(100))
    order_id = Column(String(100))
    operation_type = Column(String(50))  # login, query, update
    operation_action = Column(String(200))
    before_status = Column(String(100))
    after_status = Column(String(100))
    error_message = Column(Text)
    execution_time = Column(Float)
    success = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)

# 创建表
def init_db():
    Base.metadata.create_all(bind=engine)
    
    # 初始化默认管理员账号
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == "admin").first()
        if not admin:
            admin = User(
                username="admin",
                password_hash=hash_password("admin123"),
                name="系统管理员",
                role="admin",
                status="active"
            )
            db.add(admin)
            db.commit()
            print("✅ 默认管理员账号已创建：admin / admin123")
    finally:
        db.close()

if __name__ == "__main__":
    init_db()

# ==================== 同步配置相关 ====================

class SyncConfig(Base):
    """平台同步配置表"""
    __tablename__ = "sync_config"
    
    id = Column(Integer, primary_key=True, index=True)
    platform_id = Column(String(100), unique=True, nullable=False)
    is_enabled = Column(Boolean, default=False, nullable=False)
    sync_frequency = Column(String(20), default="5min", nullable=False)  # 5min, 10min, 30min, 2h, 5h, 12h, 1d
    last_sync_time = Column(DateTime, nullable=True)
    next_sync_time = Column(DateTime, nullable=True)
    status = Column(String(20), default="stopped", nullable=False)  # running, stopped, error
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)  # 重试次数
    max_retries = Column(Integer, default=5, nullable=False)  # 最大重试次数
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class SyncLog(Base):
    """同步日志表"""
    __tablename__ = "sync_log"
    
    id = Column(Integer, primary_key=True, index=True)
    platform_id = Column(String(100), nullable=False)
    sync_type = Column(String(20), nullable=False)  # manual, scheduled
    status = Column(String(20), nullable=False)  # success, failed, running
    started_at = Column(DateTime, default=datetime.now, nullable=False)
    finished_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    orders_synced = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.now)

class BusinessSystem(Base):
    """业务系统配置表"""
    __tablename__ = "business_system"
    
    id = Column(Integer, primary_key=True, index=True)
    system_name = Column(String(100), nullable=False)
    system_code = Column(String(50), unique=True, nullable=False)
    api_base_url = Column(String(500), nullable=False)
    auth_type = Column(String(20), default="api_key", nullable=False)
    api_key = Column(String(500), nullable=True)
    username = Column(String(100), nullable=True)
    password = Column(String(200), nullable=True)
    create_order_endpoint = Column(String(500), nullable=True)
    query_order_endpoint = Column(String(500), nullable=True)
    update_order_endpoint = Column(String(500), nullable=True)
    request_timeout = Column(Integer, default=30, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
