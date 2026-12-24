<template>
  <div class="page">
    <div class="head">
      <h2>{{ title }}</h2>
      <el-button @click="load">刷新</el-button>
    </div>
    <p v-if="error" class="error">{{ error }}</p>
    <el-table :data="rows" stripe empty-text="暂无数据">
      <el-table-column v-for="col in columns" :key="col[0]" :label="col[1]" min-width="120">
        <template #default="{ row }">{{ display(row[col[0]]) }}</template>
      </el-table-column>
      <el-table-column v-if="action" label="操作" width="220">
        <template #default="{ row }">
          <el-button v-if="action === 'booking' && row.status === 'pending_confirm'" size="small" type="primary" @click="confirmBooking(row)">确认预定</el-button>
          <el-button v-if="action === 'service' && row.status === 'submitted'" size="small" @click="handleService(row)">受理</el-button>
          <el-button v-if="action === 'work' && row.status !== 'closed'" size="small" @click="processWork(row)">处理完成</el-button>
          <el-button v-if="action === 'bill' && row.status !== 'paid'" size="small" type="primary" @click="pay(row)">登记收款</el-button>
          <el-button v-if="action === 'contract' && row.status === 'draft'" size="small" @click="submitContract(row)">提交审批</el-button>
          <el-button v-if="action === 'contract' && row.status === 'approving'" size="small" type="primary" @click="approve(row)">审批通过</el-button>
          <el-button v-if="action === 'contract' && row.status === 'pending_effect'" size="small" type="primary" @click="activate(row)">生效</el-button>
          <el-button v-if="action === 'session'" size="small" @click="openSession(row)">查看</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-dialog v-model="dialog" title="会话内容" width="560px">
      <p v-for="(msg, idx) in messages" :key="idx"><b>{{ msg.role }}：</b>{{ msg.content }}</p>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '../api'

const props = defineProps({ title: String, path: String, columns: Array, action: String })
const labels = {
  vacant: '空置', leased: '已租', reserved: '预留', unavailable: '不可租',
  published: '已上架', offline: '已下架', draft: '草稿',
  enterprise: '企业', person: '个人', active: '有效', potential: '潜在',
  new: '新线索', assigned: '已分配', following: '跟进中', closed: '已关闭',
  approving: '审批中', pending_effect: '待生效',
  unpaid: '未收', partial: '部分收款', paid: '已收', overdue: '逾期',
  pending_confirm: '待确认', ready: '待使用', completed: '已完成', cancelled: '已取消',
  submitted: '已提交', processing: '处理中', waiting_confirm: '待客户确认',
  open: '进行中', handed_off: '已转人工',
  meeting: '会议室', desk: '工位', studio: '直播间',
  hour: '小时', day: '天', month: '月', session: '场',
  true: '是', false: '否',
  login: '登录', 'receipt.create': '登记收款', 'contract.activate': '合同生效',
  'booking.create': '提交预定', 'booking.confirm': '确认预定', admin_user: '后台账号',
}
function display(value) {
  if (value === true || value === false) return labels[String(value)]
  if (value === null || value === undefined || value === '') return '—'
  return labels[value] || value
}
const rows = ref([])
const error = ref('')
const dialog = ref(false)
const messages = ref([])

async function load() {
  error.value = ''
  try { rows.value = await api(props.path) }
  catch (err) { error.value = err.message }
}
async function run(fn) {
  try { await fn(); ElMessage.success('已处理'); await load() }
  catch (err) { ElMessage.error(err.message) }
}
function confirmBooking(row) { return run(() => api(`/api/admin/v1/booking/orders/${row.id}/confirm`, { method: 'POST' })) }
function handleService(row) { return run(() => api(`/api/admin/v1/service-requests/${row.id}/handle?status=processing`, { method: 'POST' })) }
function processWork(row) { return run(() => api(`/api/admin/v1/work-orders/${row.id}/process`, { method: 'POST' })) }
function pay(row) { return run(() => api('/api/admin/v1/receipts', { method: 'POST', body: JSON.stringify({ bill_id: row.id, amount: row.amount_due, received_at: new Date().toISOString().slice(0, 10), method: 'bank' }) })) }
function submitContract(row) { return run(() => api(`/api/admin/v1/contracts/${row.id}/submit`, { method: 'POST' })) }
function approve(row) { return run(() => api(`/api/admin/v1/contracts/${row.id}/approve?decision=approved`, { method: 'POST' })) }
function activate(row) { return run(() => api(`/api/admin/v1/contracts/${row.id}/activate`, { method: 'POST' })) }
async function openSession(row) {
  messages.value = await api(`/api/admin/v1/ai/sessions/${row.id}`)
  dialog.value = true
}
onMounted(load)
watch(() => props.path, load)
</script>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: center; }
.error { color: #b42318; }
</style>
