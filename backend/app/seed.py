from datetime import datetime, timedelta
from decimal import Decimal

from app.db import Base, SessionLocal, engine
from app.models import (
    AdminUser, Asset, Bill, BookableResource, Building, Contract, Customer, CustomerBind,
    KnowledgeDoc, Lead, MpUser, Park, PolicyDoc, Receipt, ResourceSlot, ServiceItem,
    ServiceRequest, Space, WorkOrder,
)
from app.security import hash_password


def seed() -> None:
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        park = db.query(Park).first()
        if park and park.name == "前海大厦":
            return
        if park and park.name == "示例园区":
            db.close()
            Base.metadata.drop_all(engine)
            Base.metadata.create_all(engine)
            db = SessionLocal()
        elif park:
            return

        park = Park(
            code="QHDS",
            name="前海大厦",
            address="深圳市南山区前海深港合作区桂湾五路123号",
            intro=(
                "模拟演示数据，非正式运营台账。"
                "地址取自公开区位信息，便于对照前海大厦场景。"
                "楼栋、房源面积、标价、入驻企业、合同、账单和预定价格均为虚构，不能当作真实招商或财务数据。"
            ),
        )
        db.add(park)
        db.flush()

        asset = Asset(
            park_id=park.id,
            code="QH-ASSET",
            name="前海大厦模拟经营资产",
            hold_mode="owned",
            leasable_area=Decimal("2490.00"),
        )
        db.add(asset)
        db.flush()

        buildings = {}
        for code, name in (("T1", "T1栋"), ("T2", "T2栋"), ("T3", "T3栋")):
            row = Building(park_id=park.id, asset_id=asset.id, code=code, name=name)
            db.add(row)
            db.flush()
            buildings[code] = row

        spaces_spec = [
            ("T1", "T1-1208", "T1栋 1208", "286.00", "vacant", "118.00", "published", "模拟房源：高层办公，非正式招租面积"),
            ("T1", "T1-1502", "T1栋 1502", "412.00", "leased", "118.00", "offline", "模拟房源：已租单元"),
            ("T1", "T1-1806", "T1栋 1806", "198.00", "vacant", "118.00", "published", "模拟房源：可分割办公"),
            ("T2", "T2-0803", "T2栋 0803", "356.00", "leased", "108.00", "offline", "模拟房源：已租单元"),
            ("T2", "T2-1101", "T2栋 1101", "520.00", "vacant", "108.00", "published", "模拟房源：整层办公"),
            ("T2", "T2-1605", "T2栋 1605", "240.00", "reserved", "108.00", "draft", "模拟房源：预留，未上架"),
            ("T3", "T3-0502", "T3栋 0502", "168.00", "vacant", "96.00", "published", "模拟房源：低区办公"),
            ("T3", "T3-0701", "T3栋 0701", "310.00", "leased", "96.00", "offline", "模拟房源：已租单元"),
        ]
        spaces = {}
        for code, space_code, name, area, status, price, publish, summary in spaces_spec:
            row = Space(
                park_id=park.id,
                building_id=buildings[code].id,
                code=space_code,
                name=name,
                usage_type="office",
                leasable_area=Decimal(area),
                status=status,
                list_price=Decimal(price),
                publish_status=publish,
                summary=summary,
            )
            db.add(row)
            db.flush()
            spaces[space_code] = row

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

        customers_spec = [
            ("演示企业·桂湾数字科技有限公司", "91440300DEMO0001X", "数字科技", "active", "T1-1502"),
            ("演示企业·前湾供应链有限公司", "91440300DEMO0002X", "供应链", "active", "T2-0803"),
            ("演示企业·南山专业服务合伙企业", "91440300DEMO0003X", "专业服务", "active", "T3-0701"),
            ("演示企业·意向入驻客户", "91440300DEMO0004X", "金融科技", "potential", None),
        ]
        customers = []
        for name, credit, industry, status, _space in customers_spec:
            row = Customer(
                park_id=park.id,
                customer_type="enterprise",
                name=name,
                credit_code=credit,
                industry=industry,
                status=status,
            )
            db.add(row)
            db.flush()
            customers.append(row)

        mp_user = MpUser(openid="demo-qianhai-user", mobile="13800000000", nickname="前海演示客户")
        db.add(mp_user)
        db.flush()
        db.add(CustomerBind(mp_user_id=mp_user.id, customer_id=customers[0].id, status="active", bind_role="admin"))

        leads = [
            ("周演示", "13900001001", "咨询 T1栋 1208 看房", "new"),
            ("陈演示", "13900001002", "需要 200 平左右办公", "following"),
            ("林演示", "13900001003", "询问共享会议室", "assigned"),
        ]
        for name, mobile, note, status in leads:
            db.add(Lead(
                park_id=park.id,
                contact_name=name,
                contact_mobile=mobile,
                source="manual",
                intent_note=note,
                status=status,
            ))

        lease_plan = [
            (customers[0], spaces["T1-1502"], "HT-DEMO-1502", "48616.00", "unpaid", "0.00"),
            (customers[1], spaces["T2-0803"], "HT-DEMO-0803", "38448.00", "partial", "15000.00"),
            (customers[2], spaces["T3-0701"], "HT-DEMO-0701", "29760.00", "paid", "29760.00"),
        ]
        for customer, space, contract_no, rent, bill_status, paid in lease_plan:
            contract = Contract(
                contract_no=contract_no,
                park_id=park.id,
                customer_id=customer.id,
                space_id=space.id,
                status="active",
                start_date="2026-01-01",
                end_date="2027-12-31",
                rent_unit_price=space.list_price or Decimal("0"),
                monthly_rent=Decimal(rent),
                deposit_amount=Decimal(rent) * 2,
            )
            db.add(contract)
            db.flush()
            bill = Bill(
                bill_no=f"ZD-{contract_no}",
                contract_id=contract.id,
                customer_id=customer.id,
                bill_type="rent",
                period_start="2026-12-01",
                period_end="2026-12-31",
                amount_due=Decimal(rent),
                amount_paid=Decimal(paid),
                due_date="2026-12-05",
                status=bill_status,
            )
            db.add(bill)
            db.flush()
            if Decimal(paid) > 0:
                db.add(Receipt(
                    receipt_no=f"SK-{contract_no}",
                    customer_id=customer.id,
                    bill_id=bill.id,
                    amount=Decimal(paid),
                    received_at="2026-12-03",
                    method="bank",
                    remark="模拟收款，非正式财务凭证",
                ))

        resources = [
            ("meeting", "观澜厅", "T1栋 3F", 12, "168", "hour", "", "投屏、视频会议、隔音"),
            ("meeting", "桂湾厅", "T2栋 2F", 8, "128", "hour", "", "投屏、白板"),
            ("meeting", "前湾厅", "T3栋 2F", 16, "198", "hour", "", "视频会议、同传预留"),
            ("desk", "开放工位 T2-A12", "T2栋 4F", 1, "45", "day", "日租", "显示器、网络"),
            ("desk", "固定工位 T1-F03", "T1栋 5F", 1, "880", "month", "月租", "储物柜"),
            ("studio", "桂湾直播间 1号", "T3栋 1F", 6, "1280", "session", "标准套餐", "灯光、收音、推流"),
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
            ("compute", "算力服务咨询", "前海大厦运营（模拟）", "面议", "智算券与算力使用咨询，一期只受理申请。"),
            ("resource", "资源对接", "前海大厦运营（模拟）", "面议", "提交供需需求，由运营人工跟进。"),
            ("promote", "产品推广申请", "前海大厦运营（模拟）", "面议", "申请上架展示。佣金结算未开通。"),
            ("tax", "财税服务咨询", "合作机构（模拟）", "面议", "代理记账、税务体检等咨询申请。"),
            ("finance", "投融资对接", "前海大厦运营（模拟）", "面议", "融资诊断与机构对接申请。"),
            ("policy", "政策代办咨询", "前海大厦运营（模拟）", "面议", "根据已发布的演示政策提交代办意向。"),
        ]
        for item in services:
            db.add(ServiceItem(park_id=park.id, category=item[0], name=item[1], provider_name=item[2], price_text=item[3], summary=item[4]))

        db.add(PolicyDoc(
            park_id=park.id,
            title="前海办事与政策咨询说明（模拟）",
            agency="前海大厦演示档案",
            deadline="长期有效",
            summary="这是演示条目，不是主管部门正式文件。具体补贴条件和金额待业主发布，系统不自动给出补贴金额。",
        ))
        db.add(KnowledgeDoc(
            title="会议室预定说明",
            category="booking",
            content="前海大厦模拟场景下，会议室按小时预定。提交后由运营确认，确认前不视为预定成功。取消规则待业主配置。",
            status="published",
        ))
        db.add(KnowledgeDoc(
            title="报修说明",
            category="guide",
            content="入驻客户可在小程序提交报修。安全相关事项会升级主管确认。当前工单为模拟数据。",
            status="published",
        ))

        db.add(ServiceRequest(
            request_no="SR-DEMO-001",
            park_id=park.id,
            category="viewing",
            title="预约看房",
            mp_user_id=mp_user.id,
            customer_id=customers[3].id,
            remark="模拟申请：想看 T1栋 1208",
            status="submitted",
        ))
        db.add(WorkOrder(
            order_no="WO-DEMO-001",
            park_id=park.id,
            mp_user_id=mp_user.id,
            customer_id=customers[0].id,
            category="repair",
            title="T1栋 1502 空调不制冷",
            content="模拟报修，非正式工单。",
            status="submitted",
        ))
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed()
    print("seeded")
