from datetime import datetime, timedelta
from decimal import Decimal

from app.db import Base, SessionLocal, engine
from app.models import (
    AdminUser, Asset, BookableResource, Building, Contract, Customer, KnowledgeDoc,
    Park, PolicyDoc, ResourceSlot, ServiceItem, Space,
)
from app.security import hash_password


def seed() -> None:
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if db.query(Park).first():
            return
        park = Park(
            code="P001",
            name="示例园区",
            address="待业主回填",
            intro="示例数据，用于本地开发核对。正式园区名称、面积和入驻企业待 A1 回填。",
        )
        db.add(park)
        db.flush()
        asset = Asset(park_id=park.id, code="A001", name="示例经营资产", hold_mode="owned", leasable_area=Decimal("1200"))
        db.add(asset)
        db.flush()
        building = Building(park_id=park.id, asset_id=asset.id, code="B1", name="B座")
        db.add(building)
        db.flush()
        db.add(Space(park_id=park.id, building_id=building.id, code="B-301", name="B座 301", usage_type="office", leasable_area=Decimal("320"), status="vacant", list_price=Decimal("4.50"), publish_status="published", summary="整层办公，示例房源"))
        db.add(Space(park_id=park.id, building_id=building.id, code="B-302", name="B座 302", usage_type="office", leasable_area=Decimal("280"), status="leased", list_price=Decimal("4.50"), publish_status="offline", summary="已租示例"))

        users = [
            ("admin", "系统管理员", "admin"),
            ("supervisor", "运营主管", "supervisor"),
            ("leasing", "招商人员", "leasing"),
            ("finance", "财务人员", "finance"),
            ("service", "客服管家", "service"),
            ("asset", "资产管理员", "asset"),
        ]
        for username, name, role in users:
            db.add(AdminUser(username=username, password_hash=hash_password("ChangeMe123"), display_name=name, role=role))

        customer = Customer(park_id=park.id, customer_type="enterprise", name="示例入驻企业", credit_code="91310000DEMO00001", industry="智能装备", status="active")
        db.add(customer)

        resources = [
            ("meeting", "启明厅", "B座 3F", 8, "128", "hour", "", "投屏、视频会议、白板"),
            ("meeting", "观澜厅", "B座 3F", 12, "168", "hour", "", "投屏、视频会议、隔音"),
            ("desk", "开放工位 A-12", "B座 3F", 1, "45", "day", "日租", "显示器、网络"),
            ("desk", "固定工位 F-03", "C座 5F", 1, "880", "month", "月租", "储物柜"),
            ("studio", "晨光直播间 1号", "C座 1F", 6, "1280", "session", "标准套餐", "灯光、收音、推流"),
        ]
        created = []
        for item in resources:
            row = BookableResource(
                park_id=park.id, resource_type=item[0], name=item[1], location_text=item[2],
                capacity=item[3], price_amount=Decimal(item[4]), price_unit=item[5],
                package_name=item[6], equip_text=item[7],
            )
            db.add(row)
            created.append(row)
        db.flush()

        start_day = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        for row in created:
            if row.resource_type != "meeting":
                continue
            for day in range(0, 7):
                date = start_day + timedelta(days=day)
                for hour in range(9, 18):
                    start = date.replace(hour=hour)
                    end = start + timedelta(hours=1)
                    db.add(ResourceSlot(
                        resource_id=row.id,
                        start_at=start.strftime("%Y-%m-%d %H:%M:%S"),
                        end_at=end.strftime("%Y-%m-%d %H:%M:%S"),
                    ))

        services = [
            ("compute", "算力服务咨询", "园区运营", "面议", "智算券与算力使用咨询，一期只受理申请。"),
            ("resource", "资源对接", "园区运营", "面议", "提交供需需求，由运营人工跟进。"),
            ("promote", "产品推广申请", "园区运营", "面议", "申请上架展示。佣金结算未开通。"),
            ("tax", "财税服务咨询", "合作机构", "面议", "代理记账、税务体检等咨询申请。"),
            ("finance", "投融资对接", "园区运营", "面议", "融资诊断与机构对接申请。"),
            ("policy", "政策代办咨询", "园区运营", "面议", "根据已发布政策提交代办意向。"),
        ]
        for item in services:
            db.add(ServiceItem(park_id=park.id, category=item[0], name=item[1], provider_name=item[2], price_text=item[3], summary=item[4]))

        db.add(PolicyDoc(park_id=park.id, title="园区办事与政策咨询说明", agency="示例园区", deadline="长期有效", summary="具体补贴政策待业主发布。当前仅提供办事指引，不自动给出补贴金额。"))
        db.add(KnowledgeDoc(title="会议室预定说明", category="booking", content="会议室按小时预定。提交后由园区确认，确认前不视为预定成功。取消规则待业主配置。", status="published"))
        db.add(KnowledgeDoc(title="报修说明", category="guide", content="入驻客户可在小程序提交报修。安全相关事项会升级主管确认。", status="published"))
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed()
    print("seeded")
