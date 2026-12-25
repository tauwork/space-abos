# 商办资产智能业务操作系统

一期可运行版本。单体后端、运营管理后台、微信小程序。当前使用前海大厦模拟数据，不是业主正式台账。地址取自公开区位信息，房源、租金、入驻企业和账单均为虚构。

## 本次开工采用的默认

用户要求开始开发。设计文档中尚未逐项确认的事项，按文档建议默认落地：

- 一个园区，表结构保留 `park_id`
- 小程序底栏：AI、预定、服务、我的
- 预定提交后由后台确认并生成核销码；不接通微信支付、钱包、佣金
- 不做电子签；发票只登记
- 合同审批节点先做成提交、主管审批、生效
- AI 先按规则回查业务数据和已发布知识；未配置大模型密钥时不把数据送到外部模型

本地演示账号（仅开发环境）：

| 账号 | 角色 | 密码 |
| --- | --- | --- |
| admin | 系统管理员 | ChangeMe123 |
| supervisor | 运营主管 | ChangeMe123 |
| finance | 财务 | ChangeMe123 |
| leasing | 招商 | ChangeMe123 |
| service | 客服 | ChangeMe123 |
| asset | 资产 | ChangeMe123 |

## 启动

需要 MySQL 8，数据库 `space_abos`，用户 `abos`。

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHONPATH=. .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

```bash
cd admin-web
npm install
npm run dev
```

- 管理后台：http://127.0.0.1:5173
- 小程序浏览器预览（开发核对，非正式产品面）：http://127.0.0.1:8000/preview
- 微信开发者工具打开 `mini-program/`。当前 App ID 为 `wx4ee6a3b3a2e2606a`。未配置 App Secret 时，真机微信登录不可用，开发环境会回退到开发登录。

## 测试

```bash
cd backend
PYTHONPATH=. .venv/bin/pytest -q
```
