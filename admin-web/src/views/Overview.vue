<template>
  <div class="page">
    <h2>{{ data?.park_name || '经营概览' }} · 经营概览</h2>
    <p class="muted">当前为前海大厦模拟数据。出租率只按空间状态汇总，正式口径待 A2 确认。</p>
    <el-row :gutter="12" v-if="data">
      <el-col :span="6" v-for="item in cards" :key="item.label">
        <el-card><div class="muted">{{ item.label }}</div><div class="num">{{ item.value }}</div></el-card>
      </el-col>
    </el-row>
    <p v-if="error" class="error">{{ error }}</p>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'

const data = ref(null)
const error = ref('')
const cards = computed(() => {
  if (!data.value) return []
  return [
    { label: '可租面积', value: data.value.leasable_area },
    { label: '已租面积', value: data.value.leased_area },
    { label: '出租情况', value: data.value.occupancy_display },
    { label: '待确认预定', value: data.value.pending_bookings },
    { label: '未关闭线索', value: data.value.open_leads },
    { label: '未关闭工单', value: data.value.open_work_orders },
    { label: '未结清账单', value: data.value.unpaid_bills },
    { label: '空间数', value: data.value.space_count },
  ]
})
onMounted(async () => {
  try { data.value = await api('/api/admin/v1/reports/overview') }
  catch (err) { error.value = err.message }
})
</script>

<style scoped>
.num { font-size: 24px; margin-top: 8px; }
.error { color: #b42318; }
.el-col { margin-bottom: 12px; }
</style>
