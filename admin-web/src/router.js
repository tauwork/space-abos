import { createRouter, createWebHistory } from 'vue-router'
import { getToken } from './api'
import Login from './views/Login.vue'
import Shell from './views/Shell.vue'
import Overview from './views/Overview.vue'
import ListPage from './views/ListPage.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: Login },
    {
      path: '/',
      component: Shell,
      children: [
        { path: '', component: Overview },
        { path: 'spaces', component: ListPage, props: { title: '空间台账', path: '/api/admin/v1/spaces', columns: [['code', '编号'], ['name', '名称'], ['status', '状态'], ['leasable_area', '可租面积'], ['publish_status', '上架']] } },
        { path: 'leads', component: ListPage, props: { title: '招商线索', path: '/api/admin/v1/leads', columns: [['contact_name', '联系人'], ['contact_mobile', '电话'], ['source', '来源'], ['status', '状态'], ['intent_note', '意向']] } },
        { path: 'customers', component: ListPage, props: { title: '客户', path: '/api/admin/v1/customers', columns: [['name', '名称'], ['customer_type', '类型'], ['status', '状态'], ['credit_code', '信用代码']] } },
        { path: 'contracts', component: ListPage, props: { title: '合同', path: '/api/admin/v1/contracts', columns: [['contract_no', '编号'], ['status', '状态'], ['monthly_rent', '月租'], ['start_date', '开始'], ['end_date', '结束']], action: 'contract' } },
        { path: 'bills', component: ListPage, props: { title: '账单与收款', path: '/api/admin/v1/bills', columns: [['bill_no', '账单'], ['amount_due', '应收'], ['amount_paid', '已收'], ['status', '状态']], action: 'bill' } },
        { path: 'bookings', component: ListPage, props: { title: '预定订单', path: '/api/admin/v1/booking/orders', columns: [['order_no', '订单'], ['name', '资源'], ['start_at', '开始'], ['amount_payable', '金额'], ['status', '状态'], ['verify_code', '核销码']], action: 'booking' } },
        { path: 'services', component: ListPage, props: { title: '服务申请', path: '/api/admin/v1/service-requests', columns: [['request_no', '编号'], ['title', '事项'], ['category', '类型'], ['status', '状态']], action: 'service' } },
        { path: 'works', component: ListPage, props: { title: '报事工单', path: '/api/admin/v1/work-orders', columns: [['order_no', '编号'], ['title', '标题'], ['status', '状态'], ['safety_flag', '安全类']], action: 'work' } },
        { path: 'sessions', component: ListPage, props: { title: 'AI 会话', path: '/api/admin/v1/ai/sessions', columns: [['id', '会话'], ['mp_user_id', '用户'], ['status', '状态']], action: 'session' } },
        { path: 'audit', component: ListPage, props: { title: '审计日志', path: '/api/admin/v1/audit-logs', columns: [['action', '动作'], ['object_type', '对象'], ['object_id', '编号'], ['detail', '说明'], ['created_at', '时间']] } },
      ],
    },
  ],
})

router.beforeEach((to) => {
  if (to.path !== '/login' && !getToken()) return '/login'
  return true
})

export default router
