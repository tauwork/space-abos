import json
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import BookableResource, KnowledgeDoc, PolicyDoc, ResourceSlot, ServiceItem


def detect_intent(text: str) -> str:
    rules = [
        ("booking_meeting", ["会议室", "开会", "会议"]),
        ("booking_desk", ["工位"]),
        ("booking_studio", ["直播"]),
        ("policy", ["政策", "补贴", "申报"]),
        ("resource", ["对接", "服务商", "订单机会", "供需"]),
        ("tax", ["财税", "记账", "税务"]),
        ("finance_svc", ["融资", "贷款", "投融资"]),
        ("compute", ["算力", "智算"]),
        ("repair", ["报修", "报事", "坏了", "漏水"]),
        ("bill", ["账单", "房租", "欠费"]),
        ("contract", ["合同", "租约"]),
        ("handoff", ["人工", "管家", "投诉"]),
    ]
    for intent, words in rules:
        if any(word in text for word in words):
            return intent
    return "unknown"


def answer(db: Session, text: str) -> dict:
    intent = detect_intent(text)
    if intent.startswith("booking_"):
        resource_type = {"booking_meeting": "meeting", "booking_desk": "desk", "booking_studio": "studio"}[intent]
        rows = db.query(BookableResource).filter(
            BookableResource.resource_type == resource_type,
            BookableResource.publish_status == "published",
        ).all()
        cards = []
        for row in rows:
            free = None
            if resource_type == "meeting":
                slot = db.query(ResourceSlot).filter(
                    ResourceSlot.resource_id == row.id, ResourceSlot.status == "free"
                ).order_by(ResourceSlot.start_at).first()
                free = None if not slot else {"start_at": slot.start_at, "end_at": slot.end_at}
            cards.append({
                "id": row.id,
                "name": row.name,
                "location_text": row.location_text,
                "price_amount": str(row.price_amount),
                "price_unit": row.price_unit,
                "capacity": row.capacity,
                "next_slot": free,
            })
        label = {"meeting": "会议室", "desk": "工位", "studio": "直播间"}[resource_type]
        return {
            "intent": intent,
            "reply": f"已按当前可订{label}查询，结果来自园区排期，不是模型估价。请选择后确认，确认前不会下单。",
            "citations": ["会议室预定说明"] if resource_type == "meeting" else [],
            "cards": cards,
            "draft": None,
        }
    if intent == "policy":
        rows = db.query(PolicyDoc).filter(PolicyDoc.status == "published").all()
        return {
            "intent": intent,
            "reply": "以下内容来自已发布政策。未发布的补贴金额不会补充。",
            "citations": [row.title for row in rows],
            "cards": [{"id": row.id, "title": row.title, "agency": row.agency, "deadline": row.deadline, "summary": row.summary} for row in rows],
            "draft": None,
        }
    if intent in {"resource", "tax", "finance_svc", "compute"}:
        category = {"resource": "resource", "tax": "tax", "finance_svc": "finance", "compute": "compute"}[intent]
        rows = db.query(ServiceItem).filter(ServiceItem.category == category, ServiceItem.publish_status == "published").all()
        return {
            "intent": intent,
            "reply": "已找到可申请的服务。提交申请前需要你确认，一期不自动成交，也不计算佣金。",
            "citations": [],
            "cards": [{"id": row.id, "name": row.name, "summary": row.summary, "price_text": row.price_text} for row in rows],
            "draft": None,
        }
    if intent == "repair":
        return {
            "intent": intent,
            "reply": "我可以帮你预填报修。请确认地点和描述后再提交。",
            "citations": ["报修说明"],
            "cards": [],
            "draft": {"action_type": "create_work_order", "title": "报修", "content": text},
        }
    docs = db.query(KnowledgeDoc).filter(KnowledgeDoc.status == "published").all()
    hits = [doc for doc in docs if any(token in doc.content or token in doc.title for token in text[:8])]
    if intent in {"bill", "contract"}:
        return {
            "intent": intent,
            "reply": "合同和账单只能查询你已绑定企业的记录。请到“我的”查看，我不能改金额或状态。",
            "citations": [],
            "cards": [],
            "draft": None,
        }
    if hits:
        doc = hits[0]
        return {"intent": "guide", "reply": doc.content, "citations": [doc.title], "cards": [], "draft": None}
    return {
        "intent": "unknown",
        "reply": "这个问题我暂时没有可引用的依据。可以换个说法，或转园区管家。",
        "citations": [],
        "cards": [],
        "draft": None,
        "handoff_suggested": True,
    }


def tomorrow_slot() -> tuple[str, str]:
    start = (datetime.utcnow() + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    end = start + timedelta(hours=1)
    return start.strftime("%Y-%m-%d %H:%M:%S"), end.strftime("%Y-%m-%d %H:%M:%S")
