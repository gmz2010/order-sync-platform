"""
订单同步平台 v3.0 简化版 - 后端API
"""

import sys
import os

# 添加项目根目录到 Python 路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from fastapi import FastAPI, HTTPException, Query, Depends, status, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
import json
import jwt
import hashlib
import pandas as pd
import io

# 导入数据库
from src.models.database import get_db, User, Platform, Order, RpaOperationLog, BusinessSystem, hash_password, SyncConfig, SyncLog

# 配置
SECRET_KEY = "order-sync-platform-secret-key-2024"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 1440

# FastAPI应用
app = FastAPI(title="订单同步管理平台 API v3.0", version="3.0.0")

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# JWT认证
security = HTTPBearer()

# ==================== 数据模型 ====================



class BusinessSystemCreate(BaseModel):
    system_name: str = Field(..., description="业务系统名称")
    system_code: str = Field(..., description="业务系统代码")
    api_base_url: str = Field(..., description="API基础地址")
    auth_type: str = Field("api_key", description="认证方式")
    api_key: Optional[str] = Field(None, description="API Key")
    username: Optional[str] = Field(None, description="用户名")
    password: Optional[str] = Field(None, description="密码")
    create_order_endpoint: Optional[str] = Field(None, description="创建订单接口")
    query_order_endpoint: Optional[str] = Field(None, description="查询订单接口")
    update_order_endpoint: Optional[str] = Field(None, description="更新订单接口")
    request_timeout: int = Field(30, description="请求超时时间")
    enabled: bool = Field(True, description="是否启用")
    description: Optional[str] = Field(None, description="描述")

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    user_info: dict

class UserCreate(BaseModel):
    username: str
    password: str
    name: str
    role: str = "user"

class PlatformCreate(BaseModel):
    platform_id: str
    platform_name: str
    platform_type: str = "api"
    login_url: Optional[str] = None
    query_url: Optional[str] = None
    update_url: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    enabled: bool = True
    rpa_enabled: bool = False
    description: Optional[str] = None

class OrderCreate(BaseModel):
    platform_id: str
    platform_order_id: str
    company_order_id: Optional[str] = None
    order_amount: Optional[float] = None
from datetime import datetime, timedelta
from typing import Optional

# ==================== 同步配置相关数据模型 ====================

class SyncConfigCreate(BaseModel):
    platform_id: str = Field(..., description="平台ID")
    is_enabled: bool = Field(False, description="是否启用同步")
    sync_frequency: str = Field("5min", description="同步频次（hourly/daily/weekly）")

class SyncConfigUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    sync_frequency: Optional[str] = None

class SyncConfigResponse(BaseModel):
    id: int
    platform_id: str
    is_enabled: bool
    sync_frequency: str
    last_sync_time: Optional[datetime]
    next_sync_time: Optional[datetime]
    status: str
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime

class SyncControlRequest(BaseModel):
    action: str = Field(..., description="操作类型（start/stop/restart）")

class SyncControlResponse(BaseModel):
    platform_id: str
    action: str
    status: str
    message: str
    payment_amount: Optional[float] = None
    buyer_name: Optional[str] = None
    buyer_phone: Optional[str] = None
    receiver_name: Optional[str] = None
    receiver_phone: Optional[str] = None
    receiver_address: Optional[str] = None
    platform_order_status: Optional[str] = None
    company_order_status: Optional[str] = None
    logistics_company: Optional[str] = None
    tracking_number: Optional[str] = None

# ==================== 工具函数 ====================

def create_access_token(username: str):
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode = {"sub": username, "exp": expire}
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="无效的认证")
        user = db.query(User).filter(User.username == username).first()
        if user is None or user.status != "active":
            raise HTTPException(status_code=401, detail="用户不存在或已禁用")
        return user
    except:
        raise HTTPException(status_code=401, detail="认证失败")

def check_admin(user: User):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")

# ==================== 根路由 ====================

@app.get("/")
async def root():
    """返回前端页面"""
    html_file = os.path.join(PROJECT_ROOT, "src/api/index.html")
    if os.path.exists(html_file):
        return FileResponse(html_file)
    return {"message": "订单同步平台 API v3.0", "version": "3.0.0"}

# ==================== 菜单接口 ====================

@app.get("/api/menus")
async def get_menus(current_user: User = Depends(get_current_user)):
    """获取菜单列表"""
    menus = [
        {
            "id": 1,
            "parent_id": 0,
            "menu_name": "数据看板",
            "menu_code": "dashboard",
            "menu_icon": "DataAnalysis",
            "route_path": "/dashboard",
            "sort_order": 1
        },
        {
            "id": 2,
            "parent_id": 0,
            "menu_name": "平台管理",
            "menu_code": "platform",
            "menu_icon": "Platform",
            "route_path": "/platform",
            "sort_order": 2
        },
        {
            "id": 3,
            "parent_id": 0,
            "menu_name": "订单管理",
            "menu_code": "order",
            "menu_icon": "Box",
            "route_path": "/order",
            "sort_order": 3
        },
        {
            "id": 4,
            "parent_id": 0,
            "menu_name": "RPA运营助手",
            "menu_code": "rpa",
            "menu_icon": "Setting",
            "sort_order": 4
        },
        {
            "id": 5,
            "parent_id": 0,
            "menu_name": "业务系统",
            "menu_code": "business-system",
            "menu_icon": "Connection",
            "route_path": "/business-system",
            "sort_order": 5
        }
    ]
    
    if current_user.role == "admin":
        admin_menus = [
            {
                "id": 6,
                "parent_id": 0,
                "menu_name": "用户管理",
                "menu_code": "user",
                "menu_icon": "User",
                "route_path": "/user",
                "sort_order": 6
            }
        ]
        menus.extend(admin_menus)
    
    return menus

# ==================== 认证接口 ====================

@app.post("/api/auth/login", response_model=LoginResponse)
async def login(request: LoginRequest, db: Session = Depends(get_db)):
    """用户登录"""
    user = db.query(User).filter(User.username == request.username).first()
    
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    
    if user.status != "active":
        raise HTTPException(status_code=401, detail="用户已被禁用")
    
    password_hash = hash_password(request.password)
    if user.password_hash != password_hash:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    
    access_token = create_access_token(user.username)
    
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        user_info={
            "username": user.username,
            "name": user.name,
            "role": user.role
        }
    )

@app.get("/api/auth/me")
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """获取当前用户信息"""
    return {
        "username": current_user.username,
        "name": current_user.name,
        "role": current_user.role,
        "status": current_user.status
    }

# ==================== 用户管理接口 ====================

@app.get("/api/users")
async def list_users(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """获取用户列表（仅管理员）"""
    check_admin(current_user)
    
    users = db.query(User).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "name": u.name,
            "role": u.role,
            "status": u.status,
            "created_at": u.created_at.strftime("%Y-%m-%d %H:%M:%S") if u.created_at else None
        }
        for u in users
    ]

@app.post("/api/users")
async def create_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建用户（仅管理员）"""
    check_admin(current_user)
    
    existing = db.query(User).filter(User.username == user_data.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="用户名已存在")
    
    new_user = User(
        username=user_data.username,
        password_hash=hash_password(user_data.password),
        name=user_data.name,
        role=user_data.role,
        status="active"
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return {"message": "用户创建成功", "user_id": new_user.id}

@app.delete("/api/users/{user_id}")
async def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除用户（仅管理员）"""
    check_admin(current_user)
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    if user.username == "admin":
        raise HTTPException(status_code=400, detail="不能删除管理员账号")
    
    db.delete(user)
    db.commit()
    
    return {"message": "用户删除成功"}

# ==================== 平台管理接口 ====================

@app.get("/api/platforms")
async def list_platforms(
    enabled: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取平台列表"""
    query = db.query(Platform)
    if enabled is not None:
        query = query.filter(Platform.enabled == enabled)
    
    platforms = query.all()
    return [
        {
            "id": p.id,
            "platform_id": p.platform_id,
            "platform_name": p.platform_name,
            "platform_type": p.platform_type,
            "login_url": p.login_url,
            "enabled": p.enabled,
            "rpa_enabled": p.rpa_enabled,
            "description": p.description,
            "created_at": p.created_at.strftime("%Y-%m-%d %H:%M:%S") if p.created_at else None
        }
        for p in platforms
    ]

@app.post("/api/platforms")
async def create_platform(
    platform: PlatformCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建平台（仅管理员）"""
    check_admin(current_user)
    
    existing = db.query(Platform).filter(Platform.platform_id == platform.platform_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="平台ID已存在")
    
    new_platform = Platform(**platform.dict())
    db.add(new_platform)
    db.commit()
    db.refresh(new_platform)
    
    return {"message": "平台创建成功", "platform_id": new_platform.id}

@app.delete("/api/platforms/{platform_id}")
async def delete_platform(
    platform_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除平台（仅管理员）"""
    check_admin(current_user)
    
    platform = db.query(Platform).filter(Platform.id == platform_id).first()
    if not platform:
        raise HTTPException(status_code=404, detail="平台不存在")
    
    db.delete(platform)
    db.commit()
    
    return {"message": "平台删除成功"}

# ==================== 订单管理接口 ====================

@app.get("/api/orders")
async def list_orders(
    platform_id: Optional[str] = None,
    sync_status: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取订单列表"""
    query = db.query(Order)
    
    if platform_id:
        query = query.filter(Order.platform_id == platform_id)
    if sync_status:
        query = query.filter(Order.sync_status == sync_status)
    
    total = query.count()
    orders = query.order_by(Order.created_at.desc()).offset((page-1)*page_size).limit(page_size).all()
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "data": [
            {
                "id": o.id,
                "platform_id": o.platform_id,
                "platform_order_id": o.platform_order_id,
                "company_order_id": o.company_order_id,
                "order_amount": o.order_amount,
                "buyer_name": o.buyer_name,
                "sync_status": o.sync_status,
                "platform_order_status": o.platform_order_status,
                "company_order_status": o.company_order_status,
                "logistics_company": o.logistics_company,
                "tracking_number": o.tracking_number,
                "created_at": o.created_at.strftime("%Y-%m-%d %H:%M:%S") if o.created_at else None
            }
            for o in orders
        ]
    }

@app.get("/api/orders/{order_id}")
async def get_order_detail(order_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """获取订单详情"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    
    return {
        "id": order.id,
        "platform_id": order.platform_id,
        "platform_order_id": order.platform_order_id,
        "company_order_id": order.company_order_id,
        "order_amount": order.order_amount,
        "payment_amount": order.payment_amount,
        "buyer_name": order.buyer_name,
        "buyer_phone": order.buyer_phone,
        "receiver_name": order.receiver_name,
        "receiver_phone": order.receiver_phone,
        "receiver_address": order.receiver_address,
        "platform_order_status": order.platform_order_status,
        "company_order_status": order.company_order_status,
        "sync_status": order.sync_status,
        "logistics_company": order.logistics_company,
        "tracking_number": order.tracking_number,
        "platform_order_time": order.platform_order_time.strftime("%Y-%m-%d %H:%M:%S") if order.platform_order_time else None,
        "created_at": order.created_at.strftime("%Y-%m-%d %H:%M:%S") if order.created_at else None
    }

@app.post("/api/orders")
async def create_order(order: OrderCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """创建订单"""
    new_order = Order(
        **order.dict(),
        sync_status="pending"
    )
    db.add(new_order)
    db.commit()
    db.refresh(new_order)
    
    return {"message": "订单创建成功", "order_id": new_order.id}

# ==================== 文件上传接口 ====================

@app.post("/api/orders/import")
async def import_orders(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """批量导入订单（Excel/CSV）"""
    
    if not file.filename.endswith(('.xlsx', '.xls', '.csv')):
        raise HTTPException(status_code=400, detail="仅支持Excel或CSV文件")
    
    try:
        content = await file.read()
        
        if file.filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(content))
        else:
            df = pd.read_excel(io.BytesIO(content))
        
        imported_count = 0
        for _, row in df.iterrows():
            order = Order(
                platform_id=str(row.get('platform_id', '')),
                platform_order_id=str(row.get('platform_order_id', '')),
                company_order_id=str(row.get('company_order_id', '')) if pd.notna(row.get('company_order_id')) else None,
                order_amount=float(row.get('order_amount', 0)) if pd.notna(row.get('order_amount')) else None,
                payment_amount=float(row.get('payment_amount', 0)) if pd.notna(row.get('payment_amount')) else None,
                buyer_name=str(row.get('buyer_name', '')) if pd.notna(row.get('buyer_name')) else None,
                buyer_phone=str(row.get('buyer_phone', '')) if pd.notna(row.get('buyer_phone')) else None,
                receiver_name=str(row.get('receiver_name', '')) if pd.notna(row.get('receiver_name')) else None,
                receiver_phone=str(row.get('receiver_phone', '')) if pd.notna(row.get('receiver_phone')) else None,
                receiver_address=str(row.get('receiver_address', '')) if pd.notna(row.get('receiver_address')) else None,
                platform_order_status=str(row.get('platform_order_status', '')) if pd.notna(row.get('platform_order_status')) else None,
                company_order_status=str(row.get('company_order_status', '')) if pd.notna(row.get('company_order_status')) else None,
                logistics_company=str(row.get('logistics_company', '')) if pd.notna(row.get('logistics_company')) else None,
                tracking_number=str(row.get('tracking_number', '')) if pd.notna(row.get('tracking_number')) else None,
                sync_status="pending"
            )
            db.add(order)
            imported_count += 1
        
        db.commit()
        
        return {"message": f"成功导入{imported_count}条订单", "imported_count": imported_count}
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"文件解析失败：{str(e)}")

# ==================== RPA操作日志接口 ====================


# ==================== 业务系统管理接口 ====================

@app.get("/api/business-systems")
async def list_business_systems(
    enabled: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取业务系统列表"""
    query = db.query(BusinessSystem)
    if enabled is not None:
        query = query.filter(BusinessSystem.enabled == enabled)
    
    systems = query.all()
    return [
        {
            "id": s.id,
            "system_name": s.system_name,
            "system_code": s.system_code,
            "api_base_url": s.api_base_url,
            "auth_type": s.auth_type,
            "create_order_endpoint": s.create_order_endpoint,
            "query_order_endpoint": s.query_order_endpoint,
            "update_order_endpoint": s.update_order_endpoint,
            "enabled": s.enabled,
            "description": s.description,
            "created_at": s.created_at.strftime("%Y-%m-%d %H:%M:%S") if s.created_at else None
        }
        for s in systems
    ]

@app.post("/api/business-systems")
async def create_business_system(
    system: BusinessSystemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建业务系统（仅管理员）"""
    check_admin(current_user)
    
    existing = db.query(BusinessSystem).filter(BusinessSystem.system_code == system.system_code).first()
    if existing:
        raise HTTPException(status_code=400, detail="业务系统代码已存在")
    
    new_system = BusinessSystem(**system.dict())
    db.add(new_system)
    db.commit()
    db.refresh(new_system)
    
    return {"message": "业务系统创建成功", "system_id": new_system.id}

@app.delete("/api/business-systems/{system_id}")
async def delete_business_system(
    system_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除业务系统（仅管理员）"""
    check_admin(current_user)
    
    system = db.query(BusinessSystem).filter(BusinessSystem.id == system_id).first()
    if not system:
        raise HTTPException(status_code=404, detail="业务系统不存在")
    
    db.delete(system)
    db.commit()
    
    return {"message": "业务系统删除成功"}

@app.get("/api/rpa/logs")
async def list_rpa_logs(
    platform_id: Optional[str] = None,
    operation_type: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取RPA操作日志"""
    query = db.query(RpaOperationLog)
    
    if platform_id:
        query = query.filter(RpaOperationLog.platform_id == platform_id)
    if operation_type:
        query = query.filter(RpaOperationLog.operation_type == operation_type)
    
    total = query.count()
    logs = query.order_by(RpaOperationLog.created_at.desc()).offset((page-1)*page_size).limit(page_size).all()
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "data": [
            {
                "id": log.id,
                "platform_id": log.platform_id,
                "order_id": log.order_id,
                "operation_type": log.operation_type,
                "operation_action": log.operation_action,
                "before_status": log.before_status,
                "after_status": log.after_status,
                "error_message": log.error_message,
                "execution_time": log.execution_time,
                "success": log.success,
                "created_at": log.created_at.strftime("%Y-%m-%d %H:%M:%S") if log.created_at else None
            }
            for log in logs
        ]
    }

# ==================== 统计接口 ====================

@app.get("/api/dashboard/stats")
async def get_dashboard_stats(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """获取仪表盘统计数据"""
    
    total_platforms = db.query(Platform).count()
    enabled_platforms = db.query(Platform).filter(Platform.enabled == True).count()
    total_orders = db.query(Order).count()
    synced_orders = db.query(Order).filter(Order.sync_status == "synced").count()
    pending_orders = db.query(Order).filter(Order.sync_status == "pending").count()
    
    today = datetime.now().date()
    today_orders = db.query(Order).filter(Order.created_at >= today).count()
    
    rpa_logs_today = db.query(RpaOperationLog).filter(RpaOperationLog.created_at >= today).count()
    
    return {
        "total_platforms": total_platforms,
        "enabled_platforms": enabled_platforms,
        "total_orders": total_orders,
        "synced_orders": synced_orders,
        "pending_orders": pending_orders,
        "today_orders": today_orders,
        "rpa_logs_today": rpa_logs_today,
        "sync_rate": round(synced_orders / total_orders * 100, 1) if total_orders > 0 else 0
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

# ==================== 同步配置管理API ====================

@app.get("/api/sync-config/{platform_id}", response_model=SyncConfigResponse)
async def get_sync_config(platform_id: str, db: Session = Depends(get_db)):
    """获取平台同步配置"""
    config = db.query(SyncConfig).filter(SyncConfig.platform_id == platform_id).first()
    if not config:
        return SyncConfigResponse(
            id=0,
            platform_id=platform_id,
            is_enabled=False,
            sync_frequency="hourly",
            last_sync_time=None,
            next_sync_time=None,
            status="stopped",
            error_message=None,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
    return SyncConfigResponse(
        id=config.id,
        platform_id=config.platform_id,
        is_enabled=config.is_enabled,
        sync_frequency=config.sync_frequency,
        last_sync_time=config.last_sync_time,
        next_sync_time=config.next_sync_time,
        status=config.status,
        error_message=config.error_message,
        created_at=config.created_at,
        updated_at=config.updated_at
    )

@app.post("/api/sync-config/{platform_id}", response_model=SyncConfigResponse)
async def create_sync_config(platform_id: str, config: SyncConfigCreate, db: Session = Depends(get_db)):
    """创建同步配置"""
    existing = db.query(SyncConfig).filter(SyncConfig.platform_id == platform_id).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"平台 {platform_id} 已有同步配置")
    
    platform = db.query(Platform).filter(Platform.platform_id == platform_id).first()
    if not platform:
        raise HTTPException(status_code=404, detail=f"平台 {platform_id} 不存在")
    
    next_sync_time = calculate_next_sync_time(config.sync_frequency)
    
    new_config = SyncConfig(
        platform_id=platform_id,
        is_enabled=config.is_enabled,
        sync_frequency=config.sync_frequency,
        next_sync_time=next_sync_time,
        status="stopped" if not config.is_enabled else "pending"
    )
    
    db.add(new_config)
    db.commit()
    db.refresh(new_config)
    
    return SyncConfigResponse(
        id=new_config.id,
        platform_id=new_config.platform_id,
        is_enabled=new_config.is_enabled,
        sync_frequency=new_config.sync_frequency,
        last_sync_time=new_config.last_sync_time,
        next_sync_time=new_config.next_sync_time,
        status=new_config.status,
        error_message=new_config.error_message,
        created_at=new_config.created_at,
        updated_at=new_config.updated_at
    )

@app.put("/api/sync-config/{platform_id}", response_model=SyncConfigResponse)
async def update_sync_config(platform_id: str, config: SyncConfigUpdate, db: Session = Depends(get_db)):
    """更新同步配置"""
    sync_config = db.query(SyncConfig).filter(SyncConfig.platform_id == platform_id).first()
    if not sync_config:
        raise HTTPException(status_code=404, detail=f"平台 {platform_id} 的同步配置不存在")
    
    if config.is_enabled is not None:
        sync_config.is_enabled = config.is_enabled
        if config.is_enabled:
            sync_config.status = "pending"
        else:
            sync_config.status = "stopped"
    
    if config.sync_frequency is not None:
        sync_config.sync_frequency = config.sync_frequency
        sync_config.next_sync_time = calculate_next_sync_time(config.sync_frequency)
    
    sync_config.updated_at = datetime.now()
    db.commit()
    db.refresh(sync_config)
    
    return SyncConfigResponse(
        id=sync_config.id,
        platform_id=sync_config.platform_id,
        is_enabled=sync_config.is_enabled,
        sync_frequency=sync_config.sync_frequency,
        last_sync_time=sync_config.last_sync_time,
        next_sync_time=sync_config.next_sync_time,
        status=sync_config.status,
        error_message=sync_config.error_message,
        created_at=sync_config.created_at,
        updated_at=sync_config.updated_at
    )

@app.post("/api/sync-control/{platform_id}", response_model=SyncControlResponse)
async def sync_control(platform_id: str, request: SyncControlRequest, db: Session = Depends(get_db)):
    """同步控制接口（启动/停止/重启）"""
    sync_config = db.query(SyncConfig).filter(SyncConfig.platform_id == platform_id).first()
    
    if not sync_config:
        raise HTTPException(status_code=404, detail=f"平台 {platform_id} 的同步配置不存在")
    
    action = request.action.lower()
    
    if action == "start":
        sync_config.is_enabled = True
        sync_config.status = "pending"
        sync_config.next_sync_time = calculate_next_sync_time(sync_config.sync_frequency)
        message = "同步任务已启动"
    elif action == "stop":
        sync_config.is_enabled = False
        sync_config.status = "stopped"
        message = "同步任务已停止"
    elif action == "restart":
        sync_config.is_enabled = True
        sync_config.status = "pending"
        sync_config.next_sync_time = calculate_next_sync_time(sync_config.sync_frequency)
        message = "同步任务已重启"
    else:
        raise HTTPException(status_code=400, detail=f"不支持的操作类型: {action}")
    
    sync_config.updated_at = datetime.now()
    sync_config.error_message = None
    db.commit()
    
    return SyncControlResponse(
        platform_id=platform_id,
        action=action,
        status=sync_config.status,
        message=message
    )

# 计算下次同步时间
def calculate_next_sync_time(frequency: str) -> datetime:
    """根据频次计算下次同步时间"""
    now = datetime.now()
    
    if frequency == "hourly":
        return now + timedelta(hours=1)
    elif frequency == "daily":
        return (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    elif frequency == "weekly":
        return (now + timedelta(weeks=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        return now + timedelta(hours=1)
