import json
import secrets
from decimal import Decimal

import httpx
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai_engine import answer
from app.config import settings
from app.db import Base, engine, get_db
from app.deps import bound_customer_ids, current_admin, current_mp, optional_mp, require_perm
from app.models import (
    AdminUser, AiDraft, AiMessage, AiSession, Approval, Asset, AuditLog, Bill, BookableResource,
    BookingOrder, Building, Contract, Customer, CustomerBind, FollowUp, Invoice, KnowledgeDoc,
    Lead, MpUser, Park, PolicyDoc, Receipt, ResourceSlot, ServiceItem, ServiceRequest, Space, WorkOrder,
)
from app.security import create_token, verify_password
from app.seed import seed
from app.util import audit, money, next_no

app = FastAPI(title="商办资产智能业务操作系统", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(engine)
    seed()


def ok(data=None, message="ok"):
    return {"code": 0, "message": message, "data": data}


class LoginIn(BaseModel):
    username: str
    password: str


class WxLoginIn(BaseModel):
    code: str
    nickname: str = "访客"


class LeadIn(BaseModel):
    contact_name: str
    contact_mobile: str
    intent_note: str = ""
    space_id: int | None = None


class BookingIn(BaseModel):
    resource_id: int
    start_at: str
    end_at: str
    contact_name: str = ""


class ServiceReqIn(BaseModel):
    service_item_id: int | None = None
    category: str = "service"
    title: str
    remark: str = ""


class WorkIn(BaseModel):
    title: str
    content: str = ""
    category: str = "repair"
    safety_flag: bool = False


class ChatIn(BaseModel):
    content: str = Field(min_length=1, max_length=500)


class ConfirmDraftIn(BaseModel):
    resource_id: int | None = None
    start_at: str | None = None
    end_at: str | None = None


@app.get("/api/health")
def health():
    return ok({"status": "up"})


@app.get("/preview")
def preview():
    return FileResponse(Path(__file__).resolve().parents[2] / "preview" / "index.html")


@app.post("/api/admin/v1/auth/login")
def admin_login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(AdminUser).filter(AdminUser.username == body.username).first()
    if not user or user.status != "active" or not verify_password(body.password, user.password_hash):
        if user:
            user.failed_logins += 1
            if user.failed_logins >= 5:
                user.status = "locked"
            db.commit()
        raise HTTPException(401, "用户名或密码错误")
    user.failed_logins = 0
    audit(db, "admin", user.id, "login", "admin_user", user.id)
    db.commit()
    return ok({"access_token": create_token(str(user.id), "admin"), "display_name": user.display_name, "role": user.role})


@app.get("/api/admin/v1/auth/me")
def admin_me(user: AdminUser = Depends(current_admin)):
    return ok({"id": user.id, "username": user.username, "display_name": user.display_name, "role": user.role})


@app.post("/api/mp/v1/auth/wechat-login")
def mp_login(body: WxLoginIn, db: Session = Depends(get_db)):
    openid = ""
    if settings.wechat_appid and settings.wechat_secret and not body.code.startswith("dev:"):
        resp = httpx.get(
            "https://api.weixin.qq.com/sns/jscode2session",
            params={"appid": settings.wechat_appid, "secret": settings.wechat_secret, "js_code": body.code, "grant_type": "authorization_code"},
            timeout=8,
        )
        payload = resp.json()
        openid = payload.get("openid") or ""
        if not openid:
            raise HTTPException(401, "微信登录失败")
    elif settings.dev_auth and body.code.startswith("dev:"):
        openid = body.code[4:] or "dev-user"
    elif settings.wechat_appid and not settings.wechat_secret and not body.code.startswith("dev:"):
        raise HTTPException(401, "已配置小程序 App ID，但未配置 App Secret，无法完成微信登录")
    else:
        raise HTTPException(401, "未配置微信登录，且未开启开发登录")
    user = db.query(MpUser).filter(MpUser.openid == openid).first()
    if not user:
        user = MpUser(openid=openid, nickname=body.nickname)
        db.add(user)
        db.flush()
    db.commit()
    return ok({"access_token": create_token(str(user.id), "mp"), "user_id": user.id, "nickname": user.nickname})


@app.get("/api/mp/v1/home")
def mp_home(db: Session = Depends(get_db), user: MpUser | None = Depends(optional_mp)):
    park = db.query(Park).first()
    orders = []
    if user:
        orders = db.query(BookingOrder).filter(BookingOrder.mp_user_id == user.id).order_by(BookingOrder.id.desc()).limit(3).all()
    return ok({
        "park_name": park.name if park else "",
        "address": park.address if park else "",
        "intro": park.intro if park else "",
        "sample_data": True,
        "recent_orders": [_order_out(db, row) for row in orders],
        "questions": [
            {"group": "空间预定", "text": "订明天上午的会议室", "intent": "booking_meeting"},
            {"group": "空间预定", "text": "帮我看一个工位", "intent": "booking_desk"},
            {"group": "空间预定", "text": "下周想订直播间", "intent": "booking_studio"},
            {"group": "政策申报", "text": "现在有哪些政策可以看", "intent": "policy"},
            {"group": "企业服务", "text": "我想咨询财税服务", "intent": "tax"},
            {"group": "资源对接", "text": "帮我做一次资源对接", "intent": "resource"},
        ],
    })


def _order_out(db: Session, row: BookingOrder) -> dict:
    resource = db.get(BookableResource, row.resource_id)
    return {
        "id": row.id,
        "order_no": row.order_no,
        "name": resource.name if resource else "",
        "resource_type": resource.resource_type if resource else "",
        "location_text": resource.location_text if resource else "",
        "start_at": row.start_at,
        "end_at": row.end_at,
        "amount_payable": money(row.amount_payable),
        "status": row.status,
        "verify_code": row.verify_code if row.status in {"ready", "completed"} else "",
    }


@app.get("/api/mp/v1/booking/resources")
def mp_resources(resource_type: str, db: Session = Depends(get_db)):
    rows = db.query(BookableResource).filter(
        BookableResource.resource_type == resource_type,
        BookableResource.publish_status == "published",
    ).all()
    data = []
    for row in rows:
        slots = []
        if row.resource_type == "meeting":
            slots = [
                {"id": slot.id, "start_at": slot.start_at, "end_at": slot.end_at, "status": slot.status}
                for slot in db.query(ResourceSlot).filter(ResourceSlot.resource_id == row.id).order_by(ResourceSlot.start_at).limit(18)
            ]
        data.append({
            "id": row.id, "name": row.name, "location_text": row.location_text, "capacity": row.capacity,
            "price_amount": money(row.price_amount), "price_unit": row.price_unit, "package_name": row.package_name,
            "equip_text": row.equip_text, "slots": slots,
        })
    return ok(data)


@app.post("/api/mp/v1/booking/orders")
def create_booking(body: BookingIn, db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    resource = db.get(BookableResource, body.resource_id)
    if not resource or resource.publish_status != "published":
        raise HTTPException(404, "资源不存在")
    amount = Decimal(resource.price_amount)
    slot = None
    if resource.resource_type == "meeting":
        slot = db.query(ResourceSlot).filter(
            ResourceSlot.resource_id == resource.id,
            ResourceSlot.start_at == body.start_at,
            ResourceSlot.status == "free",
        ).first()
        if not slot:
            raise HTTPException(409, "该时段不可订")
        body_end = slot.end_at
    else:
        body_end = body.end_at
    binds = bound_customer_ids(db, user.id)
    order = BookingOrder(
        order_no=next_no("BK"),
        mp_user_id=user.id,
        customer_id=binds[0] if binds else None,
        resource_id=resource.id,
        start_at=body.start_at,
        end_at=body_end,
        amount_payable=amount,
        status="pending_confirm",
        contact_name=body.contact_name or user.nickname,
    )
    db.add(order)
    db.flush()
    if slot:
        slot.status = "held"
        slot.order_id = order.id
    audit(db, "mp", user.id, "booking.create", "booking_order", order.id, resource.name)
    db.commit()
    return ok(_order_out(db, order))


@app.get("/api/mp/v1/booking/orders")
def my_orders(db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    rows = db.query(BookingOrder).filter(BookingOrder.mp_user_id == user.id).order_by(BookingOrder.id.desc()).all()
    return ok([_order_out(db, row) for row in rows])


@app.get("/api/mp/v1/booking/orders/{order_id}")
def my_order(order_id: int, db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    row = db.get(BookingOrder, order_id)
    if not row or row.mp_user_id != user.id:
        raise HTTPException(404, "订单不存在")
    return ok(_order_out(db, row))


@app.post("/api/mp/v1/booking/orders/{order_id}/cancel")
def cancel_order(order_id: int, db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    row = db.get(BookingOrder, order_id)
    if not row or row.mp_user_id != user.id:
        raise HTTPException(404, "订单不存在")
    if row.status not in {"pending_confirm", "ready"}:
        raise HTTPException(409, "当前状态不能取消")
    row.status = "cancelled"
    for slot in db.query(ResourceSlot).filter(ResourceSlot.order_id == row.id):
        slot.status = "free"
        slot.order_id = None
    audit(db, "mp", user.id, "booking.cancel", "booking_order", row.id)
    db.commit()
    return ok(_order_out(db, row))


@app.get("/api/mp/v1/services")
def mp_services(category: str | None = None, db: Session = Depends(get_db)):
    query = db.query(ServiceItem).filter(ServiceItem.publish_status == "published")
    if category:
        query = query.filter(ServiceItem.category == category)
    return ok([
        {"id": row.id, "category": row.category, "name": row.name, "provider_name": row.provider_name, "price_text": row.price_text, "summary": row.summary}
        for row in query.all()
    ])


@app.get("/api/mp/v1/policies")
def mp_policies(db: Session = Depends(get_db)):
    rows = db.query(PolicyDoc).filter(PolicyDoc.status == "published").all()
    return ok([{"id": row.id, "title": row.title, "agency": row.agency, "deadline": row.deadline, "summary": row.summary} for row in rows])


@app.get("/api/mp/v1/listings")
def mp_listings(db: Session = Depends(get_db)):
    rows = db.query(Space).filter(Space.publish_status == "published").all()
    return ok([
        {"id": row.id, "name": row.name, "usage_type": row.usage_type, "leasable_area": str(row.leasable_area), "list_price": money(row.list_price or 0), "summary": row.summary, "status": row.status}
        for row in rows
    ])


@app.post("/api/mp/v1/service-requests")
def create_request(body: ServiceReqIn, db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    park = db.query(Park).first()
    title = body.title
    category = body.category
    if body.service_item_id:
        item = db.get(ServiceItem, body.service_item_id)
        if not item:
            raise HTTPException(404, "服务不存在")
        title = item.name
        category = item.category
    binds = bound_customer_ids(db, user.id)
    row = ServiceRequest(
        request_no=next_no("SR"), park_id=park.id, category=category, title=title,
        mp_user_id=user.id, customer_id=binds[0] if binds else None, remark=body.remark,
    )
    db.add(row)
    db.flush()
    if category == "viewing":
        db.add(Lead(park_id=park.id, contact_name=user.nickname or "看房客户", contact_mobile=user.mobile or "未留手机", source="mp", intent_note=body.remark or title, status="new"))
    audit(db, "mp", user.id, "service.request", "service_request", row.id, title)
    db.commit()
    return ok({"id": row.id, "request_no": row.request_no, "title": row.title, "status": row.status})


@app.get("/api/mp/v1/service-requests")
def my_requests(db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    rows = db.query(ServiceRequest).filter(ServiceRequest.mp_user_id == user.id).order_by(ServiceRequest.id.desc()).all()
    return ok([{"id": row.id, "request_no": row.request_no, "title": row.title, "status": row.status, "category": row.category} for row in rows])


@app.post("/api/mp/v1/work-orders")
def create_work(body: WorkIn, db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    park = db.query(Park).first()
    binds = bound_customer_ids(db, user.id)
    row = WorkOrder(
        order_no=next_no("WO"), park_id=park.id, mp_user_id=user.id, customer_id=binds[0] if binds else None,
        category=body.category, title=body.title, content=body.content, safety_flag=body.safety_flag,
    )
    db.add(row)
    db.flush()
    audit(db, "mp", user.id, "workorder.create", "work_order", row.id)
    db.commit()
    return ok({"id": row.id, "order_no": row.order_no, "status": row.status})


@app.get("/api/mp/v1/work-orders")
def my_works(db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    rows = db.query(WorkOrder).filter(WorkOrder.mp_user_id == user.id).order_by(WorkOrder.id.desc()).all()
    return ok([{"id": row.id, "order_no": row.order_no, "title": row.title, "status": row.status, "safety_flag": row.safety_flag} for row in rows])


@app.post("/api/mp/v1/work-orders/{work_id}/confirm")
def confirm_work(work_id: int, db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    row = db.get(WorkOrder, work_id)
    if not row or row.mp_user_id != user.id:
        raise HTTPException(404, "工单不存在")
    if row.status != "waiting_confirm":
        raise HTTPException(409, "工单尚未处理完成")
    row.status = "closed"
    db.commit()
    return ok({"id": row.id, "status": row.status})


@app.get("/api/mp/v1/contracts")
def my_contracts(db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    ids = bound_customer_ids(db, user.id)
    if not ids:
        return ok([])
    rows = db.query(Contract).filter(Contract.customer_id.in_(ids)).all()
    return ok([{"id": row.id, "contract_no": row.contract_no, "status": row.status, "start_date": row.start_date, "end_date": row.end_date, "monthly_rent": money(row.monthly_rent)} for row in rows])


@app.get("/api/mp/v1/bills")
def my_bills(db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    ids = bound_customer_ids(db, user.id)
    if not ids:
        return ok([])
    rows = db.query(Bill).filter(Bill.customer_id.in_(ids)).all()
    return ok([{"id": row.id, "bill_no": row.bill_no, "amount_due": money(row.amount_due), "amount_paid": money(row.amount_paid), "status": row.status, "due_date": row.due_date} for row in rows])


@app.post("/api/mp/v1/bindings")
def apply_bind(customer_name: str, credit_code: str = "", db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    customer = db.query(Customer).filter(Customer.name == customer_name).first()
    if not customer:
        raise HTTPException(404, "未找到该企业，请联系园区")
    if credit_code and customer.credit_code and credit_code != customer.credit_code:
        raise HTTPException(409, "信用代码不匹配")
    row = CustomerBind(mp_user_id=user.id, customer_id=customer.id, status="pending")
    db.add(row)
    db.commit()
    return ok({"id": row.id, "status": row.status})


@app.post("/api/mp/v1/ai/sessions")
def ai_open(db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    row = AiSession(mp_user_id=user.id)
    db.add(row)
    db.commit()
    return ok({"id": row.id})


@app.post("/api/mp/v1/ai/sessions/{session_id}/messages")
def ai_message(session_id: int, body: ChatIn, db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    session = db.get(AiSession, session_id)
    if not session or session.mp_user_id != user.id:
        raise HTTPException(404, "会话不存在")
    db.add(AiMessage(session_id=session.id, role="user", content=body.content))
    result = answer(db, body.content)
    db.add(AiMessage(session_id=session.id, role="assistant", content=result["reply"], intent=result["intent"]))
    draft_id = None
    if result.get("draft"):
        draft = AiDraft(session_id=session.id, action_type=result["draft"]["action_type"], payload_json=json.dumps(result["draft"], ensure_ascii=False))
        db.add(draft)
        db.flush()
        draft_id = draft.id
    db.commit()
    result["draft_id"] = draft_id
    result["model_used"] = False
    return ok(result)


@app.post("/api/mp/v1/ai/drafts/{draft_id}/confirm")
def ai_confirm(draft_id: int, body: ConfirmDraftIn, db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    draft = db.get(AiDraft, draft_id)
    if not draft or draft.status != "pending_confirm":
        raise HTTPException(404, "草稿不存在")
    session = db.get(AiSession, draft.session_id)
    if not session or session.mp_user_id != user.id:
        raise HTTPException(403, "不能确认他人的草稿")
    payload = json.loads(draft.payload_json)
    if draft.action_type == "create_work_order":
        park = db.query(Park).first()
        row = WorkOrder(order_no=next_no("WO"), park_id=park.id, mp_user_id=user.id, title=payload.get("title") or "报修", content=payload.get("content") or "")
        db.add(row)
        db.flush()
        draft.result_ref_id = row.id
    elif draft.action_type == "create_booking":
        if not body.resource_id or not body.start_at:
            raise HTTPException(422, "请选择资源和时段")
        created = create_booking(BookingIn(resource_id=body.resource_id, start_at=body.start_at, end_at=body.end_at or body.start_at), db, user)
        draft.result_ref_id = created["data"]["id"]
        draft.status = "confirmed"
        db.commit()
        return created
    draft.status = "confirmed"
    audit(db, "mp", user.id, "ai.confirm", "ai_draft", draft.id, draft.action_type)
    db.commit()
    return ok({"draft_id": draft.id, "result_ref_id": draft.result_ref_id})


@app.post("/api/mp/v1/ai/sessions/{session_id}/handoff")
def ai_handoff(session_id: int, db: Session = Depends(get_db), user: MpUser = Depends(current_mp)):
    session = db.get(AiSession, session_id)
    if not session or session.mp_user_id != user.id:
        raise HTTPException(404, "会话不存在")
    session.status = "handed_off"
    db.commit()
    return ok({"id": session.id, "status": session.status})


# ---------- admin ----------

@app.get("/api/admin/v1/reports/overview")
def overview(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "overview")
    spaces = db.query(Space).all()
    leasable = sum((row.leasable_area for row in spaces if row.status != "unavailable"), Decimal("0"))
    leased = sum((row.leasable_area for row in spaces if row.status == "leased"), Decimal("0"))
    rate = "基线口径待确认" if leasable == 0 else f"{(leased / leasable * 100):.1f}%"
    unpaid = db.query(Bill).filter(Bill.status.in_(["unpaid", "partial", "overdue"])).count()
    return ok({
        "space_count": len(spaces),
        "leased_area": str(leased),
        "leasable_area": str(leasable),
        "occupancy_display": rate,
        "open_leads": db.query(Lead).filter(Lead.status != "closed").count(),
        "pending_bookings": db.query(BookingOrder).filter(BookingOrder.status == "pending_confirm").count(),
        "open_work_orders": db.query(WorkOrder).filter(WorkOrder.status != "closed").count(),
        "unpaid_bills": unpaid,
        "park_name": (db.query(Park).first().name if db.query(Park).first() else ""),
        "sample_data": True,
    })


@app.get("/api/admin/v1/spaces")
def admin_spaces(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "space")
    rows = db.query(Space).all()
    return ok([{"id": row.id, "code": row.code, "name": row.name, "status": row.status, "leasable_area": str(row.leasable_area), "publish_status": row.publish_status, "list_price": money(row.list_price or 0)} for row in rows])


@app.get("/api/admin/v1/leads")
def admin_leads(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "lead")
    rows = db.query(Lead).order_by(Lead.id.desc()).all()
    return ok([{"id": row.id, "contact_name": row.contact_name, "contact_mobile": row.contact_mobile, "source": row.source, "status": row.status, "intent_note": row.intent_note} for row in rows])


@app.post("/api/admin/v1/leads")
def admin_create_lead(body: LeadIn, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "lead")
    park = db.query(Park).first()
    row = Lead(park_id=park.id, contact_name=body.contact_name, contact_mobile=body.contact_mobile, intent_note=body.intent_note, source="manual", owner_admin_id=user.id, status="assigned")
    db.add(row)
    db.flush()
    audit(db, "admin", user.id, "lead.create", "lead", row.id)
    db.commit()
    return ok({"id": row.id})


@app.post("/api/admin/v1/leads/{lead_id}/follow-ups")
def admin_follow(lead_id: int, content: str, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "lead")
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(404, "线索不存在")
    db.add(FollowUp(lead_id=lead.id, content=content, created_by=user.id))
    lead.status = "following"
    db.commit()
    return ok({"id": lead.id, "status": lead.status})


@app.get("/api/admin/v1/customers")
def admin_customers(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "customer")
    rows = db.query(Customer).all()
    return ok([{"id": row.id, "name": row.name, "customer_type": row.customer_type, "status": row.status, "credit_code": row.credit_code} for row in rows])


@app.get("/api/admin/v1/bindings")
def admin_bindings(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "customer")
    rows = db.query(CustomerBind).order_by(CustomerBind.id.desc()).all()
    return ok([{"id": row.id, "mp_user_id": row.mp_user_id, "customer_id": row.customer_id, "status": row.status} for row in rows])


@app.post("/api/admin/v1/bindings/{bind_id}/approve")
def approve_bind(bind_id: int, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "customer")
    row = db.get(CustomerBind, bind_id)
    if not row:
        raise HTTPException(404, "申请不存在")
    row.status = "active"
    audit(db, "admin", user.id, "bind.approve", "customer_bind", row.id)
    db.commit()
    return ok({"id": row.id, "status": row.status})


class ContractIn(BaseModel):
    customer_id: int
    space_id: int
    start_date: str
    end_date: str
    rent_unit_price: Decimal
    monthly_rent: Decimal
    deposit_amount: Decimal = Decimal("0")


@app.get("/api/admin/v1/contracts")
def admin_contracts(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "contract")
    rows = db.query(Contract).order_by(Contract.id.desc()).all()
    return ok([{"id": row.id, "contract_no": row.contract_no, "customer_id": row.customer_id, "space_id": row.space_id, "status": row.status, "monthly_rent": money(row.monthly_rent), "start_date": row.start_date, "end_date": row.end_date} for row in rows])


@app.post("/api/admin/v1/contracts")
def create_contract(body: ContractIn, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "contract")
    space = db.get(Space, body.space_id)
    if not space:
        raise HTTPException(404, "空间不存在")
    park = db.query(Park).first()
    row = Contract(
        contract_no=next_no("HT"), park_id=park.id, customer_id=body.customer_id, space_id=body.space_id,
        start_date=body.start_date, end_date=body.end_date, rent_unit_price=body.rent_unit_price,
        monthly_rent=body.monthly_rent, deposit_amount=body.deposit_amount, created_by=user.id,
    )
    db.add(row)
    db.flush()
    audit(db, "admin", user.id, "contract.create", "contract", row.id)
    db.commit()
    return ok({"id": row.id, "contract_no": row.contract_no, "status": row.status})


@app.post("/api/admin/v1/contracts/{contract_id}/submit")
def submit_contract(contract_id: int, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "contract")
    row = db.get(Contract, contract_id)
    if not row or row.status != "draft":
        raise HTTPException(409, "只有草稿可以提交")
    row.status = "approving"
    db.add(Approval(biz_type="contract", biz_id=row.id))
    audit(db, "admin", user.id, "contract.submit", "contract", row.id)
    db.commit()
    return ok({"id": row.id, "status": row.status})


@app.post("/api/admin/v1/contracts/{contract_id}/approve")
def approve_contract(contract_id: int, decision: str, comment: str = "", db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "contract.approve")
    row = db.get(Contract, contract_id)
    approval = db.query(Approval).filter(Approval.biz_type == "contract", Approval.biz_id == contract_id, Approval.decision == "pending").first()
    if not row or not approval:
        raise HTTPException(404, "没有待审批合同")
    if decision not in {"approved", "rejected"}:
        raise HTTPException(422, "审批结论不正确")
    approval.decision = decision
    approval.approver_id = user.id
    approval.comment = comment
    row.status = "pending_effect" if decision == "approved" else "draft"
    audit(db, "admin", user.id, "contract.approve", "contract", row.id, decision)
    db.commit()
    return ok({"id": row.id, "status": row.status})


@app.post("/api/admin/v1/contracts/{contract_id}/activate")
def activate_contract(contract_id: int, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "contract")
    row = db.get(Contract, contract_id)
    if not row or row.status != "pending_effect":
        raise HTTPException(409, "合同尚未审批通过")
    space = db.get(Space, row.space_id)
    overlap = db.query(Contract).filter(
        Contract.space_id == row.space_id, Contract.status == "active", Contract.id != row.id,
        Contract.start_date <= row.end_date, Contract.end_date >= row.start_date,
    ).first()
    if overlap:
        raise HTTPException(409, "该空间在租期内已被占用")
    row.status = "active"
    space.status = "leased"
    bill = Bill(
        bill_no=next_no("ZD"), contract_id=row.id, customer_id=row.customer_id, bill_type="rent",
        period_start=row.start_date, period_end=row.end_date, amount_due=row.monthly_rent,
        due_date=row.start_date, status="unpaid",
    )
    db.add(bill)
    audit(db, "admin", user.id, "contract.activate", "contract", row.id)
    db.commit()
    return ok({"id": row.id, "status": row.status, "bill_no": bill.bill_no})


@app.get("/api/admin/v1/bills")
def admin_bills(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "bill")
    rows = db.query(Bill).order_by(Bill.id.desc()).all()
    return ok([{"id": row.id, "bill_no": row.bill_no, "customer_id": row.customer_id, "amount_due": money(row.amount_due), "amount_paid": money(row.amount_paid), "status": row.status} for row in rows])


class ReceiptIn(BaseModel):
    bill_id: int
    amount: Decimal
    received_at: str
    method: str = "bank"
    remark: str = ""


@app.post("/api/admin/v1/receipts")
def create_receipt(body: ReceiptIn, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "receipt")
    bill = db.get(Bill, body.bill_id)
    if not bill or bill.status == "void":
        raise HTTPException(404, "账单不存在")
    if body.amount <= 0:
        raise HTTPException(422, "收款金额必须大于 0")
    bill.amount_paid = Decimal(bill.amount_paid) + body.amount
    bill.status = "paid" if bill.amount_paid >= bill.amount_due else "partial"
    receipt = Receipt(receipt_no=next_no("SK"), customer_id=bill.customer_id, bill_id=bill.id, amount=body.amount, received_at=body.received_at, method=body.method, remark=body.remark)
    db.add(receipt)
    db.flush()
    audit(db, "admin", user.id, "receipt.create", "receipt", receipt.id, money(body.amount))
    db.commit()
    return ok({"id": receipt.id, "bill_status": bill.status, "amount_paid": money(bill.amount_paid)})


@app.post("/api/admin/v1/receipts/{receipt_id}/reverse")
def reverse_receipt(receipt_id: int, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "receipt")
    receipt = db.get(Receipt, receipt_id)
    if not receipt or receipt.status != "confirmed":
        raise HTTPException(409, "收款不可冲正")
    bill = db.get(Bill, receipt.bill_id)
    receipt.status = "reversed"
    bill.amount_paid = Decimal(bill.amount_paid) - Decimal(receipt.amount)
    bill.status = "unpaid" if bill.amount_paid <= 0 else "partial"
    audit(db, "admin", user.id, "receipt.reverse", "receipt", receipt.id)
    db.commit()
    return ok({"id": receipt.id, "status": receipt.status})


@app.get("/api/admin/v1/receipts")
def list_receipts(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "receipt")
    rows = db.query(Receipt).order_by(Receipt.id.desc()).all()
    return ok([{"id": row.id, "receipt_no": row.receipt_no, "bill_id": row.bill_id, "amount": money(row.amount), "status": row.status} for row in rows])


class InvoiceIn(BaseModel):
    bill_id: int
    invoice_no: str
    amount: Decimal


@app.post("/api/admin/v1/invoices")
def create_invoice(body: InvoiceIn, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "invoice")
    bill = db.get(Bill, body.bill_id)
    if not bill:
        raise HTTPException(404, "账单不存在")
    row = Invoice(invoice_no=body.invoice_no, customer_id=bill.customer_id, bill_id=bill.id, amount=body.amount)
    db.add(row)
    db.flush()
    audit(db, "admin", user.id, "invoice.register", "invoice", row.id)
    db.commit()
    return ok({"id": row.id})


@app.get("/api/admin/v1/booking/resources")
def admin_resources(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "booking")
    rows = db.query(BookableResource).all()
    return ok([{"id": row.id, "resource_type": row.resource_type, "name": row.name, "price_amount": money(row.price_amount), "price_unit": row.price_unit, "publish_status": row.publish_status} for row in rows])


@app.get("/api/admin/v1/booking/orders")
def admin_bookings(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "booking")
    rows = db.query(BookingOrder).order_by(BookingOrder.id.desc()).all()
    return ok([_order_out(db, row) | {"verify_code": row.verify_code, "mp_user_id": row.mp_user_id} for row in rows])


@app.post("/api/admin/v1/booking/orders/{order_id}/confirm")
def confirm_booking(order_id: int, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "booking")
    row = db.get(BookingOrder, order_id)
    if not row or row.status != "pending_confirm":
        raise HTTPException(409, "订单不能确认")
    row.status = "ready"
    row.verify_code = f"{secrets.randbelow(9000) + 1000} {secrets.randbelow(9000) + 1000}"
    for slot in db.query(ResourceSlot).filter(ResourceSlot.order_id == row.id):
        slot.status = "booked"
    audit(db, "admin", user.id, "booking.confirm", "booking_order", row.id)
    db.commit()
    return ok(_order_out(db, row) | {"verify_code": row.verify_code})


@app.post("/api/admin/v1/booking/orders/{order_id}/verify")
def verify_booking(order_id: int, verify_code: str, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "booking")
    row = db.get(BookingOrder, order_id)
    if not row or row.status != "ready" or row.verify_code != verify_code:
        raise HTTPException(409, "核销码不正确或订单状态不对")
    row.status = "completed"
    audit(db, "admin", user.id, "booking.verify", "booking_order", row.id)
    db.commit()
    return ok(_order_out(db, row))


@app.get("/api/admin/v1/service-requests")
def admin_requests(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "service")
    rows = db.query(ServiceRequest).order_by(ServiceRequest.id.desc()).all()
    return ok([{"id": row.id, "request_no": row.request_no, "title": row.title, "category": row.category, "status": row.status, "remark": row.remark} for row in rows])


@app.post("/api/admin/v1/service-requests/{request_id}/handle")
def handle_request(request_id: int, status: str, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "service")
    row = db.get(ServiceRequest, request_id)
    if not row:
        raise HTTPException(404, "申请不存在")
    row.status = status
    audit(db, "admin", user.id, "service.handle", "service_request", row.id, status)
    db.commit()
    return ok({"id": row.id, "status": row.status})


@app.get("/api/admin/v1/work-orders")
def admin_works(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "workorder")
    rows = db.query(WorkOrder).order_by(WorkOrder.id.desc()).all()
    return ok([{"id": row.id, "order_no": row.order_no, "title": row.title, "status": row.status, "safety_flag": row.safety_flag} for row in rows])


@app.post("/api/admin/v1/work-orders/{work_id}/process")
def process_work(work_id: int, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "workorder")
    row = db.get(WorkOrder, work_id)
    if not row:
        raise HTTPException(404, "工单不存在")
    row.status = "waiting_confirm"
    row.assignee_id = user.id
    audit(db, "admin", user.id, "workorder.process", "work_order", row.id)
    db.commit()
    return ok({"id": row.id, "status": row.status})


@app.post("/api/admin/v1/work-orders/{work_id}/close")
def close_work(work_id: int, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    row = db.get(WorkOrder, work_id)
    if not row:
        raise HTTPException(404, "工单不存在")
    if row.safety_flag:
        require_perm(user, "workorder.close_safety")
    else:
        require_perm(user, "workorder")
    row.status = "closed"
    audit(db, "admin", user.id, "workorder.close", "work_order", row.id)
    db.commit()
    return ok({"id": row.id, "status": row.status})


@app.get("/api/admin/v1/ai/sessions")
def admin_sessions(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "ai")
    rows = db.query(AiSession).order_by(AiSession.id.desc()).limit(100).all()
    return ok([{"id": row.id, "mp_user_id": row.mp_user_id, "status": row.status} for row in rows])


@app.get("/api/admin/v1/ai/sessions/{session_id}")
def admin_session(session_id: int, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "ai")
    messages = db.query(AiMessage).filter(AiMessage.session_id == session_id).all()
    return ok([{"role": row.role, "content": row.content, "intent": row.intent} for row in messages])


@app.post("/api/admin/v1/ai/sessions/{session_id}/reply")
def admin_reply(session_id: int, content: str, db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "ai")
    session = db.get(AiSession, session_id)
    if not session:
        raise HTTPException(404, "会话不存在")
    session.status = "handed_off"
    session.handoff_admin_id = user.id
    db.add(AiMessage(session_id=session.id, role="staff", content=content))
    db.commit()
    return ok({"id": session.id})


@app.get("/api/admin/v1/audit-logs")
def audit_logs(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "audit.read")
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(200).all()
    return ok([{"id": row.id, "actor_type": row.actor_type, "actor_id": row.actor_id, "action": row.action, "object_type": row.object_type, "object_id": row.object_id, "detail": row.detail, "created_at": row.created_at.isoformat()} for row in rows])


@app.get("/api/admin/v1/knowledge-docs")
def knowledge(db: Session = Depends(get_db), user: AdminUser = Depends(current_admin)):
    require_perm(user, "ai")
    rows = db.query(KnowledgeDoc).all()
    return ok([{"id": row.id, "title": row.title, "status": row.status, "content": row.content} for row in rows])
