from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=200)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=200)


class OrderStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(Processing|Completed)$")
    expected_version: Optional[int] = None
    notes: Optional[str] = None


class CustomerCreateRequest(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=200)
    phone: str = Field(..., min_length=7, max_length=20)
    address: str = ""
    extra_fields: Dict[str, Any] = Field(default_factory=dict)


class CustomerUpdateRequest(BaseModel):
    customer_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    address: Optional[str] = None
    extra_fields: Dict[str, Any] = Field(default_factory=dict)


class MenuItemCreateRequest(BaseModel):
    item_id: Optional[str] = None
    item_name: str = Field(..., min_length=1, max_length=200)
    category: str = Field(..., min_length=1, max_length=100)
    price: float = Field(..., ge=0)
    available: bool = True
    extra_fields: Dict[str, Any] = Field(default_factory=dict)


class MenuItemUpdateRequest(BaseModel):
    item_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    category: Optional[str] = Field(default=None, min_length=1, max_length=100)
    price: Optional[float] = Field(default=None, ge=0)
    available: Optional[bool] = None
    extra_fields: Dict[str, Any] = Field(default_factory=dict)


class DeliveryAreaCreateRequest(BaseModel):
    city: str = Field(..., min_length=1, max_length=100)
    locality: str = Field(..., min_length=1, max_length=150)
    area: str = Field(..., min_length=1, max_length=150)
    pincode: str = Field(..., min_length=4, max_length=15)
    delivery_available: bool = True
    delivery_charge: float = Field(..., ge=0)
    extra_fields: Dict[str, Any] = Field(default_factory=dict)


class DeliveryAreaUpdateRequest(BaseModel):
    city: Optional[str] = None
    locality: Optional[str] = None
    area: Optional[str] = None
    pincode: Optional[str] = None
    delivery_available: Optional[bool] = None
    delivery_charge: Optional[float] = Field(default=None, ge=0)
    extra_fields: Dict[str, Any] = Field(default_factory=dict)


class WhatsAppSendRequest(BaseModel):
    order_id: str = Field(..., min_length=1)
    message_type: str = Field(..., pattern="^(Processing|Completed|Custom)$")
    force_resend: bool = False
    custom_message: Optional[str] = None


class AddColumnRequest(BaseModel):
    sheet_name: str = Field(..., min_length=1)
    column_name: str = Field(..., min_length=1, max_length=64, pattern="^[a-zA-Z_][a-zA-Z0-9_]*$")
    data_type: str = Field(default="String", pattern="^(String|Number|Boolean|Date|DateTime|JSON)$")
    editable: bool = True
    visible: bool = True
    required: bool = False


class UpdateColumnConfigRequest(BaseModel):
    visible: Optional[bool] = None
    editable: Optional[bool] = None
    required: Optional[bool] = None
    data_type: Optional[str] = Field(default=None, pattern="^(String|Number|Boolean|Date|DateTime|JSON)$")


class DynamicRecordUpdateRequest(BaseModel):
    fields: Dict[str, Any]


class SettingsUpdateRequest(BaseModel):
    restaurant_name: Optional[str] = None
    logo_url: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    address: Optional[str] = None
    timezone: Optional[str] = None
    currency: Optional[str] = None
    sync_interval_minutes: Optional[int] = Field(default=None, ge=5, le=1440)
    auto_sync_enabled: Optional[bool] = None
    max_sync_retries: Optional[int] = Field(default=None, ge=0, le=10)


class N8nOrderWebhookPayload(BaseModel):
    order_id: Optional[str] = None
    request_id: Optional[str] = None
    customer_name: str = ""
    phone: str = ""
    order_type: str = "delivery"
    address: str = ""
    total_amount: float = 0.0
    status: str = "Confirmed"
    created_at: Optional[str] = None
    items: Any = ""
    order_items: Optional[List[Dict[str, Any]]] = None
    call_id: Optional[str] = None
    call_duration: Optional[float] = None
    call_status: Optional[str] = None
    language: Optional[str] = None
    transcript: Optional[str] = None
    ai_summary: Optional[str] = None
    recording_url: Optional[str] = None
    extra_fields: Dict[str, Any] = Field(default_factory=dict)
